from __future__ import annotations

import json
import os
import re
import subprocess
import uuid
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .k8s import KUBE_CONTEXT, KubectlError, exec_node, run_kubectl, run_kubectl_json
from .models import CheckSpec, Objective, ObjectiveResult


def _resolve_path(obj: Any, path: str) -> Any:
    curr = obj
    for part in path.split("."):
        if curr is None:
            return None
        if "[" in part and part.endswith("]"):
            key, idx_str = part[:-1].split("[", 1)
            if key:
                curr = curr.get(key) if isinstance(curr, dict) else None
            if isinstance(curr, list):
                idx = int(idx_str)
                curr = curr[idx] if -len(curr) <= idx < len(curr) else None
            else:
                return None
        else:
            curr = curr.get(part) if isinstance(curr, dict) else None
    return curr


def _check_resource_exists(params: dict[str, Any]) -> tuple[bool, str]:
    kind = params["kind"]
    name = params["name"]
    ns = params.get("namespace")
    args = ["get", kind, name]
    if ns:
        args.extend(["-n", ns])
    res = run_kubectl(args, check=False)
    if res.returncode == 0:
        return True, f"{kind}/{name} exists"
    return False, f"{kind}/{name} not found" + (f" in namespace {ns}" if ns else "")


def _check_pod_not_exists(params: dict[str, Any]) -> tuple[bool, str]:
    name = params["name"]
    ns = params.get("namespace", "default")
    res = run_kubectl(["get", "pod", name, "-n", ns], check=False)
    if res.returncode != 0:
        return True, f"pod/{name} removed from {ns}"
    return False, f"pod/{name} still exists in {ns}"


def _check_pod_running(params: dict[str, Any]) -> tuple[bool, str]:
    ns = params.get("namespace", "default")
    name = params.get("name")
    selector = params.get("selector")

    if name:
        try:
            pod = run_kubectl_json(["get", "pod", name, "-n", ns])
            pods = [pod]
        except KubectlError:
            return False, f"Pod {name} not found in {ns}"
    elif selector:
        data = run_kubectl_json(["get", "pods", "-n", ns, "-l", selector])
        pods = data.get("items", [])
        if not pods:
            return False, f"No pods matching selector '{selector}' in {ns}"
    else:
        return False, "pod_running check requires 'name' or 'selector'"

    min_ready = int(params.get("min_count", 1))
    ready_pods = []
    for p in pods:
        phase = p.get("status", {}).get("phase")
        cs = p.get("status", {}).get("containerStatuses", [])
        init_cs = p.get("status", {}).get("initContainerStatuses", [])
        all_main_ready = bool(cs) and all(c.get("ready") for c in cs)
        # Native sidecars (initContainers with restartPolicy=Always) must also be ready
        native_sidecars_ok = True
        for ic_spec in p.get("spec", {}).get("initContainers", []):
            if ic_spec.get("restartPolicy") == "Always":
                ic_name = ic_spec.get("name")
                matched = [s for s in init_cs if s.get("name") == ic_name]
                if not matched or not matched[0].get("ready"):
                    native_sidecars_ok = False
        if phase == "Running" and all_main_ready and native_sidecars_ok:
            ready_pods.append(p)

    if len(ready_pods) < min_ready:
        return False, f"Expected >= {min_ready} Running/Ready pod(s), found {len(ready_pods)}"

    target = ready_pods[0]
    if expected_node := params.get("node"):
        actual_node = target.get("spec", {}).get("nodeName")
        if actual_node != expected_node:
            return False, f"Pod scheduled on '{actual_node}', expected '{expected_node}'"

    if expected_image := params.get("image"):
        images = [c.get("image", "") for c in target.get("spec", {}).get("containers", [])]
        images += [c.get("image", "") for c in target.get("spec", {}).get("initContainers", [])]
        if not any(expected_image in img for img in images):
            return False, f"Expected image '{expected_image}', got {images}"

    if expected_sa := params.get("service_account"):
        actual_sa = target.get("spec", {}).get("serviceAccountName")
        if actual_sa != expected_sa:
            return False, f"Expected serviceAccountName '{expected_sa}', got '{actual_sa}'"

    if expected_sched := params.get("scheduler_name"):
        actual_sched = target.get("spec", {}).get("schedulerName")
        if actual_sched != expected_sched:
            return False, f"Expected schedulerName '{expected_sched}', got '{actual_sched}'"

    if expected_pc := params.get("priority_class"):
        actual_pc = target.get("spec", {}).get("priorityClassName")
        if actual_pc != expected_pc:
            return False, f"Expected priorityClassName '{expected_pc}', got '{actual_pc}'"

    if params.get("native_sidecar"):
        init_specs = target.get("spec", {}).get("initContainers", [])
        if not any(ic.get("restartPolicy") == "Always" for ic in init_specs):
            return False, "Pod has no native sidecar (initContainer with restartPolicy: Always)"

    return True, f"{len(ready_pods)} pod(s) Running and Ready in {ns}"


def _check_deployment_state(params: dict[str, Any]) -> tuple[bool, str]:
    name = params["name"]
    ns = params.get("namespace", "default")
    try:
        dep = run_kubectl_json(["get", "deployment", name, "-n", ns])
    except KubectlError:
        return False, f"Deployment {name} not found in {ns}"

    spec_replicas = dep.get("spec", {}).get("replicas", 1)
    ready_replicas = dep.get("status", {}).get("readyReplicas", 0)
    updated_replicas = dep.get("status", {}).get("updatedReplicas", 0)

    if (exp_rep := params.get("replicas")) is not None:
        if spec_replicas != exp_rep or ready_replicas != exp_rep or updated_replicas != exp_rep:
            return (
                False,
                f"Deployment {name}: {ready_replicas}/{spec_replicas} ready ({updated_replicas} updated), expected {exp_rep}",
            )
    elif ready_replicas < 1:
        return False, f"Deployment {name} has 0 ready replicas"

    if exp_img := params.get("image"):
        containers = dep.get("spec", {}).get("template", {}).get("spec", {}).get("containers", [])
        images = [c.get("image", "") for c in containers]
        if not any(exp_img in img for img in images):
            return False, f"Expected image '{exp_img}', got {images}"

    if min_rev := params.get("min_revision"):
        rev_str = dep.get("metadata", {}).get("annotations", {}).get("deployment.kubernetes.io/revision", "0")
        rev = int(rev_str) if str(rev_str).isdigit() else 0
        if rev < int(min_rev):
            return (
                False,
                f"Deployment {name} is at revision {rev} (expected >= {min_rev}; perform rollout & rollback)",
            )

    return True, f"Deployment {name} healthy ({ready_replicas}/{spec_replicas} ready)"


def _check_daemonset_ready(params: dict[str, Any]) -> tuple[bool, str]:
    name = params["name"]
    ns = params.get("namespace", "default")
    try:
        ds = run_kubectl_json(["get", "daemonset", name, "-n", ns])
    except KubectlError:
        return False, f"DaemonSet {name} not found in {ns}"

    status = ds.get("status", {})
    desired = status.get("desiredNumberScheduled", 0)
    ready = status.get("numberReady", 0)
    min_desired = int(params.get("min_desired", 1))
    if desired >= min_desired and ready == desired:
        return True, f"DaemonSet {name} ready ({ready}/{desired})"
    return False, f"DaemonSet {name}: {ready}/{desired} ready (expected >= {min_desired})"


def _check_service_endpoints(params: dict[str, Any]) -> tuple[bool, str]:
    name = params["name"]
    ns = params.get("namespace", "default")
    try:
        svc = run_kubectl_json(["get", "svc", name, "-n", ns])
    except KubectlError:
        return False, f"Service {name} not found in {ns}"

    if exp_type := params.get("service_type"):
        actual_type = svc.get("spec", {}).get("type")
        if actual_type != exp_type:
            return False, f"Service {name} type is '{actual_type}', expected '{exp_type}'"

    if exp_port := params.get("port"):
        ports = [p.get("port") for p in svc.get("spec", {}).get("ports", [])]
        if int(exp_port) not in ports:
            return False, f"Service {name} ports {ports} do not include {exp_port}"

    addresses = _ready_endpoint_addresses(name, ns)
    min_ep = int(params.get("min_endpoints", 1))
    if len(addresses) < min_ep:
        return False, f"Service {name} has {len(addresses)} ready endpoint(s), expected >= {min_ep}"

    return True, f"Service {name} has {len(addresses)} ready endpoint(s)"


def _get_node_internal_ip(node_name: str) -> str | None:
    try:
        node = run_kubectl_json(["get", "node", node_name])
        for addr in node.get("status", {}).get("addresses", []):
            if addr.get("type") == "InternalIP":
                return addr.get("address")
    except KubectlError:
        return None
    return None


def _check_jsonpath_equals(params: dict[str, Any]) -> tuple[bool, str]:
    kind = params["kind"]
    name = params["name"]
    ns = params.get("namespace")
    path = params["path"]
    expected = params.get("expected")
    mode = params.get("mode", "equals")

    args = ["get", kind, name]
    if ns:
        args.extend(["-n", ns])
    try:
        obj = run_kubectl_json(args)
    except KubectlError:
        return False, f"{kind}/{name} not found"

    actual = _resolve_path(obj, path)

    if mode == "equals_node_ip":
        node_ip = _get_node_internal_ip(str(expected))
        if actual and node_ip and str(actual).strip() == node_ip:
            return True, f"{kind}/{name} {path} matches {expected} InternalIP ({node_ip})"
        return False, f"{kind}/{name} {path} is '{actual}', expected exact InternalIP '{node_ip}' of {expected}"

    if mode == "regex":
        if actual is not None and re.fullmatch(str(expected), str(actual).strip()):
            return True, f"{kind}/{name} {path} matches /{expected}/"
        return False, f"{kind}/{name} {path} is '{actual}', did not match pattern /{expected}/"

    if mode == "contains":
        if actual is not None and str(expected) in str(actual):
            return True, f"{kind}/{name} {path} contains '{expected}'"
        return False, f"{kind}/{name} {path} is '{actual}', expected to contain '{expected}'"

    if actual == expected or str(actual) == str(expected):
        return True, f"{kind}/{name} {path} == {expected}"
    return False, f"{kind}/{name} {path} is '{actual}', expected '{expected}'"


def _check_rbac_can_i(params: dict[str, Any]) -> tuple[bool, str]:
    verb = params["verb"]
    resource = params["resource"]
    as_user = params["as_user"]
    ns = params.get("namespace")
    expected = params.get("expected", "yes")

    args = ["auth", "can-i", verb, resource, f"--as={as_user}"]
    if ns:
        args.extend(["-n", ns])
    res = run_kubectl(args, check=False)
    output = (res.stdout or res.stderr).strip().splitlines()[-1].strip().lower()
    if output == expected.lower():
        return True, f"RBAC check '{verb} {resource}' as {as_user} -> {output}"
    return False, f"RBAC check '{verb} {resource}' as {as_user} returned '{output}', expected '{expected}'"


def _check_node_state(params: dict[str, Any]) -> tuple[bool, str]:
    node_name = params["node"]
    try:
        node = run_kubectl_json(["get", "node", node_name])
    except KubectlError:
        return False, f"Node {node_name} not found"

    conditions = {c["type"]: c["status"] for c in node.get("status", {}).get("conditions", [])}
    if params.get("require_ready"):
        if conditions.get("Ready") != "True":
            return False, f"Node {node_name} Ready={conditions.get('Ready')}"

    if "unschedulable" in params:
        actual = bool(node.get("spec", {}).get("unschedulable", False))
        if actual != bool(params["unschedulable"]):
            return False, f"Node {node_name} unschedulable={actual}, expected {params['unschedulable']}"

    taints = [
        f"{t.get('key')}={t.get('value', '')}:{t.get('effect')}"
        for t in node.get("spec", {}).get("taints", [])
    ]
    if taint_present := params.get("taint_present"):
        if taint_present not in taints:
            return False, f"Node {node_name} missing taint '{taint_present}' (has {taints})"

    if taint_absent := params.get("taint_absent"):
        if any(t.startswith(taint_absent) for t in taints):
            return False, f"Node {node_name} still has taint matching '{taint_absent}'"

    if label := params.get("label"):
        k, v = label.split("=", 1)
        labels = node.get("metadata", {}).get("labels", {})
        if labels.get(k) != v:
            return False, f"Node {node_name} missing label {label}"

    return True, f"Node {node_name} state verified"


def _check_pvc_bound(params: dict[str, Any]) -> tuple[bool, str]:
    name = params["name"]
    ns = params.get("namespace", "default")
    try:
        pvc = run_kubectl_json(["get", "pvc", name, "-n", ns])
    except KubectlError:
        return False, f"PVC {name} not found in {ns}"

    phase = pvc.get("status", {}).get("phase")
    if phase != "Bound":
        return False, f"PVC {name} phase is '{phase}', expected 'Bound'"

    if exp_sc := params.get("storage_class"):
        actual_sc = pvc.get("spec", {}).get("storageClassName")
        if actual_sc != exp_sc:
            return False, f"PVC {name} storageClassName='{actual_sc}', expected '{exp_sc}'"

    if exp_vol := params.get("volume_name"):
        actual_vol = pvc.get("spec", {}).get("volumeName")
        if actual_vol != exp_vol:
            return False, f"PVC {name} bound to '{actual_vol}', expected '{exp_vol}'"

    return True, f"PVC {name} is Bound"


def _check_file_exists_on_node(params: dict[str, Any]) -> tuple[bool, str]:
    node = params.get("node", "cka-control-plane")
    path = params["path"]
    min_bytes = int(params.get("min_bytes", 1))
    res = exec_node(node, f"test -s '{path}' && wc -c < '{path}'", check=False)
    if res.returncode != 0:
        return False, f"File '{path}' not found or empty on {node}"
    size = int(res.stdout.strip() or "0")
    if size < min_bytes:
        return False, f"File '{path}' on {node} is {size} bytes (expected >= {min_bytes})"
    if contains := params.get("contains"):
        grep_res = exec_node(node, f"grep -qF '{contains}' '{path}'", check=False)
        if grep_res.returncode != 0:
            return False, f"File '{path}' on {node} missing expected content '{contains}'"
    return True, f"File '{path}' verified on {node} ({size} bytes)"


def _check_node_command(params: dict[str, Any]) -> tuple[bool, str]:
    node = params.get("node", "cka-control-plane")
    command = params["command"]
    res = exec_node(node, command, check=False)
    out = (res.stdout + "\n" + res.stderr).strip()
    if res.returncode != 0:
        return False, f"Command on {node} exited {res.returncode}: {out[:160]}"
    if exp := params.get("expected_contains"):
        if exp not in out:
            return False, f"Output on {node} missing '{exp}' (got '{out[:140]}')"
    return True, f"Verified on {node}"


def _check_host_file(params: dict[str, Any]) -> tuple[bool, str]:
    raw_path = os.path.expanduser(params["path"])
    path = Path(raw_path)
    if not path.is_file():
        return False, f"File {raw_path} does not exist"
    content = path.read_text(encoding="utf-8", errors="replace").strip()
    if not content:
        return False, f"File {raw_path} is empty"

    for item in params.get("contains_all", []):
        if str(item) not in content:
            return False, f"File {raw_path} missing expected value '{item}'"

    if regex := params.get("regex"):
        if not re.search(regex, content, re.MULTILINE):
            return False, f"File {raw_path} does not match expected format /{regex}/"

    if kubectl_args := params.get("equals_kubectl_output"):
        expected_out = run_kubectl(kubectl_args, check=True).stdout.strip()
        if content != expected_out:
            return False, f"File {raw_path} content '{content[:120]}' != expected '{expected_out[:120]}'"

    return True, f"Host file {raw_path} verified ({len(content)} chars)"


def _service_from_url(url: str, default_ns: str) -> tuple[str, str] | None:
    """Return (service, namespace) when the URL targets an in-cluster Service DNS name."""
    host = urlparse(url).hostname or ""
    parts = host.split(".")
    if len(parts) == 1 and parts[0]:
        return parts[0], default_ns
    if len(parts) >= 3 and parts[2] == "svc":
        return parts[0], parts[1]
    return None


def _ready_endpoint_addresses(svc: str, ns: str) -> list[str]:
    """Ready backend IPs of a Service, from v1 Endpoints or, failing that, its EndpointSlices.

    Selectorless Services may be backed by a hand-written Endpoints object or EndpointSlice; both count.
    """
    addresses: list[str] = []
    try:
        ep = run_kubectl_json(["get", "endpoints", svc, "-n", ns])
        for subset in ep.get("subsets", []) or []:
            addresses.extend(a.get("ip", "") for a in subset.get("addresses", []) or [])
    except KubectlError:
        pass
    if addresses:
        return addresses
    try:
        slices = run_kubectl_json(["get", "endpointslices", "-n", ns, "-l", f"kubernetes.io/service-name={svc}"])
    except KubectlError:
        return []
    for item in slices.get("items", []) or []:
        for endpoint in item.get("endpoints", []) or []:
            if (endpoint.get("conditions") or {}).get("ready", True) is not False:
                addresses.extend(endpoint.get("addresses", []) or [])
    return addresses


def _service_has_ready_endpoints(svc: str, ns: str) -> bool:
    return bool(_ready_endpoint_addresses(svc, ns))


def _check_connectivity(params: dict[str, Any]) -> tuple[bool, str]:
    ns = params.get("namespace", "default")
    url = params["url"]
    expect_success = bool(params.get("expect_success", True))

    # A "must be blocked" check is only meaningful if the target actually serves traffic;
    # otherwise a missing Service would "pass" for free.
    if not expect_success:
        target = _service_from_url(url, ns)
        if target and not _service_has_ready_endpoints(*target):
            return False, (
                f"Service '{target[0]}' in '{target[1]}' has no ready endpoints yet, "
                "so 'blocked' would prove nothing. Create the workload and Service first."
            )
    expect_body = params.get("expect_body_contains")
    pod_labels = params.get("from_labels", {})

    probe_name = f"cka-probe-{uuid.uuid4().hex[:6]}"
    labels_arg = ",".join(f"{k}={v}" for k, v in pod_labels.items())
    args = [
        "run",
        probe_name,
        "-n",
        ns,
        "--image=curlimages/curl:8.7.1",
        "--restart=Never",
        "--rm",
        "-i",
        "--quiet",
    ]
    if labels_arg:
        args.extend(["--labels", labels_arg])

    if expect_body:
        args.extend(["--", "curl", "-fsS", "-m", "5", url])
        res = run_kubectl(args, check=False, timeout=30)
        if res.returncode == 0 and expect_body in res.stdout:
            return True, f"GET {url} returned expected content '{expect_body}'"
        return False, f"GET {url} did not contain '{expect_body}' (rc={res.returncode}, out='{res.stdout.strip()[:100]}')"

    args.extend(["--", "curl", "-sS", "-m", "4", "-o", "/dev/null", "-w", "%{http_code}", url])
    res = run_kubectl(args, check=False, timeout=30)
    succeeded = res.returncode == 0 and res.stdout.strip().startswith(("2", "3"))
    if expect_success and succeeded:
        return True, f"Connectivity to {url} succeeded (HTTP {res.stdout.strip()})"
    if not expect_success and not succeeded:
        return True, f"Traffic to {url} blocked as expected"
    if expect_success:
        return False, f"Expected connectivity to {url} to succeed (rc={res.returncode}, out={res.stdout.strip()})"
    return False, f"Expected traffic to {url} to be blocked, but it succeeded (HTTP {res.stdout.strip()})"


def _check_helm_release(params: dict[str, Any]) -> tuple[bool, str]:
    release = params["release"]
    ns = params.get("namespace", "default")
    res = subprocess.run(
        ["helm", "--kube-context", KUBE_CONTEXT, "list", "-n", ns, "-o", "json"],
        text=True,
        capture_output=True,
        timeout=20,
    )
    if res.returncode != 0:
        return False, f"helm list failed: {res.stderr.strip()}"
    releases = json.loads(res.stdout or "[]")
    matched = [r for r in releases if r.get("name") == release]
    if not matched:
        return False, f"Helm release '{release}' not found in {ns}"
    rel = matched[0]
    if rel.get("status") != "deployed":
        return False, f"Helm release '{release}' status is '{rel.get('status')}', expected 'deployed'"
    if min_rev := params.get("min_revision"):
        if int(rel.get("revision", "0")) < int(min_rev):
            return False, f"Helm release '{release}' revision is {rel.get('revision')}, expected >= {min_rev}"
    return True, f"Helm release '{release}' deployed (revision {rel.get('revision')})"


def _check_hpa_state(params: dict[str, Any]) -> tuple[bool, str]:
    name = params["name"]
    ns = params.get("namespace", "default")
    try:
        hpa = run_kubectl_json(["get", "hpa", name, "-n", ns])
    except KubectlError:
        return False, f"HorizontalPodAutoscaler {name} not found in {ns}"

    spec = hpa.get("spec", {})
    if exp_target := params.get("target_name"):
        actual_target = spec.get("scaleTargetRef", {}).get("name")
        if actual_target != exp_target:
            return False, f"HPA scaleTargetRef.name is '{actual_target}', expected '{exp_target}'"
    if exp_min := params.get("min_replicas"):
        if spec.get("minReplicas") != int(exp_min):
            return False, f"HPA minReplicas is {spec.get('minReplicas')}, expected {exp_min}"
    if exp_max := params.get("max_replicas"):
        if spec.get("maxReplicas") != int(exp_max):
            return False, f"HPA maxReplicas is {spec.get('maxReplicas')}, expected {exp_max}"
    if exp_cpu := params.get("cpu_utilization"):
        # Check v2 metrics array or v1 targetCPUUtilizationPercentage
        v1_cpu = spec.get("targetCPUUtilizationPercentage")
        v2_metrics = spec.get("metrics", [])
        v2_cpu = None
        for m in v2_metrics:
            if m.get("type") == "Resource" and m.get("resource", {}).get("name") == "cpu":
                v2_cpu = m.get("resource", {}).get("target", {}).get("averageUtilization")
        actual_cpu = v2_cpu if v2_cpu is not None else v1_cpu
        if actual_cpu != int(exp_cpu):
            return False, f"HPA CPU averageUtilization is {actual_cpu}, expected {exp_cpu}"
    return True, f"HPA {name} configured ({spec.get('minReplicas')}..{spec.get('maxReplicas')} replicas)"


CHECK_REGISTRY = {
    "resource_exists": _check_resource_exists,
    "pod_not_exists": _check_pod_not_exists,
    "pod_running": _check_pod_running,
    "deployment_state": _check_deployment_state,
    "daemonset_ready": _check_daemonset_ready,
    "service_endpoints": _check_service_endpoints,
    "jsonpath_equals": _check_jsonpath_equals,
    "rbac_can_i": _check_rbac_can_i,
    "node_state": _check_node_state,
    "pvc_bound": _check_pvc_bound,
    "file_exists_on_node": _check_file_exists_on_node,
    "node_command": _check_node_command,
    "host_file": _check_host_file,
    "connectivity_check": _check_connectivity,
    "helm_release": _check_helm_release,
    "hpa_state": _check_hpa_state,
}


def evaluate_check(spec: CheckSpec) -> tuple[bool, str]:
    fn = CHECK_REGISTRY.get(spec.type)
    if not fn:
        return False, f"Unknown check type: {spec.type}"
    try:
        return fn(spec.params)
    except Exception as exc:
        return False, f"Check error ({spec.type}): {exc}"


def evaluate_objectives(objectives: list[Objective]) -> list[ObjectiveResult]:
    results: list[ObjectiveResult] = []
    for obj in objectives:
        passed, msg = evaluate_check(obj.check)
        results.append(
            ObjectiveResult(
                id=obj.id,
                description=obj.description,
                passed=passed,
                message=msg,
                weight=obj.weight,
            )
        )
    return results
