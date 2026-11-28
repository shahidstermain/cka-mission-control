# CLI reference

All commands act on the dedicated `kind-cka` context. Run `cka <command> --help` for the authoritative option list.

## Cluster

| Command | Description |
|---|---|
| `cka cluster up` | Create or start the Podman machine and 3-node Kind cluster (`cluster/bootstrap.sh`). Idempotent. |
| `cka cluster down [--keep-vm]` | Delete the Kind cluster; stops the Podman VM unless `--keep-vm`. |
| `cka cluster status` | Power state (running/paused), reachability, node table. |
| `cka cluster pause` / `resume` | Aliases of `cka pause` / `cka resume`. |

## Session (save RAM, keep your time)

| Command | Description |
|---|---|
| `cka pause [--keep-vm]` | Freeze the active mission timer, stop Kind containers and (default) the Podman VM. All cluster state stays on disk. |
| `cka resume` | Start VM and nodes, wait for health, resume the timer from the frozen second. |
| `cka exit [--destroy]` | Pause and release resources. With `--destroy`, delete the cluster too (**destructive**; SQLite progress is kept). |
| `cka env` | Print exam-style shell helpers. Use `eval "$(cka env)"`. |
| `cka ssh [node]` | Root shell on `cka-control-plane` (default), `cka-worker` or `cka-worker2`. Mirrors `ssh <node>` in the exam. |

## Missions

| Command | Description |
|---|---|
| `cka list [--chapter N]` | Campaign overview with completion, best score and XP. |
| `cka start <mission-id>` | Restore a clean baseline, seed the mission, start the timer. |
| `cka status` | Active mission, elapsed time, XP, rank, streak. |
| `cka check [--mission-id ID]` | Grade the live cluster against the objectives. Records the attempt (XP, par bonus, failed-check counter). |
| `cka mentor [--mission-id ID] [--force]` | Live-cluster coaching. Free, never records an attempt. Locked in Exam Mode unless `--force`. See [mentor.md](mentor.md). |
| `cka hint [1\|2\|3] [--mission-id ID] [--force]` | Unlock a hint tier. Tier 1 free, tier 2 costs 10% XP, tier 3 costs 25%. Locked in Exam Mode unless `--force`. |
| `cka solution [--mission-id ID] [--reveal]` | Show the write-up (after completion). In Exam Mode before passing, `--reveal` is required and counts as a tier-3 hint. |
| `cka reset [--mission-id ID]` | Restore the baseline and re-seed the mission. Restarts the timer and the failed-check counter; unlocked hints stay unlocked. |
| `cka readiness [--share]` | Exam-weighted readiness score, per-domain mastery, weakest domain, next mission. `--share` prints only the Markdown badge. |
| `cka cheat [topic]` | Searchable exam cheat sheet. |

## Dashboard

| Command | Description |
|---|---|
| `cka ui [--port 3847] [--pause-on-exit]` | Serve the dashboard from `web/dist` plus the REST API on `127.0.0.1`. `--pause-on-exit` hibernates the cluster when you press Ctrl+C. |

The server binds to **localhost only**.

## Contributors

| Command | Description |
|---|---|
| `cka selftest [id] [--chapter N]` | For each mission: start it, assert it does **not** already pass, run `solution_script`, poll until it passes (up to `selftest_timeout`), then restore the baseline. Uses a temporary database, so your progress is untouched. Takes a while and mutates the lab cluster. |

## Scoring

```text
penalty   = 25% if the tier-3 hint was ever unlocked, else 10% if tier 2, else 0
earned XP = base_xp × (1 − penalty)  +  par bonus
par bonus = 20% of base_xp, only if you passed within the par time
```

Hints, once unlocked, stay unlocked for that mission. A mission's XP is the **best** result over all attempts, so re-running a mission to beat your time never double-counts. The streak counts consecutive days with at least one passed mission.

Ranks: Padawan Pod (0) → Replica Ranger (500) → Scheduler Tactician (1,200) → RBAC Guardian (2,200) → Cluster Architect (3,500) → **CKA Commander** (5,000).

## REST API

The dashboard uses these endpoints (`http://localhost:3847`):

| Method | Path | Notes |
|---|---|---|
| GET | `/api/overview` | profile (incl. `paused`, `elapsed_seconds`) + chapters |
| GET | `/api/missions/{id}` | mission, progress, unlocked hints |
| POST | `/api/missions/{id}/start` \| `/reset` | seed from baseline |
| POST | `/api/missions/{id}/check` | 400 if paused |
| POST | `/api/missions/{id}/hint/{tier}?force=` | 403 in Exam Mode without `force` |
| POST | `/api/missions/{id}/mentor?force=` | 400 if paused |
| POST | `/api/cluster/pause` \| `/resume` | hibernate / wake |
| POST | `/api/system/exit` | hibernate and stop the server |
| GET | `/api/readiness` | readiness score, domains, next mission, badge URL and Markdown |
| GET | `/api/cluster/topology` | nodes and pods |
| GET | `/api/cheatsheet` | field manual |
