# Chapter 11: How to Approach Full CKA Mock Exams (Exam Mode)

## What the full mock exams simulate

Chapter 11 puts everything together: **120 minutes**, **16 to 17 weighted objectives** spanning all five CKA domains, a **66% passing threshold**, and **Exam Mode** (hints and Mentor locked, hard clock).

Passing a Chapter 11 mock exam **without hints** is also required (alongside 85%+ overall readiness) to earn the **`Exam ready`** verdict in `cka readiness`.

## Time-budgeting & triage strategy

```mermaid
flowchart LR
    P1["Pass 1: 0-75 min<br/>Knock out clear 1-3pt tasks<br/>Skip blockers over 6 min"] --> P2["Pass 2: 75-105 min<br/>Return to flagged tasks<br/>and deep troubleshooting"]
    P2 --> P3["Pass 3: 105-120 min<br/>Verify files, PVs, RBAC,<br/>NetworkPolicy and run cka check"]
```

### Real exam discipline

- **Respect objective weights**: a 3-point ETCD backup or 2-point NetworkPolicy matters more than spending 15 minutes chasing a 1-point label. If a task stalls past ~6 minutes, leave what works intact, note it, and return after sweeping the easier points.
- **Check every exact name, namespace, and file path**: exam graders check exact names (`mock-sa`, `mock-netpol`, `/var/backups/etcd/mock-exam.db`). Re-read each task line right before running `kubectl apply` or `etcdctl`.
- **Test behavior, not just YAML**:
  - RBAC: prove it with `kubectl auth can-i <verb> <resource> --as=system:serviceaccount:<ns>:<sa> [-n <ns>]`.
  - NetworkPolicy: run a throwaway curl Pod (`--labels=...`) to prove allowed callers succeed **and** denied callers time out.
  - Rollouts / Deployments: wait for `kubectl rollout status` so Pods are genuinely `Running` and `Ready`.
- **Pause cleanly if you must step away**: `cka pause` freezes the timer and hibernates the cluster; never let idle clock drain your attempt.

## You're ready when you can...

- [ ] Pace 8 multi-domain tasks across 120 minutes without getting trapped on a single blocker.
- [ ] Self-verify RBAC, NetworkPolicies, Storage binding, ETCD snapshots, and Pod rollouts using live cluster checks.
- [ ] Run `cka readiness` afterward to inspect per-domain mastery and confirm `Exam ready`.

## Next in Chapter 11

1. **Spaced review**: `cka review 11` (3 questions from Chapters 1-10)
2. **Final mock exams** (exam mode, 66% to pass): `11-cka-mock-exam-1`, `11-cka-mock-exam-2`, `11-cka-mock-exam-b`
3. **Chapter quiz (80%)**: `cka quiz 11`
4. **Check where you stand**: `cka readiness` (target 85%+ with a mock exam passed unassisted)
