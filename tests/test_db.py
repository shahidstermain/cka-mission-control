from pathlib import Path
from cka_labs.db import ProgressDB, compute_rank


def test_compute_rank_progression():
    assert compute_rank(0)[0] == "Padawan Pod"
    assert compute_rank(500)[0] == "Replica Ranger"
    assert compute_rank(5000)[0] == "CKA Commander"


def test_db_xp_hint_penalty_and_par_bonus(tmp_path: Path):
    db = ProgressDB(tmp_path / "progress.db")
    db.set_active_mission("01-imperative-launchpad")

    # Unlock tier 2 hint (-10% penalty)
    hints = db.unlock_hint("01-imperative-launchpad", 2)
    assert hints == [2]

    # Pass within par time -> 100 * 0.9 = 90 + 20 par bonus = 110
    delta, bonus = db.record_attempt(
        mission_id="01-imperative-launchpad",
        passed=True,
        score_pct=100,
        base_xp=100,
        par_minutes=5,
        elapsed_seconds=120,
    )
    assert bonus == 20
    assert delta == 110

    profile = db.get_profile(total_missions=24)
    assert profile.total_xp == 110
    assert profile.completed_count == 1
    assert profile.streak_days == 1


def test_pause_freezes_timer_and_resume_continues(tmp_path: Path):
    from datetime import datetime, timedelta, timezone
    import sqlite3

    db = ProgressDB(tmp_path / "progress.db")
    db.set_active_mission("01-imperative-launchpad")

    # Pretend the mission started 90s ago, then pause.
    started = (datetime.now(timezone.utc) - timedelta(seconds=90)).isoformat()
    with sqlite3.connect(tmp_path / "progress.db") as conn:
        conn.execute("UPDATE state SET active_started_at = ? WHERE id = 1", (started,))
    frozen = db.pause_session()
    assert 89 <= frozen <= 95
    assert db.is_paused()
    # A second pause is idempotent and the clock does not advance while paused.
    assert db.pause_session() == frozen
    assert db.get_elapsed_seconds() == frozen

    db.resume_session()
    assert not db.is_paused()
    assert frozen <= db.get_elapsed_seconds() <= frozen + 3


def test_pause_without_active_mission_is_a_noop(tmp_path: Path):
    db = ProgressDB(tmp_path / "progress.db")
    assert db.pause_session() == 0
    assert not db.is_paused()
    assert db.resume_session() == 0


def test_failed_check_counter_resets_per_mission(tmp_path: Path):
    db = ProgressDB(tmp_path / "progress.db")
    db.set_active_mission("01-imperative-launchpad")
    assert db.bump_failed_checks() == 1
    assert db.bump_failed_checks() == 2
    assert db.get_failed_checks() == 2
    db.set_active_mission("01-namespace-labels")
    assert db.get_failed_checks() == 0


def test_failed_checks_column_migrates_on_an_old_database(tmp_path: Path):
    import sqlite3

    path = tmp_path / "old.db"
    ProgressDB(path)
    with sqlite3.connect(path) as conn:
        conn.execute("ALTER TABLE state DROP COLUMN failed_checks")
    db = ProgressDB(path)  # re-opening must re-add the column
    assert db.get_failed_checks() == 0
