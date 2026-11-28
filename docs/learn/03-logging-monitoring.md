# Chapter 3: Logging & Monitoring — Observing Live Workloads

## Why observability comes before fixing

When an app slows down or crashes in Kubernetes, guessing wastes exam minutes. You need fast answers to two questions:

1. **What is the container saying?** (logs and events)
2. **How much CPU and memory is it actually using?** (live metrics)

Kubernetes separates **logs** (stdout/stderr streams captured by the container runtime on each node) from **metrics** (point-in-time CPU and RAM snapshots aggregated in memory by **Metrics Server**).

## The monitoring & autoscaling loop

```mermaid
flowchart LR
    C[Containers / cAdvisor] -->|stats| K[kubelet]
    K -->|scrape every ~15s| MS[Metrics Server]
    MS -->|metrics.k8s.io API| TOP[kubectl top nodes / pods]
    MS -->|CPU / memory %| HPA[HorizontalPodAutoscaler]
    HPA -->|adjust spec.replicas| DEP[Deployment]
```

Notice two crucial details:

- **Metrics Server** is lightweight and in-memory only (not a long-term time-series database). Brand-new Pods take ~15 seconds before showing up in `kubectl top`.
- **`HorizontalPodAutoscaler` (`autoscaling/v2`)** compares live CPU usage against each container's **`resources.requests.cpu`**. Without `requests.cpu` set on the target Deployment, CPU percentage calculation reads `<unknown>` and autoscaling never triggers.

## Multi-container logs & crash forensics

Pods often hold more than one container (an application container plus a helper sidecar).

- If a Pod has multiple containers, `kubectl logs <pod>` asks you to choose one with **`-c <container>`**.
- If a container crashed and restarted (`CrashLoopBackOff`), `kubectl logs <pod>` shows the *new* empty attempt; add **`--previous` (`-p`)** to read the logs from the container right before it died.

## Commands that matter

```bash
# Find the top CPU or memory consumer quickly
kubectl -n lab-03-metrics top pods --sort-by=cpu
kubectl top nodes

# Multi-container and crashed-container logs
kubectl -n lab-03-logs logs telemetry-shipper -c app
kubectl -n lab-03-logs logs telemetry-shipper -c app --previous

# Create an autoscaling/v2 HPA imperatively
kubectl -n lab-03-hpa autoscale deployment pulse-api --cpu-percent=50 --min=2 --max=6
```

## You're ready when you can...

- [ ] Sort Pods or Nodes by CPU or memory with `kubectl top`.
- [ ] Read logs from a specific container inside a multi-container Pod (and its previous crash with `--previous`).
- [ ] Explain why CPU-based HPA requires `resources.requests.cpu` on the Deployment containers.
- [ ] Create and inspect an `autoscaling/v2` HorizontalPodAutoscaler.

## Next in Chapter 3

1. **Spaced review**: `cka review 3` (3 questions from Chapters 1-2)
2. **Practice labs, in order, each followed by its micro-check** (`cka microcheck`): `03-metrics-hog-hunt`, `03-log-forensics`, `03-hpa-autoscaling`
3. **Chapter quiz (80%)**: `cka quiz 3`
4. **Chapter checkpoint exam (66%, no hints)**: `cka start 03-checkpoint-monitoring` (or skip ahead with `cka testout 3`)
