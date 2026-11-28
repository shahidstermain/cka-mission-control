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

### Cutting a live cluster over to a restored snapshot

A restore has two separate steps, and only the second one touches the running cluster:

1. **Rebuild the data**: `etcdutl snapshot restore <file> --data-dir <new-dir>` writes a fresh data directory. Never
   target the live `/var/lib/etcd`; a new directory is your rollback path.
2. **Cut over**: edit `/etc/kubernetes/manifests/etcd.yaml` and change only the `hostPath.path` of the `etcd-data`
   volume to the new directory. The container still mounts it at `/var/lib/etcd`, so `--data-dir` stays the same.
   The kubelet restarts the etcd static Pod; the API server is unavailable for up to a minute and then reconnects.

On a live cluster add `--bump-revision <large number> --mark-compacted` to the restore. Otherwise etcd's revision
jumps backwards and controllers that already saw newer `resourceVersion`s can miss changes until they restart.
Everything written after the snapshot is lost; that is the price of a restore.

## HA control plane & etcd quorum

Our lab has one control-plane node. Production clusters run three (or five) so that losing a machine does not stop
the API:

```mermaid
flowchart LR
    LB[Load balancer :6443] --> A1[apiserver 1]
    LB --> A2[apiserver 2]
    LB --> A3[apiserver 3]
    A1 & A2 & A3 --> E[(etcd members 1-3<br/>Raft quorum)]
```

- **API servers are stateless**: every instance serves requests, behind a load balancer whose address goes into
  every kubeconfig and kubelet config (`kubeadm init --control-plane-endpoint`).
- **kube-scheduler and kube-controller-manager run active/standby**: all instances run, but only the holder of a
  Lease in `kube-system` acts (`kubectl -n kube-system get lease`). If it dies, another instance takes the Lease.
- **etcd uses Raft**: a write commits once a majority (the *quorum*, `floor(n/2) + 1`) of members stores it.

| Members | Quorum | Failures tolerated |
|---|---|---|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Even member counts add risk without adding tolerance (4 members still tolerate only 1 failure). If quorum is lost,
etcd refuses writes and the API server cannot change anything; recovery means restoring a snapshot.

- **Stacked etcd** (kubeadm default) runs one etcd member on each control-plane node: fewer machines, but losing a
  node loses an API server and an etcd member together. **External etcd** runs on separate machines: more to
  operate, but the failure domains are independent.
- Check members and health with `etcdctl member list` and `etcdctl endpoint health --cluster` (with the TLS flags).

## Version skew & upgrade order

Kubernetes components tolerate limited version differences (*skew*), relative to the newest kube-apiserver:

- **kube-apiserver**: in an HA cluster, instances may differ by at most one minor version during an upgrade.
- **kube-controller-manager, kube-scheduler**: never newer than the API server, at most one minor older.
- **kubelet and kube-proxy**: never newer than the API server, up to three minor versions older.
- **kubectl**: within one minor version (older or newer) of the API server.

That gives the upgrade order: **one minor version at a time, control plane first, then nodes**.

1. On the first control-plane node: upgrade the `kubeadm` package, run `kubeadm upgrade plan`, then
   `kubeadm upgrade apply v1.X.Y`. Other control-plane nodes run `kubeadm upgrade node`.
2. Upgrade `kubelet` and `kubectl` on that node and restart the kubelet.
3. For each worker: `kubectl drain`, upgrade `kubeadm`, run `kubeadm upgrade node`, upgrade the kubelet and restart
   it, then `kubectl uncordon`.

Skipping a minor version (for example 1.35 to 1.37) is not supported; go through 1.36.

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
- [ ] Cut a live cluster over to a restored data directory by editing the etcd static Pod manifest.
- [ ] Explain etcd quorum, how many failures 3 or 5 members tolerate, and the supported version skew and upgrade order.

## Next in Chapter 5

1. **Spaced review**: `cka review 5` (3 questions from Chapters 1-4)
2. **Practice labs, in order, each followed by its micro-check** (`cka microcheck`): `05-node-drain-maintenance`, `05-etcd-backup`, `05-etcd-restore`, `05-kubeadm-ops`, `05-etcd-live-cutover`
3. **Chapter quiz (80%)**: `cka quiz 5`
4. **Chapter checkpoint exam (66%, no hints)**: `cka start 05-checkpoint-maintenance` (or skip ahead with `cka testout 5`)
