from __future__ import annotations

import json
import shlex
import shutil
import time
from pathlib import Path

from .db import ProgressDB
from .k8s import (
    WORKSPACE_DIR,
    KubectlError,
    apply_manifest,
    ensure_namespace,
    exec_node,
    is_cluster_reachable,
    run_kubectl,
    run_kubectl_json,
    wait_for_api_ready,
)
from .gating import Gate
from .loader import get_mission_by_id, load_missions
from .mentor import MentorReport, build_report, locked_report
from .models import Mission, VerificationResult
from .verifier import evaluate_objectives

NODES = ["cka-control-plane", "cka-worker", "cka-worker2"]
PROTECTED_NAMESPACES = {"default", "kube-system", "kube-public", "kube-node-lease", "local-path-storage"}
CONTROL_PLANE_PODS = [
    "kube-apiserver-cka-control-plane",
    "kube-scheduler-cka-control-plane",
    "kube-controller-manager-cka-control-plane",
    "etcd-cka-control-plane",
]

# Copies etcdctl/etcdutl out of the (distroless) etcd container onto the control-plane node,
# so learners can do the real exam workflow: ssh to the node, run etcdctl/etcdutl.
INSTALL_ETCD_TOOLS = r"""
if ! command -v etcdctl >/dev/null 2>&1 || ! command -v etcdutl >/dev/null 2>&1; then
  ID=$(crictl ps --name etcd -q | head -1)
  R=/run/containerd/io.containerd.runtime.v2.task/k8s.io/$ID/rootfs/usr/local/bin
  cp "$R/etcdctl" "$R/etcdutl" /usr/local/bin/
fi
mkdir -p /var/backups/etcd
"""


def _is_system_key(key: str) -> bool:
    return "kubernetes.io" in key or "k8s.io" in key


def clean_workspace(patterns: list[str], workspace: Path = WORKSPACE_DIR) -> list[Path]:
    """Delete lab artifacts (files/dirs matching globs) strictly inside the workspace directory."""
    removed: list[Path] = []
    root = workspace.resolve()
    if not root.exists():
        return removed
    for pattern in patterns:
        for candidate in root.glob(pattern):
            resolved = candidate.resolve()
            # Never follow a glob (or symlink) out of the workspace.
            if root not in resolved.parents:
                continue
            if resolved.is_dir():
                shutil.rmtree(resolved, ignore_errors=True)
            else:
                resolved.unlink(missing_ok=True)
            removed.append(resolved)
    return removed


def by_name_prefix_ready(pods: list[dict], prefix: str, minimum: int) -> bool:
    """True when at least `minimum` pods whose name starts with `prefix` are Running and Ready."""
    ready = 0
    for p in pods:
        if not p["metadata"]["name"].startswith(prefix) or p["metadata"].get("deletionTimestamp"):
            continue
        statuses = p.get("status", {}).get("containerStatuses", [])
        if p.get("status", {}).get("phase") == "Running" and statuses and all(c.get("ready") for c in statuses):
            ready += 1
    return ready >= minimum


class LabRunner:
    """Starts, verifies and coaches missions against the live cluster.

    `enforce_gating` controls section gating (see `cka_labs/gating.py`); `None` follows `CKA_GATING`.
    """

    def __init__(self, db: ProgressDB | None = None, enforce_gating: bool | None = None) -> None:
        self.db = db or ProgressDB()
        self.gate = Gate(self.db, enforce=enforce_gating)

    # ------------------------------------------------------------------ baseline
    def restore_baseline(self, log=lambda msg: None) -> None:
        """Bring the cluster back to a known-clean state before ANY mission starts.

        Order matters: node-level repairs first (scheduler/kubelet may be broken), then node
        scheduling state, then cluster-scoped leftovers, then lab namespaces.
        """
        missions = load_missions()

        log("Repairing node-level faults (static pods, kubelet, files)...")
        for m in missions:
            for action in m.setup.node_actions:
                if action.cleanup_command:
                    exec_node(action.node, action.cleanup_command, check=False, timeout=90)
        for node in NODES:
            exec_node(node, "systemctl is-active --quiet kubelet || systemctl restart kubelet", check=False)
        exec_node("cka-control-plane", INSTALL_ETCD_TOOLS, check=False)
        if not wait_for_api_ready():
            log("Warning: the API server is not reporting ready yet; continuing anyway.")

        log("Uncordoning nodes, removing lab taints and labels...")
        for n in run_kubectl_json(["get", "nodes"]).get("items", []):
            name = n["metadata"]["name"]
            if n.get("spec", {}).get("unschedulable"):
                run_kubectl(["uncordon", name], check=False)
            for t in n.get("spec", {}).get("taints", []) or []:
                if not _is_system_key(t["key"]):
                    run_kubectl(["taint", "nodes", name, f"{t['key']}:{t['effect']}-"], check=False)
            lab_labels = [k for k in n["metadata"].get("labels", {}) if not _is_system_key(k)]
            if lab_labels:
                run_kubectl(["label", "node", name, *[f"{k}-" for k in lab_labels]], check=False)

        log("Restoring kube-system add-ons...")
        run_kubectl(["-n", "kube-system", "scale", "deployment", "coredns", "--replicas=2"], check=False)

        log("Cleaning workspace artifacts...")
        clean_workspace([p for m in missions for p in m.setup.cleanup_workspace])

        log("Deleting lab namespaces...")
        lab_ns: set[str] = set()
        for m in missions:
            lab_ns.update([m.namespace, *m.setup.namespaces])
        lab_ns -= PROTECTED_NAMESPACES
        existing = {
            i["metadata"]["name"] for i in run_kubectl_json(["get", "namespaces"]).get("items", [])
        }
        to_delete = sorted(lab_ns & existing)
        if to_delete:
            run_kubectl(["delete", "namespace", *to_delete, "--wait=true"], check=False, timeout=240)

        log("Deleting cluster-scoped lab objects (PVs, StorageClasses, ClusterRoles, CRDs, CSRs)...")
        seen: set[tuple[str, str]] = set()
        for m in missions:
            for r in m.cluster_resources:
                if (r.kind, r.name) in seen:
                    continue
                seen.add((r.kind, r.name))
                # Namespaces must be fully gone, or re-creating them on the next attempt would fail.
                wait = "--wait=true" if r.kind in ("namespace", "ns") else "--wait=false"
                run_kubectl(
                    ["delete", r.kind, r.name, "--ignore-not-found=true", wait], check=False, timeout=240
                )
        for pv in run_kubectl_json(["get", "pv"]).get("items", []):
            if pv.get("status", {}).get("phase") in ("Released", "Failed"):
                run_kubectl(["delete", "pv", pv["metadata"]["name"], "--wait=false"], check=False)

        log("Waiting for nodes and control plane to be healthy...")
        self._wait_healthy()

    def _wait_healthy(self, timeout: int = 180) -> None:
        deadline = time.time() + timeout
        last_err = ""
        while time.time() < deadline:
            try:
                nodes = run_kubectl_json(["get", "nodes"]).get("items", [])
                nodes_ok = nodes and all(
                    any(c["type"] == "Ready" and c["status"] == "True" for c in n["status"]["conditions"])
                    for n in nodes
                )
                pods = run_kubectl_json(["-n", "kube-system", "get", "pods"]).get("items", [])
                by_name = {p["metadata"]["name"]: p for p in pods}
                cp_ok = all(
                    name in by_name
                    and all(cs.get("ready") for cs in by_name[name]["status"].get("containerStatuses", [{}]))
                    for name in CONTROL_PLANE_PODS
                )
                dns = by_name_prefix_ready(pods, "coredns-", minimum=2)
                if nodes_ok and cp_ok and dns:
                    return
                last_err = f"nodes_ok={bool(nodes_ok)} control_plane_ok={cp_ok} coredns_ready={dns}"
            except (KubectlError, KeyError, json.JSONDecodeError) as exc:
                last_err = str(exc)
            time.sleep(3)
        raise RuntimeError(f"Cluster did not return to a healthy baseline: {last_err}")

    # ------------------------------------------------------------------ lifecycle
    def start_mission(self, mission_id: str, log=lambda msg: None, testout: bool = False) -> Mission:
        """Restore the baseline and seed `mission_id`.

        Raises `GatingError` (before touching the cluster) if the section rules lock this mission.
        `testout=True` lets a chapter checkpoint be taken cold to clear the section without its missions.
        """
        mission = get_mission_by_id(mission_id)
        if not mission:
            raise ValueError(f"Mission '{mission_id}' not found")
        self.gate.check_start(mission.id, testout=testout)
        if not is_cluster_reachable():
            raise RuntimeError("Cluster 'kind-cka' is not reachable. Run 'cka cluster up' first.")

        self.restore_baseline(log=log)

        log("Seeding mission...")
        for ns in [mission.namespace, *mission.setup.namespaces]:
            ensure_namespace(ns)
        # Faults first, so workloads created below experience them (e.g. Pending pods).
        for action in mission.setup.node_actions:
            exec_node(action.node, action.command, check=True, timeout=120)
        for cmd in mission.setup.extra_commands:
            run_kubectl(shlex.split(cmd), check=True)
        for manifest in mission.setup.manifests:
            apply_manifest(manifest)

        # NOTE: we deliberately do NOT switch your kubectl default namespace.
        # The exam punishes a forgotten `-n`; the labs should too.
        self.db.set_active_mission(mission.id)
        return mission

    def reset_mission(self, mission_id: str, log=lambda msg: None) -> Mission:
        return self.start_mission(mission_id, log=log)

    def verify_mission(self, mission_id: str, record: bool = True) -> VerificationResult:
        mission = get_mission_by_id(mission_id)
        if not mission:
            raise ValueError(f"Mission '{mission_id}' not found")
        if not is_cluster_reachable():
            raise RuntimeError("Cluster 'kind-cka' is not reachable. Run 'cka cluster up' first.")

        obj_results = evaluate_objectives(mission.objectives)
        total_weight = sum(o.weight for o in obj_results) or 1
        earned_weight = sum(o.weight for o in obj_results if o.passed)
        score_pct = int(round((earned_weight / total_weight) * 100))
        passed = score_pct >= mission.pass_percentage

        elapsed = self.db.get_elapsed_seconds()
        overtime = mission.exam_mode and elapsed > mission.par_minutes * 60
        if overtime:
            # Like the real exam: work after the clock runs out does not count.
            passed = False

        earned_xp, par_bonus = (0, 0)
        if record:
            earned_xp, par_bonus = self.db.record_attempt(
                mission_id=mission.id,
                passed=passed,
                score_pct=score_pct,
                base_xp=mission.xp,
                par_minutes=mission.par_minutes,
                elapsed_seconds=elapsed,
            )
            if not passed:
                self.db.bump_failed_checks()

        next_step = None
        if record and passed:
            if mission.checkpoint and mission.exam_mode and self.db.is_attempt_unassisted(mission.id):
                practice = [
                    m for m in load_missions() if m.chapter == mission.chapter and not m.checkpoint
                ]
                progress = self.db.get_all_progress()
                tested_out = not all(progress.get(m.id) and progress[m.id].completed for m in practice)
                self.db.record_checkpoint_pass(mission.chapter, tested_out=tested_out)
            elif mission.checkpoint:
                next_step = (
                    "Checkpoint passed, but hints, the Mentor or the solution were used, so it does not "
                    f"clear the section. Retake it unassisted: cka reset {mission.id}"
                )
            next_step = next_step or self.gate.next_step_after(mission.id)

        return VerificationResult(
            mission_id=mission.id,
            passed=passed,
            score_pct=score_pct,
            earned_xp=earned_xp,
            par_bonus_xp=par_bonus,
            elapsed_seconds=elapsed,
            overtime=overtime,
            objectives=obj_results,
            next_step=next_step,
        )

    def mentor(self, mission_id: str, force: bool = False) -> MentorReport:
        """Live-cluster-aware coaching for a mission (never records an attempt or costs XP)."""
        mission = get_mission_by_id(mission_id)
        if not mission:
            raise ValueError(f"Mission '{mission_id}' not found")
        elapsed = self.db.get_elapsed_seconds()
        failed = self.db.get_failed_checks()
        if mission.exam_mode and not force:
            return locked_report(mission, elapsed, failed)
        if mission.exam_mode:
            self.db.mark_active_assisted(mission.id)
        if not is_cluster_reachable():
            raise RuntimeError("Cluster 'kind-cka' is not reachable. Run 'cka resume' or 'cka cluster up'.")
        results = evaluate_objectives(mission.objectives)
        prog = self.db.get_mission_progress(mission_id)
        return build_report(mission, results, elapsed, failed, prog.hints_unlocked)

    def list_missions_with_progress(self) -> list[dict]:
        missions = load_missions()
        prog_map = self.db.get_all_progress()
        return [{"mission": m, "progress": prog_map.get(m.id)} for m in missions]
