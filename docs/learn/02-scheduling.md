# Chapter 2: Scheduling — How Pods Land on Nodes

## Why scheduling matters

A Pod sitting in `Pending` state is useless until it is placed onto a healthy machine with enough CPU and memory. In a real cluster, not all nodes are identical: some have GPUs, some have fast NVMe disks, some are control-plane machines reserved for cluster plumbing, and some teams need guardrails so one runaway deployment cannot starve everyone else.

Kubernetes scheduling lets you control **where** Pods run and **how much** capacity they are allowed to claim.

## The scheduler decision loop

When a Pod is created without `spec.nodeName`, `kube-scheduler` runs a two-phase pipeline:

```mermaid
flowchart LR
    P[Unscheduled Pod] --> F[1. Filter nodes<br/>resources, nodeSelector,<br/>affinity, taints]
    F --> S[2. Score survivors<br/>spread & fit]
    S --> B[3. Bind Pod.spec.nodeName]
    B --> K[Target kubelet starts Pod]
```

If **zero** nodes pass the Filter phase, the Pod stays `Pending` and `kubectl describe pod` tells you why. If you set `spec.nodeName` manually in YAML, you skip `kube-scheduler` completely and send the Pod straight to that node's `kubelet`.

## Key placement & governance objects

- **`nodeSelector` / `nodeAffinity`**: *pull* rules on the Pod ("place me only on a node labeled `disk=nvme`"). `nodeAffinity` adds operators (`In`, `NotIn`, `Exists`) and `required...` (hard) vs `preferred...` (soft) modes.
- **Taints & Tolerations**: *push* rules on the Node ("keep Pods away unless they carry a matching pass").
  - `NoSchedule`: blocks new non-tolerating Pods; existing Pods stay.
  - `NoExecute`: blocks new Pods **and** evicts existing non-tolerating Pods.
  - `cka-control-plane` carries `node-role.kubernetes.io/control-plane:NoSchedule` by default.
- **`DaemonSet`**: ensures one Pod runs on **every** eligible node (useful for log collectors and CNI agents). Add a control-plane toleration if it must run on control-plane nodes too.
- **Static Pods**: Pods managed directly by a node's `kubelet` from YAML files in `/etc/kubernetes/manifests/` — no scheduler or API server required to start them. The control plane itself runs as Static Pods!
- **Requests, Limits, `LimitRange`, `ResourceQuota`, `PriorityClass`**:
  - `requests` reserves capacity for scheduling; `limits` caps runtime CPU/memory.
  - `ResourceQuota` caps total objects/resources in a namespace.
  - `LimitRange` injects default requests/limits when Pods omit them.
  - `PriorityClass` lets critical Pods jump ahead in the scheduling queue (and preempt lower-priority Pods if configured).
- **Multiple Schedulers**: you can run a secondary `kube-scheduler` Pod with its own `schedulerName` and route Pods to it via `spec.schedulerName`.

## Commands & snippets that matter

```bash
# Label and taint nodes
kubectl label node cka-worker disk=nvme
kubectl taint nodes cka-worker2 workload=gpu:NoSchedule
kubectl taint nodes cka-worker2 workload=gpu:NoSchedule-   # trailing '-' removes a taint
```

```yaml
# Matching toleration + nodeAffinity on a Pod
spec:
  tolerations:
    - key: "workload"
      operator: "Equal"
      value: "gpu"
      effect: "NoSchedule"
  affinity:
    nodeAffinity:
      requiredDuringSchedulingIgnoredDuringExecution:
        nodeSelectorTerms:
          - matchExpressions:
              - key: gpu
                operator: In
                values: ["true"]
```

## You're ready when you can...

- [ ] Trace why a Pod is `Pending` using `kubectl describe pod`.
- [ ] Distinguish `nodeName` (manual bypass), `nodeSelector`, `nodeAffinity`, and Taints/Tolerations.
- [ ] Explain the difference between `NoSchedule` and `NoExecute` taints.
- [ ] Write a DaemonSet with a control-plane toleration and configure `LimitRange` + `ResourceQuota` together.
- [ ] Place a Static Pod YAML in `/etc/kubernetes/manifests/` on a node.

## Next in Chapter 2

1. **Spaced review**: `cka review 2` (3 questions from Chapter 1)
2. **Practice labs, in order, each followed by its micro-check** (`cka microcheck`): `02-manual-node-selector`, `02-taints-affinity`, `02-resources-daemonset`, `02-static-pods`, `02-quotas-limits-priority`, `02-custom-scheduler`
3. **Chapter quiz (80%)**: `cka quiz 2`
4. **Chapter checkpoint exam (66%, no hints)**: `cka start 02-checkpoint-scheduling` (or skip ahead with `cka testout 2`)
