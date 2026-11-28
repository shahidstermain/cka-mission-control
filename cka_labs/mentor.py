"""The Mentor: a live-cluster-aware hint system.

Static hints tell every learner the same thing. The Mentor instead:

1. Runs the real verifier against *your* cluster (without recording an attempt),
2. Picks the first failing objective and explains what the cluster actually says,
3. Asks a Socratic question matched to the kind of check that is failing, and
4. Escalates (nudge -> free tier-1 hint -> offer tier-2) only when you are genuinely stuck,
   measured by time vs. par and by the number of failed `cka check` runs.

It never reveals tier-2/tier-3 content on its own: those still cost XP and stay opt-in.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .models import HintTier, Mission, ObjectiveResult

# Generic debugging ladder shown at every stuck level.
DEBUG_LADDER = [
    "Observe: what does the cluster say right now? (get / describe / logs / events)",
    "Hypothesize: which single field or object explains the symptom?",
    "Change ONE thing, then re-observe before touching anything else.",
]

# Socratic question per check type (used when an objective has no custom `coach`).
COACH_BY_CHECK: dict[str, str] = {
    "resource_exists": "Does `kubectl get <kind> <name>` find it? Check the exact name and whether it is namespaced.",
    "pod_not_exists": "Is the object really gone, or is it Terminating / recreated by a controller?",
    "pod_running": "Run `kubectl describe pod` and read the Events at the bottom: what is the first warning?",
    "deployment_state": "Compare `kubectl get deploy` (READY/UP-TO-DATE) with `kubectl rollout status`: which number is off?",
    "daemonset_ready": "How many nodes should run this DaemonSet? Which node is missing a pod, and what keeps it out (taints)?",
    "service_endpoints": "Does the Service selector match the pod labels exactly? Compare `get svc -o wide` with `get pods --show-labels`.",
    "jsonpath_equals": "Print the live value with `kubectl get ... -o jsonpath` or `-o yaml`. How does it differ from what is asked?",
    "rbac_can_i": "Ask the API server directly: `kubectl auth can-i <verb> <resource> --as=<user>`. Which rule or binding is missing?",
    "node_state": "Inspect `kubectl describe node`: look at Taints, Unschedulable, Labels and Conditions.",
    "pvc_bound": "Compare PV and PVC: storageClassName, accessModes and capacity must all be compatible. What does `describe pvc` say?",
    "file_exists_on_node": "SSH to the node (`cka ssh <node>`) and `ls -l` the path. Did the command write where you think it did?",
    "node_command": "Run the checked command yourself on the node (`cka ssh <node>`) and read its error output.",
    "host_file": "`cat` the file on your machine. Is the content exactly what the task asks for, with no extra whitespace?",
    "connectivity_check": "Test it yourself from a throwaway pod with the right labels: `kubectl run t --rm -it --image=curlimages/curl -- curl -m3 <url>`.",
    "helm_release": "Run `helm list -A` and `helm history <release>`: is the release deployed, and at which revision?",
    "hpa_state": "Run `kubectl describe hpa`: are the target, min/max and CPU utilization what the task asks? Do the pods set CPU requests?",
}

DEFAULT_COACH = "Re-read the objective word by word. Which noun in it have you not created or verified yet?"

STUCK_LABELS = {
    0: "Cruising",
    1: "Slowing down",
    2: "Stuck",
    3: "Really stuck",
}


@dataclass
class MentorReport:
    mission_id: str
    stuck_level: int
    stuck_label: str
    reasons: list[str]
    passed: bool
    focus: dict | None
    remaining: int
    total: int
    ladder: list[str]
    free_hint: str | None
    next_hint_tier: int | None
    next_hint_cost: str | None
    locked: bool = False
    notes: list[str] = field(default_factory=list)


def compute_stuck_level(elapsed_seconds: int, par_minutes: int, failed_checks: int) -> tuple[int, list[str]]:
    """Return (0-3, reasons) from time spent relative to par and the number of failed checks."""
    par_seconds = max(1, par_minutes * 60)
    ratio = elapsed_seconds / par_seconds
    level = 0
    reasons: list[str] = []

    if ratio >= 0.75 or failed_checks >= 2:
        level = 1
    if ratio >= 1.25 or failed_checks >= 4:
        level = 2
    if ratio >= 2.0 or failed_checks >= 6:
        level = 3

    if ratio >= 0.75:
        reasons.append(f"{int(ratio * 100)}% of par time used")
    if failed_checks >= 2:
        reasons.append(f"{failed_checks} failed checks")
    return level, reasons


def _first_failing(mission: Mission, results: list[ObjectiveResult]) -> tuple[ObjectiveResult | None, str]:
    by_id = {o.id: o for o in mission.objectives}
    for res in results:
        if not res.passed:
            spec = by_id.get(res.id)
            coach = (spec.coach if spec and spec.coach else None) or COACH_BY_CHECK.get(
                spec.check.type if spec else "", DEFAULT_COACH
            )
            return res, coach
    return None, ""


def _hint_cost(tier: int) -> str:
    return {1: "free", 2: "-10% XP", 3: "-25% XP"}[tier]


def build_report(
    mission: Mission,
    results: list[ObjectiveResult],
    elapsed_seconds: int,
    failed_checks: int,
    unlocked_tiers: list[int],
) -> MentorReport:
    level, reasons = compute_stuck_level(elapsed_seconds, mission.par_minutes, failed_checks)
    failing = [r for r in results if not r.passed]
    focus_res, coach = _first_failing(mission, results)

    focus = None
    if focus_res:
        focus = {
            "objective_id": focus_res.id,
            "description": focus_res.description,
            "cluster_says": focus_res.message,
            "ask_yourself": coach,
        }

    hints_by_tier: dict[int, HintTier] = {h.tier: h for h in mission.hints}
    free_hint = None
    # Tier-1 is free: surface it proactively once the learner is actually stuck.
    if level >= 2 and 1 in hints_by_tier:
        free_hint = hints_by_tier[1].text

    next_tier = next((t for t in (1, 2, 3) if t not in unlocked_tiers), None)

    notes: list[str] = []
    if level == 0:
        notes.append("You're on pace. Try the debug ladder before reaching for hints.")
    elif level == 1:
        notes.append("Take 60 seconds: re-read the objective and run the question below in your terminal.")
    elif level == 2:
        notes.append("Time to look at the free Tier 1 nudge. It costs no XP.")
    else:
        notes.append("Tier 2 shows the command pattern for -10% XP. It's a fair trade over burning more time.")

    return MentorReport(
        mission_id=mission.id,
        stuck_level=level,
        stuck_label=STUCK_LABELS[level],
        reasons=reasons,
        passed=not failing,
        focus=focus,
        remaining=len(failing),
        total=len(results),
        ladder=DEBUG_LADDER,
        free_hint=free_hint,
        next_hint_tier=next_tier,
        next_hint_cost=_hint_cost(next_tier) if next_tier else None,
        notes=notes,
    )


def locked_report(mission: Mission, elapsed_seconds: int, failed_checks: int) -> MentorReport:
    """Exam Mode: the Mentor stays silent (like the real exam), reporting only pacing."""
    level, reasons = compute_stuck_level(elapsed_seconds, mission.par_minutes, failed_checks)
    return MentorReport(
        mission_id=mission.id,
        stuck_level=level,
        stuck_label=STUCK_LABELS[level],
        reasons=reasons,
        passed=False,
        focus=None,
        remaining=len(mission.objectives),
        total=len(mission.objectives),
        ladder=[],
        free_hint=None,
        next_hint_tier=None,
        next_hint_cost=None,
        locked=True,
        notes=["Exam Mode: the Mentor is off. Use `--force` only if you accept forfeiting an unassisted run."],
    )
