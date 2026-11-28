from pathlib import Path
from unittest.mock import patch

from cka_labs.db import ProgressDB
from cka_labs.models import ObjectiveResult
from cka_labs.runner import LabRunner, by_name_prefix_ready, clean_workspace


def test_clean_workspace_removes_matching_files_and_dirs(tmp_path: Path):
    (tmp_path / "jane.key").write_text("k")
    (tmp_path / "ch04-pkg").mkdir()
    (tmp_path / "ch04-pkg" / "Chart.yaml").write_text("x")
    (tmp_path / "keep.txt").write_text("mine")

    removed = clean_workspace(["jane.key", "ch04-pkg", "missing.txt"], workspace=tmp_path)

    assert {p.name for p in removed} == {"jane.key", "ch04-pkg"}
    assert (tmp_path / "keep.txt").exists()
    assert not (tmp_path / "ch04-pkg").exists()


def test_clean_workspace_never_escapes_the_workspace(tmp_path: Path):
    ws = tmp_path / "ws"
    ws.mkdir()
    outside = tmp_path / "precious.txt"
    outside.write_text("do not delete")
    (ws / "link").symlink_to(outside)

    clean_workspace(["../precious.txt", "link", "*"], workspace=ws)

    assert outside.exists(), "paths resolving outside the workspace must be left alone"


def _pod(name: str, ready: bool = True, phase: str = "Running", deleting: bool = False) -> dict:
    meta = {"name": name}
    if deleting:
        meta["deletionTimestamp"] = "2026-01-01T00:00:00Z"
    return {"metadata": meta, "status": {"phase": phase, "containerStatuses": [{"ready": ready}]}}


def test_by_name_prefix_ready_counts_only_ready_non_terminating_pods():
    pods = [
        _pod("coredns-aaa"),
        _pod("coredns-bbb", ready=False),
        _pod("coredns-ccc", deleting=True),
        _pod("etcd-x"),
    ]
    assert by_name_prefix_ready(pods, "coredns-", minimum=1)
    assert not by_name_prefix_ready(pods, "coredns-", minimum=2)


def test_failed_check_increments_counter_and_new_mission_resets_it(tmp_path: Path):
    db = ProgressDB(tmp_path / "p.db")
    runner = LabRunner(db=db)
    db.set_active_mission("01-imperative-launchpad")

    failing = [
        ObjectiveResult(id="x", description="d", passed=False, message="m")
    ]
    with patch("cka_labs.runner.is_cluster_reachable", return_value=True), patch(
        "cka_labs.runner.evaluate_objectives", return_value=failing
    ):
        runner.verify_mission("01-imperative-launchpad")
        runner.verify_mission("01-imperative-launchpad")
        assert db.get_failed_checks() == 2
        # record=False (selftest / mentor) must not count against the learner
        runner.verify_mission("01-imperative-launchpad", record=False)
        assert db.get_failed_checks() == 2

    db.set_active_mission("01-namespace-labels")
    assert db.get_failed_checks() == 0


def test_exam_mode_overtime_fails_even_with_perfect_score(tmp_path: Path):
    db = ProgressDB(tmp_path / "p.db")
    runner = LabRunner(db=db)
    db.set_active_mission("10-lightning-lab-1")
    all_pass = [
        ObjectiveResult(id="x", description="d", passed=True, message="ok")
    ]
    with patch("cka_labs.runner.is_cluster_reachable", return_value=True), patch(
        "cka_labs.runner.evaluate_objectives", return_value=all_pass
    ), patch.object(db, "get_elapsed_seconds", return_value=16 * 60):
        result = runner.verify_mission("10-lightning-lab-1")

    assert result.score_pct == 100
    assert result.overtime and not result.passed
