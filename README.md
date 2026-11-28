<div align="center">

# ⎈ K8s Mission Control

### Learn Kubernetes by fixing a real cluster, not by watching videos.

**58 hands-on missions · a live 3-node cluster on your laptop · auto-graded against the real API server · a Mentor that reads *your* cluster and coaches you when you're stuck**

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Missions](https://img.shields.io/badge/missions-58-8A2BE2)
![Kubernetes](https://img.shields.io/badge/kubernetes-v1.3x-326CE5?logo=kubernetes&logoColor=white)
![CKA](https://img.shields.io/badge/exam-CKA-0A66C2)
![Runs on](https://img.shields.io/badge/runs%20on-Kind%20%2B%20Podman-FFD43B)

[Quick start](#-quick-start) ·
[Curriculum](#-curriculum) ·
[The Mentor](#-the-mentor) ·
[Readiness](#-how-ready-are-you) ·
[Exam Mode](#-exam-mode) ·
[Docs](docs/) ·
[Contributing](CONTRIBUTING.md)

New to Kubernetes? Follow the **[Learn → Practice → Exam learning path](docs/learning-path.md)** (chapter primers, graded quizzes and micro-checks, guided labs, and timed checkpoints; each chapter unlocks the next, see [sections and gating](docs/sections-and-gating.md)).

</div>

---

<p align="center">
  <img src="docs/images/dashboard-mission.png" alt="K8s Mission Control dashboard: campaign map, an active mission with live timer, the Mentor card and live cluster topology" width="900">
</p>

## Why this exists

Reading about taints doesn't prepare you for a `NoSchedule` taint on the only node that has your disk. The CKA is a **performance exam**: you get a terminal, a clock, and a broken cluster.

K8s Mission Control gives you exactly that, locally and for free:

- 🛰️ A **story-driven mission** drops you into a cluster that is misconfigured, half-built, or on fire.
- ⌨️ You fix it with plain `kubectl`, in your own terminal, exactly as in the exam.
- ✅ `cka check` **grades the live cluster** (pods running, endpoints populated, RBAC actually allows what it should, etcd snapshot really exists), not your answers to a quiz.
- 🧭 Stuck? **The Mentor** inspects *your* cluster, tells you which objective is failing and what the API server says about it, then asks the right Socratic question. No spoilers unless you ask.
- ⏱️ The timer, par bonus and exam mode train the one skill tutorials can't: **speed under pressure**.

<p align="center">
  <img src="docs/images/mission-loop.svg" alt="The mission loop: 1 cka start seeds a real fault, 2 you fix it with kubectl, 3 cka check grades the live cluster, 4 all objectives green earns XP. If checks fail you can ask the Mentor and try again." width="900">
</p>

> **Credit where it's due.** The curriculum's *topic order* follows the excellent open-source
> [KodeKloud Certified Kubernetes Administrator course](https://github.com/kodekloudhub/certified-kubernetes-administrator-course).
> That repository is the foundation this project was built on. See [CREDITS.md](CREDITS.md).

## ✨ Features

| | |
|---|---|
| **58 missions, 11 chapters** | 45 practice labs from `kubectl run` to a live etcd cutover, 9 chapter checkpoints, two 15-min lightning labs and two full 120-min mock exams. 237 auto-graded objectives, ~14,600 XP. |
| **Real cluster, real faults** | 3-node Kind cluster on Podman with Calico (NetworkPolicies truly enforce), Metrics Server, Gateway API CRDs, etcd tooling. Missions break kubelets, static pods and DNS for real. |
| **Verifies outcomes, not commands** | 16 check types (`pod_running`, `rbac_can_i`, `service_endpoints`, `connectivity_check`, `helm_release`, `hpa_state`, …) query the cluster. Any valid solution passes. |
| **🧭 The Mentor** | Live-cluster-aware coaching with stuck detection (time vs par + failed checks). [Details](#-the-mentor). |
| **3-tier hints with a real cost** | Nudge (free) → Pattern (-10% XP) → Full solution (-25% XP). Finishing under par earns +20%. |
| **📈 CKA readiness score** | One exam-weighted number for "could I pass today?", your weakest domain, the next mission to play, and a badge to share. [Details](#-how-ready-are-you). |
| **Exam Mode** | Hints and solutions locked, hard clock, work after time-up doesn't count. |
| **Chapters that unlock in order** | Graded quizzes (80%), two-question micro-checks after every lab, spaced review of earlier chapters, and a 66% checkpoint without hints clear each chapter. Confident already? `cka testout`. [Details](docs/sections-and-gating.md). |
| **Dashboard + CLI** | Gamified React dashboard (campaign map, live cluster topology, field manual) *and* a full `cka` CLI. |
| **Pause without losing anything** | `cka pause` freezes the timer **and hibernates Kind + the Podman VM** (reclaims ~6 GB RAM). `cka resume` continues to the second. |
| **Self-testing missions** | Every mission ships a reference solution; `cka selftest` proves it's solvable and gradable on a live cluster. |
| **Honest by design** | Missions that can only be graded on the spec (e.g. no ingress controller installed) say so in a `grading_note`. |

## 🚀 Start here (one command, Mac)

Paste this into Terminal. It installs Homebrew and the lab tools if you don't have them, downloads the course, creates the cluster, and opens the dashboard. The only thing macOS may ask for is your password, once, on the first run.

<p align="center">
  <img src="docs/images/install-flow.svg" alt="One command install: tools, download, build, cluster, then your browser opens the dashboard at 127.0.0.1:3847. Next time, double-click the Desktop icon." width="900">
</p>

```bash
curl -fsSL https://raw.githubusercontent.com/shahidstermain/cka-mission-control/main/scripts/install-mac.sh | bash
```

When it finishes, your browser opens **http://127.0.0.1:3847**. A **Start K8s Mission Control** icon is on your Desktop: double-click that next time. It wakes the cluster and opens the dashboard. Nothing else to configure.

First run takes several minutes (it downloads Kubernetes images). Later runs take about a minute while the virtual machine wakes up. Click **Pause & Exit** in the dashboard when you stop; that freezes the exam timer and gives back about 6 GB of RAM.

Need about 8 GB of RAM and 15 GB of free disk. Apple silicon and Intel Macs both work.

<p align="center">
  <img src="docs/images/pause-resume.svg" alt="Running uses about 6 GB of RAM with the timer ticking. cka pause freezes the timer and hibernates the cluster to 0 GB. cka resume continues to the second." width="900">
</p>

Then, in a new Terminal tab:

```bash
eval "$(cka env)"                       # alias k, $do, $now, $CKA_WS, nssh
cka start 01-imperative-launchpad       # your first mission
cka check                               # grade the live cluster
cka mentor                              # stuck? get coached
```

Already cloned the repo? Double-click `Start K8s Mission Control.command`, or run `./scripts/install-mac.sh`. Pass `--update` to pull the latest missions and rebuild.

Manual install, Linux, and a full walkthrough: **[docs/getting-started.md](docs/getting-started.md)** · Problems? **[docs/troubleshooting.md](docs/troubleshooting.md)**

## 🧭 The Mentor

Static hints give every learner the same text. The Mentor looks at **your** cluster:

Real output of `cka mentor` after four failed checks on `09-broken-app-trio`:

```text
╭──────────────────────── Mentor — 09-broken-app-trio ─────────────────────────╮
│ Stuck-o-meter: ██░ Stuck (4 failed checks)                                   │
│                                                                              │
│ Progress: 0/3 objectives passing                                             │
│ Focus: Pod 'crasher' is Running and Ready                                    │
│ Your cluster says: Expected >= 1 Running/Ready pod(s), found 0               │
│ Ask yourself: Run `kubectl describe pod` and read the Events at the bottom:  │
│ what is the first warning?                                                   │
│                                                                              │
│ Debug ladder:                                                                │
│   1. Observe: what does the cluster say right now? (get / describe / logs /  │
│ events)                                                                      │
│   2. Hypothesize: which single field or object explains the symptom?         │
│   3. Change ONE thing, then re-observe before touching anything else.        │
│                                                                              │
│ Free Tier 1 nudge (you've earned it): Pod `command` is immutable — export    │
│ `crasher` YAML (`kubectl get pod crasher -o yaml > c.yaml`), fix it, and     │
│ `kubectl replace --force -f c.yaml`.                                         │
│                                                                              │
│ Next hint: `cka hint 1` (free)                                               │
╰──────────────────────────────────────────────────────────────────────────────╯
```

<p align="center">
  <img src="docs/images/mentor-levels.svg" alt="Four stuck levels, worse of time versus par and failed checks wins: Cruising under 75% of par, Slowing down at 75% or 2 failed checks, Stuck at 125% or 4 failed checks which unlocks the free Tier 1 nudge, Really stuck at 200% or 6 failed checks." width="900">
</p>

- **Runs the real verifier** on your cluster (never records an attempt, never costs XP).
- **Picks the first failing objective** and shows the API server's own message for it.
- **Asks a Socratic question** matched to the failing check type (RBAC → "what does `auth can-i` say?").
- **Detects when you're stuck** from time vs par and failed `cka check` runs, and only then surfaces the free Tier-1 nudge.
- **Never leaks Tier-2/3 content.** Those stay opt-in and cost XP.
- In **Exam Mode** the Mentor goes silent (pacing only), like the real exam.

More: [docs/mentor.md](docs/mentor.md)

### Hints cost XP, and readiness

<p align="center">
  <img src="docs/images/hint-costs.svg" alt="Example for a 200 XP mission: no hints within par earns 240 XP at 100% readiness credit; Tier 2 within par earns 220 XP at 70%; Tier 3 over par earns 150 XP at 40%." width="900">
</p>

## 🎓 Curriculum

Mapped to the five CKA domains and their exam weights.

<p align="center">
  <img src="docs/images/curriculum-roadmap.svg" alt="Roadmap of 11 chapters: chapters 1 to 8 teach the pieces, chapter 9 is Troubleshooting, each ends with a checkpoint, and chapters 10 and 11 are Exam Mode lightning labs and mock exams." width="900">
</p>

<p align="center">
  <img src="docs/images/exam-weights.svg" alt="Exam weights: Troubleshooting 30% with 12 missions, Cluster architecture 25% with 19, Services and networking 20% with 6, Workloads and scheduling 15% with 14, Storage 10% with 3 (checkpoints included)." width="900">
</p>

Each of chapters 1-9 also ends with a short exam-mode **checkpoint** (66% to pass, no hints).

| # | Chapter | Labs | Highlights |
|---|---------|:--:|---|
| 1 | Core Concepts | 4 | Imperative speed, namespaces & labels, control-plane recon, JSONPath reports |
| 2 | Scheduling | 6 | nodeName/nodeSelector, taints & affinity, DaemonSets, static pods, quotas & priority, **custom scheduler** |
| 3 | Logging & Monitoring | 3 | Metrics Server hog hunt, multi-container log forensics, HPA v2 |
| 4 | App Lifecycle | 4 | Rolling update + rollback, ConfigMaps/Secrets, native sidecars, Helm & Kustomize |
| 5 | Cluster Maintenance | 5 | Drain/cordon, **etcd backup**, **etcd restore**, kubeadm certs/tokens/upgrade plan, **live etcd cutover** |
| 6 | Security | 7 | Kubeconfig contexts, CSR flow, RBAC lockdown, ClusterRoles & ServiceAccount tokens, registry pull secrets & cert audit, SecurityContexts, **zero-trust NetworkPolicies** |
| 7 | Storage | 2 | Static PV/PVC, dynamic StorageClass |
| 8 | Networking | 6 | CoreDNS outage, Ingress, **Gateway API**, CRDs/CNI/CRI, NodePort + selectorless Service + egress policy, **operator (CRD + controller)** |
| 9 | Troubleshooting | 8 | Broken app trio, **control-plane outage**, worker quarantine, network blackhole, **dead kubelet**, Pending storage + crash forensics, **API server + controller-manager down**, broken kubelet config + kube-proxy |
| 10 | Lightning Labs | 2 | 15-minute mixed speed drills (Exam Mode) |
| 11 | Mock Exams | 2 | **Two full 120-minute, 66%-to-pass exams** (Exam Mode) |

Full table with par times and XP: [docs/curriculum.md](docs/curriculum.md)

## 📈 How ready are you?

"I finished 40 of 58 missions" doesn't tell you whether you'd pass. If the 18 you skipped are Troubleshooting, you've skipped the domain worth 30% of the exam. `cka readiness` gives you one honest number instead:

<p align="center">
  <img src="docs/images/readiness-score.svg" alt="Readiness is 80% exam-weighted domain mastery plus 20% best mock exam, shown on a scale from Building foundations below 40, to Getting there, Almost there at 70, and Exam ready at 85." width="900">
</p>

```text
╭───────────────────────────────── Readiness ──────────────────────────────────╮
│ CKA readiness: 0% · Building foundations                                     │
│ Best mock exam: 0%                                                           │
│ Next up: cka start 03-metrics-hog-hunt (CPU Hog Hunt with Metrics Server)    │
│ Take a Chapter 11 mock exam: it is 20% of your readiness score.              │
│ Most exam points still available in: Troubleshooting.                        │
╰──────────────────────────────────────────────────────────────────────────────╯
```

- **Weighted like the real exam.** Each domain's mastery counts by its CKA weight (Troubleshooting 30, Cluster Architecture 25, Networking 20, Workloads 15, Storage 10), blended with your best mock-exam score.
- **Hints cost readiness.** A mission solved with the tier-2 hint is worth 70%, with tier 3 40%. The exam has no hints.
- **"Exam ready" has to be earned.** It needs 85%+ *and* a mock exam passed without hints.
- **It tells you what to do next**: the mission in the domain with the most exam points still on the table.
- **Quizzes are shown next to it, not inside it.** Checkpoints are exam-mode missions, so they count toward their domain's mastery like any other mission; quiz scores never change the readiness number.

Share your progress. `cka readiness --share` (or **Copy my readiness badge** in the dashboard) gives you a badge for your GitHub profile, LinkedIn or blog:

[![CKA readiness 76%](https://img.shields.io/badge/CKA%20readiness-76%25-green?logo=kubernetes&logoColor=white)](https://github.com/shahidstermain/cka-mission-control)

## ⏱️ Exam Mode

Chapters 10 and 11, and every chapter checkpoint, run like the real thing:

- Hints and the solution are **locked** (override with `--force`, which forfeits the unassisted run).
- The clock is **hard**: if you pass the checks after time is up, the attempt still fails.
- Mock exams and checkpoints are scored per objective with a **66%** pass mark.

## 🗺️ How it works

**What runs on your Mac.** A Podman VM hosts a real 3-node Kind cluster. Your terminal and the dashboard both talk to it, and the grader reads its live state.

<p align="center">
  <img src="docs/images/cluster-architecture.svg" alt="Your Mac runs a terminal, the dashboard on port 3847 and the grader. A Podman VM with 4 CPUs and 6 GB RAM hosts a Kind cluster with a control-plane node and two workers, plus Calico, Metrics Server, Gateway API CRDs and CoreDNS." width="900">
</p>

**How grading works.** Two students can fix the same problem with different commands. The grader looks at the result, so both pass.

<p align="center">
  <img src="docs/images/grading-flow.svg" alt="An imperative kubectl run and a declarative kubectl apply both produce the same live cluster state. cka check asks the API server pass or fail questions and turns them into a score." width="900">
</p>

**Under the hood.**

```mermaid
flowchart LR
    You([You + kubectl]) -->|fix| K[(kind-cka<br/>3 nodes on Podman)]
    CLI[cka CLI<br/>Typer + Rich] --> R[LabRunner]
    UI[React dashboard] -->|REST| API[FastAPI :3847] --> R
    R -->|seed / reset faults| K
    R --> V[Verifier<br/>16 check types]
    V -->|query live state| K
    R --> M[Mentor]
    V --> M
    R <--> DB[(SQLite<br/>XP, streak, timer)]
    Y[missions/*.yaml<br/>declarative] --> R
```

Missions are **declarative YAML**: setup, graded objectives, hints, a reference solution. Adding one needs zero Python. See [docs/writing-missions.md](docs/writing-missions.md) and [docs/architecture.md](docs/architecture.md).

## 🧰 CLI at a glance

```text
cka cluster up|down|pause|resume|status     manage the lab cluster
cka list [--chapter N]                      campaign + your progress (locked, in progress, cleared)
cka sections | quiz N | review N            chapter gates, graded quiz, spaced review
cka microcheck [id]   cka testout N         post-lab micro-check; skip ahead via the checkpoint
cka start <id>   cka reset                  (re)seed a mission from a clean baseline
cka check                                   grade the live cluster
cka mentor                                  live-cluster coaching (free)
cka hint 1|2|3   cka solution               progressive hints / solution
cka readiness [--share]                     exam-weighted readiness score + shareable badge
cka cheat [topic]                           exam-grade command cheat sheet
cka ssh [node]                              shell into a Kind node (kubelet, static pods, etcd)
cka pause | resume | exit [--destroy]       save RAM/CPU; freeze or resume the timer
cka ui [--pause-on-exit]                    web dashboard on :3847
cka selftest [id] [--chapter N]             prove missions are solvable (contributors)
```

Reference: [docs/cli-reference.md](docs/cli-reference.md)

## 🧪 Quality

- `pytest` covers the engine, verifiers, Mentor, DB (timer freeze, migrations), API (exam-mode locks, pause, gating 403s), chapter gating, quizzes and a **mission lint** (unique slots, 3 hint tiers, cluster-scoped cleanup declared, exam stories state every checked name).
- `cka selftest` runs every mission's reference solution against a live cluster and asserts that the mission does **not** pass before the solution and grades as passed after it, then restores the baseline.

## 🤝 Contributing

Missions are the easiest contribution: one YAML file.

<p align="center">
  <img src="docs/images/mission-anatomy.svg" alt="Each part of a mission YAML file maps to what the learner sees: header, story card, graded objectives, three hint tiers, a solution write-up, and a solution script that cka selftest runs." width="900">
</p>

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/writing-missions.md](docs/writing-missions.md). Ideas wanted: more troubleshooting scenarios, `kubeadm upgrade` on a real multi-version cluster, Linux/WSL bootstrap, Ingress controller missions, a local registry for authenticated pulls.

## 🙏 Credits & license

- Curriculum topic order inspired by **[kodekloudhub/certified-kubernetes-administrator-course](https://github.com/kodekloudhub/certified-kubernetes-administrator-course)**. All mission content here is original; no KodeKloud course material is copied. If you want guided video lessons to go with these labs, KodeKloud's CKA course is the natural companion.
- Built on [Kind](https://kind.sigs.k8s.io/), [Podman](https://podman.io/), [Calico](https://www.tigera.io/project-calico/), [Typer](https://typer.tiangolo.com/), [Rich](https://github.com/Textualize/rich), [FastAPI](https://fastapi.tiangolo.com/), [React](https://react.dev/) and [Vite](https://vitejs.dev/). Details in [CREDITS.md](CREDITS.md).
- Licensed under the [MIT License](LICENSE).

*Not affiliated with or endorsed by KodeKloud, the CNCF or The Linux Foundation. "CKA" and "Certified Kubernetes Administrator" are marks of The Linux Foundation.*

<div align="center">

**If this helped you pass (or fail better), a ⭐ helps others find it.**

</div>
