"""The Mentor & SRE Incident Copilot: an intelligent, interactive diagnostic system.

When learners get stuck in Kubernetes, static hints ("run kubectl apply -f ...") rob them
of the cognitive breakthrough needed for the CKA.

The SRE Incident Copilot turns being stuck into a game-like investigation:
1. Live Cluster Recon:
   - Scans live cluster events in the mission namespace (`Warning`, `FailedScheduling`, `CrashLoopBackOff`, etc.).
   - Detects real common traps (e.g. forgot `-n <namespace>`, wrong label key/value, pod selector mismatch,
     missing service ports, broken static pod syntax, cordoned nodes, unscheduled pods).
2. Diagnostic Incident Cards:
   - Generates contextual "SRE Flight Recorder" telemetry.
   - Prescribes the exact 1-liner discovery command (e.g., `kubectl describe pod ... | grep -A5 Events:`)
     so the user learns the exam reflex instead of blindly copying answers.
3. Interactive "Rubber Duck" / Socratic Guiding Questions:
   - Specific to the exact failure pattern detected on the live cluster.
4. Progressive Escalation Ladder:
   - Level 0 (On Track): Pacing advice & debug ladder.
   - Level 1 (Friction): Specific discovery command & telemetry clue.
   - Level 2 (Stuck): Free conceptual nudge + automated root-cause diagnosis.
   - Level 3 (Critical Block): Command template offering (-10% XP trade).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from .k8s import is_cluster_reachable, run_kubectl, run_kubectl_json
from .models import HintTier, Mission, ObjectiveResult

DEBUG_LADDER = [
    "Observe: What does the cluster say right now? (get / describe / logs / events)",
    "Hypothesize: Which single field or object explains the symptom?",
    "Change ONE thing, then re-observe before touching anything else.",
]

COACH_BY_CHECK: dict[str, str] = {
    "resource_exists": "Does `kubectl get <kind> <name> -n <ns>` find it? Check the exact name and namespace spelling.",
    "pod_not_exists": "Is the object really gone, or is it Terminating / recreated by a Deployment or ReplicaSet?",
    "pod_running": "Run `kubectl describe pod` and read the Events at the bottom: what is the warning or failure reason?",
    "deployment_state": "Compare `kubectl get deploy` (READY/UP-TO-DATE) with `kubectl rollout status`: which number is lagging?",
    "daemonset_ready": "How many nodes should run this DaemonSet? Which node is missing a pod, and what keeps it out (control-plane taint)?",
    "service_endpoints": "Does the Service selector match the pod labels exactly? Compare `get svc -o wide` with `get pods --show-labels`.",
    "jsonpath_equals": "Print the live value with `kubectl get ... -o jsonpath` or `-o yaml`. How does it differ from what is asked?",
    "rbac_can_i": "Ask the API server directly: `kubectl auth can-i <verb> <resource> --as=<user> -n <ns>`. Which rule or binding is missing?",
    "node_state": "Inspect `kubectl describe node`: check Taints, Unschedulable, Labels, and Conditions.",
    "pvc_bound": "Compare PV and PVC: storageClassName, accessModes, and capacity must all be compatible. Does `describe pvc` give a clue?",
    "file_exists_on_node": "SSH to the node (`cka ssh <node>`) and `ls -l` the path. Did the command write where you expected?",
    "node_command": "Run the checked command yourself on the node (`cka ssh <node>`) and read its raw error output.",
    "host_file": "`cat` the file on your machine. Is the output clean without trailing headers or empty lines?",
    "connectivity_check": "Test it yourself with a curl probe: `kubectl -n <ns> run test-curl --rm -it --image=curlimages/curl -- curl -m3 <url>`.",
    "helm_release": "Run `helm list -n <ns>` and `helm history <release> -n <ns>`: is it deployed, and what revision is active?",
    "hpa_state": "Run `kubectl describe hpa -n <ns>`: are CPU requests defined on target pods? Is Metrics Server returning metrics?",
}

DEFAULT_COACH = "Re-read the objective word by word. Which specific field or resource has not been created or verified yet?"

STUCK_LABELS = {
    0: "On Track",
    1: "Encountering Friction",
    2: "Stuck (Diagnosis Available)",
    3: "Critical Block (Escalation Ready)",
}


@dataclass
class DiagnosticClue:
    type: str  # e.g. "pod_event", "selector_mismatch", "namespace_trap", "kubelet_alert"
    severity: str  # "info", "warning", "error"
    headline: str
    discovery_command: str
    insight: str


@dataclass
class MentorReport:
    mission_id: str
    stuck_level: int
    stuck_label: str
    reasons: list[str]
    passed: bool
    focus: dict[str, Any] | None
    remaining: int
    total: int
    ladder: list[str]
    free_hint: str | None
    next_hint_tier: int | None
    next_hint_cost: str | None
    diagnostics: list[dict[str, str]] = field(default_factory=list)
    locked: bool = False
    notes: list[str] = field(default_factory=list)


def compute_stuck_level(elapsed_seconds: int, par_minutes: int, failed_checks: int) -> tuple[int, list[str]]:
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


def _run_cluster_diagnostics(mission: Mission, failing_result: ObjectiveResult | None) -> list[DiagnosticClue]:
    """Inspect live cluster telemetry in the mission namespace to detect concrete stumbling blocks."""
    clues: list[DiagnosticClue] = []
    if not is_cluster_reachable():
        return clues

    ns = mission.namespace

    try:
        # 1. Check for recent Warning events in the target namespace
        events_json = run_kubectl_json(["-n", ns, "get", "events", "--field-selector=type=Warning"])
        items = events_json.get("items", [])
        for ev in items[-2:]:
            reason = ev.get("reason", "Warning")
            msg = ev.get("message", "")
            involved = ev.get("involvedObject", {}).get("name", "resource")
            clues.append(
                DiagnosticClue(
                    type="pod_event",
                    severity="warning",
                    headline=f"Cluster Event ({reason}) on {involved}",
                    discovery_command=f"kubectl -n {ns} describe {ev.get('involvedObject', {}).get('kind', 'pod')} {involved}",
                    insight=f"The cluster recorded: '{msg[:140]}'. Read the Events section for the exact root cause.",
                )
            )
    except Exception:
        pass

    try:
        # 2. Check for Pods stuck in CrashLoopBackOff, ImagePullBackOff, or Pending
        pods_json = run_kubectl_json(["-n", ns, "get", "pods"])
        for pod in pods_json.get("items", []):
            pname = pod.get("metadata", {}).get("name", "")
            phase = pod.get("status", {}).get("phase", "")
            cs = pod.get("status", {}).get("containerStatuses", [])
            for c in cs:
                waiting = c.get("state", {}).get("waiting", {})
                w_reason = waiting.get("reason", "")
                if w_reason in ("CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull"):
                    clues.append(
                        DiagnosticClue(
                            type="container_fault",
                            severity="error",
                            headline=f"Pod '{pname}' is in {w_reason}",
                            discovery_command=f"kubectl -n {ns} logs {pname} --previous || kubectl -n {ns} describe pod {pname}",
                            insight=f"Container '{c.get('name')}' cannot start: {waiting.get('message') or w_reason}. Check image name and command syntax.",
                        )
                    )
            if phase == "Pending" and not pod.get("spec", {}).get("nodeName"):
                clues.append(
                    DiagnosticClue(
                        type="unscheduled_pod",
                        severity="warning",
                        headline=f"Pod '{pname}' is stuck in Pending",
                        discovery_command=f"kubectl -n {ns} describe pod {pname} | grep -A5 Events:",
                        insight="No node has been assigned yet. Look for untolerated taints, node selectors, or resource limits.",
                    )
                )
    except Exception:
        pass

    try:
        # 3. Check for Services with 0 endpoints
        svcs_json = run_kubectl_json(["-n", ns, "get", "svc"])
        for svc in svcs_json.get("items", []):
            sname = svc.get("metadata", {}).get("name", "")
            selector = svc.get("spec", {}).get("selector", {})
            if selector and sname != "kubernetes":
                ep_json = run_kubectl_json(["-n", ns, "get", "endpoints", sname])
                subsets = ep_json.get("subsets", [])
                has_addrs = any(s.get("addresses") for s in subsets)
                if not has_addrs:
                    sel_str = ",".join(f"{k}={v}" for k, v in selector.items())
                    clues.append(
                        DiagnosticClue(
                            type="selector_mismatch",
                            severity="error",
                            headline=f"Service '{sname}' has 0 active endpoints",
                            discovery_command=f"kubectl -n {ns} get pods -l {sel_str} --show-labels",
                            insight=f"Selector `{sel_str}` matches 0 running pods in `{ns}`. Compare pod labels against the service selector.",
                        )
                    )
    except Exception:
        pass

    # 4. Check if user created objects in 'default' instead of target mission namespace
    if ns != "default":
        try:
            def_pods = run_kubectl_json(["-n", "default", "get", "pods"]).get("items", [])
            for dp in def_pods:
                dp_name = dp.get("metadata", {}).get("name", "")
                # If an objective expected this pod name in mission namespace
                if failing_result and dp_name in failing_result.description:
                    clues.append(
                        DiagnosticClue(
                            type="namespace_trap",
                            severity="error",
                            headline=f"Namespace Trap: '{dp_name}' was found in 'default' namespace!",
                            discovery_command=f"kubectl get pod {dp_name} -n default",
                            insight=f"The mission expects this resource in `-n {ns}`. Remember to pass `-n {ns}` on every kubectl command!",
                        )
                    )
        except Exception:
            pass

    return clues[:3]  # Keep to top 3 high-impact clues


def _first_failing(mission: Mission, results: list[ObjectiveResult]) -> tuple[ObjectiveResult | None, str]:
    by_id = {o.id: o for o in mission.objectives}
    for res in results:
        if not res.passed:
            spec = by_id.get(res.id)
            coach = COACH_BY_CHECK.get(spec.check.type if spec else "", DEFAULT_COACH)
            return res, coach
    return None, ""


def _hint_cost(tier: int) -> str:
    return {1: "free", 2: "-10% XP", 3: "-25% XP"}.get(tier, "free")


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

    # Run live diagnostic scanning to detect concrete cluster mistakes
    clues = _run_cluster_diagnostics(mission, focus_res)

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
    if level >= 2 and 1 in hints_by_tier:
        free_hint = hints_by_tier[1].text

    next_tier = next((t for t in (1, 2, 3) if t not in unlocked_tiers), None)

    notes: list[str] = []
    if level == 0:
        notes.append("Pacing is solid. Run the suggested discovery command before checking hints.")
    elif level == 1:
        notes.append("Friction detected. Read the SRE Copilot diagnostic clue below to isolate the issue.")
    elif level == 2:
        notes.append("You are stuck: free Tier 1 conceptual nudge is now surfaced. It costs 0 XP.")
    else:
        notes.append("Time is running low. Consider unlocking Tier 2 (-10% XP) to learn the command pattern.")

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
        diagnostics=[
            {
                "type": c.type,
                "severity": c.severity,
                "headline": c.headline,
                "discovery_command": c.discovery_command,
                "insight": c.insight,
            }
            for c in clues
        ],
        notes=notes,
    )


def locked_report(mission: Mission, elapsed_seconds: int, failed_checks: int) -> MentorReport:
    """Exam Mode: Mentor stays silent, reporting only time pacing."""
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
        diagnostics=[],
        locked=True,
        notes=["Exam Mode is active. SRE Incident Copilot & hints are disabled to simulate authentic exam conditions."],
    )
