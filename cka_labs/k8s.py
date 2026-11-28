from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any


KUBE_CONTEXT = "kind-cka"
CLUSTER_NAME = "cka"
NODES = ["cka-control-plane", "cka-worker", "cka-worker2"]
WORKSPACE_DIR = Path.home() / ".cka-mission-control" / "workspace"


class KubectlError(RuntimeError):
    pass


def ensure_workspace_dir() -> Path:
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    return WORKSPACE_DIR


def run_kubectl(
    args: list[str],
    input_text: str | None = None,
    check: bool = True,
    timeout: int = 30,
    context: str | None = KUBE_CONTEXT,
) -> subprocess.CompletedProcess[str]:
    cmd = ["kubectl"]
    if context:
        cmd.extend(["--context", context])
    cmd.extend(args)
    res = subprocess.run(
        cmd,
        input=input_text,
        text=True,
        capture_output=True,
        timeout=timeout,
    )
    if check and res.returncode != 0:
        raise KubectlError(res.stderr.strip() or res.stdout.strip() or f"kubectl failed: {' '.join(cmd)}")
    return res


def run_kubectl_json(args: list[str], timeout: int = 20) -> dict[str, Any]:
    res = run_kubectl([*args, "-o", "json"], check=True, timeout=timeout)
    return json.loads(res.stdout)


def apply_manifest(yaml_str: str) -> None:
    run_kubectl(["apply", "-f", "-"], input_text=yaml_str, check=True, timeout=45)


def ensure_namespace(namespace: str) -> None:
    if namespace in ("default", "kube-system", "kube-public", "kube-node-lease", "local-path-storage"):
        return
    res = run_kubectl(["get", "namespace", namespace], check=False)
    if res.returncode != 0:
        run_kubectl(["create", "namespace", namespace], check=True)


def delete_namespace(namespace: str, wait: bool = True) -> None:
    if namespace in ("default", "kube-system", "kube-public", "kube-node-lease", "local-path-storage"):
        return
    args = ["delete", "namespace", namespace, "--ignore-not-found=true"]
    args.append("--wait=true" if wait else "--wait=false")
    run_kubectl(args, check=False, timeout=120)


def exec_node(
    node: str,
    command: str,
    check: bool = True,
    timeout: int = 45,
) -> subprocess.CompletedProcess[str]:
    res = subprocess.run(
        ["podman", "exec", node, "sh", "-c", command],
        text=True,
        capture_output=True,
        timeout=timeout,
    )
    if check and res.returncode != 0:
        raise KubectlError(res.stderr.strip() or res.stdout.strip() or f"podman exec failed on {node}")
    return res


def is_podman_machine_running() -> bool:
    try:
        res = subprocess.run(
            ["podman", "machine", "list", "--format", "{{.Running}}"],
            text=True,
            capture_output=True,
            timeout=6,
        )
        return "true" in res.stdout.lower()
    except Exception:
        return False


def get_cluster_power_state() -> str:
    """Return 'running', 'paused', or 'missing'."""
    if not is_podman_machine_running():
        return "paused"
    try:
        res = subprocess.run(
            ["podman", "ps", "-a", "--filter", f"label=io.x-k8s.kind.cluster={CLUSTER_NAME}", "--format", "{{.State}}"],
            text=True,
            capture_output=True,
            timeout=8,
        )
        states = [line.strip().lower() for line in res.stdout.splitlines() if line.strip()]
        if not states:
            return "missing"
        if all(s == "running" for s in states):
            return "running" if is_cluster_reachable() else "starting"
        return "paused"
    except Exception:
        return "missing"


def pause_cluster(stop_vm: bool = True, log=lambda msg: None) -> dict[str, Any]:
    """Gracefully stop Kind node containers and the Podman VM to free RAM & CPU."""
    stopped_nodes = False
    stopped_vm = False

    if is_podman_machine_running():
        res = subprocess.run(
            ["podman", "ps", "-q", "--filter", f"label=io.x-k8s.kind.cluster={CLUSTER_NAME}"],
            text=True,
            capture_output=True,
            timeout=10,
        )
        running_ids = [line.strip() for line in res.stdout.splitlines() if line.strip()]
        if running_ids:
            log("Gracefully stopping Kind cluster nodes (flushing ETCD & containerd)...")
            # Stop workers first, then control-plane for clean ETCD shutdown
            for node in ["cka-worker2", "cka-worker", "cka-control-plane"]:
                subprocess.run(["podman", "stop", "-t", "20", node], capture_output=True, timeout=35)
            stopped_nodes = True

        if stop_vm:
            log("Stopping Podman VM to reclaim 6 GB RAM and background CPU...")
            subprocess.run(["podman", "machine", "stop"], capture_output=True, timeout=60)
            stopped_vm = True

    return {"power_state": "paused", "stopped_nodes": stopped_nodes, "stopped_vm": stopped_vm}


def resume_cluster(log=lambda msg: None, wait_timeout: int = 150) -> dict[str, Any]:
    """Start Podman VM and Kind node containers, then wait until nodes are Ready."""
    if not is_podman_machine_running():
        log("Starting Podman VM...")
        res = subprocess.run(["podman", "machine", "start"], text=True, capture_output=True, timeout=120)
        if res.returncode != 0 and "already running" not in (res.stderr + res.stdout).lower():
            raise KubectlError(f"Failed to start Podman machine: {res.stderr.strip() or res.stdout.strip()}")

    res = subprocess.run(
        ["podman", "ps", "-a", "--filter", f"label=io.x-k8s.kind.cluster={CLUSTER_NAME}", "--format", "{{.Names}}"],
        text=True,
        capture_output=True,
        timeout=10,
    )
    existing = [line.strip() for line in res.stdout.splitlines() if line.strip()]
    if not existing:
        raise KubectlError("Cluster 'cka' does not exist yet. Run 'cka cluster up' to create it.")

    log("Starting Kind cluster nodes (control-plane -> workers)...")
    for node in ["cka-control-plane", "cka-worker", "cka-worker2"]:
        if node in existing:
            subprocess.run(["podman", "start", node], check=True, capture_output=True, timeout=30)

    log("Waiting for Kubernetes API server and all 3 nodes to become Ready...")
    deadline = time.time() + wait_timeout
    while time.time() < deadline:
        if is_cluster_reachable():
            wait_res = run_kubectl(
                ["wait", "--for=condition=Ready", "nodes", "--all", "--timeout=20s"],
                check=False,
                timeout=25,
            )
            if wait_res.returncode == 0:
                return {"power_state": "running"}
        time.sleep(3)

    raise KubectlError("Timed out waiting for cluster nodes to become Ready after resume.")


def destroy_cluster(stop_vm: bool = True, log=lambda msg: None) -> None:
    if is_podman_machine_running():
        log("Deleting Kind cluster 'cka'...")
        subprocess.run(
            ["kind", "delete", "cluster", "--name", CLUSTER_NAME],
            env={**os.environ, "KIND_EXPERIMENTAL_PROVIDER": "podman"},
            check=False,
        )
        if stop_vm:
            log("Stopping Podman VM...")
            subprocess.run(["podman", "machine", "stop"], check=False)


def is_cluster_reachable() -> bool:
    if not is_podman_machine_running():
        return False
    try:
        res = run_kubectl(["get", "nodes", "--request-timeout=3s"], check=False, timeout=6)
        return res.returncode == 0
    except Exception:
        return False


def wait_for_api_ready(timeout_s: float = 150, stable_checks: int = 3, interval_s: float = 2) -> bool:
    """Block until the API server answers `/readyz` with `ok` several times in a row.

    Node-level repairs (etcd cutover rollback, restored static-Pod manifests) restart etcd or the
    API server, and the first `ok` can be followed by another restart. Returns False on timeout.
    """
    deadline = time.monotonic() + timeout_s
    streak = 0
    while time.monotonic() < deadline:
        try:
            res = run_kubectl(["get", "--raw", "/readyz", "--request-timeout=3s"], check=False, timeout=6)
            ready = res.returncode == 0 and res.stdout.strip() == "ok"
        except subprocess.TimeoutExpired:
            ready = False
        streak = streak + 1 if ready else 0
        if streak >= stable_checks:
            return True
        time.sleep(interval_s)
    return False


def get_cluster_topology() -> dict[str, Any]:
    power_state = get_cluster_power_state()
    if power_state != "running" or not is_cluster_reachable():
        return {
            "reachable": False,
            "power_state": power_state,
            "nodes": [],
            "pods": [],
            "services": [],
            "pvcs": [],
        }

    nodes_raw = run_kubectl_json(["get", "nodes"]).get("items", [])
    pods_raw = run_kubectl_json(["get", "pods", "-A"]).get("items", [])
    svcs_raw = run_kubectl_json(["get", "svc", "-A"]).get("items", [])
    pvcs_raw = run_kubectl_json(["get", "pvc", "-A"]).get("items", [])

    nodes = []
    for n in nodes_raw:
        meta = n.get("metadata", {})
        spec = n.get("spec", {})
        status = n.get("status", {})
        conditions = {c["type"]: c["status"] for c in status.get("conditions", [])}
        roles = [
            k.replace("node-role.kubernetes.io/", "")
            for k in meta.get("labels", {})
            if k.startswith("node-role.kubernetes.io/")
        ]
        nodes.append(
            {
                "name": meta.get("name"),
                "roles": roles or ["worker"],
                "ready": conditions.get("Ready") == "True",
                "unschedulable": bool(spec.get("unschedulable", False)),
                "taints": [
                    f"{t.get('key')}={t.get('value', '')}:{t.get('effect')}"
                    for t in spec.get("taints", [])
                ],
                "labels": meta.get("labels", {}),
                "kubelet_version": status.get("nodeInfo", {}).get("kubeletVersion", ""),
            }
        )

    pods = []
    for p in pods_raw:
        meta = p.get("metadata", {})
        ns = meta.get("namespace", "")
        if ns in ("local-path-storage",):
            continue
        spec = p.get("spec", {})
        status = p.get("status", {})
        cs = status.get("containerStatuses", [])
        restarts = sum(c.get("restartCount", 0) for c in cs)
        ready_count = sum(1 for c in cs if c.get("ready"))
        total_count = len(spec.get("containers", []))
        reason = status.get("phase", "Unknown")
        for c in cs:
            waiting = c.get("state", {}).get("waiting", {})
            if waiting.get("reason"):
                reason = waiting["reason"]
                break
        pods.append(
            {
                "name": meta.get("name"),
                "namespace": ns,
                "node": spec.get("nodeName") or "unscheduled",
                "phase": status.get("phase", "Unknown"),
                "status_reason": reason,
                "ready": f"{ready_count}/{total_count}",
                "restarts": restarts,
                "ip": status.get("podIP", ""),
            }
        )

    services = [
        {
            "name": s["metadata"]["name"],
            "namespace": s["metadata"]["namespace"],
            "type": s["spec"].get("type", "ClusterIP"),
            "cluster_ip": s["spec"].get("clusterIP", ""),
            "ports": [f"{p.get('port')}->{p.get('targetPort')}" for p in s["spec"].get("ports", [])],
        }
        for s in svcs_raw
        if s["metadata"]["namespace"] not in ("kube-system",)
    ]

    pvcs = [
        {
            "name": pvc["metadata"]["name"],
            "namespace": pvc["metadata"]["namespace"],
            "status": pvc.get("status", {}).get("phase", "Pending"),
            "capacity": pvc.get("status", {}).get("capacity", {}).get("storage", ""),
            "storage_class": pvc.get("spec", {}).get("storageClassName", ""),
        }
        for pvc in pvcs_raw
    ]

    return {
        "reachable": True,
        "power_state": "running",
        "nodes": nodes,
        "pods": pods,
        "services": services,
        "pvcs": pvcs,
    }
