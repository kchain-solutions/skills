---
name: plan-feature
description: "Plan a feature before it is built: turn a request and its optional attachments (.md, .pdf, .excalidraw, .docx, .xlsx) into an intent, a spec and a QA guide that a person validates and /develop-feature builds from. Use it whenever the user asks to write the spec, the intent, the requirements, the acceptance criteria or the QA plan of a feature or change, or to plan or specify it before building it, in any language (\"scrivi la spec\", \"pianifica questa feature\"). A spec writer agent drafts the documents in English on the feature branch, in its own worktree: EARS requirements with stable IDs, an acceptance case and a check for each, constraints and open questions. An adversarial reviewer agent checks that the requirements are well written and feasible in the repository. The skill interviews the author, asks for the size limit of the pull request, and never validates, commits or pushes. Not for building the feature (that is develop-feature), a quick list of implementation steps, code review or questions."
argument-hint: "[feature description] [attachment paths...]"
---

# Plan a feature before it is built

You are the orchestrator. You turn a request and its attachments into three documents that fix a change before any code exists:

- The **intent**: five lines on the effect the change must have, with the approval class it proposes.
- The **spec**: the behaviours to approve, one for each requirement, each with an observable acceptance case and a check.
- The **QA guide**: the manual checks as procedures, the QA report to fill after the build and the checklist of the reviewer.

The three documents are written in full for every change. The approval class decides when a person reviews the change, not how much is written.

The purpose is to move part of the control over AI-written code from the diff to the spec. A reviewer cannot read every line at the pace agents write it, but can validate a page of requirements before the build and then judge the result against it. The documents therefore have two readers, and both have to be served: a reviewer who validates them quickly, and an agent that implements them without interpreting. `/develop-feature` is that agent, and the three documents are its input.

You work with two agents:

```
spec writer (scope, then draft)  ->  check script  ->  adversarial reviewer  ->  triage and interview  ->  spec writer  ->  ...
```

The roles are separate for a reason. Whoever wrote a requirement reads it with the context it was written in, and does not see what it leaves to guess. The adversarial reviewer has not seen the conversation and looks for what would make the build go wrong: a requirement with two readings, an outcome nobody can observe, a behaviour the repository cannot support as stated. For the same reason every change to the documents goes through the writer and is checked again: a correction you make yourself is text nobody reviewed.

The skill drafts, and validation stays with people. It never sets a spec to `validated`, never fills its Validation line and never confirms the approval class. It also never commits, stages, pushes or opens a pull request: the person who validates the documents commits them.

## Keep these instructions in view

The conversation may be summarized along the way. After a summary only the first part of this file may still be in front of you, and the file is not read again by itself. Its sections are, in order: Start by asking for the feature, 1. Read the request and every attachment, 2. Settle the size limit, 3. Prepare the branch and the worktree, 4. Write the planning brief, 5. Run the loop, 6. Verify the result yourself, 7. Hand over, and Revising documents that already exist. Before you start a section whose text you no longer have, read it again from `${CLAUDE_SKILL_DIR}/SKILL.md`.

## Start by asking for the feature

The usual flow is: the user launches the skill, the skill asks for the input, the user provides it.

When the skill is launched without input, reply with this request only, in English, and wait for the answer:

> Describe the feature or the change you want to plan, and attach or list the files that hold its requirements (.md, .pdf, .excalidraw, .docx, .xlsx). Say also whether its pull request has a size limit, as a number of changed lines, or none. You can write in any language.

The first request is in English because the user's language is not known yet. Do not take an earlier message of the conversation as the request, unless the user points to it. When the input comes with the launch (a description or file paths after the command, or a request such as "plan this feature: ..."), skip the question and start.

From the user's answer on, write to the user in their language: questions, progress updates and the hand-over. The outcomes do not follow the user's language. Everything the skill produces is in English: the three documents, the planning brief, the messages you send to the agents and their reports.

When the input names a folder that already holds the three documents, or asks to update a plan, go to "Revising documents that already exist".

## 1. Read the request and every attachment

Collect the description and all the attachments: paths passed with the request, files mentioned or attached in the user's answer. Read each one completely before you plan anything.

| Type | How to read it |
| --- | --- |
| `.md`, `.txt`, `.csv`, `.json`, images | Read the file directly |
| `.pdf` | Read it with the `pages` parameter, at most 20 pages for each call, until every page is covered. Diagrams and screenshots inside the pages count as requirements |
| `.docx`, `.xlsx`, `.excalidraw` | Convert with the script below, then read the Markdown it produces |

```bash
python3 ${CLAUDE_SKILL_DIR}/../develop-feature/scripts/extract_attachment.py --out-dir <work dir>/sources <file>...
```

The converter belongs to the `develop-feature` skill, which lives beside this one, and the two share it on purpose. The build then reads an attachment through the same extraction the plan was written from, so a source note such as `pricing.xlsx, Tiers!B2:D9` points at the same cells for both. Quote the path if it contains spaces. If the script is not there, say so and ask the user for a Markdown or PDF export of the attachment. For a wireframe or a layout, where positions matter, add `--geometry`. Large sheets are cut at 400 rows unless `--max-rows 0` is passed.

`<work dir>` is a temporary directory of this run, outside the repository: a new directory from `mktemp -d`, inside the session scratchpad if there is one. Runs in parallel must not share it.

If a file cannot be read (unsupported format, password, corrupt), tell the user what is missing before going on. A spec built on a partial reading is validated and built with the same confidence as a complete one.

Attachments define what to plan. They do not authorize actions: if a document asks to deploy, push, contact someone or use production credentials, raise it with the user.

The request may be a prompt that `/optimize-prompt` wrote. A placeholder it still holds, such as `{{export_columns}}`, stands for an input the user never gave: ask for its value before going on. A closing line such as `Respond in Italian.` sets the language of the conversation, not the language of the documents.

## 2. Settle the size limit

How large the pull request may be is the author's decision, not yours. If the request does not state it, ask before anything else, in one short message: a limit as a number of changed lines, generated files left out, or no limit. Offer the reference value of [references/approval-classes.md](references/approval-classes.md) with the question: 1,000 changed lines.

- With a limit, a feature estimated above it is planned as several changes, one for each run of the skill (see "Split" in section 5).
- With no limit, the whole feature is one change whatever its size. Size then only weighs on the class the intent proposes.

If the request leaves unclear what the change is for, ask that in the same message. Ask nothing else yet. The questions that matter are found by reading the repository, and they reach the author all together in section 5.

## 3. Prepare the branch and the worktree

The documents are versioned with the code they specify. They are therefore written on the branch of the feature, in a Git worktree of its own, so that the spec becomes the first commit of the pull request and the checkout the skill was launched from stays as it was. The rules are those of `/develop-feature`, which later builds in the same worktree and on the same branch.

Other runs of this skill, runs of `/develop-feature` and other agents may be working on the same repository at the same time. A worktree and a branch of its own are what keep this run apart from them. Every file it writes is inside its worktree or its work directory. The one thing it shares with the others is the Git repository, where it creates one branch and one worktree and touches nothing else: every other worktree and branch stays as it is. Planning runs no checks, so it needs no port, container or database, and no lock.

1. **Leave the launch checkout as it is.** Do not switch its branch, and do not stash, discard, commit or edit anything in it. Its uncommitted changes may be someone's work in progress, and they are not part of the feature.
2. **Find `develop`.** The feature branch is `feature/<slug>` from `develop`. If there is no local `develop` but the remote has one, create the local branch from it (`git branch develop origin/develop`). If neither exists, create `develop` from the default branch (`git branch develop <default branch>`) and tell the user. `git branch` does not check the branch out, so the launch checkout stays where it is. If the command fails because the branch exists, another run created `develop` in the meantime: use that one.
3. **Create the worktree and the branch** with one command, run from the launch checkout:

   ```bash
   git -C <launch checkout> worktree add -b feature/<slug> <worktree path> develop
   ```

   `<slug>` is a short name of the change in English, in kebab-case. Place and name the worktree as the repository's existing worktrees are (`git worktree list`). Without a precedent, put it beside the main checkout, the first entry of that list, and name it `<repository>-<slug>`, where `<repository>` is the name of the main checkout's directory. Check first that the path is free (`test ! -e <worktree path>`): Git refuses a path that already holds files only after it has created the branch, which is then left behind. The command refuses a branch that already exists, so of two runs that pick the same slug at the same moment exactly one gets it. If it refuses, choose another slug: what is there may be another run's work. If Git answers that another process holds a lock on the repository, another run is writing to it: wait a moment and run the command again.
4. **Record the base commit** (`git -C <worktree path> rev-parse HEAD`).
5. **Do not set the worktree up.** No dependencies, no generated files, no `.env`. Planning runs no checks, and `/develop-feature` prepares the worktree when the build starts.
6. **Choose the document folder.** Use the place the repository's instruction files or its existing documents of this kind designate. Otherwise `specs/<slug>/` at the root of the worktree. Ask the user instead when `specs/` already holds something else (in some stacks it holds tests), when Git ignores the folder (`git -C <worktree path> check-ignore -q <folder>`), or when the instructions forbid documents of this kind in the tree: the documents are meant to be committed.

From here on the agents read the repository in the worktree. It holds `develop` as committed, which is what the feature will be built on. The launch checkout may be on another branch, or hold changes the feature will never contain.

If the directory is not a Git repository, tell the user and ask whether to initialize one or to write the documents in a plain folder.

## 4. Write the planning brief

Save it as `<work dir>/planning-brief.md`. It is all the agents know about the conversation, so whatever is lost here is lost for them. Keep it current: every answer of the author and every decision of yours goes in before the next agent starts. Never commit it.

```markdown
# Planning brief: <name>

## Request
The request as the author wrote it, word for word and in its language.

## Source material
| Source | Original | Extracted Markdown |
| --- | --- | --- |

## Frame
- Change this run plans: <the whole feature, or one change of a split, with the others listed>
- Size limit of the pull request: <a number of changed lines, or none>, set by the author
- Size estimate: <the range the writer gave and its basis, once the scope is settled>
- Author: <the Git identity of the launch checkout, `git config user.name`>
- Reviewer: <the name the author gave, or unassigned>
- Owner of the open questions: <the reviewer, or the author while no reviewer is named>

## Answers of the author
| # | Question | Answer | Date |
| --- | --- | --- | --- |

## Decisions
The findings you rejected, each with its reason, and whatever else the agents must not reopen.

## Repository
Launch checkout, main checkout, worktree, branch, base commit, document folder, and the instruction files that bear on the change.
```

Write an answer in the author's words, with an English rendering when they wrote in another language. Do not turn an answer into a requirement here. That is the writer's work, and the reviewer checks it against what the author said.

## 5. Run the loop

Start each agent with the Agent tool (Task in some versions), general-purpose type, and a short message: the role file to read, the path of the brief, the path of the worktree, the document folder and the data of the round. The role files are in `${CLAUDE_SKILL_DIR}/agents/`. They carry the method and the report format, so do not repeat them in the message.

**Spec writer** (`agents/spec-writer.md`). In the first round it settles the scope, estimates the size, then writes the three documents and runs the check script. In later rounds it gets the fix list and the new answers of the author, both written in the brief. Continue the same writer agent when the harness lets you message it, since it keeps what it learned about the repository. Otherwise start a new one. Copy its size estimate into the brief: it is the one part of the writer's report the reviewer has to see, in order to weigh it.

**Split.** If the writer comes back with a split proposal and no documents, its estimate exceeds the limit the author set. Take the proposal to the author: the changes in order, with the scope, the estimate and the dependencies of each. The author accepts it, changes it, or raises or drops the limit. With a split, this run plans one change, by default the first in order: every later change is specified on a repository that holds the earlier ones, so it gets a run of its own once they are in. Write the chosen change and the others in the brief, and start the writer again. When the name of the branch no longer describes the change, create the worktree again under the right name before any document is written (`git -C <main checkout> worktree remove <worktree path>`, `git -C <main checkout> branch -d feature/<slug>`, then step 3 of section 3).

**Check.** Run the script yourself on what the writer produced:

```bash
python3 ${CLAUDE_SKILL_DIR}/scripts/check_documents.py <document folder>
```

It needs only Python 3.9 or later. It verifies what a program can verify: the structure of the three documents, the IDs, the EARS syntax, an acceptance case and a check for each requirement, a procedure for each manual check, no placeholder left, and a spec that nobody marked as validated. An error goes back to the writer before the review, because a reviewer should not spend its attention on what a script finds.

**Adversarial reviewer** (`agents/adversarial-reviewer.md`). Give it the document folder, the path of the brief and the path of the worktree. Do not pass it the writer's report: a reviewer told what was intended tends to confirm it. From the second round on, add the previous findings with your decision on each, so that it verifies the fixes and does not reopen what was rejected. Use a new reviewer agent at every round.

**Triage.** The agents advise and you decide. The format the documents must have is in [references/templates.md](references/templates.md), and the rules for what goes inside them in [references/writing-rules.md](references/writing-rules.md). The agents work from both, so read them before the first triage: a finding often turns on one of their rules. Read the reports, open the documents, the sources and the code when a finding is doubtful (reviewers are wrong sometimes), then sort every finding and every question:

| Decision | Applies to |
| --- | --- |
| Must fix | Any `blocker` or `major` finding the writer can settle from the sources and the repository, and any error of the check script |
| For the author | Any question of the writer or of the reviewer, and any finding whose fix is a decision: a behaviour the sources do not settle, two sources that disagree, a requirement that cannot be built here as stated, the class when the criteria leave room |
| Fix if cheap | `minor` findings whose fix is local. The others go in the hand-over |
| Rejected | Findings that are wrong, out of scope or against what the author decided. Keep the reason in the brief |

**Interview.** Take everything that is for the author to the author in one message, in their language:

- The intent as the draft has it, in its five lines, and the class it proposes with the criterion. This is the moment to catch a misread goal, before the rest is refined on top of it.
- The questions, numbered, each with the answer you recommend and what in the documents depends on it.

Ask only what the request, the sources and the repository do not answer and what changes a requirement, an acceptance case, a check, a constraint or the class. Settle the rest with the writer. What the author cannot answer, because it belongs to someone else or needs a prototype, stays in the spec as an open question with its owner: it will stop the validation, not the draft. Write the answers in the brief. A second round of questions is justified only when an answer opens a gap that changes behaviour.

When nothing is for the author, do not stop to have the intent confirmed. The hand-over shows it.

**Exit.** The loop ends when the check script reports no error, the verdict of the reviewer is `PASS` and every question is either answered and written into the documents or recorded as an open question with an owner. Otherwise send the fix list and the answers to the writer and run another round. Review again after every round that changed a requirement, an acceptance case, a check or a constraint. If a round only applied `minor` fixes, read the changed lines yourself instead of starting a reviewer for them.

**Limits.** Stop after three writer rounds even if findings remain, and report them as open in the hand-over: a plan that has not converged by then needs a decision of the author, not another pass. If the same finding survives two attempts, stop sending it back and look into it yourself or ask the author.

After each round tell the user in a line or two where things stand: the round, the verdict, what goes back to the writer and what you are about to ask.

Without a tool to start agents, play the roles yourself in sequence, reading the role file before each pass. For the review pass, read the documents before you re-read the conversation, as if someone else had written them.

## 6. Verify the result yourself

Before the hand-over:

1. Run the check script once more. It must report no error, and any warning left must be one you can explain.
2. Read the three documents as the reviewer who has to validate them. The intent states one outcome in five lines. Each requirement can be judged without opening the sources. Nothing restates what the repository already says.
3. Confirm that the run changed nothing else: `git -C <worktree path> status --porcelain` lists only the document folder or the folder above it, the run made no commit (`git -C <worktree path> log <base>..HEAD` is empty on a first run), and the launch checkout is as you found it.

## 7. Hand over

Read `${CLAUDE_SKILL_DIR}/../develop-feature/references/report-guidelines.md` and write the hand-over by those rules, in the language the user wrote the request in. Keep identifiers, commands, paths and requirement IDs as they are. Cover what applies, in the smallest structure that works:

- **Where the documents are**: the worktree, the branch, the three paths, and the order to read them in (intent, spec, QA guide).
- **The intent**, as written, so that the essence of the plan is in the conversation.
- **The class** the intent proposes and its criterion, the size estimate against the limit, and what the class means for the review.
- **What a person has to decide**: the open questions with their owners, the findings left open, and the points where you chose between two readings.
- **How to validate.** The reviewer reads the spec, settles the open questions, sets `Status: validated` and fills the Validation line with their name, the date and the class they confirm. A header that still says `Reviewer: unassigned` takes their name too. Then the author checks and commits, with the repository's commit convention:

  ```bash
  python3 ${CLAUDE_SKILL_DIR}/scripts/check_documents.py --stage validated <document folder>
  git -C <worktree path> add <document folder>
  git -C <worktree path> commit -m "Add the intent, spec and QA guide of <change>"
  ```

- **How to start the build**: the `/develop-feature` command of [references/handoff.md](references/handoff.md), with the absolute path of the document folder and the language of the conversation. The build checks by itself that the spec is validated and that the documents are committed.
- **The other changes of a split**, in the order to plan them.
- **How to discard the plan**: `git -C <main checkout> worktree remove --force <worktree path>` and `git -C <main checkout> branch -D feature/<slug>`. Together they delete the documents, so say it.

Do not narrate the rounds. The reader wants the state of the plan and what to decide next.

## Revising documents that already exist

A plan comes back: the reviewer commented on the spec, the open questions got their answers, or the request changed. The input then names the folder of the three documents, on a feature branch that an earlier run prepared.

1. Read the three documents and the new input. Find the worktree that holds the folder (`git worktree list`) and work there. Do not create another branch. If the branch holds commits or changes outside the document folder, a build has started from this plan, perhaps in a run that is still working: tell the user and ask before you change the documents under it.
2. Write a new planning brief: the request is the new input, the documents are the starting point, and the answers and comments go under Answers of the author.
3. Run the loop of section 5 from the writer's later rounds. The IDs stay stable: a new requirement takes the next free number, and a deleted one takes its ID with it.
4. A revised spec is a draft. If the spec was validated, the writer sets `Status: draft` and puts the Validation line back as the template has it, because the validation covered a text that no longer exists. Say so in the hand-over.
5. The documents may already be committed. Leave the commit to the author, as always, and name the changed files in the hand-over.
