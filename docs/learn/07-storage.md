# Chapter 7: Storage — PersistentVolumes, Claims & StorageClasses

## Why Kubernetes separates storage from Pods

Containers have ephemeral disks: when a Pod is deleted or rescheduled onto another node, everything inside its writable container filesystem disappears. Even an `emptyDir` volume dies with the Pod.

To keep database files or user uploads alive across restarts and reschedules, Kubernetes splits storage into **what storage exists** (`PersistentVolume`), **what an app asks for** (`PersistentVolumeClaim`), and **how storage gets provisioned on demand** (`StorageClass`).

## Static vs dynamic binding

```mermaid
flowchart LR
    POD[Pod<br/>volumeMounts: /data] -->|claims| PVC[PersistentVolumeClaim<br/>500Mi, ReadWriteOnce]
    PVC -->|static match: class + accessMode + size| PV[PersistentVolume<br/>cluster-scoped, 1Gi]
    PVC -->|dynamic request| SC[StorageClass<br/>provisioner + reclaimPolicy<br/>+ volumeBindingMode]
    SC -.->|creates automatically| DYNPV[Dynamically Provisioned PV]
```

### How the control loop binds them

1. **Cluster-scoped vs Namespaced**: `PersistentVolume` (PV) and `StorageClass` are **cluster-scoped** (no namespace). `PersistentVolumeClaim` (PVC) is **namespaced**, sitting beside your Pod.
2. **Matching rules**: for a PVC to enter **`Bound`** status, `storageClassName` must match (for static PVs, both commonly share `manual` or `""`), `accessModes` (`ReadWriteOnce`, `ReadOnlyMany`, `ReadWriteMany`) must match, and the PV capacity must be **>=** the PVC's requested storage.
3. **`volumeBindingMode: WaitForFirstConsumer`**: keeps a newly created PVC in `Pending` until a Pod mounts it. The scheduler picks a node for the Pod *first*, and only then does the CSI provisioner create the volume on that node's topology.
4. **Reclaim lifecycle (`Retain` vs `Delete`)**: when a PVC is deleted on a `Retain` PV, the PV becomes **`Released`** (data stays intact, and a new PVC cannot bind to it until `spec.claimRef` is cleared or the PV is recreated).

## Example YAML that matters

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: fast-retain
provisioner: rancher.io/local-path
reclaimPolicy: Retain
volumeBindingMode: WaitForFirstConsumer
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: fast-claim
  namespace: lab-07-sc
spec:
  accessModes: ["ReadWriteOnce"]
  storageClassName: fast-retain
  resources:
    requests:
      storage: 256Mi
```

```bash
kubectl get pv,pvc -A
kubectl -n lab-07-sc describe pvc fast-claim
```

## You're ready when you can...

- [ ] Explain the relationship between a `StorageClass`, `PersistentVolume`, `PersistentVolumeClaim`, and a Pod's `volumeMounts`.
- [ ] Debug a `Pending` PVC by checking `storageClassName`, `accessModes`, capacity, and `WaitForFirstConsumer`.
- [ ] Explain what `Released` state means on a `Retain` PersistentVolume.
- [ ] Create both static PV/PVC pairs and dynamic `StorageClass` PVCs mounted into Pods.

## Next in Chapter 7

1. **Spaced review**: `cka review 7` (3 questions from Chapters 1-6)
2. **Practice labs, in order, each followed by its micro-check** (`cka microcheck`): `07-static-pv-pvc`, `07-dynamic-storageclass`
3. **Chapter quiz (80%)**: `cka quiz 7`
4. **Chapter checkpoint exam (66%, no hints)**: `cka start 07-checkpoint-storage` (or skip ahead with `cka testout 7`)
