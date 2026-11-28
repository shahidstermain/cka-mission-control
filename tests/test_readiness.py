from pathlib import Path

from fastapi.testclient import TestClient

from cka_labs.loader import load_missions
from cka_labs.models import MissionProgress
from cka_labs.readiness import EXAM_WEIGHTS, badge_url, build_readiness, mission_credit
from cka_labs.server import app


def _done(mid: str, hints: list[int] | None = None, score: int = 100) -> MissionProgress:
    return MissionProgress(mission_id=mid, completed=True, best_score_pct=score, hints_unlocked=hints or [])


def test_exam_weights_cover_every_graded_domain():
    assert sum(EXAM_WEIGHTS.values()) == 100
    domains = {m.cka_domain for m in load_missions()} - {"Mixed"}
    assert domains == set(EXAM_WEIGHTS)


def test_hints_reduce_mission_credit():
    assert mission_credit(None) == 0
    assert mission_credit(MissionProgress(mission_id="x", completed=False)) == 0
    assert mission_credit(_done("x")) == 1.0
    assert mission_credit(_done("x", [1])) == 1.0  # tier 1 is free
    assert mission_credit(_done("x", [2])) == 0.7
    assert mission_credit(_done("x", [2, 3])) == 0.4


def test_fresh_learner_is_zero_and_pointed_at_troubleshooting():
    missions = load_missions()
    report = build_readiness(missions, {})
    assert report.score == 0
    assert report.verdict == "Building foundations"
    assert report.weakest_domain == "Troubleshooting"  # 30%: biggest gap
    troubleshooting_ids = {m.id for m in missions if m.cka_domain == "Troubleshooting"}
    assert report.next_mission_id in troubleshooting_ids


def test_everything_unassisted_is_exam_ready():
    missions = load_missions()
    progress = {m.id: _done(m.id) for m in missions}
    report = build_readiness(missions, progress)
    assert report.score == 100
    assert report.verdict == "Exam ready"
    assert report.weakest_domain is None and report.next_mission_id is None


def test_exam_ready_requires_an_unassisted_mock():
    missions = load_missions()
    progress = {m.id: _done(m.id) for m in missions}
    for m in missions:
        if m.chapter == 11:
            progress[m.id] = _done(m.id, [3], score=90)
    report = build_readiness(missions, progress)
    assert report.score >= 85
    assert report.verdict == "Almost there"
    assert any("mock exam without hints" in n for n in report.notes)


def test_badge_is_a_valid_shields_url_and_markdown():
    url = badge_url(72)
    assert url.startswith("https://img.shields.io/badge/CKA%20readiness-72%25-green")
    report = build_readiness(load_missions(), {})
    assert report.share_markdown.startswith("[![CKA readiness 0%](https://img.shields.io/")
    assert "github.com/shahidstermain/cka-mission-control" in report.share_markdown


def test_readiness_endpoint(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CKA_DB_PATH", str(tmp_path / "t.db"))
    res = TestClient(app).get("/api/readiness")
    assert res.status_code == 200
    body = res.json()
    assert body["score"] == 0 and len(body["domains"]) == 5
