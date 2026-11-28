"""Section gating: a chapter ("section") must be cleared before the next one opens.

A chapter is CLEARED when:
  1. every practice mission is completed and its micro-check passed (or the chapter was tested out),
  2. the chapter quiz was passed with >= `QUIZ_PASS_PCT` percent, and
  3. the checkpoint exam was passed in exam mode without hints, Mentor or revealed solution
     (Chapters 10 and 11 have no checkpoint: missions + quiz clear them).

Inside an unlocked chapter, missions open in `order`:
  * the first mission of Chapters 2+ needs the spaced-review quiz (earlier chapters) passed,
  * each next mission needs the previous one completed and its micro-check passed,
  * the checkpoint needs all practice missions + the chapter quiz, unless it is started as a test-out.

Never-lose-progress rules: completed missions are always replayable, the active mission is always
allowed, a chapter in which you already completed a mission stays open, and `cleared` is sticky.

Set `CKA_GATING=off` to disable all of this (used by `cka selftest` and the test-suite).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field

from .db import ProgressDB
from .loader import load_missions
from .microchecks import MICROCHECKS
from .models import MicroCheckProgress, Mission, MissionProgress, SectionProgress
from .quiz_bank import QUIZ_POOLS
from .quizzes import (
    QUIZ_PASS_PCT,
    QuizAttempt,
    QuizKind,
    QuizResult,
    draw_microcheck,
    draw_quiz,
    draw_review,
    grade_attempt,
)

GATING_ENV = "CKA_GATING"
_OFF_VALUES = {"off", "0", "false", "no", "disabled"}


def gating_enabled() -> bool:
    """Return False when `CKA_GATING` is set to off/0/false/no/disabled; gating is on by default."""
    return os.environ.get(GATING_ENV, "on").strip().lower() not in _OFF_VALUES


class GatingError(PermissionError):
    """Raised when a learner tries to start content whose section requirements are not met."""


@dataclass
class Requirement:
    label: str
    done: bool


@dataclass
class MissionGate:
    id: str
    title: str
    order: int
    checkpoint: bool
    completed: bool
    microcheck_required: bool
    microcheck_passed: bool
    skipped: bool
    unlocked: bool
    lock_reason: str | None = None


@dataclass
class SectionStatus:
    chapter: int
    title: str
    unlocked: bool
    cleared: bool
    tested_out: bool
    lock_reason: str | None
    missions: list[MissionGate]
    practice_total: int
    practice_done: int
    microchecks_pending: list[str]
    quiz_best_pct: int
    quiz_attempts: int
    quiz_passed: bool
    review_required: bool
    review_passed: bool
    checkpoint_id: str | None
    checkpoint_passed: bool
    requirements: list[Requirement] = field(default_factory=list)

    @property
    def practice_ok(self) -> bool:
        return self.tested_out or (
            self.practice_done == self.practice_total and not self.microchecks_pending
        )

    def missing_summary(self) -> str:
        """Human summary of what is left, e.g. 'Finish Chapter 2: 2 missions left, quiz 80% needed'."""
        parts: list[str] = []
        left = self.practice_total - self.practice_done
        if left and not self.tested_out:
            parts.append(f"{left} mission{'s' if left != 1 else ''} left")
        if self.microchecks_pending and not self.tested_out:
            n = len(self.microchecks_pending)
            parts.append(f"{n} micro-check{'s' if n != 1 else ''} pending")
        if not self.quiz_passed:
            best = f" (best {self.quiz_best_pct}%)" if self.quiz_attempts else ""
            parts.append(f"quiz {QUIZ_PASS_PCT}% needed{best}")
        if self.checkpoint_id and not self.checkpoint_passed:
            parts.append("checkpoint pending")
        return f"Finish Chapter {self.chapter}: " + (", ".join(parts) if parts else "all requirements met")

    def to_dict(self) -> dict:
        return {
            "chapter": self.chapter,
            "title": self.title,
            "unlocked": self.unlocked,
            "cleared": self.cleared,
            "tested_out": self.tested_out,
            "lock_reason": self.lock_reason,
            "practice_total": self.practice_total,
            "practice_done": self.practice_done,
            "microchecks_pending": self.microchecks_pending,
            "quiz_best_pct": self.quiz_best_pct,
            "quiz_attempts": self.quiz_attempts,
            "quiz_passed": self.quiz_passed,
            "quiz_pass_pct": QUIZ_PASS_PCT,
            "review_required": self.review_required,
            "review_passed": self.review_passed,
            "checkpoint_id": self.checkpoint_id,
            "checkpoint_passed": self.checkpoint_passed,
            "can_test_out": bool(self.checkpoint_id) and self.unlocked and not self.cleared,
            "summary": self.missing_summary(),
            "requirements": [{"label": r.label, "done": r.done} for r in self.requirements],
            "missions": [m.__dict__ for m in self.missions],
        }


def _completed(progress: dict[str, MissionProgress], mission_id: str) -> bool:
    p = progress.get(mission_id)
    return bool(p and p.completed)


def _microcheck_ok(checks: dict[str, MicroCheckProgress], mission_id: str) -> bool:
    if mission_id not in MICROCHECKS:
        return True
    c = checks.get(mission_id)
    return bool(c and c.passed_at)


def compute_sections(
    missions: list[Mission],
    progress: dict[str, MissionProgress],
    sections: dict[int, SectionProgress],
    microchecks: dict[str, MicroCheckProgress],
    active_mission_id: str | None = None,
    enforce: bool = True,
) -> list[SectionStatus]:
    """Pure function: derive every chapter's gate state from persisted progress.

    With `enforce=False` every mission is unlocked, but statuses (cleared, quiz, ...) are still reported.
    """
    by_chapter: dict[int, list[Mission]] = {}
    for m in missions:
        by_chapter.setdefault(m.chapter, []).append(m)

    out: list[SectionStatus] = []
    prev_cleared = True
    prev_summary = ""
    for chapter in sorted(by_chapter):
        ms = sorted(by_chapter[chapter], key=lambda m: (m.order, m.id))
        sp = sections.get(chapter) or SectionProgress(chapter=chapter)
        practice = [m for m in ms if not m.checkpoint]
        checkpoint = next((m for m in ms if m.checkpoint), None)
        started = any(_completed(progress, m.id) for m in ms)
        has_quiz = chapter in QUIZ_POOLS

        unlocked = (not enforce) or chapter == min(by_chapter) or prev_cleared or started
        section_lock = None if unlocked else f"Chapter {chapter} is locked. {prev_summary}"

        done = [m for m in practice if _completed(progress, m.id)]
        pending_mc = [m.id for m in done if not _microcheck_ok(microchecks, m.id)]
        quiz_passed = (not has_quiz) or sp.quiz_passed_at is not None
        checkpoint_passed = checkpoint is None or sp.checkpoint_passed_at is not None
        review_required = chapter > min(by_chapter)
        review_passed = sp.review_passed_at is not None or (
            bool(practice) and _completed(progress, practice[0].id)
        )

        status = SectionStatus(
            chapter=chapter,
            title=ms[0].chapter_title,
            unlocked=unlocked,
            cleared=False,
            tested_out=sp.tested_out,
            lock_reason=section_lock,
            missions=[],
            practice_total=len(practice),
            practice_done=len(done),
            microchecks_pending=pending_mc,
            quiz_best_pct=sp.quiz_best_pct,
            quiz_attempts=sp.quiz_attempts,
            quiz_passed=quiz_passed,
            review_required=review_required,
            review_passed=review_passed,
            checkpoint_id=checkpoint.id if checkpoint else None,
            checkpoint_passed=checkpoint_passed,
        )
        status.cleared = sp.cleared_at is not None or (status.practice_ok and quiz_passed and checkpoint_passed)

        reqs: list[Requirement] = []
        if review_required:
            reqs.append(Requirement("Spaced review of earlier chapters (2 of 3 correct)", review_passed))
        reqs.append(
            Requirement(
                f"Complete all {len(practice)} practice missions"
                + (" (tested out)" if sp.tested_out else f" ({len(done)}/{len(practice)})"),
                status.practice_ok,
            )
        )
        if any(m.id in MICROCHECKS for m in practice):
            reqs.append(Requirement("Pass each mission's micro-check", sp.tested_out or not pending_mc))
        if has_quiz:
            best = f", best {sp.quiz_best_pct}%" if sp.quiz_attempts else ""
            reqs.append(Requirement(f"Chapter quiz >= {QUIZ_PASS_PCT}%{best}", quiz_passed))
        if checkpoint:
            reqs.append(
                Requirement(
                    f"Checkpoint exam >= {checkpoint.pass_percentage}%, exam mode, no hints", checkpoint_passed
                )
            )
        status.requirements = reqs

        free = (not enforce) or status.cleared or sp.tested_out
        prev_id: str | None = None
        for m in ms:
            completed = _completed(progress, m.id)
            reason: str | None = None
            if m.id == active_mission_id:
                reason = None
            elif not unlocked:
                reason = section_lock
            elif free or completed:
                reason = None
            elif m.checkpoint:
                if not status.practice_ok or not quiz_passed:
                    reason = (
                        status.missing_summary().replace("Finish", "Before the checkpoint, finish", 1)
                        + f". Or test out: cka testout {chapter}"
                    )
            elif prev_id is None:
                if review_required and not review_passed:
                    reason = f"Pass the spaced review first: cka review {chapter}"
            elif not _completed(progress, prev_id):
                reason = f"Complete '{prev_id}' first"
            elif not _microcheck_ok(microchecks, prev_id):
                reason = f"Pass the micro-check for '{prev_id}' first: cka microcheck {prev_id}"
            status.missions.append(
                MissionGate(
                    id=m.id,
                    title=m.title,
                    order=m.order,
                    checkpoint=m.checkpoint,
                    completed=completed,
                    microcheck_required=m.id in MICROCHECKS,
                    microcheck_passed=_microcheck_ok(microchecks, m.id),
                    skipped=sp.tested_out and not m.checkpoint and not completed,
                    unlocked=reason is None,
                    lock_reason=reason,
                )
            )
            if not m.checkpoint:
                prev_id = m.id

        out.append(status)
        prev_cleared = status.cleared
        prev_summary = status.missing_summary()
    return out


class Gate:
    """Database-backed view of section gating, used by the runner, CLI and API."""

    def __init__(self, db: ProgressDB, enforce: bool | None = None, missions: list[Mission] | None = None):
        self.db = db
        self.enforce = gating_enabled() if enforce is None else enforce
        self._missions = missions

    @property
    def missions(self) -> list[Mission]:
        if self._missions is None:
            self._missions = load_missions()
        return self._missions

    def sections(self) -> list[SectionStatus]:
        """Compute every section and persist newly cleared chapters (clearing is sticky)."""
        active, _ = self.db.get_active_mission()
        result = compute_sections(
            self.missions,
            self.db.get_all_progress(),
            self.db.get_section_progress(),
            self.db.get_microchecks(),
            active_mission_id=active,
            enforce=self.enforce,
        )
        persisted = self.db.get_section_progress()
        for s in result:
            sp = persisted.get(s.chapter)
            if s.cleared and not (sp and sp.cleared_at):
                self.db.mark_section_cleared(s.chapter)
        return result

    def section(self, chapter: int) -> SectionStatus | None:
        return next((s for s in self.sections() if s.chapter == chapter), None)

    def mission_gate(self, mission_id: str) -> tuple[SectionStatus, MissionGate] | None:
        for s in self.sections():
            for m in s.missions:
                if m.id == mission_id:
                    return s, m
        return None

    def check_start(self, mission_id: str, testout: bool = False) -> None:
        """Raise `GatingError` naming what is missing if `mission_id` may not be started now."""
        if not self.enforce:
            return
        found = self.mission_gate(mission_id)
        if not found:
            return
        section, gate = found
        if testout:
            if not gate.checkpoint:
                raise GatingError(f"'{mission_id}' is not a checkpoint; only checkpoints can be used to test out.")
            if not section.unlocked:
                raise GatingError(section.lock_reason or "Locked.")
            return
        if not gate.unlocked:
            raise GatingError(gate.lock_reason or "Locked.")

    def check_quiz(self, chapter: int) -> None:
        """Chapter quizzes and spaced reviews open once their section is unlocked."""
        if not self.enforce:
            return
        s = self.section(chapter)
        if s and not s.unlocked:
            raise GatingError(s.lock_reason or "Locked.")

    def check_microcheck(self, mission_id: str) -> None:
        """A micro-check opens once its mission is completed."""
        if not _completed(self.db.get_all_progress(), mission_id):
            raise GatingError(f"Complete '{mission_id}' before taking its micro-check.")

    # ------------------------------------------------------------------ graded attempts
    def open_attempt(self, kind: QuizKind, key: str, seed: int | None = None) -> QuizAttempt:
        """Return a (seeded) attempt after checking it may be taken now. Raises `GatingError`/`LookupError`."""
        if kind == "chapter":
            chapter = int(key)
            self.check_quiz(chapter)
            attempt = draw_quiz(chapter, seed)
        elif kind == "review":
            chapter = int(key)
            self.check_quiz(chapter)
            attempt = draw_review(chapter, seed)
        else:
            mission = next((m for m in self.missions if m.id == key), None)
            if mission is None:
                raise LookupError(f"Mission '{key}' not found")
            self.check_microcheck(key)
            attempt = draw_microcheck(key, mission.chapter, seed)
        if attempt is None:
            raise LookupError(f"No {kind} quiz exists for '{key}'")
        return attempt

    def submit_attempt(self, kind: QuizKind, key: str, seed: int, answers: list[str]) -> QuizResult:
        """Re-derive the attempt from its seed, grade `answers` and persist the outcome."""
        attempt = self.open_attempt(kind, key, seed)
        result = grade_attempt(attempt, answers)
        if kind == "chapter":
            self.db.record_quiz_attempt(int(key), result.score_pct, result.passed)
        elif kind == "review":
            self.db.record_review_attempt(int(key), result.passed)
        else:
            self.db.record_microcheck_attempt(key, result.passed)
        return result

    def next_step_after(self, mission_id: str) -> str | None:
        """Learner-facing pointer to what to do after `mission_id` passes."""
        found = self.mission_gate(mission_id)
        if not found:
            return None
        section, gate = found
        if gate.microcheck_required and not gate.microcheck_passed:
            return f"Pass the 2-question micro-check to open the next mission: cka microcheck {mission_id}"
        if section.cleared:
            nxt = section.chapter + 1
            if any(s.chapter == nxt for s in self.sections()):
                return f"Chapter {section.chapter} cleared. Chapter {nxt} is unlocked: cka review {nxt}"
            return f"Chapter {section.chapter} cleared."
        if section.practice_ok and not section.quiz_passed:
            return f"All missions done. Take the chapter quiz: cka quiz {section.chapter}"
        if section.practice_ok and section.checkpoint_id and not section.checkpoint_passed:
            return f"Quiz passed. Take the checkpoint exam: cka start {section.checkpoint_id}"
        return None
