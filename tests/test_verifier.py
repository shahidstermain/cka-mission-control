from unittest.mock import patch
from cka_labs.models import CheckSpec, Objective
from cka_labs.verifier import evaluate_objectives


def test_verifier_pod_running_and_jsonpath():
    fake_pod = {
        "metadata": {"name": "beacon", "labels": {"tier": "edge"}},
        "spec": {
            "nodeName": "cka-worker",
            "containers": [{"name": "nginx", "image": "nginx:1.27-alpine"}],
        },
        "status": {
            "phase": "Running",
            "containerStatuses": [{"name": "nginx", "ready": True, "restartCount": 0}],
        },
    }

    with patch("cka_labs.verifier.run_kubectl_json", return_value=fake_pod):
        results = evaluate_objectives(
            [
                Objective(
                    id="p1",
                    description="Pod running",
                    check=CheckSpec(
                        type="pod_running",
                        params={"name": "beacon", "namespace": "lab-01", "node": "cka-worker"},
                    ),
                ),
                Objective(
                    id="p2",
                    description="Label edge",
                    check=CheckSpec(
                        type="jsonpath_equals",
                        params={
                            "kind": "pod",
                            "name": "beacon",
                            "namespace": "lab-01",
                            "path": "metadata.labels.tier",
                            "expected": "edge",
                        },
                    ),
                ),
            ]
        )

    assert all(r.passed for r in results)


def _eval(check_type: str, params: dict, kube_obj: dict | None = None):
    obj = Objective(id="t", description="t", check=CheckSpec(type=check_type, params=params))
    with patch("cka_labs.verifier.run_kubectl_json", return_value=kube_obj or {}):
        return evaluate_objectives([obj])[0]


def test_host_file_contains_regex_and_empty(tmp_path):
    f = tmp_path / "out.txt"
    f.write_text("worker-1 Ready\nworker-2 Ready\n")
    assert _eval("host_file", {"path": str(f), "contains_all": ["worker-1", "worker-2"]}).passed
    assert not _eval("host_file", {"path": str(f), "contains_all": ["worker-3"]}).passed
    assert _eval("host_file", {"path": str(f), "regex": r"^worker-\d Ready$"}).passed
    assert not _eval("host_file", {"path": str(f), "regex": r"^master"}).passed

    f.write_text("   \n")
    assert "empty" in _eval("host_file", {"path": str(f)}).message
    assert not _eval("host_file", {"path": str(tmp_path / "nope")}).passed


def test_deployment_min_revision_requires_a_rollout():
    dep = {
        "metadata": {"annotations": {"deployment.kubernetes.io/revision": "1"}},
        "spec": {"replicas": 2, "template": {"spec": {"containers": [{"image": "nginx:1.27"}]}}},
        "status": {"readyReplicas": 2, "updatedReplicas": 2},
    }
    params = {"name": "web", "namespace": "lab", "replicas": 2, "min_revision": 3}
    assert not _eval("deployment_state", params, dep).passed
    dep["metadata"]["annotations"]["deployment.kubernetes.io/revision"] = "3"
    assert _eval("deployment_state", params, dep).passed
    assert not _eval("deployment_state", {**params, "image": "nginx:9"}, dep).passed


def test_jsonpath_modes():
    pod = {"metadata": {"name": "p"}, "spec": {"containers": [{"image": "nginx:1.27-alpine"}]}}
    base = {"kind": "pod", "name": "p", "namespace": "n", "path": "spec.containers[0].image"}
    assert _eval("jsonpath_equals", {**base, "expected": "nginx:1.27-alpine"}, pod).passed
    assert _eval("jsonpath_equals", {**base, "expected": "1.27", "mode": "contains"}, pod).passed
    assert _eval("jsonpath_equals", {**base, "expected": r"nginx:\d+\.\d+-alpine", "mode": "regex"}, pod).passed
    # regex must match the whole value, not a substring
    assert not _eval("jsonpath_equals", {**base, "expected": "nginx", "mode": "regex"}, pod).passed
    assert not _eval("jsonpath_equals", {**base, "path": "spec.containers[5].image", "expected": "x"}, pod).passed


def test_node_state_taints_labels_and_cordon():
    node = {
        "metadata": {"labels": {"disk": "ssd"}},
        "spec": {"unschedulable": True, "taints": [{"key": "dedicated", "value": "gpu", "effect": "NoSchedule"}]},
        "status": {"conditions": [{"type": "Ready", "status": "True"}]},
    }
    ok = {"node": "w", "require_ready": True, "unschedulable": True, "taint_present": "dedicated=gpu:NoSchedule",
          "label": "disk=ssd"}
    assert _eval("node_state", ok, node).passed
    assert not _eval("node_state", {**ok, "unschedulable": False}, node).passed
    assert not _eval("node_state", {"node": "w", "taint_absent": "dedicated"}, node).passed
    assert not _eval("node_state", {"node": "w", "label": "disk=hdd"}, node).passed


def test_hpa_state_v2_metrics():
    hpa = {
        "spec": {
            "scaleTargetRef": {"name": "web"},
            "minReplicas": 2,
            "maxReplicas": 6,
            "metrics": [{"type": "Resource", "resource": {"name": "cpu", "target": {"averageUtilization": 60}}}],
        }
    }
    good = {"name": "h", "namespace": "n", "target_name": "web", "min_replicas": 2, "max_replicas": 6,
            "cpu_utilization": 60}
    assert _eval("hpa_state", good, hpa).passed
    assert not _eval("hpa_state", {**good, "cpu_utilization": 80}, hpa).passed
    assert not _eval("hpa_state", {**good, "target_name": "api"}, hpa).passed
