#!/usr/bin/env bash
#
# resource-lock.sh
#
# Allocates resources that parallel runs share on one machine (host ports, Docker
# containers, Compose projects, databases) so that two runs never use one at the same time.
#
# A lock is a directory created with mkdir, which is atomic: of two runs that create it at
# the same instant, exactly one succeeds. Inside it a file names the holder. All the locks
# live in one fixed directory, not in a session's temporary directory, so every run of the
# user on this machine sees them, whatever worktree or repository it works in.
#
# Works with bash 3.2 and later. All output is in English.

set -u

export LC_ALL=C

LOCK_ROOT=${AGENT_RESOURCE_LOCKS:-/tmp/agent-resource-locks-$(id -u)}
POLL_SECONDS=5

usage() {
  cat <<'EOF'
Usage:
  resource-lock.sh acquire --run <id> --agent <role> [--purpose <text>] [--wait <seconds>] <resource>...
  resource-lock.sh run --run <id> --agent <role> [--purpose <text>] [--wait <seconds>] <resource>... -- <command> [<argument>...]
  resource-lock.sh release --run <id> --agent <role> <resource>...
  resource-lock.sh release --force <resource>...
  resource-lock.sh list [--run <id>]

  acquire  Take the resources in alphabetical order. A resource this run and agent already
           hold counts as taken. While someone else holds one, retry until the wait ends
           (default 300 seconds). If it is still held then, give back what this call took,
           print the holder and exit with 3.
  run      Acquire, run the command, then release what this call took, however the
           command ends, a HUP, INT or TERM signal included. The exit status is the
           command's. The command gets no standard input.
  release  Give the resources back. Only their holder can, unless --force is given:
           that is for a lock the user decided to remove.
  list     Print every lock with its holder, or only the locks of one run.

  <id>        the run, by convention the absolute path of its worktree
  <role>      the agent of the run that uses the resource, such as orchestrator or developer
  <resource>  <kind>-<name> in lowercase letters, digits, dots, underscores and hyphens,
              for example port-5432, compose-shop, database-localhost-5432-shop_test

Locks live in $AGENT_RESOURCE_LOCKS, by default /tmp/agent-resource-locks-<user id>.
Exit status: 0 done, 2 wrong usage or a lock that cannot be written, 3 held by someone else.
EOF
}

fail() {
  printf 'resource-lock: %s\n' "$1" >&2
  exit 2
}

one_line() { printf '%s' "$1" | tr '\n\r' '  '; }

valid_resource() {
  case "$1" in
    '' | [!a-z]* | *[!a-z0-9._-]* | *-) return 1 ;;
    *-*) return 0 ;;
    *) return 1 ;;
  esac
}

prepare_root() {
  if [ ! -d "$LOCK_ROOT" ]; then
    mkdir -p "$LOCK_ROOT" 2>/dev/null || fail "cannot create the lock directory $LOCK_ROOT"
    chmod 700 "$LOCK_ROOT" 2>/dev/null
  fi
  [ ! -L "$LOCK_ROOT" ] || fail "$LOCK_ROOT is a symbolic link, refusing to use it"
  [ -O "$LOCK_ROOT" ] || fail "$LOCK_ROOT belongs to another user, refusing to use it"
}

holder_field() { sed -n "s/^$2=//p" "$1/holder" 2>/dev/null | head -n 1; }

describe_holder() {
  if [ ! -f "$1/holder" ]; then
    printf 'a holder that is still being recorded'
    return
  fi
  printf 'agent %s of the run %s, since %s, for: %s' \
    "$(holder_field "$1" agent)" "$(holder_field "$1" run)" "$(holder_field "$1" since)" "$(holder_field "$1" purpose)"
}

held_by_me() {
  [ "$(holder_field "$1" run)" = "$run_id" ] && [ "$(holder_field "$1" agent)" = "$agent" ]
}

try_take() {
  local dir="$LOCK_ROOT/$1" record
  if mkdir "$dir" 2>/dev/null; then
    record="$dir/.holder.$$"
    {
      printf 'run=%s\n' "$run_id"
      printf 'agent=%s\n' "$agent"
      printf 'purpose=%s\n' "$purpose"
      printf 'since=%s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')"
    } >"$record" && mv "$record" "$dir/holder" || fail "cannot record the holder in $dir"
    return 0
  fi
  [ -d "$dir" ] || fail "cannot create $dir"
  held_by_me "$dir" && return 4
  return 1
}

taken=""

give_back_taken() {
  local resource
  for resource in $taken; do
    rm -rf "${LOCK_ROOT:?}/$resource" && printf 'released: %s\n' "$resource"
  done
  taken=""
}

acquire() {
  local deadline=$(($(date '+%s') + wait_seconds)) resource status announced
  for resource in $(printf '%s\n' "${resources[@]}" | sort -u); do
    announced=no
    while :; do
      try_take "$resource"
      status=$?
      if [ "$status" -eq 0 ]; then
        taken="$taken $resource"
        printf 'acquired: %s\n' "$resource"
        break
      fi
      if [ "$status" -eq 4 ]; then
        printf 'already held by this agent: %s\n' "$resource"
        break
      fi
      if [ "$(date '+%s')" -ge "$deadline" ]; then
        printf 'resource-lock: %s is held by %s\n' "$resource" "$(describe_holder "$LOCK_ROOT/$resource")" >&2
        give_back_taken
        return 3
      fi
      if [ "$announced" = no ]; then
        printf 'waiting for %s, held by %s\n' "$resource" "$(describe_holder "$LOCK_ROOT/$resource")" >&2
        announced=yes
      fi
      sleep "$POLL_SECONDS"
    done
  done
  return 0
}

release() {
  local resource dir result=0
  for resource in "${resources[@]}"; do
    dir="$LOCK_ROOT/$resource"
    if [ ! -d "$dir" ]; then
      printf 'not held: %s\n' "$resource"
      continue
    fi
    if [ "$force" = no ] && ! held_by_me "$dir"; then
      printf 'resource-lock: %s is held by %s, not by this agent\n' "$resource" "$(describe_holder "$dir")" >&2
      result=2
      continue
    fi
    rm -rf "${dir:?}" && printf 'released: %s\n' "$resource"
  done
  return "$result"
}

list_locks() {
  local dir found=no
  if [ -d "$LOCK_ROOT" ]; then
    for dir in "$LOCK_ROOT"/*; do
      [ -d "$dir" ] || continue
      if [ -n "$run_id" ] && [ "$(holder_field "$dir" run)" != "$run_id" ]; then continue; fi
      printf '%s  held by %s\n' "${dir##*/}" "$(describe_holder "$dir")"
      found=yes
    done
  fi
  [ "$found" = yes ] || printf 'no locks%s\n' "${run_id:+ held by the run $run_id}"
}

case "${1:-}" in
  acquire | run | release | list) action=$1; shift ;;
  -h | --help) usage; exit 0 ;;
  *) usage >&2; exit 2 ;;
esac

run_id=""
agent=""
purpose=""
wait_seconds=300
force=no
resources=()
command=()

while [ $# -gt 0 ]; do
  case "$1" in
    --run | --agent | --purpose | --wait)
      [ $# -ge 2 ] || fail "$1 needs a value"
      case "$1" in
        --run) run_id=$(one_line "$2") ;;
        --agent) agent=$(one_line "$2") ;;
        --purpose) purpose=$(one_line "$2") ;;
        --wait)
          case "$2" in '' | *[!0-9]*) fail "--wait expects a number of seconds, got '$2'" ;; esac
          wait_seconds=$2
          ;;
      esac
      shift 2
      ;;
    --force) force=yes; shift ;;
    --)
      shift
      [ "$action" = run ] || fail "only run takes a command after --"
      command=("$@")
      break
      ;;
    -h | --help) usage; exit 0 ;;
    -*) fail "unknown option: $1" ;;
    *)
      valid_resource "$1" || fail "invalid resource name '$1': use <kind>-<name> in lowercase letters, digits, dots, underscores and hyphens"
      resources+=("$1")
      shift
      ;;
  esac
done

if [ "$action" = list ]; then
  list_locks
  exit 0
fi

[ "${#resources[@]}" -gt 0 ] || fail "name at least one resource"
if [ "$action" != release ] || [ "$force" = no ]; then
  [ -n "$run_id" ] || fail "--run is required"
  [ -n "$agent" ] || fail "--agent is required"
fi
[ "$force" = no ] || [ "$action" = release ] || fail "--force applies only to release"

prepare_root

case "$action" in
  acquire)
    acquire
    exit $?
    ;;
  release)
    release
    exit $?
    ;;
  run)
    [ "${#command[@]}" -gt 0 ] || fail "run needs a command after --"
    acquire || exit $?
    child=""
    trap give_back_taken EXIT
    trap '[ -z "$child" ] || kill -TERM "$child" 2>/dev/null; exit 129' HUP
    trap '[ -z "$child" ] || kill -TERM "$child" 2>/dev/null; exit 130' INT
    trap '[ -z "$child" ] || kill -TERM "$child" 2>/dev/null; exit 143' TERM
    "${command[@]}" &
    child=$!
    wait "$child"
    exit $?
    ;;
esac
