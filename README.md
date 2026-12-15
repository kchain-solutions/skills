# Claude Code skills

Four Claude Code skills for work in a Git repository: preparing the prompt that starts a task, planning a feature, building it, and reviewing a change. Each skill is a folder with a `SKILL.md`, which Claude Code loads, and the agent role files, references and scripts that the `SKILL.md` points to.

| Skill | Use it to | Start it with |
| --- | --- | --- |
| [optimize-prompt](optimize-prompt/SKILL.md) | turn a prompt into an English prompt an LLM acts on without guessing | `/optimize-prompt [prompt text or file]` |
| [plan-feature](plan-feature/SKILL.md) | write the intent, the spec and the QA guide of a feature before it is built | `/plan-feature [description] [attachments]` |
| [develop-feature](develop-feature/SKILL.md) | build a feature with a test planner, a developer and two reviewers | `/develop-feature [description] [attachments]` |
| [guided-review](guided-review/SKILL.md) | be walked through a branch or a pull request, one change at a time | `/guided-review [branch, pull request number or commit range]` |

Every skill can also be launched without arguments, and then asks for its input. Claude Code also starts a skill by itself when a request matches the `description` in its `SKILL.md`.

## The skills

### optimize-prompt

Rewrites a prompt written in any language into an English prompt with an explicit goal, context, constraints and output format. Inside a Git repository it reads the branch in progress (commits, changed files, uncommitted work, instruction files such as `CLAUDE.md`), so that a reference like "the new endpoint" becomes an exact path and symbol. It returns the prompt with short notes on the assumptions it made, and never carries the prompt out. A prompt meant for `/plan-feature` or `/develop-feature` is grounded in `develop`, because both skills start from it.

### plan-feature

Turns a request and its attachments (`.md`, `.pdf`, `.excalidraw`, `.docx`, `.xlsx`) into three documents that fix a change before any code exists. The intent states the effect the change must have and proposes an approval class. The spec holds the requirements in EARS syntax, with stable IDs, an acceptance case and a check for each. The QA guide holds the manual checks as procedures and the QA report to fill after the build. A spec writer agent drafts the documents and an adversarial reviewer agent looks for what would make the build go wrong, such as a requirement with two readings or one the repository cannot support. The skill asks for the size limit of the pull request, writes on a `feature/<slug>` branch in a worktree of its own, and leaves validation and the commit to a person.

### develop-feature

Builds a feature from a description and its attachments, or from the three documents of `plan-feature`. A test planner first defines deterministic unit, integration and end-to-end tests and the static checks. Then a loop runs until every verdict passes: a developer implements against that plan and commits, the test planner verifies the tests, a requirements reviewer checks the result against the request and a quality reviewer checks maintainability, security, performance and readability. Each run works on its own branch in a worktree of its own, so several runs can work on one repository at the same time, and resources the runs share on the machine, such as host ports and Docker containers, are allocated through locks. At the end the run merges the feature into `develop` in the main checkout, removes its worktree, checks out in the main checkout a branch it did not merge, and closes with a recap. Commits carry no co-author trailer or agent signature. Nothing is pushed unless your request or the repository's instructions say so.

### guided-review

An interactive review of a branch, a pull request or a commit range in the local repository. It asks which language to use, establishes the target and the base to compare it with (stacked branches included), explains the repository and maps the change. Then it examines one coherent part of the change at a time, with findings scored by likelihood and impact, and pauses after each step. The review is read-only: it changes nothing in the repository unless you authorize a specific action. On request it saves notes along the way and turns them into a final report for someone who did not follow the review.

## How the skills work together

`plan-feature` and `develop-feature` form a chain. `plan-feature` ends with the command that starts the build. Once a person has validated the spec and committed the documents, `develop-feature` builds in the same worktree and on the same branch, keeps the requirement IDs of the spec, and fills the QA report. The approval class decides the merge: for Ask the build stops before the merge and leaves the branch for a pull request, for Show and Ship it merges. `optimize-prompt` can prepare the request for either skill. `guided-review` works on its own.

Two skills read files of another one through the parent folder (`${CLAUDE_SKILL_DIR}/../`):

| Skill | Reads | For |
| --- | --- | --- |
| `plan-feature` | `develop-feature/scripts/extract_attachment.py` | reading `.docx`, `.xlsx` and `.excalidraw` attachments |
| `plan-feature` | `develop-feature/references/report-guidelines.md` | writing the hand-over |
| `develop-feature` | `plan-feature/scripts/check_documents.py` | checking the documents when it builds from a plan |

`plan-feature` therefore needs `develop-feature` beside it, and `develop-feature` needs `plan-feature` only to build from a plan. `optimize-prompt` and `guided-review` need no other skill.

## What plan-feature and develop-feature assume

Both follow Gitflow: a feature is developed on `feature/<slug>`, created from `develop`. When the repository has no local `develop`, they create it from the remote one or, failing that, from the default branch, and say so. They leave the checkout they were launched from as they found it and create their worktree next to the main checkout, unless the repository's existing worktrees set another place. Everything they produce (documents, code, tests, commit messages) is in English, while they talk to you in the language you write in.

## Installation

Claude Code loads personal skills from `~/.claude/skills/<skill>/SKILL.md`, and this repository has that layout:

```bash
git clone <repository URL> ~/.claude/skills
```

Keep the four folders side by side, because of the shared files listed above.

## Requirements

| Tool | Needed by | Version |
| --- | --- | --- |
| Claude Code | every skill | a version that supports skills |
| Git | every skill | 2.38 or later for `guided-review/scripts/merge-check.sh` |
| bash | the `.sh` scripts | 3.2 or later |
| Python | `extract_attachment.py`, `check_documents.py` | 3.9 or later, standard library only |
| GitHub CLI (`gh`) | `guided-review`, optional | used for pull request data and CI results on GitHub |

`plan-feature` and `develop-feature` start their agents with the Agent tool. Without it, the orchestrator plays the roles itself, one after the other.

## Tests

The checks of `plan-feature/scripts/check_documents.py` have unit tests:

```bash
cd plan-feature
python3 -m unittest discover -s tests
```

The other scripts have no tests in this repository.
