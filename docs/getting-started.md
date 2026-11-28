# Getting started

On a Mac, you do not need to install anything by hand. Paste this into Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/shahidstermain/cka-mission-control/main/scripts/install-mac.sh | bash
```

That command installs Homebrew (if needed), Podman, Kind, kubectl, Helm, Python and Node, clones the lab to `~/cka-mission-control`, builds the dashboard, creates the 3-node cluster, and opens http://127.0.0.1:3847. It also puts **Start K8s Mission Control** on your Desktop. Double-click that icon every time you want to study.

![One command install: tools, download, build, cluster, then the dashboard opens at 127.0.0.1:3847](images/install-flow.svg)

The first run takes several minutes and may ask for your Mac password once. Running it again only wakes the cluster. `./scripts/install-mac.sh --update` pulls new missions and rebuilds. Your progress and any Podman machine you already have are left in place.

The steps below are the same work, done one command at a time. Use them on Linux, or when you want to see each piece.

## 1. Prerequisites

| Tool | Why | Install (macOS) |
|---|---|---|
| Homebrew | package manager | <https://brew.sh> |
| Podman | container runtime for the Kind nodes | `brew install podman` |
| Kind | creates the 3-node cluster | `brew install kind` |
| kubectl | you will use this a lot | `brew install kubectl` |
| Helm | Helm missions | `brew install helm` |
| Python 3.11+ | CLI + API server | `brew install python@3.12` |
| Node 18+ and npm | builds the dashboard | `brew install node` |

Resources: the bootstrap creates a **rootful Podman machine with 4 CPUs, 6 GB RAM and 30 GB disk** if none exists. Give the machine at least that. If you already have a Podman machine, bootstrap reuses it (it must be rootful).

> Platform note: developed and tested on macOS. Linux and WSL2 should work with Podman installed natively, but the bootstrap script assumes `podman machine`; see [troubleshooting](troubleshooting.md#linux--wsl2).

## 2. Install

```bash
git clone https://github.com/shahidstermain/cka-mission-control.git
cd cka-mission-control

python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'

cd web && npm install && npm run build && cd ..
```

`web/dist` is git-ignored, so **you must run `npm run build` once** for `cka ui` to serve the dashboard. The CLI works without it.

Check the install:

```bash
cka --help
pytest -q          # optional: 30+ tests, no cluster needed
```

## 3. Create the lab cluster

```bash
eval "$(cka env)"     # exam-style shell helpers (see below)
cka cluster up        # runs cluster/bootstrap.sh
cka cluster status
```

![What runs on your Mac: terminal, dashboard and grader on the host, and a Podman VM hosting a 3-node Kind cluster](images/cluster-architecture.svg)

`cka cluster up` is idempotent: it initializes/starts the Podman machine, creates the Kind cluster `cka` (context `kind-cka`), installs Calico, Metrics Server and the Gateway API CRDs, and copies `etcdctl`/`etcdutl` onto the control-plane node.

`eval "$(cka env)"` gives you:

| Helper | Meaning |
|---|---|
| `k` | alias for `kubectl` |
| `$do` | `--dry-run=client -o yaml` (e.g. `k run x --image=nginx $do > x.yaml`) |
| `$now` | `--force --grace-period=0` for instant deletes |
| `$CKA_WS` | lab workspace directory (`~/.cka-mission-control/workspace`) for files missions ask you to create |
| `nssh [node]` | shell into a Kind node |

It also selects the `kind-cka` context. Mission Control always passes `--context kind-cka` itself and never touches your other clusters.

## 4. Your first mission

```bash
cka list                          # the campaign and your progress
cka start 01-imperative-launchpad
```

Read the story it prints, then solve it in your own terminal:

```bash
k -n lab-01-imperative run beacon --image=nginx:1.27-alpine --labels=tier=edge
# ...and the rest of the objectives
cka check
```

`cka check` prints each objective as pass/fail with what the cluster actually reports. A mission passes at its `pass_percentage` (100% for normal missions, 66-80% for exam missions). Fix what's red, check again; failed checks cost nothing.

### When you get stuck

1. `cka mentor` is free and spoiler-free: it names the failing objective and asks a guiding question. See [mentor.md](mentor.md).
2. `cka hint 1` nudge (free), `cka hint 2` pattern (-10% XP), `cka hint 3` full solution (-25% XP).
3. `cka solution` shows the write-up after you complete the mission.
4. `cka reset` re-seeds the mission from a clean baseline.

### What opens next

The 58 missions are grouped into 11 chapters that unlock in order. After a mission passes, answer its two-question micro-check (`cka microcheck`) to open the next one. When a chapter's labs are done, pass its quiz (`cka quiz <chapter>`, 80%) and its checkpoint exam (66%, no hints) to unlock the next chapter. `cka sections` shows what is left; [sections-and-gating.md](sections-and-gating.md) has the full rules, including `cka testout` and `CKA_GATING=off`.

## 5. The dashboard

```bash
cka ui                # http://localhost:3847
```

![Campaign overview](images/dashboard-campaign.png)

You get the campaign map, mission panel with timer and objective checklist, the Mentor card, a live cluster topology panel (nodes, control-plane pods, pods in the mission namespace), and a searchable **Field Manual** of exam-grade commands. Header buttons **Pause** and **Exit** save RAM exactly like the CLI.

## 6. Pausing and quitting (save your laptop)

The lab cluster uses about 6 GB RAM while running. When you step away:

| Command | What it does |
|---|---|
| `cka pause` | Freezes the mission timer, stops the Kind containers **and** the Podman VM. `--keep-vm` keeps the VM warm for faster resume. |
| `cka resume` | Starts the VM and nodes, waits until healthy, resumes the timer from the exact second you paused. |
| `cka exit` | Same as pause (timer frozen, Kind + VM stopped). `cka exit --destroy` **deletes** the cluster and stops the VM; your SQLite progress is kept. |
| `cka ui --pause-on-exit` | Hibernate automatically when you Ctrl+C the dashboard. |

Your XP, streak and per-mission progress live in `~/.cka-mission-control/progress.db` (override with `CKA_DB_PATH`).

## 7. Suggested study plan

| Week | Focus |
|---|---|
| 1 | Chapters 1-3: imperative speed, scheduling, metrics/logs |
| 2 | Chapters 4-6: rollouts, Helm, etcd backup and live cutover, PKI, RBAC, NetworkPolicy |
| 3 | Chapters 7-9: storage, networking and operators, **all of troubleshooting (30% of the exam)** |
| 4 | Chapter 10 lightning labs twice, then Chapter 11 mock exams under real conditions |

Tip: on the second run of any mission, set yourself the par time and don't use the Mentor. Speed is half the exam.

## Next

- [CLI reference](cli-reference.md)
- [Curriculum map](curriculum.md)
- [Sections and gating](sections-and-gating.md)
- [Writing your own missions](writing-missions.md)
