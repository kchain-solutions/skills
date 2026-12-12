#!/usr/bin/env bash
#
# merge-check.sh
#
# Simulates the merge of a target into a base and reports whether it is clean.
#
# Read-only: no checkout, no index, no refs. "git merge-tree" on its own writes the
# merged tree into .git/objects, so here it writes into a temporary object directory
# that is removed at the end, and the repository is only read.
#
# Needs Git 2.38 or later. Works with bash 3.2 and later. All output is in English.

set -u

export LC_ALL=C
export GIT_PAGER=cat
export GIT_OPTIONAL_LOCKS=0
export GIT_TERMINAL_PROMPT=0
export GIT_NO_LAZY_FETCH=1 # a partial clone must fail here instead of downloading

usage() {
  cat <<'EOF'
Usage: merge-check.sh <base> <target>

  <base>    Branch or commit the target would be merged into.
  <target>  Branch or commit under review.

Exit status: 0 clean merge, 1 conflicts, 2 the simulation could not run.
EOF
}

fail() {
  printf 'error: %s\n' "$1" >&2
  exit 2
}

case "${1:-}" in -h | --help) usage; exit 0 ;; esac
[ $# -eq 2 ] || { usage >&2; exit 2; }
case "$1" in -*) fail "expected a branch or a commit, got '$1'" ;; esac
case "$2" in -*) fail "expected a branch or a commit, got '$2'" ;; esac

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || fail "not inside a Git working tree: $(pwd)"
base=$(git rev-parse --verify --quiet "$1^{commit}") || fail "cannot resolve the base '$1' to a commit"
target=$(git rev-parse --verify --quiet "$2^{commit}") || fail "cannot resolve the target '$2' to a commit"

common_dir=$(git rev-parse --git-common-dir)
case "$common_dir" in /*) ;; *) common_dir="$(pwd)/$common_dir" ;; esac
objects="$common_dir/objects"
[ -d "$objects" ] || fail "cannot find the object directory of the repository"

scratch=$(mktemp -d "${TMPDIR:-/tmp}/merge-check.XXXXXX") || fail "cannot create a temporary directory"
trap 'rm -rf "$scratch"' EXIT

printf 'base:        %s  %s\n' "$1" "$base"
printf 'target:      %s  %s\n' "$2" "$target"
printf 'merge base:  %s\n' "$(git merge-base "$base" "$target" 2>/dev/null || echo none)"
printf '$ git merge-tree --write-tree --name-only %s %s   (objects written to a temporary directory)\n' "$1" "$2"

output=$(GIT_OBJECT_DIRECTORY="$scratch" \
  GIT_ALTERNATE_OBJECT_DIRECTORIES="$objects${GIT_ALTERNATE_OBJECT_DIRECTORIES:+:$GIT_ALTERNATE_OBJECT_DIRECTORIES}" \
  git merge-tree --write-tree --name-only "$base" "$target" 2>&1)
status=$?

case "$status" in
  0)
    printf 'result:      clean merge, no conflicts\n'
    ;;
  1)
    # first line: the merged tree. Then the conflicted files, a blank line, the messages.
    files=$(printf '%s\n' "$output" | sed '1d' | sed '/^$/,$d')
    printf 'result:      conflicts (files affected: %s)\n' "$(printf '%s\n' "$files" | grep -c .)"
    printf '%s\n' "$files" | sed 's/^/  /'
    printf '%s\n' "$output" | grep '^CONFLICT' | sed 's/^/  /'
    ;;
  *)
    printf 'result:      the simulation could not run\n'
    printf '%s\n' "$output" | sed 's/^/  /'
    status=2
    ;;
esac

printf 'Nothing was written into the repository. Clean means no textual conflict: it says nothing about tests on the merged result.\n'
exit "$status"
