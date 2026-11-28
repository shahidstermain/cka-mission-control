"""Graded knowledge checks: chapter quizzes, spaced-review quizzes and per-mission micro-checks.

Every attempt is generated from an integer seed that picks the questions *and* shuffles option order,
so retakes are not pure memorization. Graders never trust client-side answer keys: they re-derive the
attempt from `(kind, key, seed)` and compare the submitted choices against it.

Question data lives in `quiz_bank.py` (chapter pools) and `microchecks.py` (two questions per mission).
"""

from __future__ import annotations

import random
from typing import Literal

from pydantic import BaseModel

from .loader import primer_path_for_chapter
from .microchecks import MICROCHECKS
from .models import ChapterQuiz, QuizQuestion
from .quiz_bank import QUIZ_POOLS

QuizKind = Literal["chapter", "review", "microcheck"]

QUIZ_PASS_PCT = 80
"""Minimum chapter-quiz score (percent) that counts toward clearing a section."""
QUIZ_DRAW = 5
"""Questions drawn from a chapter pool per attempt."""
REVIEW_DRAW = 3
"""Spaced-review questions drawn from earlier chapters before a new chapter's first mission."""
REVIEW_PASS_CORRECT = 2
"""Correct answers (out of `REVIEW_DRAW`) needed to pass a spaced review."""
MICROCHECK_PASS_CORRECT = 2
"""Micro-checks have two questions and both must be correct."""

# Backwards-compatible name for code that imported the phase-1 dict.
QUIZZES: dict[int, ChapterQuiz] = QUIZ_POOLS


class AttemptQuestion(BaseModel):
    """One question as presented in a specific attempt (options already shuffled)."""

    id: str
    chapter: int
    prompt: str
    options: list[str]
    answer_index: int
    explanation: str
    see: str | None = None


class QuizAttempt(BaseModel):
    """A reproducible quiz attempt. Use `public()` before sending it to a client."""

    kind: QuizKind
    key: str
    seed: int
    title: str
    pass_correct: int
    questions: list[AttemptQuestion]

    @property
    def total(self) -> int:
        return len(self.questions)

    def public(self) -> dict:
        """Attempt payload without answer keys or explanations."""
        return {
            "kind": self.kind,
            "key": self.key,
            "seed": self.seed,
            "title": self.title,
            "pass_correct": self.pass_correct,
            "total": self.total,
            "questions": [
                {"id": q.id, "chapter": q.chapter, "prompt": q.prompt, "options": q.options}
                for q in self.questions
            ],
        }


class QuestionFeedback(BaseModel):
    """Per-question grading result."""

    index: int
    id: str
    prompt: str
    selected_index: int | None
    correct_index: int
    correct: bool
    explanation: str
    see: str | None = None
    primer: str | None = None
    review_hint: str | None = None


class QuizResult(BaseModel):
    """Graded attempt summary."""

    kind: QuizKind
    key: str
    seed: int
    title: str
    correct_count: int
    total_count: int
    score_pct: int
    passed: bool
    feedback: list[QuestionFeedback]


def new_seed() -> int:
    """Return a fresh random attempt seed."""
    return random.SystemRandom().randrange(1, 2**31)


def get_quiz(chapter: int) -> ChapterQuiz | None:
    """Return the full question pool for `chapter`, or `None` if the chapter has no quiz."""
    return QUIZ_POOLS.get(chapter)


def get_microcheck(mission_id: str) -> list[QuizQuestion] | None:
    """Return the two micro-check questions for a mission, or `None` (e.g. checkpoints have none)."""
    return MICROCHECKS.get(mission_id)


def _rng(kind: QuizKind, key: str, seed: int) -> random.Random:
    return random.Random(f"{kind}:{key}:{seed}")


def _present(rng: random.Random, qid: str, chapter: int, q: QuizQuestion) -> AttemptQuestion:
    order = list(range(len(q.options)))
    rng.shuffle(order)
    return AttemptQuestion(
        id=qid,
        chapter=chapter,
        prompt=q.prompt,
        options=[q.options[i] for i in order],
        answer_index=order.index(q.answer_index),
        explanation=q.explanation,
        see=q.see,
    )


def draw_quiz(chapter: int, seed: int | None = None) -> QuizAttempt | None:
    """Draw a graded chapter-quiz attempt (`QUIZ_DRAW` questions from the chapter pool)."""
    quiz = get_quiz(chapter)
    if quiz is None:
        return None
    seed = new_seed() if seed is None else seed
    rng = _rng("chapter", str(chapter), seed)
    picks = sorted(rng.sample(range(len(quiz.questions)), min(QUIZ_DRAW, len(quiz.questions))))
    rng.shuffle(picks)
    questions = [_present(rng, f"c{chapter}q{i + 1}", chapter, quiz.questions[i]) for i in picks]
    total = len(questions)
    pass_correct = -(-total * QUIZ_PASS_PCT // 100)
    return QuizAttempt(
        kind="chapter",
        key=str(chapter),
        seed=seed,
        title=f"Chapter {chapter}: {quiz.title}",
        pass_correct=pass_correct,
        questions=questions,
    )


def draw_review(chapter: int, seed: int | None = None) -> QuizAttempt | None:
    """Draw a spaced-review attempt from chapters before `chapter` (`None` for Chapter 1)."""
    earlier = [(c, i) for c in sorted(QUIZ_POOLS) if c < chapter for i in range(len(QUIZ_POOLS[c].questions))]
    if chapter <= 1 or not earlier:
        return None
    seed = new_seed() if seed is None else seed
    rng = _rng("review", str(chapter), seed)
    picks = rng.sample(earlier, min(REVIEW_DRAW, len(earlier)))
    questions = [_present(rng, f"c{c}q{i + 1}", c, QUIZ_POOLS[c].questions[i]) for c, i in picks]
    return QuizAttempt(
        kind="review",
        key=str(chapter),
        seed=seed,
        title=f"Spaced review before Chapter {chapter}",
        pass_correct=min(REVIEW_PASS_CORRECT, len(questions)),
        questions=questions,
    )


def draw_microcheck(mission_id: str, chapter: int, seed: int | None = None) -> QuizAttempt | None:
    """Draw the micro-check for a completed mission (both questions, shuffled)."""
    items = get_microcheck(mission_id)
    if not items:
        return None
    seed = new_seed() if seed is None else seed
    rng = _rng("microcheck", mission_id, seed)
    order = list(range(len(items)))
    rng.shuffle(order)
    questions = [_present(rng, f"{mission_id}#{i + 1}", chapter, items[i]) for i in order]
    return QuizAttempt(
        kind="microcheck",
        key=mission_id,
        seed=seed,
        title=f"Micro-check: {mission_id}",
        pass_correct=min(MICROCHECK_PASS_CORRECT, len(questions)),
        questions=questions,
    )


def normalize_choice(raw: str, num_options: int) -> int | None:
    """Convert user input (`A`/`a`/`1` .. `D`/`d`/`4`) to a 0-based option index, or `None` if invalid."""
    cleaned = str(raw).strip().lower()
    if not cleaned:
        return None
    if cleaned.isdigit():
        idx = int(cleaned) - 1
        return idx if 0 <= idx < num_options else None
    if len(cleaned) == 1 and "a" <= cleaned <= "z":
        idx = ord(cleaned) - ord("a")
        return idx if 0 <= idx < num_options else None
    return None


def grade_attempt(attempt: QuizAttempt, raw_choices: list[str]) -> QuizResult:
    """Grade learner choices for `attempt`. Wrong answers point back to the primer heading to re-read."""
    feedback: list[QuestionFeedback] = []
    correct_count = 0
    for idx, q in enumerate(attempt.questions):
        raw = raw_choices[idx] if idx < len(raw_choices) else ""
        selected = normalize_choice(raw, len(q.options))
        is_correct = selected == q.answer_index
        correct_count += int(is_correct)
        primer = primer_path_for_chapter(q.chapter)
        hint = None
        if not is_correct and q.see:
            hint = f"Re-read '{q.see}' in {primer}" if primer else f"Re-read '{q.see}'"
        feedback.append(
            QuestionFeedback(
                index=idx + 1,
                id=q.id,
                prompt=q.prompt,
                selected_index=selected,
                correct_index=q.answer_index,
                correct=is_correct,
                explanation=q.explanation,
                see=q.see,
                primer=primer,
                review_hint=hint,
            )
        )
    total = len(attempt.questions)
    return QuizResult(
        kind=attempt.kind,
        key=attempt.key,
        seed=attempt.seed,
        title=attempt.title,
        correct_count=correct_count,
        total_count=total,
        score_pct=round(100 * correct_count / total) if total else 0,
        passed=total > 0 and correct_count >= attempt.pass_correct,
        feedback=feedback,
    )
