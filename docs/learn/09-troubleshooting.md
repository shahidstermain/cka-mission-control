# Chapter 9: Troubleshooting — Systematic Triage Under Pressure

## Why troubleshooting is 30% of the CKA

Anyone can copy-paste YAML when a cluster is healthy. Real administrators earn their keep when Pods are `Pending`, containers enter `CrashLoopBackOff`, a worker node goes `NotReady`, or a typo inside `/etc/kubernetes/manifests/` takes down the control plane.

Randomly changing YAML wastes minutes. Use a **top-down isolation ladder** every single time.

## The triage decision flow

```mermaid
flowchart TB
    S[Symptom reported] --> N{All nodes Ready?}
    N -- No --> SSHW["SSH to worker:<br/>systemctl status kubelet<br/>journalctl -u kubelet"]
    N -- Yes --> CP{kube-system<br/>control plane Ready?}
    CP -- No --> SSHCP["SSH to control-plane:<br/>/etc/kubernetes/manifests/*.yaml<br/>crictl ps -a / crictl logs"]
    CP -- Yes --> POD{Pod Pending or<br/>Crashing?}
    POD -- Pending --> DESC["describe pod Events:<br/>cordon / taint / quota"]
    POD -- Crash or ImagePull --> LOGS["logs --previous /<br/>fix command or image"]
    POD -- Running --> NET["Check Endpoints, CoreDNS,<br/>NetworkPolicy with curl probe"]
```

### The three habits that solve 90% of outages

1. **Read the exact error before editing**:
   - `Pending` -> `kubectl describe pod <name> -n <ns>` -> read **Events** (taints? cordon? missing PVC? dead `kube-scheduler`?).
   - `ImagePullBackOff` -> typo in `image:` tag or missing pull secret.
   - `CrashLoopBackOff` -> `kubectl logs <pod> -n <ns> --previous` + check `command`/`args`.
   - `0 endpoints` -> `kubectl get svc -o wide` vs `kubectl get pods --show-labels`.
   - Traffic timeout on healthy Pods -> check `kube-system` CoreDNS and `kubectl get networkpolicy -n <ns>`.
2. **Immutable Pod fields**: you cannot edit `spec.containers[*].command` or `image` limits in place on a bare Pod. Export (`kubectl get pod <name> -o yaml > fix.yaml`), edit, and run `kubectl replace --force -f fix.yaml`.
3. **Node & control-plane recovery**:
   - Control-plane static Pods live in `/etc/kubernetes/manifests/` on `cka-control-plane`; `kubelet` automatically restarts them when you save a fixed manifest. If the API server is down, use `crictl ps -a` and `crictl logs <id>` on the node.
   - Worker `NotReady` usually points to `kubelet` service failure or a broken `/var/lib/kubelet/config.yaml`: inspect with `systemctl status kubelet` and `journalctl -u kubelet -n 50 --no-pager`.

### Which component is down? Read the symptom

| Symptom | Likely component | Where to look |
|---|---|---|
| `kubectl`: connection refused / timeout | kube-apiserver (or etcd behind it) | `crictl ps -a`, `crictl logs`, `/var/log/pods/kube-system_kube-apiserver*` |
| Deployments exist but have no ReplicaSets/Pods | kube-controller-manager | its static Pod log; `--kubeconfig` and cert paths in its manifest |
| New Pods stay `Pending` with no Events | kube-scheduler | its static Pod log and manifest |
| Node `NotReady`, kubelet restarting | kubelet | `journalctl -u kubelet`; `/var/lib/kubelet/config.yaml`; `systemctl cat kubelet` |
| Services fail on one node only | kube-proxy | `kubectl -n kube-system get pods -l k8s-app=kube-proxy -o wide` |
| Names do not resolve anywhere | CoreDNS | `kubectl -n kube-system get deploy coredns`, endpoints of `kube-dns` |
| Pod `Pending`, PVC `Pending` | storage | `kubectl describe pvc` (StorageClass name, access mode, capacity) |

When the API server is down, fix it first: every other component reports through it. A wrong flag value (for
example a port or file path) shows up as the last lines of the container log before it exits.

## Commands that matter

```bash
# Workload & networking triage
kubectl -n <ns> describe pod <pod>
kubectl -n <ns> logs <pod> --previous
kubectl -n <ns> get svc,endpoints,networkpolicy

# Node & control-plane triage (via `cka ssh <node>`)
systemctl status kubelet
journalctl -u kubelet -n 50 --no-pager
crictl ps -a
```

## You're ready when you can...

- [ ] Diagnose `CrashLoopBackOff`, `ImagePullBackOff`, `Pending`, and empty Service endpoints in under two minutes.
- [ ] Recover a broken control-plane static Pod manifest using `crictl` and `/etc/kubernetes/manifests/`.
- [ ] Unblock quarantined worker nodes (`uncordon` and remove stale taints) and restart a stopped `kubelet`.
- [ ] Isolate NetworkPolicy selector typos from DNS outages with live probe tests.
- [ ] Recover an API server and controller-manager with no working `kubectl`, and a kubelet broken by its config file.
- [ ] Fix a PVC stuck on a wrong StorageClass and pull the real error out of a crashed container with `--previous`.

## Next in Chapter 9

1. **Spaced review**: `cka review 9` (3 questions from Chapters 1-8)
2. **Practice labs, in order, each followed by its micro-check** (`cka microcheck`): `09-broken-app-trio`, `09-control-plane-outage`, `09-worker-quarantine`, `09-network-blackhole`, `09-kubelet-worker-failure`, `09-worker-kubelet-recovery`, `09-storage-log-forensics`, `09-apiserver-kcm-recovery`, `09-kubelet-config-kube-proxy`
3. **Chapter quiz (80%)**: `cka quiz 9`
4. **Chapter checkpoint exam (66%, no hints)**: `cka start 09-checkpoint-troubleshooting` (or skip ahead with `cka testout 9`)
