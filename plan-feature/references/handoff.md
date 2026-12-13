# Handing over to the build

`/develop-feature` builds from the three documents. It recognizes a folder that holds `intent.md`, `spec.md` and `qa.md`, and its own file `references/planned-feature.md` says how it uses each part: which worktree it builds in, how the spec becomes its brief and its test plan, who fills the QA report and when it does not merge. This page says what the documents have to guarantee for that to work, and gives the command that starts the build.

## What the documents guarantee

- **The IDs are final.** The build copies every requirement (`R1`, `R2`, ...) and every constraint (`C1`, `C2`, ...) into its brief with the same ID and the same text, through `scripts/check_documents.py --brief-table`. An ID that changes after the validation breaks every reference to it.
- **The spec decides what counts as proof.** The Verification table says for each requirement whether its proof is automatic or manual, which acceptance cases it covers and which command gives it. The test planner of the build adds levels, locations and further cases, and cannot weaken the table. A manual check exists for the build only as a procedure `M1`, `M2`, ... of the QA guide.
- **Nothing is left undecided.** A validated spec has no open question, and the build records no assumption about behaviour. Whatever it finds undecided comes back to the author as a question.
- **The class decides the merge.** For Ask the build stops before the merge and leaves the branch for the pull request. For Show and Ship it merges.

## The gates

`scripts/check_documents.py` gives the three moments a mechanical check:

| Stage | Run by | It confirms |
| --- | --- | --- |
| `draft` (default) | this skill, before the hand-over | The documents follow the templates and nobody validated them |
| `validated` | the author before committing, and the build before it starts | A person set `Status: validated` and filled the Validation line, the reviewer is named and no open question is left |
| `reported` | the build, after it filled the QA report | No line of the report is left to fill, and every requirement with an automatic check has its evidence and its result |

## The command that starts the build

Give the author this command in the hand-over, with the absolute path of the document folder in place of `<folder>` and the language of the conversation in place of `<language>`. The build finds the worktree and the branch from the folder. The documents have to be validated and committed first: the build checks both and stops otherwise.

```text
/develop-feature Build the change planned in <folder>. <folder>/intent.md <folder>/spec.md <folder>/qa.md Write to me in <language>.
```

The command is in English because it is written for a skill, and `/develop-feature` answers in the language of the request. Without its last sentence the build would answer in English an author who planned the feature in another language.
