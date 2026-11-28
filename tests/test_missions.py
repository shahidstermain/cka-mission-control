import re
from pathlib import Path
from cka_labs.loader import PROJECT_ROOT, get_primer_for_chapter, load_missions, resolve_learn_path
from cka_labs.microchecks import MICROCHECKS
from cka_labs.quiz_bank import QUIZ_POOLS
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


def test_loader_accepts_optional_learn_field(tmp_path: Path):
    base = """
id: "{mid}"
chapter: 1
chapter_title: "Core Concepts"
order: {order}
title: "Sample {mid}"
{learn_line}cka_domain: "Workloads & Scheduling"
story: "Test story"
namespace: "default"
objectives:
  - id: "o1"
    description: "Pod ok"
    check:
      type: "pod_running"
      params: {{name: "p", namespace: "default"}}
hints:
  - {{tier: 1, text: "h1"}}
  - {{tier: 2, text: "h2"}}
  - {{tier: 3, text: "h3"}}
solution_md: "sol"
solution_script: "true"
"""
    (tmp_path / "01-with-learn.yaml").write_text(
        base.format(mid="with-learn", order=1, learn_line='learn: "docs/learn/01-core-concepts.md"\n'),
        encoding="utf-8",
    )
    (tmp_path / "02-without-learn.yaml").write_text(
        base.format(mid="without-learn", order=2, learn_line=""),
        encoding="utf-8",
    )
    loaded = load_missions(tmp_path)
    assert [m.id for m in loaded] == ["with-learn", "without-learn"]
    assert loaded[0].learn == "docs/learn/01-core-concepts.md"
    assert loaded[1].learn is None


def test_every_mission_learn_primer_exists_and_every_chapter_has_a_primer():
    missions = load_missions()
    chapters = sorted({m.chapter for m in missions})
    assert chapters == list(range(1, 12))

    for ch in chapters:
        primer = get_primer_for_chapter(ch)
        assert primer is not None, f"Chapter {ch} is missing a primer under docs/learn/"
        rel_path, content = primer
        assert rel_path.startswith("docs/learn/")
        assert "You're ready when you can..." in content, f"{rel_path} missing readiness checklist"
        assert "```mermaid" in content, f"{rel_path} missing Mermaid diagram"

    for m in missions:
        assert m.learn, f"{m.id} is missing a 'learn:' primer link"
        resolved = resolve_learn_path(m.learn, PROJECT_ROOT)
        assert resolved is not None and resolved.is_file(), f"{m.id} references missing primer '{m.learn}'"
        expected_primer = get_primer_for_chapter(m.chapter)
        assert expected_primer is not None and m.learn == expected_primer[0], (
            f"{m.id}: learn '{m.learn}' does not match chapter primer '{expected_primer}'"
        )


def test_chapters_1_to_9_end_with_an_exam_checkpoint():
    missions = load_missions()
    for ch in range(1, 10):
        ch_missions = [m for m in missions if m.chapter == ch]
        assert any(m.exam_mode for m in ch_missions), f"Chapter {ch} has no exam_mode checkpoint mission"
        assert ch_missions[-1].exam_mode, f"Chapter {ch}'s final mission should be its exam checkpoint"
        checkpoints = [m for m in ch_missions if m.checkpoint]
        assert checkpoints == [ch_missions[-1]], f"Chapter {ch} needs exactly one checkpoint, ordered last"
        assert checkpoints[0].pass_percentage == 66, f"Chapter {ch} checkpoint must use the CKA 66% pass mark"
        orders = [m.order for m in ch_missions]
        assert len(set(orders)) == len(orders), f"Chapter {ch} has duplicate mission orders"


def test_only_chapters_1_to_9_have_checkpoints_and_every_chapter_has_a_quiz_pool():
    missions = load_missions()
    assert all(m.exam_mode for m in missions if m.checkpoint)
    assert not [m.id for m in missions if m.checkpoint and m.chapter > 9]
    assert {m.chapter for m in missions} <= set(QUIZ_POOLS)



def test_every_practice_mission_has_a_two_question_microcheck():
    missions = load_missions()
    ids = {m.id for m in missions}
    assert set(MICROCHECKS) <= ids, f"Micro-checks for unknown missions: {set(MICROCHECKS) - ids}"
    for m in missions:
        if m.checkpoint:
            assert m.id not in MICROCHECKS, f"{m.id}: checkpoints have no micro-check"
            continue
        items = MICROCHECKS.get(m.id)
        assert items and len(items) == 2, f"{m.id} needs exactly 2 micro-check questions"
        primer = get_primer_for_chapter(m.chapter)
        headings = {ln.lstrip("#").strip() for ln in primer[1].splitlines() if ln.startswith(("## ", "### "))}
        for q in items:
            assert 0 <= q.answer_index < len(q.options) and q.explanation.strip()
            assert q.see in headings, f"{m.id}: micro-check points at missing primer heading {q.see!r}"
