# Establishing the review scope

The scope is the target commit, the base commit and the commits between them. This file explains how to find them, how to read the output of `scripts/review-scope.sh`, and which situations make the obvious answer wrong.

## Contents

1. Collect the facts
2. Choose the target
3. Find the base
4. Stacked branches
5. Inherited commits the graph does not show
6. Other situations
7. State the scope
8. Without the script

## 1. Collect the facts

Run `scripts/review-scope.sh` with the command given in `SKILL.md`. It reads the repository and changes nothing: no fetch, no checkout, no index refresh.

| Invocation | Use |
| --- | --- |
| no argument | the current branch, or the current commit on a detached HEAD |
| `<target>` | another branch, a remote-tracking branch such as `origin/feat/x`, or a commit |
| `<target> --base <ref>` | the range against a base you chose |
| `--max-candidates <n>` | compare with more branch tips than the default 100 |

What the output contains:

- **Repository**: current branch, remotes, the default branch as recorded at the last fetch, when the last fetch happened, a shallow or partial clone, an operation in progress.
- **Working tree**: uncommitted changes.
- **Target**: the resolved commit, whether the files on disk are that commit, the other copies of the same branch and how far they differ, and where the branch was created from when the reflog still knows.
- **Recently updated branches**: alternatives to suggest.
- **Fork points with other branches**: one row per other branch tip, nearest first.
- **History of the target with branch tips**: the commits back to the default branch, with the branches that point into them.
- **Range**: base commit, target commit, commit list and size, against the nearest fork point or against `--base`.
- **Commits of the range that already exist elsewhere**: copies under another hash, and identical content on another branch.

The script does not query the hosting platform, because that needs the network and credentials. Ask separately. On GitHub:

```
gh pr view <branch> --json number,title,state,isDraft,url,baseRefName,baseRefOid,headRefName,headRefOid
gh pr list --state open --limit 100 --json number,headRefName,baseRefName
```

The first gives the base the author declared for the target. The second gives the shape of every open stack, that is which branch is based on which. Other platforms have equivalents, for example `glab mr view` on GitLab. Read the help of the CLI for the field names instead of guessing them. If no CLI is installed or authenticated, continue with the history and say that the pull request base could not be checked.

## 2. Choose the target

- Suggest the current branch. On a detached HEAD the target is the commit.
- Name three or four alternatives at most: branches with recent commits, branches with an open pull request, remote branches without a local copy.
- A pull request number resolves to a head branch and a head commit (`gh pr view <number> --json headRefName,headRefOid,baseRefName,isCrossRepository`). If that commit is not in the local repository (`git cat-file -e <hash>^{commit}` fails), reviewing it needs a fetch, and a fetch needs the user's agreement.
- When the local branch and its remote copy differ, say which one is reviewed. "Diverged" usually means the local branch was rebased or amended after the last push. A pull request shows the pushed commit, not the local one.
- Resolve the target to a commit hash once. The review is tied to that hash even if the branch moves later.

## 3. Find the base

No single source is reliable alone. Each one answers a different question and fails in its own way.

| Evidence | What it tells | When it misleads |
| --- | --- | --- |
| Base branch of the pull request | The base the author declared, and what a merge will apply to | The pull request targets the integration branch while the branch is built on another feature branch that is not merged yet |
| `ancestor` row at the nearest fork point | The target is built on top of that tip | The tip is a backup or an older copy of the target itself |
| `diverged` row at the nearest fork point | The two branches split at that commit | It cannot tell a parent from a child or a sibling |
| Creation record | The branch the author was on when creating the target in this clone | The branch was fetched, or it was later moved onto another parent |
| Upstream with another name | The start point, when the branch was created from a remote-tracking branch | It is the remote copy of the target under another name |

Decide as follows.

1. If the target has a pull request, start from its base branch. The base commit is the merge base of the target and that branch (`git merge-base <target> <base branch>`), not the tip of the base branch, which may have moved on. A local branch and its remote-tracking copy are the same branch at two moments: use whichever is nearer to the target.
2. Check that base against the fork point table. If the pull request base is the nearest fork point, the scope is settled.
3. If a nearer fork point exists and it is an `ancestor` with a pull request or a remote copy of its own, the target is stacked on a branch that is not merged yet. Review against that immediate parent, and say that the pull request will show the parent's commits too until the parent merges or the pull request is retargeted. That is a decision to settle before the merge, so carry it into the handover.
4. Without a pull request, propose the nearest fork point when it is an `ancestor`. When it is `diverged`, look at the creation record and the list of open pull requests. If they name a candidate further down the table, that candidate is the parent and the nearer one is a child or a sibling. Run the script again with `--base <that candidate>` to get the range.
5. If the evidence still disagrees, or the only evidence is a `diverged` row, ask (section 7).

Do not assume the base is `main` or `develop`. The "default branch" line of the script is a label taken from the remote, not a conclusion: many repositories integrate into another branch, and a branch in a stack is based on a feature branch.

## 4. Stacked branches

A stack is a chain such as `main`, then `feat/a` on top of it, then `feat/b` on top of `feat/a`. Each branch contains every commit of the branches below. Reviewing `feat/b` against `main` repeats the review of `feat/a`. The base of `feat/b` is its immediate parent.

```
only-in-target  only-in-candidate  relation  fork point  candidate
2               0                  ancestor  aaa22b9fa0  feat/a, origin/feat/a
5               3                  diverged  21d639029a  main, origin/main [default]
```

Read it this way: `feat/b` has 2 commits beyond `feat/a` and 5 beyond `main`. The tip of `feat/a` lies on the history of the target, so the other 3 commits are inherited. Base: `feat/a` at `aaa22b9fa0`. In the scope statement give both numbers, so that a wrong parent is visible at a glance.

Checks before proposing the nearest fork point:

- **A child is not a parent.** If another branch was created from the target and the target then gained commits, that branch appears as `diverged` with a small count. Its pull request names the target as base, or it was created later.
- **A stray copy is not a parent.** A backup or a work-in-progress branch that points into the target's own history appears as `ancestor`. It usually has no pull request and no remote copy, and its name often says what it is. Read the two or three commits just below the proposed base: if they belong to the same work as the target, the real base is further down.
- **Branches that already contain the target** are listed apart. They are children, or branches the target was merged into, and never the base. If the default branch is in that list, the target is already merged: say so before reviewing anything.
- **Several candidates at the same fork point** give the same base commit whichever is named. Name the one that matches the pull request, or the long-lived branch.

## 5. Inherited commits the graph does not show

Two common situations leave a parent's commits inside the range although the parent, as it is now, does not contain them.

**The parent was rebased or amended after the target was created.** The target still carries the old copies. The script lists them under "Same change under another hash", with the branch that holds the new copy. When they are the oldest commits of the range, they are inherited: the review starts after the last of them, and that commit is the base. Report as an operational prerequisite that the target has to be rebased onto the current parent before the merge, and that the range needs confirming after that rebase. A matched commit in the middle of the range is different. It is a cherry-pick shared with another branch: keep the range and mention it.

**The parent was squash-merged.** Its commits became one commit on the integration branch, so no hash and no single patch matches. The script reports under "Same content as a commit on another branch" a commit of the target whose files are identical to a commit elsewhere. Everything up to that commit is already there, so that commit is the base. This check succeeds only if the parent was up to date with the integration branch when it was squashed. When it finds nothing, ask the platform which pull request the oldest commits of the range belong to:

```
gh pr list --state all --search <commit hash> --json number,state,baseRefName,headRefName
```

A merged pull request with another head branch means those commits are inherited.

In both cases the base commit lies on the target's own history, and the base branch is the branch that now holds that content.

Whatever the script reports, read the commit list of the proposed range and ask whether every commit was written for this branch. Leading commits on another topic, with another pull request number in the subject, or from another author's series are a reason to look closer.

## 6. Other situations

- **Long-lived branch as target** (the default branch, a release branch). It has no parent. Ask for the range: commits not yet pushed, since a tag or a release, a date window, or explicit commits.
- **No commits in the range, uncommitted changes present.** The change under review is probably the working tree. Propose reviewing `git diff HEAD` plus the untracked files, and say that line references then describe files on disk at the time of the review, not a commit.
- **Commits in the range and uncommitted changes.** Review the commits and say that the uncommitted changes are left out. Include them only if the user asks.
- **Target not checked out.** Files on disk are another revision. Read the target through Git (`git show <commit>:<path>`, `git grep <pattern> <commit>`). Checks cannot run without an isolated checkout, which needs authorization.
- **Merge commits in the range.** A merge of the base into the target adds nothing to the diff from the merge base. Mention conflict resolutions that changed code.
- **Several merge bases.** After criss-cross merges the script prints a warning. A diff from one base can mislead: say so, and read the commit list together with `git diff <base branch>...<target>`.
- **Shallow or partial clone.** Fork points may be missing or wrong, and the script skips the steps that would download file contents. Say what could not be established. Completing the clone is a fetch.
- **Operation in progress** (rebase, merge, cherry-pick, bisect). The checkout is in an intermediate state. Tell the user and review a named commit, not the working tree.
- **Stale remote-tracking branches.** They show the remote as of the last fetch, which the script prints. If the scope depends on them and the fetch is old, say so and offer to fetch.
- **Default branch unknown.** The clone has no `refs/remotes/<remote>/HEAD`. Do not guess from a name. `gh repo view --json defaultBranchRef` answers on GitHub, and often the question does not need an answer because the base comes from the pull request or the fork points.
- **Not a Git repository.** Say so and ask what should be reviewed.

## 7. State the scope

State the scope in a few lines: target branch and full commit hash, base branch and full commit hash, number of commits and files, the reason for this base, and the uncommitted changes that are left out. On a stack add the size of the range against the integration branch, so that the user sees how much is inherited.

Then continue. Ask only when the evidence leaves two plausible scopes, and make the question answerable in one word by showing what each choice means:

> `feat/b` forks from `feat/a` 2 commits ago and from `main` 5 commits ago. Should I review the 2 commits on top of `feat/a`, or all 5 against `main`?

## 8. Without the script

If `bash` is not available, the same facts come from these commands. All of them only read.

```
git symbolic-ref --quiet --short HEAD
git --no-optional-locks status --porcelain
git for-each-ref --sort=-committerdate --count=10 --format='%(refname:short) %(objectname:short) %(committerdate:short) %(subject)' refs/heads
git rev-list --left-right --count <candidate>...<target>
git merge-base <candidate> <target>
git log --oneline --decorate <fork point>..<target>
git cherry <candidate> <target>
git log --reverse --format='%h %ad %an %s' --date=short <base>..<target>
git diff --shortstat <base> <target>
```

`git rev-list --left-right --count` prints the commits only on the candidate, then the commits only on the target. The nearest fork point belongs to the candidate with the fewest commits only on the target, leaving out the candidates where that number is zero. `git cherry` marks with `-` the commits of the target whose change already exists on the candidate under another hash.
