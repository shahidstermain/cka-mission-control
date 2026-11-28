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

## Next in Chapter 9

1. **Check understanding**: `cka quiz 9`
2. **Practice labs**: `09-broken-app-trio`, `09-control-plane-outage`, `09-worker-quarantine`, `09-network-blackhole`, `09-worker-kubelet-recovery`
3. **Chapter checkpoint exam**: `cka start 09-checkpoint-troubleshooting`
