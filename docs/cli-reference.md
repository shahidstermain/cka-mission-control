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
| `cka list [--chapter N]` | Campaign overview: each chapter's gate (LOCKED / IN PROGRESS / CLEARED) and each mission's status (`PASS`, `TODO`, `LOCK`, `SKIP` = skipped via test-out, `ACTV`). |
| `cka start <mission-id>` | Restore a clean baseline, seed the mission, start the timer. Refuses locked missions and names what is missing (see [sections-and-gating.md](sections-and-gating.md)). |
| `cka status` | Active mission, elapsed time, XP, rank, streak. |
| `cka check [--mission-id ID]` | Grade the live cluster against the objectives. Records the attempt (XP, par bonus, failed-check counter). |
| `cka mentor [--mission-id ID] [--force]` | Live-cluster coaching. Free, never records an attempt. Locked in Exam Mode unless `--force`. See [mentor.md](mentor.md). |
| `cka hint [1\|2\|3] [--mission-id ID] [--force]` | Unlock a hint tier. Tier 1 free, tier 2 costs 10% XP, tier 3 costs 25%. Locked in Exam Mode unless `--force`. |
| `cka solution [--mission-id ID] [--reveal]` | Show the write-up (after completion). In Exam Mode before passing, `--reveal` is required and counts as a tier-3 hint. |
| `cka reset [--mission-id ID]` | Restore the baseline and re-seed the mission. Restarts the timer and the failed-check counter; unlocked hints stay unlocked. |
| `cka readiness [--share]` | Exam-weighted readiness score, per-domain mastery, weakest domain, next mission. `--share` prints only the Markdown badge. |
| `cka cheat [topic]` | Searchable exam cheat sheet. |

## Learn and gates

A chapter ("section") must be cleared before the next one opens. See [sections-and-gating.md](sections-and-gating.md).

| Command | Description |
|---|---|
| `cka learn <chapter>` | Print the chapter's concept primer (`docs/learn/NN-*.md`). |
| `cka sections [chapter]` | Requirement checklist per chapter: spaced review, missions, micro-checks, quiz, checkpoint, and the next command to run. |
| `cka quiz <chapter> [--seed N] [--answers b,c,...] [--show-answers]` | **Graded** chapter quiz: 5 questions drawn from the chapter pool with shuffled options; 80% counts toward clearing the chapter. Every attempt is recorded (attempts and best score). `--seed` reproduces an attempt (the seed is printed in the header) so `--answers` can grade it non-interactively. `--show-answers` is a study mode that prints the whole pool with answers and records nothing. |
| `cka review <chapter> [--seed N] [--answers ...]` | Spaced review: 3 questions from earlier chapters; 2 correct opens the chapter's first mission. |
| `cka microcheck [mission-id] [--seed N] [--answers ...]` | Two-question check on a completed mission (defaults to the active one). Both correct opens the next mission; retries are unlimited and wrong answers name the primer section to re-read. |
| `cka testout <chapter>` | Start the chapter's checkpoint exam cold (Chapters 1-9). Passing it inside par without hints, Mentor or revealed solution clears the missions requirement; skipped missions earn no XP and the chapter quiz is still required. |

Set `CKA_GATING=off` (also `0`, `false`, `no`, `disabled`) to turn gating off for a shell; every mission can then be started. `cka selftest` always runs with gating off.

## Dashboard

| Command | Description |
|---|---|
| `cka ui [--port 3847] [--pause-on-exit]` | Serve the dashboard from `web/dist` plus the REST API on `127.0.0.1`. `--pause-on-exit` hibernates the cluster when you press Ctrl+C. |

The server binds to **localhost only**.

## Contributors

| Command | Description |
|---|---|
| `cka selftest [id] [--chapter N]` | Ignores section gating. For each mission: start it, assert it does **not** already pass (an unreachable API server during that pre-check counts as not passing), run `solution_script`, poll until it passes (up to `selftest_timeout`), then restore the baseline. Uses a temporary database, so your progress is untouched. Takes a while and mutates the lab cluster. |

Contributors: `python scripts/gen_curriculum.py` regenerates `docs/curriculum.md` and each primer's "Next in Chapter N" list from the missions; `--check` exits 1 when they are stale (a test runs it).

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
| GET | `/api/overview` | profile (incl. `paused`, `elapsed_seconds`, `gating`) + chapters with `section` gate state and per-mission `locked`, `lock_reason`, `skipped`, `microcheck_passed` |
| GET | `/api/sections` | every chapter's gate: requirements checklist, quiz best, checkpoint, `can_test_out` |
| POST | `/api/sections/{chapter}/testout` | start the checkpoint cold as a test-out; 403 if the chapter is locked |
| GET | `/api/quiz/{chapter}?seed=` | draw a graded chapter-quiz attempt (no answer keys); 403 if the chapter is locked |
| POST | `/api/quiz/{chapter}/submit` | body `{"seed": N, "answers": ["B", ...]}`; the server re-derives the attempt from the seed, grades and records it |
| GET / POST | `/api/review/{chapter}` / `/submit` | spaced-review attempt, same shape |
| GET / POST | `/api/microcheck/{id}` / `/submit` | micro-check for a completed mission, same shape; 403 before the mission is completed |
| GET | `/api/missions/{id}` | mission, progress, unlocked hints |
| POST | `/api/missions/{id}/start` \| `/reset` | seed from baseline; **403** with what is missing when section gating locks the mission |
| POST | `/api/missions/{id}/check` | 400 if paused |
| POST | `/api/missions/{id}/hint/{tier}?force=` | 403 in Exam Mode without `force` |
| POST | `/api/missions/{id}/mentor?force=` | 400 if paused |
| POST | `/api/cluster/pause` \| `/resume` | hibernate / wake |
| POST | `/api/system/exit` | hibernate and stop the server |
| GET | `/api/readiness` | readiness score, domains, next mission, badge URL and Markdown |
| GET | `/api/cluster/topology` | nodes and pods |
| GET | `/api/cheatsheet` | field manual |
