from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .models import MicroCheckProgress, MissionProgress, SectionProgress, UserProfile

RANKS = [
    (0, "Padawan Pod"),
    (500, "Replica Ranger"),
    (1200, "Scheduler Tactician"),
    (2200, "RBAC Guardian"),
    (3500, "Cluster Architect"),
    (5000, "CKA Commander"),
]


def compute_rank(xp: int) -> tuple[str, str | None, int | None]:
    current_rank = RANKS[0][1]
    next_rank: str | None = None
    next_xp: int | None = None
    for idx, (threshold, name) in enumerate(RANKS):
        if xp >= threshold:
            current_rank = name
            if idx + 1 < len(RANKS):
                next_rank = RANKS[idx + 1][1]
                next_xp = RANKS[idx + 1][0]
            else:
                next_rank = None
                next_xp = None
    return current_rank, next_rank, next_xp


class ProgressDB:
    def __init__(self, db_path: Path | None = None) -> None:
        if db_path is None:
            env_path = os.environ.get("CKA_DB_PATH")
            if env_path:
                db_path = Path(env_path)
            else:
                db_path = Path.home() / ".cka-mission-control" / "progress.db"
        self.db_path = db_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    active_mission_id TEXT,
                    active_started_at TEXT,
                    paused_at TEXT,
                    accumulated_seconds INTEGER NOT NULL DEFAULT 0,
                    failed_checks INTEGER NOT NULL DEFAULT 0,
                    streak_days INTEGER NOT NULL DEFAULT 0,
                    last_active_date TEXT
                )
                """
            )
            # Migrate older DBs smoothly if columns are missing
            cols = {r["name"] for r in conn.execute("PRAGMA table_info(state)").fetchall()}
            if "paused_at" not in cols:
                conn.execute("ALTER TABLE state ADD COLUMN paused_at TEXT")
            if "accumulated_seconds" not in cols:
                conn.execute("ALTER TABLE state ADD COLUMN accumulated_seconds INTEGER NOT NULL DEFAULT 0")
            if "failed_checks" not in cols:
                conn.execute("ALTER TABLE state ADD COLUMN failed_checks INTEGER NOT NULL DEFAULT 0")
            if "active_assisted" not in cols:
                # 1 once a hint, solution reveal or forced Mentor was used during the active attempt.
                conn.execute("ALTER TABLE state ADD COLUMN active_assisted INTEGER NOT NULL DEFAULT 0")

            conn.execute("INSERT OR IGNORE INTO state (id, streak_days) VALUES (1, 0)")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS mission_progress (
                    mission_id TEXT PRIMARY KEY,
                    completed INTEGER NOT NULL DEFAULT 0,
                    best_score_pct INTEGER NOT NULL DEFAULT 0,
                    best_time_seconds INTEGER,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    hints_unlocked TEXT NOT NULL DEFAULT '[]',
                    xp_earned INTEGER NOT NULL DEFAULT 0,
                    completed_at TEXT
                )
                """
            )
            self._migrate_gating(conn)

    def _migrate_gating(self, conn: sqlite3.Connection) -> None:
        """Additive tables for section gating. Never alters or drops existing data."""
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS section_progress (
                chapter INTEGER PRIMARY KEY,
                quiz_attempts INTEGER NOT NULL DEFAULT 0,
                quiz_best_pct INTEGER NOT NULL DEFAULT 0,
                quiz_passed_at TEXT,
                review_attempts INTEGER NOT NULL DEFAULT 0,
                review_passed_at TEXT,
                checkpoint_passed_at TEXT,
                tested_out INTEGER NOT NULL DEFAULT 0,
                cleared_at TEXT
            )
            """
        )
        had_microchecks = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'mission_microchecks'"
        ).fetchone()
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS mission_microchecks (
                mission_id TEXT PRIMARY KEY,
                attempts INTEGER NOT NULL DEFAULT 0,
                passed_at TEXT,
                source TEXT NOT NULL DEFAULT 'quiz'
            )
            """
        )
        if not had_microchecks:
            # Missions finished before gating existed keep their standing: their micro-check is
            # credited as 'legacy' so existing learners are not sent back through every lab.
            conn.execute(
                """
                INSERT OR IGNORE INTO mission_microchecks (mission_id, passed_at, source)
                SELECT mission_id, COALESCE(completed_at, ?), 'legacy'
                FROM mission_progress WHERE completed = 1
                """,
                (datetime.now(timezone.utc).isoformat(),),
            )

    def set_active_mission(self, mission_id: str | None) -> str:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                """
                UPDATE state
                SET active_mission_id = ?, active_started_at = ?, paused_at = NULL, accumulated_seconds = 0,
                    failed_checks = 0, active_assisted = 0
                WHERE id = 1
                """,
                (mission_id, now if mission_id else None),
            )
        return now

    def mark_active_assisted(self, mission_id: str) -> None:
        """Flag the current attempt of `mission_id` as assisted (hint, solution reveal, forced Mentor)."""
        with self._connect() as conn:
            conn.execute(
                "UPDATE state SET active_assisted = 1 WHERE id = 1 AND active_mission_id = ?",
                (mission_id,),
            )

    def is_attempt_unassisted(self, mission_id: str) -> bool:
        """True when `mission_id` is the active mission and no help was used since it was (re)started."""
        with self._connect() as conn:
            row = conn.execute("SELECT active_mission_id, active_assisted FROM state WHERE id = 1").fetchone()
            return bool(row and row["active_mission_id"] == mission_id and not row["active_assisted"])

    # ------------------------------------------------------------------ section gating
    def get_section_progress(self) -> dict[int, SectionProgress]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM section_progress").fetchall()
        return {
            r["chapter"]: SectionProgress(
                chapter=r["chapter"],
                quiz_attempts=r["quiz_attempts"],
                quiz_best_pct=r["quiz_best_pct"],
                quiz_passed_at=r["quiz_passed_at"],
                review_attempts=r["review_attempts"],
                review_passed_at=r["review_passed_at"],
                checkpoint_passed_at=r["checkpoint_passed_at"],
                tested_out=bool(r["tested_out"]),
                cleared_at=r["cleared_at"],
            )
            for r in rows
        }

    def _ensure_section(self, conn: sqlite3.Connection, chapter: int) -> None:
        conn.execute("INSERT OR IGNORE INTO section_progress (chapter) VALUES (?)", (chapter,))

    def record_quiz_attempt(self, chapter: int, score_pct: int, passed: bool) -> SectionProgress:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            self._ensure_section(conn, chapter)
            conn.execute(
                """
                UPDATE section_progress
                SET quiz_attempts = quiz_attempts + 1,
                    quiz_best_pct = MAX(quiz_best_pct, ?),
                    quiz_passed_at = COALESCE(quiz_passed_at, CASE WHEN ? THEN ? END)
                WHERE chapter = ?
                """,
                (score_pct, int(passed), now, chapter),
            )
        return self.get_section_progress()[chapter]

    def record_review_attempt(self, chapter: int, passed: bool) -> SectionProgress:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            self._ensure_section(conn, chapter)
            conn.execute(
                """
                UPDATE section_progress
                SET review_attempts = review_attempts + 1,
                    review_passed_at = COALESCE(review_passed_at, CASE WHEN ? THEN ? END)
                WHERE chapter = ?
                """,
                (int(passed), now, chapter),
            )
        return self.get_section_progress()[chapter]

    def record_checkpoint_pass(self, chapter: int, tested_out: bool) -> None:
        """Record an unassisted checkpoint pass; `tested_out` when practice missions were skipped."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            self._ensure_section(conn, chapter)
            conn.execute(
                """
                UPDATE section_progress
                SET checkpoint_passed_at = COALESCE(checkpoint_passed_at, ?),
                    tested_out = CASE WHEN checkpoint_passed_at IS NULL THEN ? ELSE tested_out END
                WHERE chapter = ?
                """,
                (now, int(tested_out), chapter),
            )

    def mark_section_cleared(self, chapter: int) -> None:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            self._ensure_section(conn, chapter)
            conn.execute(
                "UPDATE section_progress SET cleared_at = COALESCE(cleared_at, ?) WHERE chapter = ?",
                (now, chapter),
            )

    def get_microchecks(self) -> dict[str, MicroCheckProgress]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM mission_microchecks").fetchall()
        return {
            r["mission_id"]: MicroCheckProgress(
                mission_id=r["mission_id"], attempts=r["attempts"], passed_at=r["passed_at"], source=r["source"]
            )
            for r in rows
        }

    def record_microcheck_attempt(self, mission_id: str, passed: bool) -> MicroCheckProgress:
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO mission_microchecks (mission_id, source) VALUES (?, 'quiz')", (mission_id,)
            )
            conn.execute(
                """
                UPDATE mission_microchecks
                SET attempts = attempts + 1,
                    passed_at = COALESCE(passed_at, CASE WHEN ? THEN ? END)
                WHERE mission_id = ?
                """,
                (int(passed), now, mission_id),
            )
        return self.get_microchecks()[mission_id]

    def bump_failed_checks(self) -> int:
        """Count a failed `cka check` for the active mission (feeds the Mentor's stuck detector)."""
        with self._connect() as conn:
            conn.execute("UPDATE state SET failed_checks = failed_checks + 1 WHERE id = 1")
            row = conn.execute("SELECT failed_checks FROM state WHERE id = 1").fetchone()
            return int(row["failed_checks"]) if row else 0

    def get_failed_checks(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT failed_checks FROM state WHERE id = 1").fetchone()
            return int(row["failed_checks"]) if row else 0

    def pause_session(self) -> int:
        """Freeze the active mission timer so break/offline time never counts against par/exam time."""
        now = datetime.now(timezone.utc)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT active_mission_id, active_started_at, paused_at, accumulated_seconds FROM state WHERE id = 1"
            ).fetchone()
            if not row or not row["active_mission_id"]:
                return 0
            if row["paused_at"]:
                return int(row["accumulated_seconds"] or 0)
            acc = int(row["accumulated_seconds"] or 0)
            if row["active_started_at"]:
                dt = datetime.fromisoformat(row["active_started_at"])
                acc += max(0, int((now - dt).total_seconds()))
            conn.execute(
                "UPDATE state SET paused_at = ?, accumulated_seconds = ?, active_started_at = NULL WHERE id = 1",
                (now.isoformat(), acc),
            )
            return acc

    def resume_session(self) -> int:
        """Resume a paused mission timer from its exact frozen elapsed seconds."""
        now = datetime.now(timezone.utc).isoformat()
        with self._connect() as conn:
            row = conn.execute(
                "SELECT active_mission_id, paused_at, accumulated_seconds FROM state WHERE id = 1"
            ).fetchone()
            if not row or not row["active_mission_id"]:
                return 0
            if row["paused_at"]:
                conn.execute(
                    "UPDATE state SET active_started_at = ?, paused_at = NULL WHERE id = 1",
                    (now,),
                )
            return int(row["accumulated_seconds"] or 0)

    def is_paused(self) -> bool:
        with self._connect() as conn:
            row = conn.execute("SELECT paused_at FROM state WHERE id = 1").fetchone()
            return bool(row and row["paused_at"])

    def get_active_mission(self) -> tuple[str | None, str | None]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT active_mission_id, active_started_at FROM state WHERE id = 1"
            ).fetchone()
            return (row["active_mission_id"], row["active_started_at"]) if row else (None, None)

    def get_elapsed_seconds(self) -> int:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT active_mission_id, active_started_at, paused_at, accumulated_seconds FROM state WHERE id = 1"
            ).fetchone()
            if not row or not row["active_mission_id"]:
                return 0
            acc = int(row["accumulated_seconds"] or 0)
            if row["paused_at"] or not row["active_started_at"]:
                return acc
            dt = datetime.fromisoformat(row["active_started_at"])
            return acc + max(0, int((datetime.now(timezone.utc) - dt).total_seconds()))

    def unlock_hint(self, mission_id: str, tier: int) -> list[int]:
        prog = self.get_mission_progress(mission_id)
        hints = sorted(set(prog.hints_unlocked + [tier]))
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO mission_progress (mission_id, hints_unlocked)
                VALUES (?, ?)
                ON CONFLICT(mission_id) DO UPDATE SET hints_unlocked = excluded.hints_unlocked
                """,
                (mission_id, json.dumps(hints)),
            )
        self.mark_active_assisted(mission_id)
        return hints

    def record_attempt(
        self,
        mission_id: str,
        passed: bool,
        score_pct: int,
        base_xp: int,
        par_minutes: int,
        elapsed_seconds: int,
    ) -> tuple[int, int]:
        prog = self.get_mission_progress(mission_id)
        attempts = prog.attempts + 1

        penalty = 0.0
        if 3 in prog.hints_unlocked:
            penalty = 0.25
        elif 2 in prog.hints_unlocked:
            penalty = 0.10

        par_bonus = 0
        total_for_mission = 0
        if passed:
            effective_base = int(round(base_xp * (1.0 - penalty)))
            if elapsed_seconds > 0 and elapsed_seconds <= par_minutes * 60:
                par_bonus = int(round(base_xp * 0.2))
            total_for_mission = effective_base + par_bonus

        new_xp_earned = max(prog.xp_earned, total_for_mission)
        xp_delta = max(0, new_xp_earned - prog.xp_earned)

        best_score = max(prog.best_score_pct, score_pct)
        best_time = prog.best_time_seconds
        if passed and elapsed_seconds > 0:
            best_time = elapsed_seconds if best_time is None else min(best_time, elapsed_seconds)

        completed = 1 if (prog.completed or passed) else 0
        completed_at = prog.completed_at or (datetime.now(timezone.utc).isoformat() if passed else None)

        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO mission_progress (
                    mission_id, completed, best_score_pct, best_time_seconds,
                    attempts, hints_unlocked, xp_earned, completed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(mission_id) DO UPDATE SET
                    completed = excluded.completed,
                    best_score_pct = excluded.best_score_pct,
                    best_time_seconds = excluded.best_time_seconds,
                    attempts = excluded.attempts,
                    xp_earned = excluded.xp_earned,
                    completed_at = excluded.completed_at
                """,
                (
                    mission_id,
                    completed,
                    best_score,
                    best_time,
                    attempts,
                    json.dumps(prog.hints_unlocked),
                    new_xp_earned,
                    completed_at,
                ),
            )
            if passed:
                self._touch_streak(conn)

        return xp_delta, par_bonus

    def _touch_streak(self, conn: sqlite3.Connection) -> None:
        today = datetime.now(timezone.utc).date()
        row = conn.execute("SELECT streak_days, last_active_date FROM state WHERE id = 1").fetchone()
        if not row:
            return
        last_str = row["last_active_date"]
        streak = row["streak_days"]
        if not last_str:
            streak = 1
        else:
            last_date = datetime.fromisoformat(last_str).date()
            diff = (today - last_date).days
            if diff == 1:
                streak += 1
            elif diff > 1:
                streak = 1
        conn.execute(
            "UPDATE state SET streak_days = ?, last_active_date = ? WHERE id = 1",
            (streak, today.isoformat()),
        )

    def get_mission_progress(self, mission_id: str) -> MissionProgress:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM mission_progress WHERE mission_id = ?", (mission_id,)
            ).fetchone()
            if not row:
                return MissionProgress(mission_id=mission_id)
            return MissionProgress(
                mission_id=row["mission_id"],
                completed=bool(row["completed"]),
                best_score_pct=row["best_score_pct"],
                best_time_seconds=row["best_time_seconds"],
                attempts=row["attempts"],
                hints_unlocked=json.loads(row["hints_unlocked"] or "[]"),
                xp_earned=row["xp_earned"],
                completed_at=row["completed_at"],
            )

    def get_all_progress(self) -> dict[str, MissionProgress]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM mission_progress").fetchall()
            return {
                r["mission_id"]: MissionProgress(
                    mission_id=r["mission_id"],
                    completed=bool(r["completed"]),
                    best_score_pct=r["best_score_pct"],
                    best_time_seconds=r["best_time_seconds"],
                    attempts=r["attempts"],
                    hints_unlocked=json.loads(r["hints_unlocked"] or "[]"),
                    xp_earned=r["xp_earned"],
                    completed_at=r["completed_at"],
                )
                for r in rows
            }

    def get_profile(self, total_missions: int) -> UserProfile:
        all_prog = self.get_all_progress()
        total_xp = sum(p.xp_earned for p in all_prog.values())
        completed_count = sum(1 for p in all_prog.values() if p.completed)
        rank, next_rank, next_xp = compute_rank(total_xp)
        with self._connect() as conn:
            row = conn.execute(
                "SELECT active_mission_id, active_started_at, streak_days, failed_checks FROM state WHERE id = 1"
            ).fetchone()
            return UserProfile(
                total_xp=total_xp,
                rank=rank,
                next_rank=next_rank,
                next_rank_xp=next_xp,
                streak_days=row["streak_days"] if row else 0,
                active_mission_id=row["active_mission_id"] if row else None,
                active_started_at=row["active_started_at"] if row else None,
                failed_checks=row["failed_checks"] if row else 0,
                completed_count=completed_count,
                total_missions=total_missions,
            )
