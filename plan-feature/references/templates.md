# The three documents

The format of the intent, the spec and the QA guide, as this skill writes them. [writing-rules.md](writing-rules.md) says how to write what goes inside. [example/](example/) holds one complete set: [intent.md](example/intent.md), [spec.md](example/spec.md) and [qa.md](example/qa.md). The example shows the format and the density to aim for. Its content is an illustration, so do not copy its requirements, names or commands.

The documents of one change live in one folder as `intent.md`, `spec.md` and `qa.md`, and link each other with relative links. They are in English. Text that the feature must show or match as written, such as interface labels, messages and enumeration values, stays in its original language.

`scripts/check_documents.py` verifies everything on this page that a program can verify. A draft is finished only when it reports no error.

Contents: [Who fills what](#who-fills-what), [Intent](#intent), [Spec](#spec), [QA guide](#qa-guide).

## Who fills what

| Part | Filled by | When |
| --- | --- | --- |
| The intent, the spec and the manual checks of the QA guide | the spec writer | before the build |
| `Status: validated`, the Validation line and the class it confirms | the reviewer | at the spec review, before the build |
| The QA report: its five lines and its evidence table | whoever builds | after the build, on the final diff |
| The reviewer checklist and the Outcome line | the reviewer | at the QA review |

A draft never holds what a person has to sign. Its spec says `Status: draft`, and the Validation line, the checklist and the Outcome line stay exactly as the templates below have them. Those lines are the only places where a `<placeholder>` survives in a finished draft. Everywhere else a placeholder left in place is an error.

## Intent

```markdown
# Intent: <short title>

- **Problem.** <What is wrong today, and for whom.>
- **Outcome.** <The one rule that must hold after the change.>
- **Out of scope.** <What this change must not touch.>
- **Proposed class.** <Ship | Show | Ask>: <the criterion that applies>
- **Links.** <PRD, issue, plan.>
```

- The intent is five lines and nothing else. It is pasted into the issue or into the description of the pull request, and it answers one question: what effect must this change have?
- **Outcome** is one rule, the one a reviewer would use to decide whether the change did its job. When it takes two rules, the change is probably two changes.
- **Proposed class** names the class and the criterion that decides it, as [approval-classes.md](approval-classes.md) defines them.
- **Links** names the sources the author gave: the PRD, the issue, the plan. Write `None.` when there are none, and never invent a link.

## Spec

````markdown
# Spec: <title>

Intent: [intent.md](intent.md) · Class: <Ship | Show | Ask> · Author: <name> · Reviewer: <name> · Status: draft

## Context
- Entry points: <files, modules or APIs where the change starts>
- Pattern to follow: <existing code to imitate>
- Decisions not visible in the repo: <choices the agent cannot infer from the code>

## Reference data
<Tables, enumerations, formulas and labels copied verbatim from the sources, each with its source.>

## Requirements
One behaviour per line, EARS syntax, stable IDs.
- R1. When <trigger>, the <system> shall <response>. (<source>)
- R2. While <state>, the <system> shall <response>. (<source>)
- R3. If <unwanted condition>, then the <system> shall <response>. (<source>)

## Acceptance cases
At least one per requirement. The outcome must be observable.
- A1 (R1). Given <context>, When <action>, Then <observable outcome>.

## Verification
| Requirement | Check | Type | Command or procedure |
| --- | --- | --- | --- |
| R1 | <the acceptance cases to automate> | automatic | `<command that returns pass or fail>` |
| R3 | <what a person verifies> | manual | [M1](qa.md#<anchor of M1>), performed by <who> |

## Constraints
- C1. MUST NOT <forbidden change>
- C2. SHOULD <preference between valid approaches>

## Out of scope
- <what the agent must leave untouched>

## Open questions
Must be empty before validation.
- <question> Proposed: <answer>. (owner: <name>)

## Validation
Validated by <reviewer> on <date>. Class confirmed: <Ship | Show | Ask>.
````

The sections come in this order. The three lines of guidance under Requirements, Acceptance cases and Open questions stay in the document, because they tell the reviewer the rule of the section.

- **Header.** One line, with the fields separated by ` · `. Author is the Git identity the planning brief gives. Reviewer is the person the author named, or `unassigned`. Class is the class the intent proposes. Status is `draft`.
- **Context.** Three lines, each of which may continue in sub-items. Every path and symbol exists in the worktree. Pattern to follow and Decisions not visible in the repo take `None.` when there is nothing to say.
- **Reference data.** Optional: leave the whole section out when the requirements need no table. When the sources hold tiers, enumerations, formulas or labels, copy them here verbatim, name the source of each and let the requirements refer to them. A value retyped from memory is the most common way a feature ends up subtly wrong.
- **Requirements.** One list item and one line for each. IDs are `R1`, `R2` and so on, in the order they were written. An ID names one requirement for the life of the documents: never renumber, and never give a deleted requirement's ID to another. Each line ends with a source note.
- **Acceptance cases.** One list item and one line for each, with the requirements it proves in parentheses: `A2 (R2)` or `A5 (R1, R4)`.
- **Verification.** At least one row for each requirement. A constraint that a command or a person can check gets a row too. The first cell holds one or more IDs. Check says which acceptance cases become automated tests, or what a person verifies. Type is `automatic` or `manual`. The last cell holds the command in backticks for an automatic check, and for a manual one the link to its procedure in the QA guide and who performs it.
- **Constraints.** IDs `C1`, `C2` and so on, each followed by `MUST`, `MUST NOT`, `SHOULD`, `SHOULD NOT` or `MAY`. Write `None.` when there are none.
- **Out of scope.** List items, or `None.`.
- **Open questions.** Each item ends with `(owner: <name>)`, and carries the answer you would propose when you have one. Write `None.` when nothing is open.
- **Validation.** Leave the line as it is.

A **source note** says where a requirement comes from, precisely enough to be found again: a document with its page, heading, sheet and range or diagram element, `request` for the text of the request, or `author, <date>` for an answer the author gave during the planning. It goes in parentheses at the end of the line and holds no parentheses of its own.

## QA guide

````markdown
# QA guide: <title>

Spec: [spec.md](spec.md) · Class: <Ship | Show | Ask>

## Manual checks
Procedures for the manual rows of the spec's Verification table. Written before the build.

### M1 (R3): <what a person verifies>
- Performed by: <role or name>
- When: <before the merge | after the merge, on the integrated build>
- Setup: <the state and the data the check needs>
- Steps:
  1. <action>
  2. <action>
- Expected: <observable outcome>

## QA report
Filled after the build, on the final diff. A field that starts with `[after build]` is still to fill.

- **What changed.** [after build] Summary based on the final diff.
- **Start reading from.** [after build] The file to read first, then the next ones.
- **Deviations from the spec.** [after build] None, or each deviation with its reason.
- **Not covered.** [after build] Requirements without evidence, if any.
- **Post-merge verification (Ask only).** [after build] <the manual checks to run on the integrated build>: who, when, result.

| Requirement | Evidence | Result |
| --- | --- | --- |
| R1 | [after build] Output of `<command>`, or the link to the CI job | pending |
| R3 | [after build] M1: who, what, when | pending |

## Reviewer checklist

- [ ] Every requirement has evidence, and the evidence is a command output, not a statement.
- [ ] The tests would fail on a wrong implementation: break one acceptance case on purpose and confirm that a test fails.
- [ ] The diff contains nothing outside the scope of the spec.
- [ ] The design is sound and no more complex than the requirements need.
- [ ] Every line of non-generated code is understood.
- [ ] Each deviation from the spec is justified, or the spec is updated.

Outcome: <approve | request changes | escalate to Ask>
````

- **Header.** The class is the one in the header of the spec.
- **Manual checks.** One procedure for each manual row of the Verification table, and no other: the spec says what a person verifies and who, the QA guide says how. A procedure is written for someone who did not follow the planning, so its steps name the environment, the data and the screens or commands. Setup is optional. Expected is one observable outcome. When the spec has no manual row, the section holds the line `None: every requirement has an automatic check.`
- **QA report.** Before the build its five lines start with `[after build]`, followed by what will go there. The evidence table has one row for each ID that has a row in the Verification table, with the evidence marked `[after build]` and the result `pending`. Name in each row the command or the procedure the evidence will come from. When no manual check runs after the merge, the last line reads `[after build] None expected: the spec has no manual check to run after the merge.`
- **Reviewer checklist.** The six items word for word, unticked, and the Outcome line as it is.

The link from a manual row of the spec to its procedure uses the anchor that GitHub derives from the heading: lower case, punctuation dropped, spaces turned into hyphens. `### M1 (R4): one import in the operator console` becomes `qa.md#m1-r4-one-import-in-the-operator-console`.
