# 🚀 K8s Mission Control — CKA Certification Mastery Engine

<p align="center">
  <img src="https://raw.githubusercontent.com/kubernetes/kubernetes/master/logo/logo.png" width="100" alt="Kubernetes Logo" />
</p>

<p align="center">
  <strong>An open-source, local, gamified Kubernetes lab platform modeled 1:1 on the <a href="https://github.com/kodekloudhub/certified-kubernetes-administrator-course">KodeKloud CKA Course</a>.</strong><br/>
  Featuring a 3-Node Kind cluster (Apple Silicon & x86), real Calico CNI NetworkPolicy enforcement, automated verifiers, two full 120-minute CKA mock exams, and instant 0 GB RAM hibernation.
</p>

<p align="center">
  <a href="#quickstart"><img src="https://img.shields.io/badge/Status-Production--Ready-emerald.svg" alt="Status" /></a>
  <a href="#curriculum-breakdown"><img src="https://img.shields.io/badge/Missions-31%20Labs-cyan.svg" alt="Missions" /></a>
  <a href="#cka-mock-exams"><img src="https://img.shields.io/badge/Mock%20Exams-2%20Full%20(120m)-purple.svg" alt="Mock Exams" /></a>
  <a href="#graceful-pause--save-ram"><img src="https://img.shields.io/badge/RAM%20Savings-100%25%20Hibernation-amber.svg" alt="Pause" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License" /></a>
</p>

---

## 🌟 Why K8s Mission Control?

Studying for the **Certified Kubernetes Administrator (CKA)** exam traditionally requires either paying for cloud sandboxes or writing ephemeral YAML manifests by hand with no automated verification.

**K8s Mission Control** solves this by providing:
1. **Real 3-Node Cluster on Your Machine**: Provisions `cka-control-plane`, `cka-worker`, and `cka-worker2` locally via **Kind on Podman** (running Debian Trixie + Kubernetes v1.37 / v1.31+ compatible).
2. **Real NetworkPolicy Enforcement**: Ships with **Calico CNI**, meaning `NetworkPolicy` allow/deny rules are genuinely enforced and verified via live HTTP probe pods.
3. **Story-Driven SRE Campaign**: You play as the Lead SRE at **NebulaOps**, troubleshooting, securing, and scaling production Kubernetes infrastructure.
4. **Automated Grading & Instant Feedback**: Run `cka check` in your terminal or click **Verify Cluster State** in the UI to evaluate your cluster with detailed error feedback.
5. **Exam-Authentic Ergonomics**: Doesn't cheat by switching your default namespace—trains your muscle memory to pass `-n <namespace>` explicitly, just like the real Linux Foundation exam.
6. **Graceful Pause & 0 GB RAM Hibernation**: Done studying for the night? Run `cka pause` (or click **Pause & Save RAM**) to freeze your mission timer and hibernate the cluster and VM—reclaiming **100% of your 6 GB RAM and CPU** instantly!

---

## 🖥️ Mission Control Web Dashboard

Run `cka ui` to launch your local command center at `http://localhost:3847`:

- **Live Cluster Topology**: Auto-syncs every 4s, showing live Nodes, Taints, Labels, Pods (with real container status and restart counts), Services, and PVCs.
- **SRE Profile & Rank Progression**: Earn XP and level up from `Padawan Pod` to `CKA Commander`.
- **3-Tier Progressive Hints**: Tier 1 (Conceptual Nudge · Free), Tier 2 (Command Pattern · -10% XP), Tier 3 (Full Solution Script · -25% XP). In Exam Mode, hints are locked to simulate exam conditions!
- **SRE Field Manual**: Instant searchable cheat sheet of imperative generators, JSONPath queries, `etcdctl`/`etcdutl` commands, and kubeadm operations.

---

## ⚡ Quickstart

### Prerequisites
- macOS (Apple Silicon or Intel) or Linux
- [Homebrew](https://brew.sh/)
- `podman`, `kind`, `kubectl`, `helm`, `python3` (>=3.11), `node` & `npm`

### 1. Installation
```bash
# Clone the repository
git clone https://github.com/shahidstermain/cka-mission-control.git
cd cka-mission-control

# Set up Python virtual environment and install dependencies
uv venv .venv && source .venv/bin/activate
uv pip install -e ".[dev]"
# Or with standard pip:
# python3 -m venv .venv && source .venv/bin/activate && pip install -e ".[dev]"

# (Optional) Build frontend assets if modifying the UI
cd web && npm install && npm run build && cd ..
```

### 2. Exam Shell Setup
Configure the exact aliases and variables used by CKA exam veterans:
```bash
eval "$(cka env)"
# Sets:
# alias k=kubectl
# export do='--dry-run=client -o yaml'
# export now='--force --grace-period=0'
# nssh <node> -> instant interactive shell on any cluster node
```

### 3. Bootstrap the 3-Node Cluster
```bash
cka cluster up
```
This initializes a rootful Podman machine (4 CPU, 6 GB RAM), boots the 3-node Kind cluster, installs Calico CNI, Metrics Server, and Gateway API CRDs, and verifies all nodes are `Ready`.

### 4. Launch Mission Control & Start Learning
```bash
cka ui
# Open http://localhost:3847 in your browser
```

In a separate terminal tab:
```bash
eval "$(cka env)"

# List all chapters and missions
cka list

# Start Chapter 1 Mission 1
cka start 01-imperative-launchpad

# Solve the mission using kubectl...
# When finished, grade your work:
cka check
```

---

## 💤 Graceful Pause: Save 100% RAM & CPU

Running Kubernetes clusters locally can drain battery and consume RAM when you are not actively learning. K8s Mission Control includes full state hibernation:

```bash
# Freeze your mission timer, gracefully flush ETCD, and stop Podman VM:
cka pause

# Ready to resume learning? Wake the cluster in ~15s:
cka resume

# Done for the day?
cka exit
```

---

## 📚 Curriculum Breakdown (31 Missions)

Modeled 1:1 on the [KodeKloud Certified Kubernetes Administrator Course](https://github.com/kodekloudhub/certified-kubernetes-administrator-course):

| Chapter | Title | Missions | Key Topics & CKA Objectives |
|:---|:---|:---:|:---|
| **01** | Core Concepts | 4 | Imperative generators, Namespace isolation, Label surgery, Control plane anatomy, JSONPath & Custom-columns output to file |
| **02** | Scheduling | 6 | Manual scheduling (`nodeName`), `nodeSelector`, Taints & Tolerations, Node Affinity, DaemonSets on all nodes, Static Pods, ResourceQuotas, LimitRanges, PriorityClasses, Multiple Schedulers |
| **03** | Logging & Monitoring | 3 | CPU/Memory hog hunt (`kubectl top`), Multi-container log forensics, HorizontalPodAutoscaler (`autoscaling/v2`) |
| **04** | Application Lifecycle | 4 | Rolling updates & multi-revision rollbacks, ConfigMaps & Secrets via `envFrom`, InitContainers & Native Sidecars (`restartPolicy: Always`), Helm & Kustomize overlays |
| **05** | Cluster Maintenance | 4 | Node drain/cordon/uncordon, ETCD live backup (`etcdctl`), ETCD offline restore (`etcdutl`), Kubeadm cert renewal, join tokens & upgrade plan |
| **06** | Security | 5 | RBAC least-privilege Roles & RoleBindings, Client CSR generation & approval, Pod & Container `securityContext` (`drop: [ALL]`), Custom Kubeconfig context creation, Zero-Trust NetworkPolicies (Calico) |
| **07** | Storage | 2 | Static PersistentVolumes & PVC binding, Dynamic provisioning with CSI StorageClasses (`WaitForFirstConsumer`) |
| **08** | Networking | 4 | CoreDNS outage recovery, Ingress path/host routing, Gateway API (`GatewayClass`, `Gateway`, `HTTPRoute`), CRDs & CRI/CNI extension recon |
| **09** | Troubleshooting | 5 | Application triage (`CrashLoopBackOff`, `ImagePullBackOff`), Control plane static pod outages, Worker node quarantine, NetworkPolicy typos, Worker node Kubelet crashes (`systemctl`/`journalctl`) |
| **10** | Lightning Labs | 2 | Rapid-fire 15-minute speed drills testing multi-domain reflex under time pressure |
| **11** | Full Mock Exams | 2 | **Full 120-minute CKA mock exams** (16 and 17 weighted tasks each, strict 66% pass threshold) |

---

## 🎯 CKA Full Mock Exams (120 Mins Each)

K8s Mission Control includes two full-scale simulated exams matching the Linux Foundation environment:
- **Mock Exam 1 (16 Tasks · 120 Mins)**: RBAC, ClusterRoles, Deployments, Services, Rollbacks, ConfigMaps/Secrets, Manual Scheduling, Taints/Affinity, DaemonSets, Quotas, Storage, NetworkPolicies, Gateway API, and ETCD Backups.
- **Mock Exam 2 (17 Tasks · 120 Mins)**: Kubeconfig switching, JSONPath reporting, Native sidecars, PriorityClasses, LimitRanges, CSI Dynamic Storage, Ingress, NetworkPolicy default-deny, HPA, Worker Node Kubelet failures, Control plane outages, CSR signing, and Kubeadm upgrade planning.

---

## 🛠️ CLI Reference (`cka`)

```text
Usage: cka [OPTIONS] COMMAND [ARGS]...

Commands:
  env         Print CKA exam shell aliases & exports (eval "$(cka env)").
  list        List all CKA campaign chapters, missions, and completion status.
  start       Restore baseline, seed a mission, and display briefing.
  status      Show currently active mission, pause state, and elapsed time.
  pause       Freeze active timer and hibernate cluster & VM to 0 GB RAM.
  resume      Wake Podman VM and 3-node Kind cluster; resume timer.
  exit        Save progress and hibernate resources cleanly.
  ssh         Open root shell on any node (e.g. cka ssh cka-worker).
  hint        Unlock progressive hints (Tier 1 Nudge, Tier 2 Pattern, Tier 3 Solution).
  check       Auto-grade current cluster state against mission objectives.
  solution    Display full architectural solution and explanation.
  reset       Revert cluster baseline and restart active mission.
  cheat       Search the CKA SRE Field Manual cheat sheet.
  selftest    Run automated end-to-end testing of missions against the cluster.
  ui          Start the local Web Dashboard (http://localhost:3847).
  cluster     Manage cluster lifecycle (up, down, status, pause, resume).
```

---

## 🧪 Testing & Verification

Run the full automated test suite:
```bash
.venv/bin/pytest -v
```

Run live selftests of individual missions against your running cluster:
```bash
cka selftest 01-imperative-launchpad
```

---

## 🙏 Credits & Acknowledgments

- **[KodeKloud Certified Kubernetes Administrator Course](https://github.com/kodekloudhub/certified-kubernetes-administrator-course)**: The architectural structure, chapter sequencing, and pedagogical inspiration for this project come directly from Mumshad Mannambeth and the incredible KodeKloud team. If you haven't taken their video lectures, check out [KodeKloud](https://kodekloud.com/).
- **[Kubernetes](https://kubernetes.io/)** & **[The Linux Foundation](https://www.linuxfoundation.org/)**: For creating and maintaining the CKA certification standard.
- **[Kind (Kubernetes in Docker)](https://kind.sigs.k8s.io/)**: For enabling multi-node Kubernetes clusters inside container runtimes.
- **[Project Calico](https://www.tigera.io/project-calico/)**: For providing the CNI driver that makes local NetworkPolicy enforcement possible.

---

## 📄 License

Apache License 2.0. Built with ❤️ for the Kubernetes and cloud native community.
