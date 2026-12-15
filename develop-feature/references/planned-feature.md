# Building from a plan

`/plan-feature` fixes a change before it is built in three documents, kept in one folder on the branch of the feature: `intent.md`, `spec.md` and `qa.md`. A person validates the spec. When the attachments of a run are those three documents, the run builds what the spec says, and the rules below add to `SKILL.md` or replace the part of it they name. Everything else in `SKILL.md` applies as written.

The reason for these rules is that somebody signed the spec. Its requirements, their IDs and the way each one is proven are decisions already taken, and a build that rewords or renumbers them makes the signature cover a different text. The run therefore carries the spec over as it is, and takes back to the user whatever it cannot follow.

Contents: [1. Check that the spec is ready](#1-check-that-the-spec-is-ready), [2. Use the worktree of the plan](#2-use-the-worktree-of-the-plan), [3. Write the brief from the spec](#3-write-the-brief-from-the-spec), [4. Plan the tests from the spec](#4-plan-the-tests-from-the-spec), [5. Deviations](#5-deviations), [6. Fill the QA report](#6-fill-the-qa-report), [7. Merge by class](#7-merge-by-class).

## What maps to what

| In the documents | In the run |
| --- | --- |
| Intent: Problem and Outcome | Brief: Goal |
| Spec: requirements `R1`, `R2`, ... | Brief: Requirements, with the same ID and the same text |
| Spec: constraints `C1`, `C2`, ... | Brief: Requirements, with the same ID and the same text, so that the reviewers trace them too |
| Spec: Reference data | Brief: Reference data |
| Spec: acceptance cases `A1`, `A2`, ... and the Verification table | Brief: Acceptance cases and verification. Test plan: at least one case for each acceptance case |
| Spec: Context | Brief: Repository |
| Spec: Out of scope | Brief: Out of scope |
| Spec: Open questions | Nothing: a validated spec has none |
| QA guide: manual checks `M1`, `M2`, ... | Test plan: the manual checks, and no other |
| QA guide: QA report | Filled by the run after its final checks |
| QA guide: reviewer checklist and Outcome | Left to the reviewer |

## 1. Check that the spec is ready

Before the brief, run the check script of `/plan-feature` on the folder. `SKILL.md` gives its path.

```bash
python3 <check script> --stage validated <document folder>
```

It confirms that a person set the spec to `validated` and filled its Validation line, that the reviewer is named and that no open question is left. If it reports an error, stop and tell the user what it found: the spec is not ready for the build. If the script is not there, check the same four things by reading the spec, and say in the recap that the mechanical check was skipped.

If the user wants to build from a draft all the same, treat the three documents as ordinary attachments and follow `SKILL.md` as written. The rules of this file hold only for a validated spec.

## 2. Use the worktree of the plan

This replaces steps 3 and 4 of section 3 of `SKILL.md`. `/plan-feature` already created the branch and the worktree of the change, and the documents are committed there, so the spec is the first commit of the feature. A second worktree would build the feature on a branch that does not hold its own spec.

Find where the documents are:

```bash
git -C <document folder> rev-parse --show-toplevel
git -C <document folder> symbolic-ref --short HEAD
git -C <document folder> status --porcelain
```

- **The folder is in a worktree on a `feature/` branch, and `git status` prints nothing.** That worktree is the worktree of this run and that branch its branch. Do not create another one. Take its `HEAD` as the base commit, then go on from step 5 of section 3: the worktree holds only tracked files, so it still has to be set up.
- **`git status` lists the documents or anything else.** Stop and tell the user. Uncommitted documents would stay out of the feature, and other uncommitted changes are not yours to commit.
- **The folder is in a checkout on `develop` or on another branch that is not a feature branch.** Follow section 3 as written and create the worktree from `develop`. The documents have to be committed on `develop` first: untracked, they would not reach the worktree and would block the merge of section 8.

## 3. Write the brief from the spec

The brief of section 2 of `SKILL.md` keeps its shape. Its content comes from the documents and is not rewritten:

- **Requirements.** Print the table with the check script and paste it as it is. Every requirement and every constraint keeps its ID and its text. Do not reword, renumber, merge or split.

  ```bash
  python3 <check script> --stage validated --brief-table <document folder>
  ```

- **Goal.** The Problem and the Outcome of the intent.
- **Reference data.** The section of the spec with that name, word for word.
- **Acceptance cases and verification.** Copy the Acceptance cases list and the Verification table of the spec, word for word, and name the path of `qa.md`, which holds the procedure of every manual check.
- **Out of scope.** The section of the spec.
- **Repository.** The Context of the spec (entry points, pattern to follow, decisions the repository does not show), beside what section 3 asks for.
- **Assumptions.** None about what the feature does. A validated spec has no open question, so a gap you find now is a defect of the spec: ask the user, and do not fill it.
- **Source material.** The three documents.

## 4. Plan the tests from the spec

The spec decides what counts as proof, and the test plan decides how to test it. Say in your message to the test planner that the brief comes from a validated spec: its role file has the rule. When you read the plan, check three more things:

- every acceptance case of the spec is named by at least one test case;
- no requirement that the Verification table proves automatically is left to a manual check;
- the manual checks of the plan are the procedures of `qa.md`, and no other.

A requirement the planner cannot prove the way the spec says is a question for the user, like any deviation.

## 5. Deviations

When the developer, the test planner or a reviewer reports that the spec cannot be followed on a point, or that following it gives a wrong result, ask the user. Do not settle it yourself, even when the answer looks obvious: the person who validated the spec validated that point too.

A deviation the user approves is written into `spec.md` in the same commit as the code that deviates, and listed in the QA report. It also changes the class of the change to Ask, whatever the spec confirmed, because a change that no longer matches its validated spec needs a person before the merge.

A requirement whose proof the spec leaves to a manual check after the merge is `unverifiable` during the run. That is expected and does not keep the loop open.

## 6. Fill the QA report

After the final checks of section 7 of `SKILL.md` pass, have the developer fill the QA report in `qa.md`: the lines and the evidence rows that start with `[after build]`. Give the developer the commands you ran and their real output, because the evidence of a requirement is a command with its output and not a statement that the tests pass.

- The evidence of a manual check that runs after the merge stays as planned.
- The reviewer checklist and the Outcome line belong to the reviewer and stay untouched.
- Deviations from the spec lists what the user approved under Deviations above, or says `None.`

Then check the result and have it committed as the last commit of the feature:

```bash
python3 <check script> --stage reported <document folder>
```

## 7. Merge by class

Read the class that the Validation line of the spec confirms, or Ask after an approved deviation.

- **Ask.** Do not merge. A person reviews the final diff before the merge, so section 8 of `SKILL.md` is skipped and the branch stays for the pull request. Section 9 still applies: it removes the worktree and checks the branch out in the main checkout, where the person can review it. In the recap give the branch, the intent as the description of the pull request, the path of the QA report in the branch and the manual checks to run after the merge.
- **Show and Ship.** Merge as section 8 says. For Show the review comes after the merge and before the release, so name in the recap what is left to review.
