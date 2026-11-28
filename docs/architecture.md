# Architecture

## At a glance

![What runs on your Mac: terminal, dashboard and grader on the host, and a Podman VM hosting a 3-node Kind cluster with Calico, Metrics Server, Gateway API CRDs and CoreDNS](images/cluster-architecture.svg)

## Module map

```mermaid
flowchart TB
    subgraph Host["Your machine"]
        CLI["cka CLI<br/>cka_labs/cli.py"]
        UI["React dashboard<br/>web/src → web/dist"]
        API["FastAPI :3847<br/>cka_labs/server.py"]
        RUN["LabRunner<br/>cka_labs/runner.py"]
        VER["Verifier + CHECK_REGISTRY<br/>cka_labs/verifier.py"]
        MEN["Mentor<br/>cka_labs/mentor.py"]
        DB[("SQLite<br/>~/.cka-mission-control/progress.db")]
        YML["missions/*.yaml"]
        K8S["k8s.py<br/>kubectl / podman wrappers"]
        subgraph Podman["Podman VM (rootful)"]
            CP["cka-control-plane"]
            W1["cka-worker"]
            W2["cka-worker2"]
        end
    end
    CLI --> RUN
    UI -- REST --> API --> RUN
    RUN --> YML
    RUN --> DB
    RUN --> VER --> K8S
    RUN --> MEN --> VER
    RUN --> K8S
    K8S -- "--context kind-cka" --> CP
    K8S -- "podman exec" --> CP & W1 & W2
```

## Modules

| Module | Responsibility |
|---|---|
| `models.py` | Pydantic schema for missions, objectives, setup, results, profile. The mission file contract. |
| `loader.py` | Reads and validates `missions/**/*.yaml`; ordering by `(chapter, order)`. |
| `k8s.py` | Thin, safe wrappers over `kubectl`/`podman`. Always pins `--context kind-cka`. Pause/resume/destroy of the cluster and VM. |
| `runner.py` | Orchestration: `restore_baseline` (node cleanups, then a stable `/readyz`, then cluster objects), `start_mission` (gate check first), `verify_mission` (records checkpoint passes), `mentor`. No I/O formatting. |
| `verifier.py` | 16 pure-ish check functions returning `(passed, message)`; `evaluate_objectives` fans them out. |
| `mentor.py` | Stuck detection and report building. Pure functions, no cluster access (the runner supplies results). |
| `db.py` | SQLite state: XP, streak, per-mission progress, active mission, **pause-aware timer**, failed-check counter, per-chapter section progress (quiz, review, checkpoint, cleared) and micro-check results. Schema migrations are additive (`ALTER TABLE ADD COLUMN`, `CREATE TABLE IF NOT EXISTS`). |
| `gating.py` | Section gating: pure `compute_sections` decides which chapters and missions are open and why; `Gate` wraps it for the runner, CLI and API (start checks, test-out, graded quiz/review/micro-check attempts). `CKA_GATING=off` disables enforcement. |
| `quizzes.py`, `quiz_bank.py`, `microchecks.py` | Seeded quiz draws and grading; the chapter quiz pools; the two-question micro-check per practice mission. |
| `server.py` | FastAPI routes + static serving of `web/dist`. Localhost only. |
| `cli.py` | Typer commands and Rich rendering. |
| `cheatsheet.py` | Field Manual content shared by CLI and API. |

Dependency direction: `cli`/`server` → `runner` → (`gating`, `verifier`, `mentor`, `db`, `k8s`, `loader`) → `models`. Nothing below `runner` imports a presentation layer.

## The baseline-restore contract

The single most important invariant: **every mission starts from the same clean cluster**, whatever ran before.

`start_mission` always calls `restore_baseline()` first, which, in order:

1. Runs **every** mission's `cleanup_command` on its node (so a half-finished kubelet fault can't block the rest). Hence cleanups must be idempotent.
2. Restarts kubelets that are down; reinstalls `etcdctl`/`etcdutl` on the control plane.
3. Uncordons nodes; removes non-system taints and labels.
4. Scales CoreDNS back to 2.
5. Deletes workspace artifacts declared by `cleanup_workspace`.
6. Deletes all lab namespaces (`--wait=true`).
7. Deletes declared cluster-scoped objects and Released/Failed PVs.
8. Waits for nodes, control-plane pods and 2 ready CoreDNS pods.

Then it applies the mission's setup (**node faults → extra commands → manifests**) and only *then* starts the timer, so setup time is never charged to you.

## Timer, pause and exam clock

State columns: `active_started_at`, `paused_at`, `accumulated_seconds`. Pausing folds the running segment into `accumulated_seconds` and clears `active_started_at`; resuming sets a new `active_started_at`. `elapsed = accumulated + (now − active_started_at)` when running, else `accumulated`. Exam-mode missions compare `elapsed` to `par_minutes × 60`; passing after the clock fails the attempt.

The dashboard polls `/api/overview` and ticks locally between polls (frozen while paused), so the timer is correct without per-second requests.

## Verification philosophy

![Two different kubectl commands lead to the same live cluster state, and cka check turns the API server's answers into pass or fail objectives](images/grading-flow.svg)

Verifiers query **state**, never command history. They run `kubectl get … -o json` (or `auth can-i`, `helm status`, `podman exec` for node files) and compare. Messages are written for humans because the Mentor shows them verbatim. `connectivity_check` creates a short-lived pod with the requested labels to test real network policy behavior (Calico enforces).

## Frontend

React 18 + Vite 6 + Tailwind v4 + lucide-react. `App.tsx` owns state and polling (overview 6s, topology 3.5s); components are presentational: `Header`, `CampaignMap`, `MissionPanel` (with `MentorCard`), `TopologyPanel`, `FieldManual`. Types in `types.ts` mirror the API; `api.ts` is the fetch wrapper. Exam-mode overrides (hint/Mentor) require a browser confirm and pass `?force=true`.

## Security notes

- The API server binds to `127.0.0.1` only; there is no auth because there is no remote exposure. Don't change the bind address.
- All `kubectl`/`podman` invocations use argv lists, not shell strings, except mission-authored `solution_script`/`node_actions` which are trusted repository content, so **review mission PRs like code**.
- `clean_workspace` only deletes paths that resolve inside the workspace (symlink/`..` escapes are skipped, with a test).
- Secrets: none are required. The demo token in the `cka-restricted` kubeconfig context is a placeholder for a kubeconfig-switching exercise.
