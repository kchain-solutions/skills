#!/usr/bin/env bash
#
# review-scope.sh
#
# Prints the facts needed to choose the target, the base and the commit range of a
# code review: the state of the repository, the target and its other copies, recently
# updated branches, the fork point of the target with every other branch, the range
# against a base, and signs that commits of that range already exist elsewhere under
# another hash.
#
# Read-only: it does not fetch, check out, write refs or refresh the index.
# It reports facts. Choosing the base is left to the reader, see references/scope.md.
# Works with bash 3.2 and later. All output is in English.

set -u

export LC_ALL=C
export GIT_PAGER=cat
export GIT_OPTIONAL_LOCKS=0
export GIT_TERMINAL_PROMPT=0

SEP=$'\037'
NL=$'\n'

MAX_ROWS=12          # fork point rows printed
MAX_LOG=60           # commits printed per list
MAX_RANGE_SCAN=200   # commits of the range checked for copies elsewhere
MAX_OTHER_SCAN=1000  # commits outside the target scanned for copies

usage() {
  cat <<'EOF'
Usage: review-scope.sh [<target>] [--base <ref>] [--max-candidates <n>]

  <target>              Branch, remote-tracking branch or commit to review.
                        Default: HEAD.
  --base <ref>          Describe the range against this base. Default: the
                        nearest fork point found in the history.
  --max-candidates <n>  Compare the target with the <n> most recently updated
                        branch tips. Default: 100. The default branch and a
                        differently named upstream are always compared.
EOF
}

die() {
  printf 'error: %s\n' "$1" >&2
  exit 1
}

section() { printf '\n== %s ==\n' "$1"; }
ran() { printf '$ %s\n' "$1"; }
short() { printf '%s' "${1:0:10}"; }
describe() { git log -1 --format='%ad  %an  %s' --date=short "$1"; }

target_arg=""
base_arg=""
max_candidates=100

while [ $# -gt 0 ]; do
  case "$1" in
    --base)
      [ $# -ge 2 ] || { usage >&2; exit 2; }
      base_arg=$2
      shift 2
      ;;
    --max-candidates)
      [ $# -ge 2 ] || { usage >&2; exit 2; }
      case "$2" in '' | *[!0-9]* | 0) usage >&2; exit 2 ;; esac
      max_candidates=$2
      shift 2
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    -*)
      printf 'unknown option: %s\n' "$1" >&2
      usage >&2
      exit 2
      ;;
    *)
      [ -z "$target_arg" ] || { usage >&2; exit 2; }
      target_arg=$1
      shift
      ;;
  esac
done

case "$base_arg" in -*) die "--base expects a branch or a commit, got '$base_arg'" ;; esac

git rev-parse --is-inside-work-tree >/dev/null 2>&1 || die "not inside a Git working tree: $(pwd)"
git rev-parse --verify --quiet HEAD >/dev/null || die "the repository has no commits yet"

target_in=${target_arg:-HEAD}
target_sha=$(git rev-parse --verify --quiet "${target_in}^{commit}") || die "cannot resolve the target '$target_in' to a commit"
base_ref_sha=""
if [ -n "$base_arg" ]; then
  base_ref_sha=$(git rev-parse --verify --quiet "${base_arg}^{commit}") || die "cannot resolve the base '$base_arg' to a commit"
fi

# ---------------------------------------------------------------------------------------
section "Repository"

root=$(git rev-parse --show-toplevel)
head_sha=$(git rev-parse HEAD)
current_branch=$(git symbolic-ref --quiet --short HEAD 2>/dev/null) || current_branch=""
remotes=$(git remote 2>/dev/null)

printf 'root:            %s\n' "$root"
printf 'git version:     %s\n' "$(git --version | sed 's/^git version //')"
if [ -n "$current_branch" ]; then
  printf 'current branch:  %s\n' "$current_branch"
else
  printf 'current branch:  none (detached HEAD)\n'
fi
printf 'HEAD:            %s\n' "$head_sha"

if [ -n "$remotes" ]; then
  for r in $remotes; do
    # credentials embedded in a URL are not printed
    url=$(git config --get "remote.$r.url" 2>/dev/null | sed -E 's#(://)[^/@]*@#\1#')
    printf 'remote:          %s  %s\n' "$r" "$url"
  done
else
  printf 'remote:          none\n'
fi

default_ref=""
for r in origin $remotes; do
  d=$(git symbolic-ref --quiet "refs/remotes/$r/HEAD" 2>/dev/null) || continue
  default_ref=$d
  break
done
default_sha=""
default_name=""
if [ -n "$default_ref" ]; then
  default_sha=$(git rev-parse --verify --quiet "$default_ref^{commit}") || default_sha=""
  default_name=${default_ref#refs/remotes/}
fi
if [ -n "$default_sha" ]; then
  printf 'default branch:  %s (what the remote HEAD pointed to at the last fetch or clone)\n' "$default_name"
else
  printf 'default branch:  unknown (this clone has no refs/remotes/<remote>/HEAD)\n'
fi

if [ -n "$remotes" ]; then
  fetch_head=$(git rev-parse --git-path FETCH_HEAD)
  if [ -f "$fetch_head" ]; then
    last_fetch=$(date -r "$fetch_head" '+%Y-%m-%d %H:%M' 2>/dev/null) || last_fetch="unknown"
  else
    last_fetch="none recorded in this working tree"
  fi
  printf 'last fetch:      %s (remote-tracking branches show the remote as of the last fetch)\n' "$last_fetch"
fi

if [ -f "$(git rev-parse --git-path shallow)" ]; then
  printf 'shallow clone:   yes (history is cut, fork points may be missing or wrong)\n'
fi

partial=no
if git config --get-regexp '^remote\..*\.promisor$' 2>/dev/null | grep -q 'true$'; then partial=yes; fi
if [ -n "$(git config --get extensions.partialclone 2>/dev/null)" ]; then partial=yes; fi
if [ "$partial" = yes ]; then
  printf 'partial clone:   yes (steps that would download file contents are skipped)\n'
fi

operations=""
[ -d "$(git rev-parse --git-path rebase-merge)" ] && operations="$operations rebase"
[ -d "$(git rev-parse --git-path rebase-apply)" ] && operations="$operations rebase-or-am"
[ -f "$(git rev-parse --git-path MERGE_HEAD)" ] && operations="$operations merge"
[ -f "$(git rev-parse --git-path CHERRY_PICK_HEAD)" ] && operations="$operations cherry-pick"
[ -f "$(git rev-parse --git-path REVERT_HEAD)" ] && operations="$operations revert"
[ -f "$(git rev-parse --git-path BISECT_LOG)" ] && operations="$operations bisect"
if [ -n "$operations" ]; then
  printf 'in progress:    %s (the checkout is in an intermediate state)\n' "$operations"
fi

# ---------------------------------------------------------------------------------------
section "Working tree"

ran "git status --porcelain"
status=$(git status --porcelain 2>/dev/null)
if [ -z "$status" ]; then
  printf 'clean\n'
else
  staged=$(printf '%s\n' "$status" | grep -c '^[MADRCTU]')
  unstaged=$(printf '%s\n' "$status" | grep -c '^.[MADRCTU]')
  untracked=$(printf '%s\n' "$status" | grep -c '^??')
  total=$(printf '%s\n' "$status" | grep -c .)
  printf '%s\n' "$status" | head -n 15
  [ "$total" -le 15 ] || printf '... and %s more paths\n' "$((total - 15))"
  printf 'summary: %s staged, %s unstaged, %s untracked\n' "$staged" "$unstaged" "$untracked"
fi

# ---------------------------------------------------------------------------------------
section "Target"

target_full=$(git rev-parse --symbolic-full-name "$target_in" 2>/dev/null) || target_full=""

branch_name=""
case "$target_full" in
  refs/heads/*)
    target_kind="local branch"
    target_short=${target_full#refs/heads/}
    branch_name=$target_short
    ;;
  refs/remotes/*)
    target_kind="remote-tracking branch"
    target_short=${target_full#refs/remotes/}
    for r in $remotes; do
      case "$target_short" in
        "$r"/*)
          candidate_name=${target_short#"$r"/}
          # with remotes "a" and "a/b", the longest remote name leaves the shortest branch name
          if [ -z "$branch_name" ] || [ ${#candidate_name} -lt ${#branch_name} ]; then
            branch_name=$candidate_name
          fi
          ;;
      esac
    done
    ;;
  refs/tags/*)
    target_kind="tag"
    target_short=${target_full#refs/tags/}
    ;;
  *)
    target_kind="commit"
    target_short=$(short "$target_sha")
    target_full=""
    ;;
esac

printf 'target:          %s (%s)\n' "$target_short" "$target_kind"
printf 'commit:          %s\n' "$target_sha"
printf '                 %s\n' "$(describe "$target_sha")"
if [ "$target_sha" = "$head_sha" ]; then
  if [ -z "$status" ]; then
    printf 'checked out:     yes, and the working tree is clean: files on disk are the target\n'
  else
    printf 'checked out:     yes, but the working tree has uncommitted changes: files on disk differ from the target commit\n'
  fi
else
  printf 'checked out:     no (HEAD is %s): files on disk are another revision, read the target through Git\n' "$(short "$head_sha")"
fi

# Other refs that are the same branch in another place: never a base.
exclude=""
if [ -n "$branch_name" ]; then
  exclude="refs/heads/$branch_name"
  for r in $remotes; do exclude="$exclude refs/remotes/$r/$branch_name"; done
fi

upstream_other_sha=""
if [ "$target_kind" = "local branch" ]; then
  upstream_full=$(git rev-parse --symbolic-full-name "$target_short@{upstream}" 2>/dev/null) || upstream_full=""
  if [ -n "$upstream_full" ]; then
    upstream_name=${upstream_full#refs/heads/}
    upstream_name=${upstream_name#refs/remotes/}
    case " $exclude " in
      *" $upstream_full "*)
        printf 'upstream:        %s (the remote copy of this branch)\n' "$upstream_name"
        ;;
      *)
        upstream_other_sha=$(git rev-parse --verify --quiet "$upstream_full^{commit}") || upstream_other_sha=""
        printf 'upstream:        %s (another branch name: the branch it was created from, or its remote copy under another name)\n' "$upstream_name"
        ;;
    esac
  else
    merge_config=$(git config --get "branch.$target_short.merge" 2>/dev/null) || merge_config=""
    if [ -n "$merge_config" ]; then
      printf 'upstream:        configured as %s, not present locally (deleted on the remote, or never fetched)\n' "$merge_config"
    else
      printf 'upstream:        none\n'
    fi
  fi
fi

for ref in $exclude; do
  [ "$ref" = "$target_full" ] && continue
  copy_sha=$(git rev-parse --verify --quiet "$ref^{commit}") || continue
  copy_name=${ref#refs/heads/}
  copy_name=${copy_name#refs/remotes/}
  if [ "$copy_sha" = "$target_sha" ]; then
    printf 'other copy:      %s is at the same commit\n' "$copy_name"
  else
    set -- $(git rev-list --left-right --count "$target_sha...$copy_sha")
    note=""
    if [ "$1" -gt 0 ] && [ "$2" -gt 0 ]; then note=" (diverged: rebased or amended on one side)"; fi
    printf 'other copy:      %s is at %s. Commits only on the target: %s. Commits only on the copy: %s%s\n' \
      "$copy_name" "$(short "$copy_sha")" "$1" "$2" "$note"
  fi
done

# Where the branch was created from, as far as the reflog of this clone remembers.
if [ "$target_kind" = "local branch" ]; then
  created=$(git reflog show --format='%gs' "refs/heads/$target_short" 2>/dev/null | tail -n 1)
  case "$created" in
    "branch: Created from "*)
      start=${created#branch: Created from }
      start=${start#refs/heads/}
      start=${start#refs/remotes/}
      if [ "$start" = "HEAD" ]; then
        first_checkout=$(git reflog show --format='%gs' HEAD 2>/dev/null | awk -v name="$target_short" '
          index($0, "checkout: moving from ") == 1 {
            suffix = " to " name
            if (length($0) > length(suffix) && substr($0, length($0) - length(suffix) + 1) == suffix) oldest = $0
          }
          END { if (oldest != "") print oldest }')
        if [ -n "$first_checkout" ]; then
          start=${first_checkout#checkout: moving from }
          start=${start% to $target_short}
          printf 'creation record: created in this clone while on %s (reflog: "%s")\n' "$start" "$first_checkout"
        else
          printf 'creation record: created in this clone, the branch it started from is no longer in the reflog\n'
        fi
      else
        case " $exclude " in
          *" refs/remotes/$start "*)
            printf 'creation record: fetched from its remote copy %s, so this clone does not record its parent\n' "$start"
            ;;
          *)
            printf 'creation record: created in this clone from %s (reflog: "%s")\n' "$start" "$created"
            ;;
        esac
      fi
      ;;
    *)
      printf 'creation record: none (the reflog of this clone does not go back to the creation)\n'
      ;;
  esac
fi

# ---------------------------------------------------------------------------------------
section "Recently updated branches"

ran "git for-each-ref --sort=-committerdate --count=10 refs/heads"
git for-each-ref --sort=-committerdate --count=10 \
  --format='%(HEAD) %(refname:short)  %(objectname:short)  %(committerdate:short)  %(subject)' refs/heads

remote_only=""
remote_only_count=0
while IFS=$SEP read -r ref date subject; do
  [ -n "$ref" ] || continue
  case "$ref" in refs/remotes/*/HEAD) continue ;; esac
  name=${ref#refs/remotes/}
  local_name=""
  for r in $remotes; do
    case "$name" in "$r"/*) local_name=${name#"$r"/} ;; esac
  done
  [ -n "$local_name" ] || continue
  git show-ref --verify --quiet "refs/heads/$local_name" && continue
  remote_only="$remote_only  $name  $date  $subject$NL"
  remote_only_count=$((remote_only_count + 1))
  [ "$remote_only_count" -ge 8 ] && break
done <<EOF
$(git for-each-ref --sort=-committerdate --count=200 --format='%(refname)%1f%(committerdate:short)%1f%(subject)' refs/remotes)
EOF
if [ -n "$remote_only" ]; then
  printf 'remote branches without a local copy, most recent first:\n%s' "$remote_only"
fi

# ---------------------------------------------------------------------------------------
section "Fork points with other branches"

all_refs=$(git for-each-ref --sort=-committerdate --format='%(objectname)%1f%(refname)' refs/heads refs/remotes)
grouped=$(printf '%s\n' "$all_refs" | awk -F "$SEP" -v excluded="$exclude" -v sep="$SEP" '
  BEGIN { n = split(excluded, list, " "); for (i = 1; i <= n; i++) skip[list[i]] = 1 }
  $2 == "" { next }
  $2 ~ /^refs\/remotes\/.*\/HEAD$/ { next }
  ($2 in skip) { next }
  {
    name = $2
    sub(/^refs\/heads\//, "", name)
    sub(/^refs\/remotes\//, "", name)
    if ($1 in names) names[$1] = names[$1] ", " name
    else { order[++count] = $1; names[$1] = name }
  }
  END { for (i = 1; i <= count; i++) print order[i] sep names[order[i]] }')

total_tips=$(printf '%s\n' "$grouped" | grep -c .)
# Beyond the most recently updated tips, always compare the default branch, a differently
# named upstream and the tips that lie on the history of the target: a parent in a stack
# is one of those, however old its last commit is.
on_history=$(git for-each-ref --merged "$target_sha" --sort=-committerdate --count=50 \
  --format='%(objectname)' refs/heads refs/remotes 2>/dev/null | tr '\n' ' ')
selected=$(printf '%s\n' "$grouped" | awk -F "$SEP" -v max="$max_candidates" \
  -v always="$default_sha $upstream_other_sha $on_history" '
  BEGIN { n = split(always, list, " "); for (i = 1; i <= n; i++) keep[list[i]] = 1 }
  $1 == "" { next }
  NR <= max || ($1 in keep) { print }')

rows=""
containing=""
unrelated=0
compared=0
while IFS=$SEP read -r sha names; do
  [ -n "$sha" ] || continue
  compared=$((compared + 1))
  if [ "$sha" = "$target_sha" ]; then
    containing="$containing  $names (same commit as the target)$NL"
    continue
  fi
  counts=$(git rev-list --left-right --count "$sha...$target_sha" 2>/dev/null) || continue
  set -- $counts
  only_candidate=$1
  only_target=$2
  if [ "$only_target" -eq 0 ]; then
    containing="$containing  $names (commits beyond the target: $only_candidate)$NL"
    continue
  fi
  fork=$(git merge-base "$sha" "$target_sha" 2>/dev/null) || { unrelated=$((unrelated + 1)); continue; }
  if [ "$only_candidate" -eq 0 ]; then relation="ancestor"; else relation="diverged"; fi
  flags=""
  if [ -n "$default_sha" ] && [ "$sha" = "$default_sha" ]; then flags="$flags [default]"; fi
  if [ -n "$upstream_other_sha" ] && [ "$sha" = "$upstream_other_sha" ]; then flags="$flags [upstream]"; fi
  rows="$rows$only_target$SEP$only_candidate$SEP$relation$SEP$fork$SEP$sha$SEP$names$flags$NL"
done <<EOF
$selected
EOF

sorted=$(printf '%s' "$rows" | sort -t "$SEP" -k1,1n -k2,2n)
row_count=$(printf '%s\n' "$sorted" | grep -c .)

printf 'Compared the target with %s of %s other branch tips.\n' "$compared" "$total_tips"
if [ "$total_tips" -gt "$compared" ]; then
  printf 'Left out: tips updated less recently that do not lie on the history of the target. Raise --max-candidates to include them.\n'
fi
ran "git rev-list --left-right --count <candidate>...<target>"
ran "git merge-base <candidate> <target>"

target_is_default=no
if [ -n "$default_sha" ]; then
  if [ "$target_sha" = "$default_sha" ] || [ "$branch_name" = "${default_name#*/}" ]; then target_is_default=yes; fi
fi

if [ "$row_count" -eq 0 ]; then
  printf 'No other branch forks from the history of the target.\n'
else
  printf '\n'
  printf '%-15s %-18s %-9s %-11s %s\n' "only-in-target" "only-in-candidate" "relation" "fork point" "candidate"
  printf '%s\n' "$sorted" | head -n "$MAX_ROWS" | awk -F "$SEP" \
    '{ printf "%-15s %-18s %-9s %-11s %s\n", $1, $2, $3, substr($4, 1, 10), $6 }'
  [ "$row_count" -le "$MAX_ROWS" ] || printf '... and %s more rows, all further away\n' "$((row_count - MAX_ROWS))"
  printf '\n'
  printf 'only-in-target:    commits a review against this candidate would cover\n'
  printf 'only-in-candidate: commits the candidate gained after the fork point\n'
  printf 'ancestor:          the tip of the candidate lies on the history of the target\n'
  printf 'diverged:          both sides have commits after the fork point\n'
fi

if [ -n "$containing" ]; then
  printf '\nBranches that already contain every commit of the target (children, or branches it was merged into). Never a base:\n'
  printf '%s' "$containing" | head -n 8
  containing_count=$(printf '%s' "$containing" | grep -c .)
  [ "$containing_count" -le 8 ] || printf '  ... and %s more\n' "$((containing_count - 8))"
fi
if [ "$unrelated" -gt 0 ]; then
  printf '\n%s branch tips share no history with the target and were left out.\n' "$unrelated"
fi

nearest_fork=""
nearest_count=""
if [ "$target_is_default" = yes ]; then
  printf '\nThe target is the default branch. It has no parent: other branches fork from it, so the history gives no base.\n'
elif [ "$row_count" -gt 0 ]; then
  IFS=$SEP read -r nearest_count _ _ nearest_fork _ _ <<EOF
$(printf '%s\n' "$sorted" | head -n 1)
EOF
  at_nearest=$(printf '%s\n' "$sorted" | awk -F "$SEP" -v fork="$nearest_fork" -v count="$nearest_count" \
    '$1 == count && $4 == fork { printf "  %s (%s)\n", $6, $3 }')
  printf '\nNearest fork point: %s\n' "$nearest_fork"
  printf 'Commits on the target after it: %s\n' "$nearest_count"
  printf 'Candidates that fork there:\n%s\n' "$at_nearest"
  printf 'Nearest by commit distance is a hint, not proof of parentage.\n'
  case "$at_nearest" in
    *"(ancestor)"*)
      printf 'An ancestor at the nearest fork point is usually the parent, unless it is a stray copy of the target itself (a backup or an old work-in-progress branch).\n'
      ;;
    *)
      printf 'Every candidate at the nearest fork point is diverged: each can be a child or a sibling of the target instead of its parent. Check the pull request base and the creation record.\n'
      ;;
  esac
fi

# ---------------------------------------------------------------------------------------
if [ "$row_count" -gt 0 ] && [ "$target_is_default" = no ]; then
  section "History of the target with branch tips"

  far_fork=""
  if [ -n "$default_sha" ]; then
    far_fork=$(printf '%s\n' "$sorted" | awk -F "$SEP" -v sha="$default_sha" '$5 == sha { print $4; exit }')
  fi
  if [ -z "$far_fork" ]; then
    far_fork=$(printf '%s\n' "$sorted" | head -n 3 | tail -n 1 | awk -F "$SEP" '{ print $4 }')
  fi
  far_count=$(git rev-list --count "$far_fork..$target_sha")
  ran "git log --oneline --decorate $(short "$far_fork")..$(short "$target_sha")"
  git log --oneline --decorate -n 40 "$far_fork..$target_sha"
  [ "$far_count" -le 40 ] || printf '... and %s older commits\n' "$((far_count - 40))"
  printf '%s  <- fork point\n' "$(git log --oneline --decorate -n 1 "$far_fork")"
fi

# ---------------------------------------------------------------------------------------
base_commit=""
if [ -n "$base_arg" ]; then
  base_commit=$(git merge-base "$base_ref_sha" "$target_sha" 2>/dev/null) || die "'$base_arg' shares no history with the target"
  section "Range against $base_arg"
  if [ "$base_commit" = "$base_ref_sha" ]; then
    printf 'base:            %s is an ancestor of the target\n' "$base_arg"
  else
    printf 'base:            %s is not an ancestor of the target (commits only on it: %s). The comparison starts at their merge base.\n' \
      "$base_arg" "$(git rev-list --count "$target_sha..$base_ref_sha")"
  fi
elif [ -n "$nearest_fork" ]; then
  base_commit=$nearest_fork
  section "Range against the nearest fork point"
fi

if [ -n "$base_commit" ]; then
  merge_bases=$(git merge-base --all "${base_ref_sha:-$base_commit}" "$target_sha" | grep -c .)
  commit_count=$(git rev-list --count "$base_commit..$target_sha")
  merge_count=$(git rev-list --count --merges "$base_commit..$target_sha")
  printf 'base commit:     %s\n' "$base_commit"
  printf '                 %s\n' "$(describe "$base_commit")"
  printf 'target commit:   %s\n' "$target_sha"
  printf 'commits:         %s (%s of them merges)\n' "$commit_count" "$merge_count"
  if [ "$merge_bases" -gt 1 ]; then
    printf 'warning:         %s merge bases (criss-cross merges): a diff from a single base can mislead\n' "$merge_bases"
  fi
  if [ "$commit_count" -eq 0 ]; then
    printf 'The target has no commits beyond this base.\n'
  else
    ran "git log --reverse --format='%h  %ad  %an  %s' --date=short $(short "$base_commit")..$(short "$target_sha")"
    git log --reverse --format='%h  %ad  %an  %s' --date=short "$base_commit..$target_sha" | head -n "$MAX_LOG"
    [ "$commit_count" -le "$MAX_LOG" ] || printf '... and %s more commits\n' "$((commit_count - MAX_LOG))"
    if [ "$partial" = no ]; then
      ran "git diff --shortstat $(short "$base_commit") $(short "$target_sha")"
      git diff --shortstat "$base_commit" "$target_sha"
    fi
  fi
fi

# ---------------------------------------------------------------------------------------
tips=$(printf '%s\n' "$sorted" | awk -F "$SEP" '$5 != "" { print $5 }')
if [ -n "$base_commit" ] && [ -n "$tips" ] && [ "${commit_count:-0}" -gt 0 ]; then
  section "Commits of the range that already exist elsewhere"

  branches_with() {
    git for-each-ref --contains "$1" --count=4 --format='%(refname:short)' refs/heads refs/remotes 2>/dev/null |
      tr '\n' ' ' | sed 's/ $//'
  }

  printf 'Same change under another hash (a rebased, amended or cherry-picked copy):\n'
  if [ "$partial" = yes ]; then
    printf '  skipped: comparing patches would download file contents in a partial clone\n'
  else
    patch_ids() { git diff-tree --stdin -p --root --no-ext-diff 2>/dev/null | git patch-id --stable 2>/dev/null; }
    range_ids=$(git rev-list --no-merges -n "$MAX_RANGE_SCAN" "$base_commit..$target_sha" | patch_ids)
    # shellcheck disable=SC2086
    other_ids=$(git rev-list --no-merges -n "$MAX_OTHER_SCAN" $tips "^$target_sha" | patch_ids)
    patch_matches=$(awk 'FNR == NR { if ($1 != "") other[$1] = $2; next } ($1 in other) { print $2, other[$1] }' \
      <(printf '%s\n' "$other_ids") <(printf '%s\n' "$range_ids"))
    if [ -z "$patch_matches" ]; then
      printf '  none found\n'
    else
      printf '%s\n' "$patch_matches" | head -n 30 | while read -r mine theirs; do
        printf '  %s  %s\n' "$(git log -1 --format='%h %s' "$mine")" "= $(short "$theirs") on $(branches_with "$theirs")"
      done
      match_count=$(printf '%s\n' "$patch_matches" | grep -c .)
      [ "$match_count" -le 30 ] || printf '  ... and %s more\n' "$((match_count - 30))"
      printf '  These commits of the range are probably inherited from the branch that holds the copy.\n'
    fi
  fi

  printf 'Same content as a commit on another branch (for example after a squash merge):\n'
  range_trees=$(git log --format='%T %H' -n "$MAX_RANGE_SCAN" "$base_commit..$target_sha")
  # shellcheck disable=SC2086
  other_trees=$(git log --format='%T %H' -n "$((MAX_OTHER_SCAN * 2))" $tips "^$target_sha")
  tree_match=$(awk 'FNR == NR { if ($1 != "" && !($1 in other)) other[$1] = $2; next } ($1 in other) { print $2, other[$1]; exit }' \
    <(printf '%s\n' "$other_trees") <(printf '%s\n' "$range_trees"))
  if [ -z "$tree_match" ]; then
    printf '  none found\n'
  else
    set -- $tree_match
    printf '  %s  has the same files as %s on %s\n' "$(git log -1 --format='%h %s' "$1")" "$(short "$2")" "$(branches_with "$2")"
    printf '  Everything in the range up to that commit is already on that branch.\n'
  fi
  printf 'Scanned up to %s commits of the range and up to %s recent commits of the compared branches.\n' \
    "$MAX_RANGE_SCAN" "$MAX_OTHER_SCAN"
fi

exit 0
