# Chapter 10: How to Approach Lightning Labs (Exam Mode)

## What changes in Exam Mode

Chapters 1 through 9 taught you the concepts and let you lean on hints and the Mentor while building muscle memory. Starting in **Chapter 10**, you enter **Exam Mode**:

- **Hints and solutions are locked** (using `--force` forfeits your unassisted status).
- **The Mentor reports pacing only** — no failing-objective hints.
- **Hard 15-minute clock**: any check submitted after time expires fails (`overtime: true`).
- **80% pass threshold** across mixed fast tasks.

Lightning Labs train **execution speed**: finishing 4 to 5 unrelated tasks cleanly in 15 minutes or less.

## The Exam Mode execution loop

```mermaid
flowchart LR
    ENV["1. Load aliases:<br/>eval cka env"] --> READ["2. Read namespace,<br/>exact names and paths"]
    READ --> DO{Can it be<br/>imperative?}
    DO -- Yes --> IMP["k run / create / expose / scale"]
    DO -- No --> DRY["k ... $do > task.yaml<br/>edit and apply"]
    IMP --> VER["3. Self-verify live state"]
    DRY --> VER
    VER --> NEXT["Next task -> cka check before clock ends"]
```

## Four speed habits that save minutes

1. **Arm your shell once**: run `eval "$(cka env)"` before `cka start`. You get `k` (`kubectl`), `$do` (`--dry-run=client -o yaml`), `$now` (`--force --grace-period=0`), `$CKA_WS`, and `nssh <node>`.
2. **Always pass `-n <namespace>`**: Mission Control keeps your default namespace on `default`, matching the real exam. Put `-n <ns>` right after `k` (`k -n lightning-1 ...`) so you never accidentally build objects in `default`.
3. **Never write YAML from scratch if `$do` can generate it**: `k -n ns create role r --verb=get,list --resource=pods $do > r.yaml` is faster and immune to indentation typos.
4. **Verify before moving on**: run `k -n <ns> get pods,svc,pvc`, `k auth can-i ...`, or `etcdutl snapshot status` yourself before calling `cka check`.

## You're ready when you can...

- [ ] Generate Pod, Deployment, Service, ConfigMap, Role, and PVC boilerplate in seconds using imperative flags or `$do`.
- [ ] Switch smoothly between `kubectl` commands and `cka ssh cka-control-plane` without losing track of the active namespace.
- [ ] Complete a 5-task drill and self-verify every object inside 15 minutes with zero hints.

## Next in Chapter 10

1. **Spaced review**: `cka review 10` (3 questions from Chapters 1-9)
2. **Timed labs** (exam mode): `10-lightning-lab-1`, `10-lightning-lab-2`
3. **Chapter quiz (80%)**: `cka quiz 10`
