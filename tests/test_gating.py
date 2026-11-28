import sqlite3
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

from cka_labs import gating
from cka_labs.cli import app as cli_app
from cka_labs.db import ProgressDB
from cka_labs.gating import Gate, GatingError, gating_enabled
from cka_labs.loader import load_missions
from cka_labs.models import ObjectiveResult, QuizQuestion
from cka_labs.quizzes import draw_quiz, draw_review
from cka_labs.runner import LabRunner
from cka_labs.server import app as api_app

CH1 = ["01-imperative-launchpad", "01-namespace-labels", "01-control-plane-recon", "01-jsonpath-reports"]
CH1_CP = "01-checkpoint-core"
LETTERS = "ABCDE"


@pytest.fixture
def gated(monkeypatch):
    monkeypatch.setenv("CKA_GATING", "on")


def _complete(db: ProgressDB, mission_id: str, microcheck: bool = True) -> None:
    """Pass a mission (and, by default, its micro-check) without a cluster."""
    db.record_attempt(mission_id, passed=True, score_pct=100, base_xp=100, par_minutes=10, elapsed_seconds=60)
    if microcheck:
        db.record_microcheck_attempt(mission_id, passed=True)


def _pass_quiz(gate: Gate, chapter: int) -> None:
    att = draw_quiz(chapter, 1)
    assert gate.submit_attempt("chapter", str(chapter), 1, [LETTERS[q.answer_index] for q in att.questions]).passed


def _clear_ch1(db: ProgressDB, gate: Gate) -> None:
    for mid in CH1:
        _complete(db, mid)
    _pass_quiz(gate, 1)
    db.record_checkpoint_pass(1, tested_out=False)


def _gate_of(gate: Gate, mission_id: str):
    return gate.mission_gate(mission_id)[1]


def test_gating_env_switch(monkeypatch):
    for value in ("off", "0", "false", "No", "disabled"):
        monkeypatch.setenv("CKA_GATING", value)
        assert not gating_enabled()
    monkeypatch.setenv("CKA_GATING", "on")
    assert gating_enabled()
    monkeypatch.delenv("CKA_GATING")
    assert gating_enabled(), "gating defaults to on"


def test_fresh_learner_sees_only_chapter_1_and_missions_in_order(gated):
    gate = Gate(ProgressDB())
    sections = gate.sections()
    assert sections[0].unlocked and not sections[0].cleared
    assert all(not s.unlocked for s in sections[1:])
    assert "Finish Chapter 1: 4 missions left, quiz 80% needed, checkpoint pending" in sections[1].lock_reason

    gate.check_start(CH1[0])
    with pytest.raises(GatingError, match="Complete '01-imperative-launchpad' first"):
        gate.check_start(CH1[1])
    with pytest.raises(GatingError, match="Chapter 2 is locked. Finish Chapter 1"):
        gate.check_start("02-manual-node-selector")
    with pytest.raises(GatingError, match="Before the checkpoint"):
        gate.check_start(CH1_CP)


def test_completing_a_mission_and_its_microcheck_opens_the_next_one(gated):
    db = ProgressDB()
    _complete(db, CH1[0], microcheck=False)
    with pytest.raises(GatingError, match="cka microcheck 01-imperative-launchpad"):
        Gate(db).check_start(CH1[1])
    db.record_microcheck_attempt(CH1[0], passed=True)
    Gate(db).check_start(CH1[1])


def test_microcheck_blocks_next_mission_until_both_answers_correct(gated, monkeypatch):
    items = [
        QuizQuestion(prompt="q1?", options=["x", "y", "z"], answer_index=0, explanation="e", see="The core object model"),
        QuizQuestion(prompt="q2?", options=["x", "y", "z"], answer_index=2, explanation="e", see="The core object model"),
    ]
    monkeypatch.setitem(gating.MICROCHECKS, CH1[0], items)
    db = ProgressDB()
    gate = Gate(db)

    with pytest.raises(GatingError, match="Complete '01-imperative-launchpad' before"):
        gate.open_attempt("microcheck", CH1[0])

    _complete(db, CH1[0], microcheck=False)
    with pytest.raises(GatingError, match="micro-check for '01-imperative-launchpad'"):
        gate.check_start(CH1[1])
    assert "cka microcheck 01-imperative-launchpad" in gate.next_step_after(CH1[0])

    att = gate.open_attempt("microcheck", CH1[0], seed=3)
    right = [LETTERS[q.answer_index] for q in att.questions]
    one_wrong = [right[0], "A" if right[1] != "A" else "B"]
    res = gate.submit_attempt("microcheck", CH1[0], 3, one_wrong)
    assert not res.passed and "Re-read 'The core object model'" in res.feedback[1].review_hint
    with pytest.raises(GatingError):
        gate.check_start(CH1[1])

    assert gate.submit_attempt("microcheck", CH1[0], 3, right).passed
    gate.check_start(CH1[1])
    assert db.get_microchecks()[CH1[0]].attempts == 2


def test_checkpoint_needs_all_missions_and_quiz_at_80_percent(gated):
    db = ProgressDB()
    gate = Gate(db)
    for mid in CH1:
        _complete(db, mid, microcheck=mid != CH1[-1])
    with pytest.raises(GatingError, match="1 micro-check pending"):
        gate.check_start(CH1_CP)
    db.record_microcheck_attempt(CH1[-1], passed=True)
    with pytest.raises(GatingError, match="quiz 80% needed"):
        gate.check_start(CH1_CP)

    att = draw_quiz(1, 9)
    answers = [LETTERS[q.answer_index] for q in att.questions]
    three_of_five = answers[:3] + ["A" if a != "A" else "B" for a in answers[3:]]
    assert not gate.submit_attempt("chapter", "1", 9, three_of_five).passed
    with pytest.raises(GatingError, match=r"quiz 80% needed \(best 60%\)"):
        gate.check_start(CH1_CP)

    assert gate.submit_attempt("chapter", "1", 9, answers).passed
    gate.check_start(CH1_CP)


def test_section_clears_and_next_chapter_needs_spaced_review(gated):
    db = ProgressDB()
    gate = Gate(db)
    _clear_ch1(db, gate)
    s1, s2 = gate.sections()[:2]
    assert s1.cleared and s2.unlocked
    assert db.get_section_progress()[1].cleared_at, "clearing is persisted"

    with pytest.raises(GatingError, match="cka review 2"):
        gate.check_start("02-manual-node-selector")
    att = draw_review(2, 4)
    right = [LETTERS[q.answer_index] for q in att.questions]
    assert gate.submit_attempt("review", "2", 4, right[:2] + ["A" if right[2] != "A" else "B"]).passed
    gate.check_start("02-manual-node-selector")


def test_cleared_is_sticky_when_new_missions_appear(gated):
    db = ProgressDB()
    gate = Gate(db)
    _clear_ch1(db, gate)
    gate.sections()
    extra = load_missions()[0].model_copy(update={"id": "01-brand-new", "order": 4})
    later = Gate(db, missions=[*load_missions(), extra])
    assert later.sections()[0].cleared
    later.check_start("01-brand-new")


def _verify_checkpoint(runner: LabRunner, mission_id: str):
    mission = next(m for m in load_missions() if m.id == mission_id)
    passing = [ObjectiveResult(id=o.id, description=o.description, passed=True, message="ok") for o in mission.objectives]
    with patch("cka_labs.runner.is_cluster_reachable", return_value=True), patch(
        "cka_labs.runner.evaluate_objectives", return_value=passing
    ):
        return runner.verify_mission(mission_id)


def test_checkpoint_only_counts_when_unassisted(gated):
    db = ProgressDB()
    runner = LabRunner(db=db)
    for mid in CH1:
        _complete(db, mid)
    _pass_quiz(runner.gate, 1)

    db.set_active_mission(CH1_CP)
    db.unlock_hint(CH1_CP, 1)
    res = _verify_checkpoint(runner, CH1_CP)
    assert res.passed and "does not clear the section" in res.next_step
    assert not runner.gate.sections()[0].cleared

    db.set_active_mission(CH1_CP)  # a fresh attempt resets the assisted flag
    res = _verify_checkpoint(runner, CH1_CP)
    assert res.passed and "Chapter 1 cleared" in res.next_step
    sp = db.get_section_progress()[1]
    assert sp.checkpoint_passed_at and not sp.tested_out and sp.cleared_at


def test_forced_mentor_marks_checkpoint_attempt_assisted(gated):
    db = ProgressDB()
    runner = LabRunner(db=db)
    db.set_active_mission(CH1_CP)
    with patch("cka_labs.runner.is_cluster_reachable", return_value=True), patch(
        "cka_labs.runner.evaluate_objectives", return_value=[]
    ):
        runner.mentor(CH1_CP, force=True)
    assert not db.is_attempt_unassisted(CH1_CP)


def test_test_out_clears_missions_requirement_without_completing_them(gated):
    db = ProgressDB()
    runner = LabRunner(db=db)
    with pytest.raises(GatingError):
        runner.gate.check_start(CH1_CP)
    runner.gate.check_start(CH1_CP, testout=True)
    with pytest.raises(GatingError, match="not a checkpoint"):
        runner.gate.check_start(CH1[0], testout=True)

    db.set_active_mission(CH1_CP)
    _verify_checkpoint(runner, CH1_CP)
    s1 = runner.gate.sections()[0]
    assert s1.tested_out and s1.checkpoint_passed and not s1.cleared, "quiz is still required"
    assert all(g.skipped for g in s1.missions if not g.checkpoint)
    assert not any(db.get_mission_progress(mid).completed for mid in CH1), "skipped missions are not completed"
    assert db.get_profile(1).completed_count == 1

    _pass_quiz(runner.gate, 1)
    s1, s2 = runner.gate.sections()[:2]
    assert s1.cleared and s2.unlocked
    runner.gate.check_start(CH1[2])  # tested-out chapters stay fully replayable


def test_runner_refuses_locked_mission_before_touching_the_cluster(gated):
    runner = LabRunner(db=ProgressDB())
    with patch("cka_labs.runner.is_cluster_reachable", side_effect=AssertionError("cluster touched")):
        with pytest.raises(GatingError, match="Chapter 2 is locked"):
            runner.start_mission("02-manual-node-selector")


def test_gating_off_unlocks_everything():
    gate = Gate(ProgressDB())
    assert not gate.enforce
    gate.check_start("09-checkpoint-troubleshooting")
    assert all(g.unlocked for s in gate.sections() for g in s.missions)
    assert LabRunner(db=ProgressDB(), enforce_gating=False).gate.enforce is False


def test_active_mission_and_legacy_progress_are_never_locked(gated):
    db = ProgressDB()
    ch5 = [m.id for m in load_missions() if m.chapter == 5]
    # Mid-mission when gating arrived: the active mission stays playable (reset/check) in a locked chapter.
    db.set_active_mission(ch5[1])
    gate = Gate(db)
    assert not gate.section(5).unlocked
    gate.check_start(ch5[1])
    with pytest.raises(GatingError, match="Chapter 5 is locked"):
        gate.check_start(ch5[0])
    # A chapter where the learner already completed a mission stays open; finished work stays replayable.
    _complete(db, ch5[1], microcheck=False)
    db.set_active_mission(None)
    assert gate.section(5).unlocked
    gate.check_start(ch5[1])


def test_migration_on_pre_gating_db_keeps_progress_and_grandfathers_microchecks(tmp_path: Path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE state (id INTEGER PRIMARY KEY CHECK (id = 1), active_mission_id TEXT, active_started_at TEXT,
            total_xp INTEGER NOT NULL DEFAULT 0, streak_days INTEGER NOT NULL DEFAULT 0, last_activity_date TEXT);
        INSERT INTO state (id, active_mission_id, total_xp) VALUES (1, '01-namespace-labels', 250);
        CREATE TABLE mission_progress (mission_id TEXT PRIMARY KEY, completed INTEGER NOT NULL DEFAULT 0,
            best_score_pct INTEGER NOT NULL DEFAULT 0, best_time_seconds INTEGER, attempts INTEGER NOT NULL DEFAULT 0,
            hints_unlocked TEXT NOT NULL DEFAULT '[]', xp_earned INTEGER NOT NULL DEFAULT 0, completed_at TEXT);
        INSERT INTO mission_progress (mission_id, completed, best_score_pct, attempts, xp_earned, completed_at)
            VALUES ('01-imperative-launchpad', 1, 100, 2, 250, '2026-01-02T00:00:00+00:00');
        """
    )
    conn.commit()
    conn.close()

    db = ProgressDB(path)
    assert db.get_mission_progress("01-imperative-launchpad").completed
    assert db.get_active_mission()[0] == "01-namespace-labels"
    mc = db.get_microchecks()["01-imperative-launchpad"]
    assert mc.source == "legacy" and mc.passed_at == "2026-01-02T00:00:00+00:00"
    assert db.get_section_progress() == {}
    ProgressDB(path)  # re-opening is idempotent
    assert len(db.get_microchecks()) == 1


def test_api_returns_403_for_locked_content(gated):
    client = TestClient(api_app)
    res = client.post("/api/missions/02-manual-node-selector/start")
    assert res.status_code == 403 and "Finish Chapter 1" in res.json()["detail"]
    assert client.post(f"/api/missions/{CH1_CP}/start").status_code == 403
    assert client.get("/api/quiz/3").status_code == 403
    assert client.get(f"/api/microcheck/{CH1[0]}").status_code in (403, 404)

    overview = client.get("/api/overview").json()
    ch1, ch2 = overview["chapters"][:2]
    assert ch1["section"]["unlocked"] and not ch2["section"]["unlocked"]
    assert ch1["missions"][0]["locked"] is False and ch1["missions"][1]["locked"] is True
    assert overview["profile"]["gating"] is True


def test_api_quiz_roundtrip_and_sections(gated):
    client = TestClient(api_app)
    att = client.get("/api/quiz/1", params={"seed": 21}).json()
    assert len(att["questions"]) == 5 and "answer_index" not in str(att)
    right = [LETTERS[q.answer_index] for q in draw_quiz(1, 21).questions]
    res = client.post("/api/quiz/1/submit", json={"seed": 21, "answers": right}).json()
    assert res["passed"] and res["score_pct"] == 100 and res["section"]["quiz_passed"]

    sections = client.get("/api/sections").json()
    assert sections["gating"] is True
    assert sections["sections"][0]["quiz_best_pct"] == 100
    assert sections["sections"][0]["can_test_out"] is True
    assert client.get("/api/quiz/99").status_code == 404
    assert client.post("/api/sections/10/testout").status_code == 404


def test_cli_start_and_sections_show_whats_missing(gated):
    cli = CliRunner()
    res = cli.invoke(cli_app, ["start", "02-manual-node-selector"])
    assert res.exit_code == 1 and "Locked:" in res.stdout and "Finish Chapter 1" in res.stdout
    res = cli.invoke(cli_app, ["sections", "1"])
    assert res.exit_code == 0 and "Chapter quiz >= 80%" in res.stdout
    res = cli.invoke(cli_app, ["list", "--chapter", "1"])
    assert "LOCK" in res.stdout and "TODO" in res.stdout
