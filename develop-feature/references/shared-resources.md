# Shared resources

Runs of this skill work in parallel, each in its own worktree. Worktrees separate files. They do not separate what the runs share on the machine, and a collision there makes a check fail for a reason that has nothing to do with the feature, or lets one run's tests read and change another run's data. Every agent of a run follows these rules, the orchestrator included.

## What counts

A resource is shared when two runs could use it at the same time from different worktrees:

- a host port that a server, a container or a test binds,
- a Docker container, volume or network with a fixed name, and a Compose project with a fixed name,
- a database, schema, bucket or queue with a fixed name on a server that other runs reach,
- the main checkout of the repository, which a run changes only at its end, to merge the finished feature into `develop` or to check out a branch it did not merge,
- any other file, socket or service outside the worktree that a check writes.

Not resources to allocate: what lives inside the worktree, ports the system assigns at random (port 0, Testcontainers), and caches that lock themselves, such as the stores of package managers.

Compose names a project after its directory by default, so every worktree already gets containers of its own, unless the repository fixes the name (`name:` in the Compose file, `COMPOSE_PROJECT_NAME`, `container_name:`). The host ports the Compose file publishes are shared in any case.

## The mechanism

Allocation is a lock taken with `scripts/resource-lock.sh` in the skill directory. A lock is a directory that `mkdir` creates in `/tmp/agent-resource-locks-<user id>`. `mkdir` is atomic: of two runs that take the same lock at the same instant, exactly one succeeds. The lock records its holder: the run, identified by the absolute path of its worktree, the agent, the purpose and the time it was taken.

The lock directory is fixed, and not the session's temporary directory, because that directory can differ from one session to the next, and then runs would not see each other's locks. Every run of the user on the machine sees the same locks, whatever worktree or repository it works in. `AGENT_RESOURCE_LOCKS` moves the directory, and only works if every run sets it the same way.

## Names

A name is `<kind>-<name>`, in lowercase letters, digits, dots, underscores and hyphens. Derive it from the resource itself, never from the run or the repository: two runs see the same resource only when they give it the same name.

| Resource | Name |
| --- | --- |
| Host port 5432 | `port-5432` |
| Compose project `shop` | `compose-shop` |
| Container `shop-db` | `container-shop-db` |
| Volume `shop-data` | `volume-shop-data` |
| Database `shop_test` on `localhost:5432` | `database-localhost-5432-shop_test` |
| Main checkout `/work/Shop` | `checkout-shop` |

For a checkout, the name comes from its directory: lowercase letters, with every character other than a letter, a digit, a dot or an underscore turned into a hyphen. Two repositories whose directories have the same name then share one lock. That costs a wait and nothing else.

## Use a resource

1. **Prefer a resource of your own.** When the repository lets you choose the port, the Compose project or the database name through configuration (an environment variable, a local file Git ignores), give the run its own, derived from the slug of the feature, and allocate it all the same so that no other run picks it. Runs that share a resource wait for each other, runs with their own work in parallel. Set that configuration in the worktree or on the command line, never in the launch checkout. For a port, allocate it first, then check that nothing listens on it (`lsof -nP -iTCP:<port> -sTCP:LISTEN`): the locks coordinate the runs, not every program on the machine. If something listens, release the port and pick another.
2. **Allocate before the first use.** Name every resource of one use in one call. The script takes them in alphabetical order, so two runs that need the same two resources cannot each hold one and wait for the other.

   ```bash
   bash <skill dir>/scripts/resource-lock.sh acquire --run <worktree path> --agent <role> --purpose "<what for>" <resource>...
   ```

   `<role>` is `orchestrator` or the name of the agent's role file: `developer`, `test-planner`, `requirements-reviewer`, `quality-reviewer`. While someone else holds a resource, the call waits up to five minutes, so give the command a timeout longer than that.
3. **For a single command, let the script release.** `run` acquires, runs the command and releases however it ends, failure and interruption included:

   ```bash
   bash <skill dir>/scripts/resource-lock.sh run --run <worktree path> --agent <role> --purpose "integration tests" compose-shop port-5432 -- make test-integration
   ```

4. **Release as soon as the use is over, also when it failed.** First stop what you started on the resource (containers, servers, a database you created), then release it:

   ```bash
   bash <skill dir>/scripts/resource-lock.sh release --run <worktree path> --agent <role> <resource>...
   ```

   A port released while a server still listens on it is not free, and the next run fails on it. A lock kept after the use makes every other run wait.

Within one run, the agents that work in parallel, the test planner and the two reviewers, wait for each other through the same locks.

## When the resource is held

When someone else still holds a resource after five minutes, `acquire` gives back what it took in that call, prints the holder and exits with 3.

- **The orchestrator** tells the user which resource is held, by which run (its worktree path) and agent, since when and for what, then waits for their instructions. The user may choose to wait longer, to stop the other run, or to treat the lock as stale and have it removed with `release --force <resource>`. Only the user decides that a lock is stale: one that looks abandoned may belong to a run that is still working.
- **An agent** cannot reach the user. It releases what it holds, stops and reports to the orchestrator: the resource, the holder as the script printed it, and the work left undone. The orchestrator asks the user and continues the agent with the answer.

## Before the worktree is removed

The run must hold no resource when it ends. The orchestrator checks it before it removes the worktree, in section 9 of `SKILL.md`:

```bash
bash <skill dir>/scripts/resource-lock.sh list --run <worktree path>
```

For each lock still listed, stop what was left running on the resource and release it with the agent name the list shows. `list` without `--run` shows every lock on the machine.
