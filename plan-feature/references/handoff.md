# Handing over to the build

How the three documents become the input of `/develop-feature`, so that nothing is lost on the way and nothing is decided twice.

`/develop-feature` rewrites whatever it receives into a brief of its own, with numbered requirements, and its test planner then defines the tests that prove them. Left to itself it would renumber a spec that a person validated, reword it, and plan the verification again from scratch. The rules below make the spec the contract and the build its refinement.

## What maps to what

| In the documents | In `/develop-feature` |
| --- | --- |
| Intent: Problem and Outcome | Brief: Goal |
| Spec: requirements `R1`, `R2`, ... | Brief: Requirements, with the same ID and the same text. Source: `spec.md` and the ID |
| Spec: constraints `C1`, `C2`, ... | Brief: Requirements, with the same ID and the same text, so that the reviewers trace them too |
| Spec: Reference data | Brief: Reference data |
| Spec: Context | Brief: Repository |
| Spec: Out of scope | Brief: Out of scope |
| Spec: Open questions | Nothing: the section is empty in a validated spec |
| Spec: acceptance cases `A1`, `A2`, ... | Test plan: at least one test case for each, which names it |
| Spec: Verification, automatic rows | Test plan: the command and the cases to refine into levels and locations |
| Spec: Verification, manual rows, with the procedures `M1`, `M2`, ... of the QA guide | Test plan: the manual checks. It plans no other |
| QA guide: QA report | Filled by the build after its final checks, as the last commit of the feature |
| QA guide: reviewer checklist and Outcome | Left to the reviewer |

Three things keep the two sides from doing the same work:

- **IDs are the spec's.** The brief does not number anything again. `scripts/check_documents.py --brief-table` prints the Requirements table of the brief from the spec, so the transfer is mechanical.
- **The spec decides what counts as proof, and the test plan decides how to test it.** The Verification table fixes for each requirement whether the proof is automatic or manual, which acceptance cases it covers and which command gives it. The test planner adds levels, locations, fixtures and the edge cases the acceptance cases do not spell out. It cannot weaken the table: a requirement it cannot prove the way the spec says is an open point for the author.
- **The brief records no assumption about behaviour.** A validated spec has no open question, so whatever the build finds undecided goes back to the author, as a deviation or as a question.

## The gates

`scripts/check_documents.py` gives the three moments a mechanical check:

| Stage | Run by | It confirms |
| --- | --- | --- |
| `draft` (default) | this skill, before the hand-over | The documents follow the templates and nobody validated them |
| `validated` | the author before committing, and the build before it starts | A person set `Status: validated` and filled the Validation line, the reviewer is named and no open question is left |
| `reported` | the build, after it filled the QA report | No line of the report is left to fill, and every requirement with an automatic check has its evidence and its result |

## The command that starts the build

Give the author this command in the hand-over, filled in. It is written for `/develop-feature`, so it stays in English whatever language the author uses. Replace every `<...>` with absolute paths: `<worktree>` is the worktree of the change, `<folder>` the document folder inside it, `<skill>` the directory of this skill.

````text
/develop-feature Build the change that <folder>/spec.md specifies. A person validated the spec, and its intent and QA guide are in the same folder. <folder>/intent.md <folder>/spec.md <folder>/qa.md

Worktree. /plan-feature prepared the worktree <worktree> on the branch feature/<slug> for this change, and the three documents are committed there. Use it as the worktree of this run: do not create another worktree or another branch. If the documents are not committed, stop and tell me. The worktree has no installed dependencies and no local configuration yet, so prepare it as you prepare a new worktree. Take its HEAD as the base commit.

Gate. Before anything else run `python3 <skill>/scripts/check_documents.py --stage validated <folder>`. If it reports an error, stop and tell me: the spec is not ready for the build.

Brief. The spec is the validated statement of the requirements. Carry it over without rewording it:
- Fill the Requirements table of the brief with the output of `python3 <skill>/scripts/check_documents.py --stage validated --brief-table <folder>`. Every requirement (R) and every constraint (C) keeps its ID and its text.
- Goal comes from the intent. Reference data and Out of scope come from the sections of the spec with those names. The Context of the spec goes under Repository.
- Record no assumption of your own about what the feature does. If the spec leaves something undecided, ask me.

Test plan. Every acceptance case of the spec (A1, A2, ...) becomes at least one test case, and that case names it. The Verification table of the spec says for each requirement whether its proof is automatic or manual and which command gives it. The test planner refines that into levels, locations and further cases, and raises an open point when it cannot prove a requirement the way the spec says. The manual checks are the procedures M1, M2, ... of qa.md: plan no other manual check.

Deviations. If the build cannot follow the spec on a point, stop on that point and ask me. A deviation I approve is written into the spec in the same commit as the code that deviates.

QA report. After your final checks, have the developer fill the lines and the evidence rows of <folder>/qa.md that start with [after build], from the final diff and from the real output of those checks. Then run `python3 <skill>/scripts/check_documents.py --stage reported <folder>`, fix what it reports and commit the file as the last commit of the feature. The evidence of a manual check that runs after the merge stays as planned. The reviewer checklist and the Outcome line belong to the reviewer: leave them untouched.

Merge. Read the class confirmed in the Validation line of the spec. For Ask, do not merge into develop: a person reviews the final diff before the merge, so stop after the QA report and leave the branch for the pull request. For Show and Ship, merge as you normally do.
````

## What `/develop-feature` does not do by itself

The command above asks `/develop-feature` for behaviour that its own instructions do not describe. It asks to work in a worktree that already exists, where its instructions create a new one and choose another name when the branch is taken. It asks to keep the IDs of the spec, to fill the QA report and to hold the merge for class Ask. A run follows these rules only because they come with the request, and nothing in `/develop-feature` enforces them.

Say so in the hand-over, in one sentence, and tell the author what to look at when the build ends: its recap names the worktree and the branch it used, lists the requirements by ID, and says whether it merged.
