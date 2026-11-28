import os
from pathlib import Path
from fastapi.testclient import TestClient
from cka_labs.server import app


def test_api_overview_and_mission_detail(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CKA_DB_PATH", str(tmp_path / "test.db"))
    client = TestClient(app)

    res = client.get("/api/overview")
    assert res.status_code == 200
    data = res.json()
    assert data["profile"]["total_missions"] >= 24
    assert len(data["chapters"]) == 11

    res2 = client.get("/api/missions/01-imperative-launchpad")
    assert res2.status_code == 200
    assert res2.json()["mission"]["id"] == "01-imperative-launchpad"
    assert res2.json()["mission"]["learn"] == "docs/learn/01-core-concepts.md"
    assert data["chapters"][0]["learn"] == "docs/learn/01-core-concepts.md"

    learn_res = client.get("/api/learn/1")
    assert learn_res.status_code == 200
    assert learn_res.json()["path"] == "docs/learn/01-core-concepts.md"
    assert "kube-apiserver" in learn_res.json()["markdown"]
    assert client.get("/api/learn/99").status_code == 404

    res3 = client.get("/api/cheatsheet")
    assert res3.status_code == 200
    assert len(res3.json()) >= 5


def test_exam_mode_hints_are_locked_unless_forced(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CKA_DB_PATH", str(tmp_path / "test.db"))
    client = TestClient(app)

    assert client.post("/api/missions/10-lightning-lab-1/hint/1").status_code == 403
    forced = client.post("/api/missions/10-lightning-lab-1/hint/3?force=true")
    assert forced.status_code == 200
    # Even when forced, the full solution is never exposed in exam mode.
    assert forced.json()["solution_md"] is None

    # Regular missions unlock normally and reveal the solution at tier 3.
    ok = client.post("/api/missions/01-imperative-launchpad/hint/3")
    assert ok.status_code == 200 and ok.json()["solution_md"]
    assert client.post("/api/missions/01-imperative-launchpad/hint/9").status_code == 404


def test_mentor_endpoint_locked_in_exam_mode_and_live_otherwise(tmp_path: Path, monkeypatch):
    from unittest.mock import patch
    from cka_labs.models import ObjectiveResult

    monkeypatch.setenv("CKA_DB_PATH", str(tmp_path / "test.db"))
    client = TestClient(app)

    locked = client.post("/api/missions/10-lightning-lab-1/mentor")
    assert locked.status_code == 200 and locked.json()["locked"] is True

    mission = client.get("/api/missions/01-imperative-launchpad").json()["mission"]
    failing = [
        ObjectiveResult(id=o["id"], description=o["description"], passed=False, message="nope")
        for o in mission["objectives"]
    ]
    with patch("cka_labs.runner.is_cluster_reachable", return_value=True), patch(
        "cka_labs.runner.evaluate_objectives", return_value=failing
    ):
        live = client.post("/api/missions/01-imperative-launchpad/mentor")
    body = live.json()
    assert live.status_code == 200 and body["locked"] is False
    assert body["focus"]["cluster_says"] == "nope"
    assert client.post("/api/missions/does-not-exist/mentor").status_code == 404


def test_pause_resume_endpoints_freeze_and_block_checks(tmp_path: Path, monkeypatch):
    from unittest.mock import patch
    from cka_labs.db import ProgressDB

    monkeypatch.setenv("CKA_DB_PATH", str(tmp_path / "test.db"))
    client = TestClient(app)
    ProgressDB().set_active_mission("01-imperative-launchpad")

    with patch("cka_labs.server.pause_cluster", return_value={"hibernated": True}):
        assert client.post("/api/cluster/pause").status_code == 200
    assert client.get("/api/overview").json()["profile"]["paused"] is True
    assert client.post("/api/missions/01-imperative-launchpad/check").status_code == 400
    assert client.post("/api/missions/01-imperative-launchpad/mentor").status_code == 400

    with patch("cka_labs.server.resume_cluster", return_value={"resumed": True}):
        assert client.post("/api/cluster/resume").status_code == 200
    assert client.get("/api/overview").json()["profile"]["paused"] is False
