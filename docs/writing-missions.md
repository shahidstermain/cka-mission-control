# Writing missions

A mission is one YAML file in `missions/<NN-chapter-slug>/<NN-mission-slug>.yaml`. No Python needed. The loader validates it with Pydantic (`cka_labs/models.py`) and `pytest` lints the whole library.

## Anatomy

![Each part of a mission YAML file maps to a card the learner sees: header, story, objectives, hints, solution, and a script that cka selftest runs](images/mission-anatomy.svg)

```yaml
id: "01-imperative-launchpad"      # kebab-case, globally unique; NEVER rename (progress is keyed by id)
chapter: 1
chapter_title: "Core Concepts"
order: 1                           # (chapter, order) must be unique; reorder with this, not filenames
learn: "docs/learn/01-core-concepts.md"   # the chapter primer the briefing links to
title: "Imperative Launchpad"
cka_domain: "Workloads & Scheduling"   # one of the five CKA domains, or "Mixed"
difficulty: "beginner"             # beginner | intermediate | advanced | exam
par_minutes: 5                     # target time; beating it earns +20% XP
xp: 120
exam_mode: false                   # true: locks hints/solution, hard clock
checkpoint: false                  # true: the chapter's checkpoint exam (exam_mode, pass_percentage 66, last order)
pass_percentage: 100               # weighted objective score needed to pass
story: |                           # the briefing. State EVERY name/path the grader checks.
  ...
grading_note: null                 # be honest when grading is spec-only
namespace: "lab-01-imperative"     # primary namespace; created and deleted for you

setup:                             # applied in this order:
  namespaces: []                   #   extra namespaces
  node_actions:                    #   1. faults on nodes
    - node: "cka-worker"
      command: "..."
      cleanup_command: "..."       # MUST be idempotent; runs before EVERY mission start
  extra_commands: []               #   2. kubectl invocations (argv-split, no shell)
  manifests: []                    #   3. YAML manifests applied with kubectl
  cleanup_workspace: []            # globs under $CKA_WS removed before every start

cluster_resources:                 # cluster-scoped objects the mission/learner creates
  - { kind: pv, name: archive-pv } # deleted on every baseline restore
workspace_files: []

objectives:
  - id: "beacon-pod"
    description: "Pod 'beacon' is Running ..."
    weight: 1
    coach: "optional Socratic question for the Mentor"
    check:
      type: "pod_running"
      params: { name: beacon, namespace: lab-01-imperative }

hints:                             # exactly three tiers
  - { tier: 1, text: "Nudge: no spoilers (the Mentor shows this one for free)" }
  - { tier: 2, text: "Pattern: the command shape" }
  - { tier: 3, text: "Full solution" }

solution_md: |                     # learner-facing write-up: explain WHY, not just WHAT
  ...
solution_script: |                 # bash run by `cka selftest`; proves the mission is solvable
  kubectl --context kind-cka ...
selftest_timeout: 180              # seconds selftest keeps re-checking (image pulls, HPA metrics)
```

## Check types

Every check queries the live cluster. All params are strings/numbers/lists in `params:`.

| `type` | Verifies | Params |
|---|---|---|
| `resource_exists` | an object exists | `kind`, `name`, `namespace?` |
| `pod_not_exists` | a pod is gone | `name`, `namespace` |
| `pod_running` | Running + Ready | `name`, `namespace`, `image?`, `node?`, `selector?`, `min_count?`, `priority_class?`, `scheduler_name?`, `service_account?`, `native_sidecar?` |
| `deployment_state` | replicas ready/updated | `name`, `namespace`, `replicas?`, `image?`, `min_revision?` |
| `daemonset_ready` | DaemonSet fully ready | `name`, `namespace`, `min_desired?` |
| `service_endpoints` | selector wired to ready pods | `name`, `namespace`, `service_type?`, `port?`, `min_endpoints?` |
| `jsonpath_equals` | any field of any object | `kind`, `name`, `namespace?`, `path` (dotted, `a[0].b`), `expected`, `mode?` = `equals` \| `contains` \| `regex` (full match) \| `equals_node_ip` |
| `rbac_can_i` | `kubectl auth can-i` result | `as_user`, `verb`, `resource`, `namespace?`, `expected` |
| `node_state` | node health/scheduling | `node`, `require_ready?`, `unschedulable?`, `taint_present?`, `taint_absent?`, `label?` (`k=v`) |
| `pvc_bound` | PVC Bound | `name`, `namespace`, `storage_class?`, `volume_name?` |
| `file_exists_on_node` | file on a Kind node | `node`, `path`, `min_bytes?`, `contains?` |
| `node_command` | command output on a node | `node`, `command`, `expected_contains` |
| `host_file` | file on your machine | `path` (`~` expanded), `contains_all?`, `regex?`, `equals_kubectl_output?` |
| `connectivity_check` | traffic really flows (or is blocked) | `url`, `namespace`, `from_labels?`, `expect_success?`, `expect_body_contains?` |
| `helm_release` | release deployed | `release`, `namespace`, `min_revision?` |
| `hpa_state` | HPA v2 spec | `name`, `namespace`, `target_name?`, `min_replicas?`, `max_replicas?`, `cpu_utilization?` |

Adding a new check type: implement `_check_<name>(params) -> (bool, message)` in `cka_labs/verifier.py`, register it in `CHECK_REGISTRY`, add a test, and add a default question to `COACH_BY_CHECK` in `cka_labs/mentor.py` (a test enforces this). Make failure **messages specific**: the Mentor shows them to learners verbatim.

## Design rules (hard-won)

1. **Grade outcomes, not commands.** Any valid solution should pass. Don't check how a pod got created.
2. **The story must contain every requirement.** If a name, path, image or value is graded, it must be stated in the `story` or the objective `description`. Exam stories are linted for this.
3. **A mission must fail before the solution and pass after.** `cka selftest` enforces both. A weak check that passes on a fresh setup is a bug.
4. **Leave nothing behind.** Cluster-scoped objects (PVs, StorageClasses, ClusterRoles, CRDs, CSRs, PriorityClasses) **must** be listed in `cluster_resources`, files under `$CKA_WS` in `cleanup_workspace`, and node edits need an idempotent `cleanup_command`. A lint test fails if a solution creates cluster-scoped kinds without `cluster_resources`.
5. **Namespaces are the only thing you get for free.** The primary `namespace` and `setup.namespaces` are deleted (and awaited) on restore.
6. **Faults first.** `node_actions` run before `manifests`, so workloads experience the fault (e.g. a pod that really is Pending).
7. **Don't switch the learner's default namespace.** The exam punishes a forgotten `-n`; the labs should too.
8. **Be honest about limits.** If grading is spec-only (no controller installed), say so in `grading_note`.
9. **Pin images** (`nginx:1.27-alpine`, `busybox:1.36`) so missions don't rot.
10. **Hints escalate**: tier 1 a question or direction, tier 2 the command shape, tier 3 the full answer.

## Test your mission

```bash
.venv/bin/pytest -q tests/test_missions.py          # schema + library lint, no cluster
cka selftest <your-mission-id>                      # live: setup -> fails -> solution -> passes
cka start <your-mission-id>                         # play it yourself, in the dashboard too
```

Before opening a PR, run `cka selftest --chapter <N>` for your chapter: ordering bugs (a mission that only works after another ran) show up there.

## Fit it into the chapter

Chapters are gated (see [Sections and gating](sections-and-gating.md)), so a new practice mission needs three more things:

1. **A slot before the checkpoint.** Give it an `order` below the chapter's checkpoint and move the checkpoint's `order` up. The checkpoint must stay last; a lint test checks it.
2. **A micro-check.** Add exactly two original questions under the mission id in `cka_labs/microchecks.py`. Each `see` must name a heading that exists in the chapter primer (a test checks this), so a wrong answer can point the learner somewhere useful. Checkpoints have no micro-check.
3. **Docs.** Run `python scripts/gen_curriculum.py` to regenerate `docs/curriculum.md` and the primer's "Next in Chapter N" list (`--check` fails in CI when they are stale), then update any hand-written counts (README, diagrams).

Quiz pools live in `cka_labs/quiz_bank.py`. Question ids are positional, so only ever **append** questions to a pool.

## Node faults that can take the API down

Some missions break etcd, the API server or a kubelet. Their `cleanup_command` runs before **every** mission start, with a 90-second limit, so:

- Exit immediately when there is nothing to undo (keep the original files in a backup directory such as `/root/cka-backup/<mission>/` and test for it first).
- Undo only what your fault changed (match the broken value), never "restore" a file the learner already fixed.
- If you restart a control-plane component, wait for `curl -sk https://127.0.0.1:6443/readyz` to answer `ok` several times in a row (not `/livez`, which no longer covers etcd), within one deadline. `restore_baseline` also waits for `/readyz` after all node cleanups.
