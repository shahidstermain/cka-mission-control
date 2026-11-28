# CKA Learning Path — Learn, Practice, Exam

K8s Mission Control turns Kubernetes mastery into a three-part loop that repeats in every chapter:

1. **LEARN**: read the chapter primer in `docs/learn/` (or run `cka learn <chapter>` in your terminal) to build the mental model from zero — why the objects exist, how the control loop reconciles state, diagrams, and the few commands that matter. Then take the graded chapter quiz (`cka quiz <chapter>`, 80% to pass, recorded).
2. **PRACTICE**: run the chapter's guided hands-on missions in order (`cka start <id>`), use `cka mentor` if you get stuck, and verify against the live 3-node cluster (`cka check`). After each one, answer its two-question micro-check (`cka microcheck`).
3. **EXAM**: pass the chapter's timed **Checkpoint Exam** (`exam_mode: true`, 66% to pass, hints locked, hard clock) to clear the chapter and unlock the next one, then finish with Chapter 10 Lightning Labs and Chapter 11 Full Mock Exams.

From Chapter 2 on, each chapter opens with a three-question spaced review of earlier chapters (`cka review <chapter>`). The exact rules, test-out and what happens to existing progress are in [Sections and gating](sections-and-gating.md).

![A chapter opens with a spaced review, then its labs in order with a micro-check after each, the chapter quiz at 80%, and the checkpoint at 66% without hints. cka testout jumps to the checkpoint.](images/section-gate-flow.svg)

## The Three-Part Loop & Course Roadmap

```mermaid
flowchart LR
    subgraph Loop["Every Chapter (1 to 9)"]
      direction TB
      L["1. LEARN<br/>Primer (docs/learn/) +<br/>Quiz (cka quiz N)"] --> P["2. PRACTICE<br/>Guided Missions<br/>(Mentor + Hints enabled)"]
      P --> E["3. EXAM<br/>Timed Chapter Checkpoint<br/>(Hints locked, hard clock)"]
    end

    C1["Ch 1–3: Core, Scheduling,<br/>Logging & Monitoring"] --> C2["Ch 4–6: Lifecycle,<br/>Maintenance & Security"]
    C2 --> C3["Ch 7–9: Storage,<br/>Networking & Troubleshooting"]
    C3 --> C10["Ch 10: Lightning Labs<br/>(2 x 15 min Exam Drills)"]
    C10 --> C11["Ch 11: CKA Mock Exams<br/>(2 x 120 min, 66% to pass)"]
    C11 --> R["cka readiness<br/>Target: 85%+ and Unassisted Mock"]
```

## Chapter-by-Chapter Journey & Time Estimates

| Ch | Topic | Primer & Quiz (`~time`) | Practice Labs | Checkpoint / Exam | Est. Total |
|:--:|---|---|---|---|:--:|
| 1 | [Core Concepts](learn/01-core-concepts.md) | Primer + `cka quiz 1` (~20m) | 4 labs (`01-imperative-launchpad` … `01-jsonpath-reports`) | `01-checkpoint-core` (10m) | ~1h |
| 2 | [Scheduling](learn/02-scheduling.md) | Primer + `cka quiz 2` (~25m) | 6 labs (`02-manual-node-selector` … `02-custom-scheduler`) | `02-checkpoint-scheduling` (12m) | ~1.5h |
| 3 | [Logging & Monitoring](learn/03-logging-monitoring.md) | Primer + `cka quiz 3` (~15m) | 3 labs (`03-metrics-hog-hunt` … `03-hpa-autoscaling`) | `03-checkpoint-monitoring` (10m) | ~45m |
| 4 | [App Lifecycle](learn/04-app-lifecycle.md) | Primer + `cka quiz 4` (~25m) | 4 labs (`04-rolling-rollback` … `04-helm-kustomize`) | `04-checkpoint-lifecycle` (12m) | ~1.25h |
| 5 | [Cluster Maintenance](learn/05-cluster-maintenance.md) | Primer + `cka quiz 5` (~30m) | 5 labs (`05-node-drain-maintenance` … `05-etcd-live-cutover`) | `05-checkpoint-maintenance` (12m) | ~1.5h |
| 6 | [Security](learn/06-security.md) | Primer + `cka quiz 6` (~35m) | 7 labs (`06-kubeconfig-contexts` → `06-tls-csr` → `06-rbac-lockdown` → … `06-network-policy`) | `06-checkpoint-security` (12m) | ~2h |
| 7 | [Storage](learn/07-storage.md) | Primer + `cka quiz 7` (~15m) | 2 labs (`07-static-pv-pvc`, `07-dynamic-storageclass`) | `07-checkpoint-storage` (10m) | ~45m |
| 8 | [Networking](learn/08-networking.md) | Primer + `cka quiz 8` (~35m) | 6 labs (`08-service-coredns` … `08-operator-reconcile`) | `08-checkpoint-networking` (12m) | ~2h |
| 9 | [Troubleshooting](learn/09-troubleshooting.md) | Primer + `cka quiz 9` (~25m) | 8 labs (`09-broken-app-trio` … `09-kubelet-config-kube-proxy`) | `09-checkpoint-troubleshooting` (14m) | ~2.25h |
| 10 | [Lightning Labs](learn/10-lightning-labs.md) | Strategy + `cka quiz 10` (~10m) | — | `10-lightning-lab-1`, `10-lightning-lab-2` (15m each) | ~45m |
| 11 | [Mock Exams](learn/11-mock-exams.md) | Strategy + `cka quiz 11` (~10m) | — | `11-cka-mock-exam`, `11-cka-mock-exam-b` (120m each) | ~4.25h |

## How a Learner Moves Through a Chapter

```bash
# 1. LEARN: read the concept primer & test your mental model
cka learn 1
cka review 2        # from Chapter 2 on: spaced review of earlier chapters

# 2. PRACTICE: arm exam shell shortcuts and run the guided labs, in order
eval "$(cka env)"
cka start 01-imperative-launchpad
cka mentor          # optional live coaching if stuck
cka check           # grades the live cluster
cka microcheck      # two questions; opens the next lab
cka quiz 1          # 80% to pass, recorded
cka sections        # what is left before the checkpoint

# 3. EXAM: prove mastery without hints under a real clock
cka start 01-checkpoint-core
cka check

# Track exam readiness across all 5 weighted CKA domains at any time
cka readiness
```

- **In Practice Labs** (`exam_mode: false`): Tier-1 hints and `cka mentor` help you connect concepts to live cluster symptoms.
- **In Checkpoint Exams, Lightning Labs & Mock Exams** (`exam_mode: true`): Hints, solutions, and the Mentor are locked, and passing after the timer expires fails the attempt — training real CKA speed and self-verification.
- **Pause anytime**: `cka pause` freezes the timer and hibernates Kind + the Podman VM (0 GB RAM used); `cka resume` picks up to the exact second.

Curriculum topic order follows the open-source KodeKloud CKA course ([CREDITS](../CREDITS.md)); all primers, quizzes, missions, and checkpoint exams in this repository are original.
