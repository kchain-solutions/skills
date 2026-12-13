#!/usr/bin/env bash
#
# branch-context.sh
#
# Prints a compact snapshot of the work in progress in the current Git repository:
# the branch, the trunk branch it forks from, the commits and the files of the branch,
# the uncommitted changes and the instruction files of the repository.
#
# Read-only: it does not fetch, check out, write refs or refresh the index.
# Exit status: 0 snapshot printed, 2 wrong usage, 3 not a Git repository or no commits.
# Works with bash 3.2 and later. All output is in English.

set -u

export LC_ALL=C
export GIT_PAGER=cat
export GIT_OPTIONAL_LOCKS=0
export GIT_TERMINAL_PROMPT=0

MAX_COMMITS=30   # commits of the branch printed
MAX_FILES=60     # changed files printed
MAX_STATUS=30    # uncommitted paths printed
RECENT=10        # commits printed when the branch has no base

usage() {
  cat <<'EOF'
Usage: branch-context.sh [--base <ref>]

  --base <ref>  Compare the branch with this base instead of the nearest trunk
                branch (main, master, develop, development, dev, trunk or the
                default branch of the remote). Use it for a branch stacked on
                another feature branch.
EOF
}

section() { printf '\n== %s ==\n' "$1"; }

base_arg=""
while [ $# -gt 0 ]; do
  case "$1" in
    --base)
      [ $# -ge 2 ] || { usage >&2; exit 2; }
      base_arg=$2
      shift 2
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
done

if ! git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  printf 'not inside a Git working tree: %s\n' "$(pwd)"
  exit 3
fi
if ! git rev-parse --verify --quiet HEAD >/dev/null; then
  printf 'the repository has no commits yet: %s\n' "$(pwd)"
  exit 3
fi

root=$(git rev-parse --show-toplevel)
head_sha=$(git rev-parse HEAD)
branch=$(git symbolic-ref --quiet --short HEAD 2>/dev/null) || branch=""
remotes=$(git remote 2>/dev/null)

default_name=""
for r in origin $remotes; do
  d=$(git symbolic-ref --quiet "refs/remotes/$r/HEAD" 2>/dev/null) || continue
  default_name=${d#refs/remotes/$r/}
  break
done

# ---------------------------------------------------------------------------------------
section "Repository"

printf 'root:            %s\n' "$root"
if [ -n "$branch" ]; then
  printf 'current branch:  %s\n' "$branch"
else
  printf 'current branch:  none (detached HEAD at %s)\n' "${head_sha:0:10}"
fi
[ -z "$default_name" ] || printf 'default branch:  %s\n' "$default_name"

operations=""
[ -d "$(git rev-parse --git-path rebase-merge)" ] && operations="$operations rebase"
[ -d "$(git rev-parse --git-path rebase-apply)" ] && operations="$operations rebase-or-am"
[ -f "$(git rev-parse --git-path MERGE_HEAD)" ] && operations="$operations merge"
[ -f "$(git rev-parse --git-path CHERRY_PICK_HEAD)" ] && operations="$operations cherry-pick"
[ -f "$(git rev-parse --git-path REVERT_HEAD)" ] && operations="$operations revert"
if [ -n "$operations" ]; then
  printf 'in progress:    %s (the checkout is in an intermediate state)\n' "$operations"
fi

# ---------------------------------------------------------------------------------------
section "Instruction files"

instructions=$(
  {
    for f in CLAUDE.md .claude/CLAUDE.md AGENTS.md CONTRIBUTING.md README.md; do
      [ -f "$root/$f" ] && printf '%s\n' "$f"
    done
    git -C "$root" ls-files -- ':(glob)**/CLAUDE.md' ':(glob)**/AGENTS.md' 2>/dev/null
  } | sort -u | head -n 25
)
if [ -n "$instructions" ]; then
  printf '%s\n' "$instructions"
else
  printf 'none found\n'
fi

# ---------------------------------------------------------------------------------------
section "Base"

trunk_names="main master develop development dev trunk"
case " $trunk_names " in
  *" $default_name "*) ;;
  *) [ -z "$default_name" ] || trunk_names="$trunk_names $default_name" ;;
esac

is_trunk=no
if [ -n "$branch" ]; then
  case " $trunk_names " in *" $branch "*) is_trunk=yes ;; esac
fi

base_name=""
fork=""
if [ -n "$base_arg" ]; then
  base_sha=$(git rev-parse --verify --quiet "${base_arg}^{commit}") || {
    printf 'cannot resolve the base %s to a commit\n' "$base_arg"
    exit 2
  }
  fork=$(git merge-base "$base_sha" HEAD 2>/dev/null) || fork=""
  base_name=$base_arg
elif [ "$is_trunk" = no ]; then
  # The base is the trunk with the fewest commits between it and HEAD. A branch that has no
  # commit of its own yet is 0 commits ahead of the trunk it was created from, so 0 counts:
  # skipping it would pick a trunk further back and list that trunk's commits as the branch's.
  # Between two trunks at the same distance, the one whose tip is nearer to HEAD wins.
  best=""
  best_behind=""
  for name in $trunk_names; do
    for ref in "refs/heads/$name" $(for r in $remotes; do printf 'refs/remotes/%s/%s ' "$r" "$name"; done); do
      sha=$(git rev-parse --verify --quiet "$ref^{commit}") || continue
      ahead=$(git rev-list --count "$sha..HEAD" 2>/dev/null) || continue
      candidate_fork=$(git merge-base "$sha" HEAD 2>/dev/null) || continue
      candidate_behind=$(git rev-list --count "HEAD..$sha" 2>/dev/null) || continue
      if [ -z "$best" ] || [ "$ahead" -lt "$best" ] ||
        { [ "$ahead" -eq "$best" ] && [ "$candidate_behind" -lt "$best_behind" ]; }; then
        best=$ahead
        best_behind=$candidate_behind
        fork=$candidate_fork
        base_name=${ref#refs/heads/}
        base_name=${base_name#refs/remotes/}
      fi
    done
  done
fi

if [ -n "$fork" ]; then
  ahead=$(git rev-list --count "$fork..HEAD")
  behind=$(git rev-list --count "HEAD..$base_name" 2>/dev/null) || behind=0
  printf 'base:            %s\n' "$base_name"
  printf 'fork point:      %s  %s\n' "${fork:0:10}" "$(git log -1 --format='%ad  %s' --date=short "$fork")"
  printf 'commits on the branch since the fork point: %s\n' "$ahead"
  [ "$ahead" -gt 0 ] || printf 'the branch has no commit of its own: only the uncommitted changes below, if any, belong to it\n'
  [ "$behind" -eq 0 ] || printf 'commits on %s that the branch does not have: %s\n' "$base_name" "$behind"
elif [ "$is_trunk" = yes ]; then
  printf 'none: %s is a trunk branch, so the recent history is shown instead\n' "$branch"
else
  printf 'unknown: no trunk branch (%s) shares history with HEAD. Pass --base <ref>.\n' "$trunk_names"
fi

# ---------------------------------------------------------------------------------------
if [ -n "$fork" ] && [ "$ahead" -gt 0 ]; then
  section "Commits on the branch (oldest first)"
  git log --reverse --format='%h  %ad  %s' --date=short "$fork..HEAD" | head -n "$MAX_COMMITS"
  [ "$ahead" -le "$MAX_COMMITS" ] || printf '... and %s more commits\n' "$((ahead - MAX_COMMITS))"

  section "Files changed on the branch"
  printf '$ git diff --stat %s HEAD\n' "${fork:0:10}"
  git diff --stat=120 --stat-count="$MAX_FILES" "$fork" HEAD
else
  section "Recent commits"
  git log -n "$RECENT" --format='%h  %ad  %s' --date=short
fi

# ---------------------------------------------------------------------------------------
section "Uncommitted changes"

status=$(git status --porcelain 2>/dev/null)
if [ -z "$status" ]; then
  printf 'none: the working tree is clean\n'
else
  total=$(printf '%s\n' "$status" | grep -c .)
  printf '%s\n' "$status" | head -n "$MAX_STATUS"
  [ "$total" -le "$MAX_STATUS" ] || printf '... and %s more paths\n' "$((total - MAX_STATUS))"
fi

exit 0
