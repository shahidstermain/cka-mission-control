# Chapter 5: Cluster Maintenance — Draining Nodes, ETCD & Kubeadm

## Why maintenance workflows matter

Clusters are living systems: OS kernels need patching, Kubernetes versions advance, certificates expire, and hardware fails. Cluster maintenance comes down to three habits:

1. **Move workloads safely off a node** before touching it (`cordon` / `drain`).
2. **Back up and restore `etcd`** — because `etcd` holds *every* object in your cluster.
3. **Inspect and upgrade control-plane tooling** with `kubeadm`.

## Node evacuation vs ETCD backup/restore

```mermaid
flowchart LR
    subgraph Drain["Node Maintenance"]
      C[cordon: block new Pods] --> D[drain: evict running Pods]
      D --> R[Deployment recreates Pods on healthy nodes]
      D -.->|reboot / patch| U[uncordon: allow scheduling again]
    end
    subgraph Etcd["ETCD Disaster Recovery"]
      LIVE[("Live etcd :2379")] -->|etcdctl snapshot save| SNAP["/var/backups/etcd/snap.db"]
      SNAP -->|etcdutl snapshot restore| NEWDIR["/var/lib/etcd-restored"]
    end
```

### Important details in modern Kubernetes (1.31+)

- **`cordon` vs `drain`**: `cordon` only marks a node `SchedulingDisabled` (new Pods avoid it, existing Pods stay). `drain` cordons **and** evicts existing Pods. Pass `--ignore-daemonsets` (DaemonSets cannot move to other nodes) and `--delete-emptydir-data` when Pods use ephemeral `emptyDir` volumes.
- **Distroless `etcd` & `etcdutl`**: modern `etcd` containers have no `/bin/sh` shell. On the CKA exam (and here on `cka-control-plane`), you SSH to the node (`cka ssh cka-control-plane`), check `/etc/kubernetes/manifests/etcd.yaml` for the TLS cert paths, take snapshots with **`etcdctl snapshot save`**, and inspect/restore snapshots offline with **`etcdutl`**.
- **`kubeadm`**: manages cluster PKI certificates (`kubeadm certs check-expiration`, `kubeadm certs renew ...`), worker join tokens (`kubeadm token create --print-join-command`), and upgrade readiness (`kubeadm upgrade plan`).

## Commands that matter

```bash
# Node maintenance
kubectl drain cka-worker --ignore-daemonsets --delete-emptydir-data
kubectl uncordon cka-worker

# ETCD live snapshot + offline verify/restore (run on cka-control-plane)
ETCDCTL_API=3 etcdctl snapshot save /var/backups/etcd/cka-snapshot.db \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/etcd/server.crt \
  --key=/etc/kubernetes/pki/etcd/server.key

etcdutl snapshot status /var/backups/etcd/cka-snapshot.db --write-out=table
etcdutl snapshot restore /var/backups/etcd/cka-snapshot.db --data-dir=/var/lib/etcd-restored

# Kubeadm operations (on cka-control-plane)
kubeadm certs check-expiration
kubeadm token create --print-join-command
```

## You're ready when you can...

- [ ] Safely drain a worker node so Deployments reschedule elsewhere, then uncordon it afterward.
- [ ] Locate etcd TLS flags inside `/etc/kubernetes/manifests/etcd.yaml`.
- [ ] Save a snapshot with `etcdctl`, verify it with `etcdutl snapshot status`, and restore it to a new data dir with `etcdutl snapshot restore`.
- [ ] Check certificate expiration and generate a worker join command with `kubeadm`.

## Next in Chapter 5

1. **Check understanding**: `cka quiz 5`
2. **Practice labs**: `05-node-drain-maintenance`, `05-etcd-backup`, `05-etcd-restore`, `05-kubeadm-ops`
3. **Chapter checkpoint exam**: `cka start 05-checkpoint-maintenance`
