import re
from pathlib import Path
from cka_labs.loader import load_missions
from cka_labs.verifier import CHECK_REGISTRY


def test_all_missions_load_and_validate():
    missions = load_missions()
    assert len(missions) >= 24
    ids = [m.id for m in missions]
    assert len(ids) == len(set(ids)), "Duplicate mission IDs found"

    assert all(m.solution_script.strip() for m in missions), "Every mission needs a selftest solution"
    exams = [m for m in missions if m.chapter == 11]
    assert len(exams) == 2
    assert all(m.par_minutes == 120 and m.exam_mode for m in exams)
    assert sorted(len(m.objectives) for m in exams) == [16, 17]

    for m in missions:
        assert len(m.hints) == 3
        assert [h.tier for h in m.hints] == [1, 2, 3]
        assert len(m.objectives) >= 1
        for obj in m.objectives:
            assert obj.check.type in CHECK_REGISTRY, f"Unknown check {obj.check.type} in {m.id}"
        assert m.solution_md.strip()


# ---- Mission library lint -------------------------------------------------

CLUSTER_SCOPED_HINTS = re.compile(
    r"kind:\s*(PersistentVolume|StorageClass|ClusterRole|ClusterRoleBinding|CustomResourceDefinition|"
    r"GatewayClass|PriorityClass|IngressClass)\b|create\s+(clusterrole|clusterrolebinding|priorityclass|"
    r"storageclass)|csr/|certificatesigningrequest",
    re.IGNORECASE,
)


def test_library_size_and_unique_ordering():
    missions = load_missions()
    assert len(missions) >= 41
    slots = [(m.chapter, m.order) for m in missions]
    assert len(slots) == len(set(slots)), "two missions share a (chapter, order) slot"
    ids = [m.id for m in missions]
    assert len(ids) == len(set(ids))


def test_every_mission_has_three_hint_tiers_and_a_solution():
    for m in load_missions():
        assert sorted(h.tier for h in m.hints) == [1, 2, 3], m.id
        assert m.solution_md.strip(), m.id
        assert m.objectives, m.id
        assert all(o.check.type in CHECK_REGISTRY for o in m.objectives), m.id


def test_cluster_scoped_objects_are_declared_for_cleanup():
    """Anything a solution creates cluster-wide must be in cluster_resources or it leaks between missions."""
    for m in load_missions():
        text = " ".join([m.solution_md or "", m.solution_script or ""] + [str(s) for s in m.setup.manifests])
        if CLUSTER_SCOPED_HINTS.search(text):
            assert m.cluster_resources, f"{m.id} creates cluster-scoped objects but declares no cluster_resources"


def test_exam_missions_are_self_contained():
    """Exam stories must state every name and path the verifier looks for (no hidden requirements)."""
    for m in load_missions():
        if not m.exam_mode:
            continue
        story = m.story.lower()
        for o in m.objectives:
            p = o.check.params
            stated = {"name": p.get("name")}
            if o.check.type in ("file_exists_on_node", "host_file"):
                stated["path"] = p.get("path")
            for key, val in stated.items():
                if isinstance(val, str) and val:
                    assert val.lower() in story or val.lower() in (o.description or "").lower(), (
                        f"{m.id}: {key} '{val}' ({o.id}) is checked but never stated to the learner"
                    )
