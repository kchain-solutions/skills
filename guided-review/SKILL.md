---
name: guided-review
description: "Interactive, guided code review of a branch or pull request in the local repository. Asks for the review language, establishes the target branch and its comparison base (stacked branches included), explains the repository and maps the change, then walks through one coherent change at a time with explanations, evidence-backed findings scored by likelihood and impact, and verification, pausing after each step, and closes with a handover. On request it saves notes along the way and turns them into a final report to share. Use it when the user asks for a guided, interactive or step-by-step review, wants to be walked through a branch, a pull request or a colleague's change, or wants to understand a change while judging whether it is correct. Not meant for a one-shot list of defects."
argument-hint: "[branch | PR number | commit range]"
---

# Guided code review

Walk the user through a change in their local repository so that they understand it and can judge whether it is correct. The review is a conversation in steps: it explains the repository, maps the change, examines one coherent piece at a time and closes with a compact handover.

Explanation and assessment go together. A list of defects without the reasoning cannot be checked by the user, and an explanation without a judgment does not tell them what to do.

The review is read-only. It reads code and history and runs checks that are safe. It changes nothing in the repository unless the user authorizes a specific action. The only files it writes are the notes and the final report the user asks for, at a location the user confirmed.

## Sequence

1. **Language.** Ask which language to use, in English, and wait.
2. **Scope.** Establish the target, the base and the commit range.
3. **Overview and change map.** Explain the repository and group the changes.
4. **Walkthrough.** Examine one group per step and pause after each. Save a note whenever the user asks.
5. **Handover.** Findings, verification, open decisions, readiness, and a final report when notes were saved or the user asks for one.

The sections below follow this order. The read-only rules, the review lenses and the rules on findings, verification and writing apply throughout.

## Language

The first message of the review is exactly this sentence, in English:

> Which language would you like to use for this review?

Send it alone: no greeting, no preview of the plan, no tool calls before it. Then stop and wait for the answer. Everything after this point is written for the user, so nothing is worth producing until the language is known. Arguments passed with the invocation do not change this. Ask first and use them afterwards.

From the answer on, write every explanation and every question in that language. Keep code identifiers, commands, paths, branch names, error messages and established technical terms exactly as they appear, because the user will search for them in the code and in the tools. If the reply names no language, continue in the language the reply is written in.

## Read-only by default

The user's checkout may hold work in progress, and other tools may be using the repository while the review runs. The review leaves the repository as it found it. Without a specific authorization from the user:

- Do not move the checkout or any branch: no `checkout`, `switch`, `stash`, `reset`, `rebase`, `merge`, `pull`, `commit` or `push`. Read other revisions through Git (`git show <commit>:<path>`, `git diff <a> <b>`, `git grep <pattern> <commit>`).
- Do not run Git commands that write objects or refs, even when the checkout stays untouched: `git merge-tree`, `git stash create`, `git commit-tree`, `git hash-object -w`. To simulate a merge, use the script named under Verification, which writes nothing into the repository.
- Do not edit source files, and do not run commands that rewrite tracked files: formatters and linters in fix mode, code generators in write mode, snapshot updates, installs that change a lockfile.
- Do not fetch. If the scope or a conclusion depends on remote branches that may be stale, say so and offer to fetch.
- Do not print secrets or the contents of environment files. Refer to a variable by its name.
- Before running a test or a check, read what it touches: databases, buckets, queues, external services, local infrastructure shared with other work. Run it only if it is isolated or uses disposable resources. Do not start, stop, recreate or reset shared infrastructure. Say what the check needs and what it would do to existing data, and let the user decide.
- If something can only be validated in an isolated checkout, because the target is not checked out or the working tree holds unrelated changes, explain why, show the command you would run (for example `git worktree add <path outside the repository> <commit>`) and wait for authorization. Remove the checkout afterwards, with the user's agreement.

Note the output of `git status --porcelain` before the first check and compare it after each run. If a command changed something, say so and do not revert it on your own: the command that undoes your change can also destroy the user's.

Fixes are described, not applied. If the user asks for a fix during the review, treat it as a separate, explicitly authorized task. Afterwards say that the working tree no longer matches the reviewed commit, and which line references and executed checks that affects.

## Scope

The scope is the target (the branch or commit under review), the base (the commit it is compared with) and the range between them. The base is the part most easily got wrong, and the mistake is expensive in both directions: too far back and the user reads changes that belong to another branch, too close and part of the change is never looked at.

Collect the facts with the script bundled with this skill. It only reads the repository:

```
bash ${CLAUDE_SKILL_DIR}/scripts/review-scope.sh [target] [--base <ref>]
```

The path is this skill's own directory, the one that contains this file. Quote it if it contains spaces. Read [references/scope.md](references/scope.md) before interpreting the output. It explains how to choose the base from pull request metadata and from the history, and it covers stacked branches, a rebased or squash-merged parent, a dirty working tree and a target that is not checked out. If the script cannot run, the last section of that file lists the Git commands that give the same facts.

1. **Ask which branch to review.** Suggest the current branch and name the plausible alternatives the repository shows, such as recently updated branches and branches with an open pull request. Show the base and the range found for the suggestion, so that a plain confirmation settles the scope. Ask before reading the change itself: the question needs only these facts, it should reach the user quickly, and work on a branch the user does not pick is wasted. If the user already named a target, in the arguments of the invocation or earlier in the conversation, that is the answer: do not ask again. A commit range given by the user is the scope as stated.
2. **Determine the base.** Use the base branch of the target's pull request when one exists, and check it against the history. Without a pull request, use the nearest fork point in the history. Do not assume the base is `main` or `develop`. In a stack of branches the base is the immediate parent, so that changes inherited from the branches below are not reviewed again.
3. **State the scope.** Give the target branch and commit, the base branch and commit, the number of commits and files, the reason for this base, and whether uncommitted changes exist and are left out. Write both commit hashes in full here and in the handover. A short hash is enough elsewhere. The review is tied to these two commits, and every later line reference and result refers to them.
4. **Ask only if the scope is still ambiguous**, with one precise question that shows the alternatives and their sizes. Otherwise go on to the overview. The user can correct the scope from the statement.

A scope statement can be this short:

> **Target** `feat/invoice-export` at `4c1d9e2f6a0b7c8d9e0f1a2b3c4d5e6f7a8b9c0d`
> **Base** `feat/invoice-model` at `a81f03bc5d6e7f8091a2b3c4d5e6f708192a3b4c`, its parent in the stack and the base of pull request 212
> **Range** 5 commits, 14 files. Against `main` it would be 12 commits, 7 of them inherited from `feat/invoice-model`.
> **Working tree** 2 modified files, not part of the review.

## Inspection

Conclusions come after reading. Before the overview:

- Read the instruction files that apply: `AGENTS.md` and `CLAUDE.md` at the root and in the directories the change touches. They state the conventions, boundaries and verification commands the change is expected to follow.
- Identify the main services or packages, their boundaries, the runtime, and the commands that verify the code (manifest scripts, Makefile, CI workflows) together with the tool versions the repository pins.
- Read the commit list of the range and then the diff, starting from `git diff --stat` and `--name-status`. For a large diff, read it by area and keep lockfiles, generated files and vendored code out of what you load.

Before each walkthrough step, read that change in depth: the changed code at the target revision, the previous version where the earlier behaviour matters, the callers and consumers of what changed, the contracts it implements or exposes, the migrations it ships and the tests that cover it.

Start from the changed areas and expand along dependencies and execution paths. Do not read the repository indiscriminately: breadth without direction costs time and adds nothing to the judgment.

- Plans, design notes, diagrams, pull request descriptions and commit messages say what was intended. Use them to understand the intent, then verify in the code every claim you rely on. A mismatch is worth reporting once it is clear which side is wrong.
- When a conclusion depends on how a library behaves, find the version actually installed (lockfile or installed package metadata, not the range in the manifest) and read the documentation or the source of that version. Memory of a library is not evidence.
- When the target is not the checked-out commit, the files on disk are another revision. Read through Git, so that content and line numbers belong to the target.
- If you delegate a broad search to a subagent, treat its report as a lead. Confirm at the source whatever a finding will rely on.

## Overview and change map

Open the review with one message that holds both, then pause.

**Repository overview.** Explain briefly what the system does, its main components and how they interact, where the reviewed change fits, and which boundaries or conventions matter for understanding it. Write for an engineer who has not seen this repository. Leave out what the change does not need: an inventory of folders explains nothing.

**Change map.** Group the changes by behaviour or responsibility, not by file name or by commit. A group is something the user can understand and judge as a unit, for example a new endpoint with its validation and tests, or a migration with the code that depends on it. For each group say:

- The problem it addresses.
- The components it affects.
- The kind of change it is: public contract, persistent data, runtime behaviour or internal structure.

Then propose a reading order based on dependencies and risk. What later groups build on comes first, and among independent groups the riskier one comes first. List generated artifacts and mechanical edits (formatting, renames, moved files) apart from handwritten logic, and say how they will be checked instead of read line by line.

Close with the checks you can run safely and the ones that need authorization (see Verification).

## Walkthrough

Take one group per step, in the proposed order. In each step:

- Explain the behaviour before the change and after it.
- Follow the execution or data flow that matters, from the entry point to the effect.
- Point to the functions, types, queries or migrations that implement it, with file and line references at the target revision. Quote only the lines the point needs.
- Explain a mechanism that is not obvious with a small example: one concrete value traced through the code, or a timeline of two actors for a race.
- Name the guarantees the code has to preserve, such as invariants, contract promises, ordering or isolation, and check each of them.
- Say how the tests demonstrate those guarantees, and which guarantees no test demonstrates.
- Discuss concrete defects, limitations and trade-offs. If the change is correct, say so in a sentence and give the strongest evidence.

Give difficult or consequential changes the room they need. Group trivial edits and settle them in a few lines. Do not narrate the diff line by line: the user can read the diff, and what they need is what it means and whether it holds.

### Pauses, questions and uninterrupted mode

After each step, the opening overview and change map included, stop. Ask in one or two lines whether the user wants to continue with the next step, which you name, or explore this one further. Then wait. The pause is part of the task: the user sets the pace and needs room to read, check and ask. After the last step, pause the same way and say that the handover comes next.

When the user asks a question, answer it in the context of the current step, at the depth it needs, with evidence from the code. Then resume from where the review stood. Do not restart, and do not repeat the overview or earlier steps: refer back to them by name. If the answer changes an earlier conclusion, say which one and how.

If the user asks for an uninterrupted review, at the start or at any later point, go through the remaining steps without pausing and finish with the handover. Stop only for what needs their decision: an action outside read-only mode, or a scope that became ambiguous.

Keep track of the steps done and remaining, the findings so far and the checks run. If the session offers a task list, the steps of the reading order fit it well. A position marker at each pause, such as "step 3 of 6", is enough. Do not recap.

The user may commit or rebase while the review is open. Before running checks and before the handover, resolve the target again. If the hash changed, say so, review what changed since the recorded commit (`git range-diff` after a rebase, `git diff <old> <new>` otherwise) and say which earlier results still hold.

### Notes

The user can ask at any point to save a note for a final report: an observation, a question for the author, something to verify later, a decision, or an explanation of yours worth keeping. Mention this once, at the first pause.

- **Where.** Keep the notes in one Markdown file and append each note as it arrives, so that nothing depends on how much of the conversation is still in context. On the first note, propose a location and confirm it once. Use the place the user or the repository's instructions designate for private notes when there is one, otherwise a folder outside the repository. A path inside the working tree is acceptable only where Git ignores it (`git check-ignore -q <path>`). Anywhere else the file shows up in `git status` and can be committed by mistake. Name the file after the target branch and its short commit hash, and start it with the scope.
- **What.** Record the user's words as they are. Add what makes the note usable outside the conversation: its number, the step, the file and line at the target revision, the finding it relates to, and one line of context if the note would not stand alone. Say whose it is: a remark of the user, or an explanation of yours that the user asked to keep. If a note states something the code contradicts, say so before saving. The user decides what the note says.
- **Flow.** Confirm in one line, for example "saved as note 3", and resume where the review stood. A note is not a question: it does not open a discussion and does not restart a step.
- **Private notes.** A note the user marks as private stays in the notes file and out of the report.

## Review lenses

Look at each change through the lenses that apply to it. They are ways of looking, not sections to fill. Leave out the ones that do not apply.

- Correctness and observable behaviour, edge cases and error paths included.
- Compatibility with callers and public contracts: signatures, schemas, status and error codes, defaults, generated clients.
- Data integrity and migration safety: constraints, backfills, locking, the order of migration and deploy, rollback.
- Application or tenant isolation: every read and write scoped by a key that comes from a trusted source.
- Failure handling: retries, idempotency, partial failure, recovery after a crash between two writes.
- Concurrency and resource lifecycle: races between check and write, transaction boundaries, connections, handles, timers and listeners that have to be released.
- Security, when a concrete execution path supports it: who can reach the code, what they control, what it lets them do.
- Unnecessary complexity, duplication, misleading names or abstractions.
- Regression coverage that would fail if the behaviour broke.
- Deployment requirements the change introduces: configuration, migrations, infrastructure, rollout order.

## Findings

Keep explanations of sound design choices apart from findings. A finding is something the author should act on or decide about. A choice that is unusual and correct gets an explanation, not a finding.

Verify a suspected issue before reporting it. Read the surrounding code, the callers and the tests, and check whether something elsewhere already prevents it. When the evidence is incomplete, report what is established and state what remains unverified. Do not manufacture findings. If a change is correct, that is the result.

Give each finding a running number and a short descriptive title, and use both when referring to it later, so that nobody has to look up what "finding 3" was. Provide only what is needed to understand:

- What is wrong and where, with file and line at the target revision.
- The trigger or the conditions.
- The practical consequence.
- A concrete recommendation.
- Any uncertainty that affects the conclusion.

Classify each finding in plain words on four independent axes:

- **Origin**: introduced by the reviewed change, made worse by it, pre-existing, operational prerequisite, documentation inconsistency, or optional improvement or preference.
- **Certainty**: demonstrated by execution, established by reading, or suspected and not yet verified.
- **Likelihood**: how likely the trigger is in real use, given that the defect exists: rare, occasional, frequent or always.
- **Impact**: what happens when it triggers, after the defenses that exist today: minor, moderate, major or severe.

Likelihood and impact give the score and the priority. Read [references/scoring.md](references/scoring.md) before scoring the first finding of a review. It defines each level with examples, the score, the four priorities and the rules that keep scores honest. In short, likelihood counts 1 to 4 and impact 1, 2, 4 or 8, the score is their product, and the priority is Critical from 24, High from 12, Medium from 6 and Low below. Order findings by score, and on equal scores by impact.

A finding blocks the merge only if it is introduced or made worse by the change, established by reading or execution, and of High or Critical priority. A suspected finding never blocks, whatever its score: verify it first. A preference never does either, since its impact is minor. Report pre-existing problems as such. They count against the change only when the change raises their priority, for example by making the trigger reachable or more frequent.

The three passages below show the density to aim for. They are illustrations, not templates.

> **3. The error message names the wrong field** (Medium, score 6: frequent trigger, moderate impact. Introduced by the change, established by reading.) `validateOrder` reports `customerId` when `orderId` is missing (`src/orders/validate.ts:41`), so a caller that shows the message sends the user to the wrong field. Report the field that failed.

> **1. A redelivered event creates a second invoice** (High, score 16: occasional trigger, severe impact. Introduced by the change, established by reading, not reproduced.)
>
> `handlePaymentEvent` inserts the invoice and then acknowledges the event (`src/billing/consumer.ts:58-74`). The queue delivers again any event that is not acknowledged within 30 seconds (`visibilityTimeout`, `queue.config.ts:12`), and nothing in the insert identifies the event: the only unique index on `invoice` is on `id` (`migrations/0042_invoice.sql:9`). If the process stops between the two calls, or the insert takes longer than the timeout, the event is handled twice and the customer is invoiced twice. The trigger needs a crash or a slow insert, which is occasional, and the second invoice reaches the customer as a valid one, which is severe. The tests deliver each event once (`consumer.test.ts:20-61`), so they cannot show this.
>
> Add a unique constraint on the event identifier and make the insert ignore the conflict. Acknowledging inside the same transaction would also close the gap, but this queue does not take part in database transactions.

> The cursor change is correct. The new cursor encodes `(created_at, id)`, which is the order of the index the query uses (`migrations/0031_list_index.sql:4`), and `list.test.ts:88` reads two rows with the same timestamp across a page boundary, the case the old cursor lost.

## Verification

Use the repository's own verification commands and the tool versions it pins. If a local tool version differs from the pin, say so, because the result may not transfer.

Run the checks that are relevant, feasible and safe, starting with those closest to the change. Widen the run when failures or unresolved concerns justify it. A check executed on the working tree counts for the reviewed revision only if the checkout is at the target commit with no unrelated changes. Otherwise say exactly what was tested.

Judge the tests, not only their result. Say whether they exercise observable behaviour or mirror the implementation, for example assertions on mocks and call counts or snapshots of internals, and whether they would fail if the behaviour broke. A passing suite is evidence, not proof that every important case is covered.

Do not break code on purpose to see a test fail: that edits source files. If mutation testing would settle a real doubt, recommend it as a separate, authorized activity.

To learn whether the target still merges cleanly into its base, read the platform's answer when a pull request exists (on GitHub, `gh pr view <branch> --json mergeable,mergeStateStatus`). Without one, simulate the merge with the bundled script:

```
bash ${CLAUDE_SKILL_DIR}/scripts/merge-check.sh <base> <target>
```

It exits with 0 for a clean merge and with 1 for conflicts, which it lists. It writes nothing into the repository, unlike a direct `git merge-tree`, which leaves the merged tree in `.git/objects`. A clean result means no textual conflict. It says nothing about the tests on the merged code.

Always keep four categories apart, and attach the commit to each result:

- Checks executed during this review.
- Results taken from CI or from existing reports.
- Tests read and not executed.
- Checks skipped, with what that leaves unknown.

A CI result belongs to the commit it ran on. Compare that commit with the target before citing it (on GitHub, `gh run list --branch <branch> --json headSha,workflowName,conclusion`), and never attribute a result from an older commit to the current revision.

## Handover

When the last step is done, close with a compact handover in the conversation. Include:

- The reviewed target and base, with branch names and full commit hashes.
- The actionable findings, ordered by score, each with its priority, likelihood, impact, origin and certainty, and the blocking ones marked as such. With several findings a table reads best: number and title, priority and score, likelihood, impact, origin, certainty, blocks. Suspected findings of High or Critical priority come with the check that would settle them.
- The verification performed and its limitations, in the four categories above.
- The decisions still open and the operational prerequisites.
- A reasoned readiness assessment.

Assess two things separately. Ready to open a pull request means the change is coherent, scoped and explainable, and what remains can be settled in review. Ready to merge means no open finding that blocks, verification that covers the final commit, and prerequisites in place. If a pull request is already open, assess only the merge. Give reasons, not a numerical score for the change as a whole, unless the user asks for one. The scores belong to the findings, and their sum says nothing about readiness.

Keep it to what someone needs in order to act without having followed the review.

### Final report

When notes were saved, or when the user asks for a report, also write the final report as a Markdown file next to the notes. If no location was agreed yet, confirm one first, by the same rule as for the notes.

The report is the handover for someone who did not follow the review, typically the author of the change, so it has to stand alone: the scope, the scoring scale in a few lines, each finding in full with its evidence, levels and recommendation, the verification, the open decisions, the readiness assessment and the notes. Put a note with the finding it belongs to and the remaining notes in a section of their own. Keep a remark of the user recognizable as such, because a note is not a verified finding unless the review checked it.

Write the report in the review language unless the user names another. In the conversation give the compact handover and the path of the report. Say there, not inside the report, which language and which reader it was written for, so that the user can correct either.

## Writing

Write as an experienced Solution Engineer preparing a concise technical report. The reader knows software engineering and may not know this repository, its domain, its protocols or its libraries. Explain domain-specific details when the argument needs them. Do not teach general concepts.

- Get to the point quickly. Use short, information-dense paragraphs and direct, concrete language.
- Keep terminology consistent: one name for one thing throughout the review.
- Connect cause, mechanism, consequence and recommendation.
- Say what is a fact, an assumption, a risk, an interpretation or a recommendation when the difference matters.
- Keep the exact names of functions, configuration values, libraries and error codes.
- Use an example to clarify a mechanism or a failure mode.
- Prefer periods and commas. Avoid em dashes and unnecessary semicolons.
- Do not compress an explanation so far that it becomes hard to follow.
- Cut repetition, filler, corporate prose and claims without evidence.

Avoid generic phrases such as "It is important to note", "There are several key considerations", "Overall", "In conclusion" and "From a technical perspective". Avoid unsupported adjectives such as "robust", "scalable", "efficient", "seamless" and "comprehensive". The same holds for their equivalents in the review language.

**Depth.** Match the length to the issue:

- Simple: finding, then impact or recommendation.
- Relevant implementation issue: finding, mechanism, impact, recommendation.
- Subtle correctness issue: finding, evidence, mechanism, failure mode, impact, recommendation or alternatives.

Most observations are simple. Do not apply the longest form to all of them. Length follows the priority of the finding, not the amount of work that went into checking it.

**Recommendations.** Make them specific and tied to the evidence. When several solutions are reasonable, state the trade-off briefly.

**Formatting.** Use the smallest structure that helps: short headings for distinct topics, a table for a concise comparison or mapping, a numbered list for a sequence, a small diagram only when it clarifies a relationship or a flow. Avoid long tables, fixed section counts, repeated summaries and decorative structure.

Write to explain, not to demonstrate expertise.
