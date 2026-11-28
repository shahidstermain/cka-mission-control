# Chapter 1: Core Concepts — How Kubernetes Actually Works

## Why Kubernetes exists

Suppose you run a web app in a single container on one server. If the container crashes at 3 a.m., or the server runs out of memory, the app stays down until someone wakes up and restarts it.

Kubernetes solves this by turning a pool of machines (a **cluster**) into a self-healing engine. Instead of logging into servers to start processes by hand, you write down **what should be running** (the *desired state*), and Kubernetes continuously works to keep reality matching it.

## The cluster architecture & control loop

A Kubernetes cluster has two kinds of machines:

- **Control plane** (`cka-control-plane`): the brain.
- **Worker nodes** (`cka-worker`, `cka-worker2`): the machines that run your containers.

```mermaid
flowchart LR
    U[You / kubectl] -->|HTTPS API| API[kube-apiserver]
    API <-->|read / write state| ETCD[(etcd)]
    CTRL[kube-controller-manager] <-->|watch & reconcile| API
    SCHED[kube-scheduler] <-->|assign nodes| API
    API <-->|pod specs & status| K1[kubelet on worker]
    K1 --> P1[Pods / Containers]
```

Every component follows one pattern — the **control loop** (*observe -> diff -> act*):

1. **`kube-apiserver`** is the single front door. Every `kubectl` command and every internal component talks only to it.
2. **`etcd`** is the cluster database. Only the API server reads and writes `etcd`.
3. **`kube-scheduler`** watches for Pods with no assigned machine and picks the best worker node.
4. **`kube-controller-manager`** runs reconciliation loops (for example: "you asked for 3 copies, only 2 exist, create 1 more").
5. **`kubelet`** runs on every node, asks the API server which Pods belong on its node, starts containers via the container runtime (`containerd`), and reports health back.

## The core object model

- **Node**: a single machine (virtual or physical) in the cluster.
- **Namespace**: a logical folder inside one cluster (for example `lab-01-imperative` or `kube-system`) that keeps names and teams isolated. Your `default` namespace stays `default` during the CKA exam, so pass `-n <namespace>` explicitly.
- **Pod**: the smallest deployable unit in Kubernetes. A Pod wraps one or more tightly coupled containers that share a network IP and storage volumes. Bare Pods do **not** self-heal if deleted or if their node dies.
- **Deployment**: a controller that manages identical stateless Pods (via a ReplicaSet). If a Pod dies or a node goes away, the Deployment replaces it automatically.
- **Service**: a stable virtual IP and DNS name in front of a shifting set of Pods selected by **Labels** (`key=value` tags attached to objects).
- **Labels & Selectors**: labels are simple metadata tags (`app=api`, `env=prod`); selectors filter objects matching those tags.

## Commands that matter

```bash
# Imperative creation (fast in the CKA exam)
kubectl -n lab-01-imperative run beacon --image=nginx:1.27-alpine --labels=tier=edge
kubectl -n lab-01-imperative create deployment web --image=nginx:1.27-alpine --replicas=3
kubectl -n lab-01-imperative expose deployment web --name=web-svc --port=80

# Generate starter YAML without creating anything
kubectl -n lab-01-imperative run beacon --image=nginx:1.27-alpine --dry-run=client -o yaml

# Extract exact fields with jsonpath or custom-columns
kubectl get nodes -o custom-columns=NODE:.metadata.name,IP:.status.addresses[0].address --no-headers
kubectl -n lab-01-imperative get pods --sort-by=.metadata.name -o jsonpath='{.items[*].metadata.name}'
```

## You're ready when you can...

- [ ] Name the five core control-plane and node components and trace what happens when you run `kubectl run`.
- [ ] Explain why a Deployment recovers from a crashed Pod while a standalone Pod does not.
- [ ] Create Namespaces, Pods, Deployments, and Services imperatively with `-n <namespace>`.
- [ ] Query and filter live objects using labels (`-l`), `-o custom-columns`, and `-o jsonpath`.

## Next in Chapter 1

1. **Check understanding**: `cka quiz 1`
2. **Practice labs**: `01-imperative-launchpad`, `01-namespace-labels`, `01-control-plane-recon`, `01-jsonpath-reports`
3. **Chapter checkpoint exam**: `cka start 01-checkpoint-core`
