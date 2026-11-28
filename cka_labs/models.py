from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


CKADomain = Literal[
    "Cluster Architecture, Installation & Configuration",
    "Workloads & Scheduling",
    "Services & Networking",
    "Storage",
    "Troubleshooting",
    "Mixed",
]

Difficulty = Literal["beginner", "intermediate", "advanced", "exam"]


class HintTier(BaseModel):
    tier: Literal[1, 2, 3]
    text: str


class CheckSpec(BaseModel):
    type: str
    params: dict[str, Any] = Field(default_factory=dict)


class Objective(BaseModel):
    id: str
    description: str
    weight: int = 1
    check: CheckSpec
    # Optional Socratic question the Mentor asks when this objective is failing.
    coach: str | None = None


class SetupNodeAction(BaseModel):
    node: str = "cka-control-plane"
    command: str
    # Must be idempotent: the baseline restore runs EVERY mission's cleanup before each start.
    cleanup_command: str | None = None


class SetupSpec(BaseModel):
    namespaces: list[str] = Field(default_factory=list)
    # Executed in this order: node_actions -> extra_commands -> manifests
    node_actions: list[SetupNodeAction] = Field(default_factory=list)
    extra_commands: list[str] = Field(default_factory=list)
    manifests: list[str] = Field(default_factory=list)
    # Files/globs (relative to the lab workspace, ~/.cka-mission-control/workspace) removed on every baseline restore.
    cleanup_workspace: list[str] = Field(default_factory=list)


class ClusterResource(BaseModel):
    """Cluster-scoped object a mission (or its learner) creates; deleted on every baseline restore."""

    kind: str
    name: str


class Mission(BaseModel):
    id: str
    chapter: int
    chapter_title: str
    order: int = 1
    title: str
    learn: str | None = None
    cka_domain: CKADomain
    difficulty: Difficulty = "intermediate"
    par_minutes: int = 8
    xp: int = 150
    exam_mode: bool = False
    # The chapter's gate exam: must be exam_mode and the last mission of its chapter.
    checkpoint: bool = False
    pass_percentage: int = 100
    story: str
    # Honest disclosure when grading is spec-only (e.g. no Ingress controller installed)
    grading_note: str | None = None
    namespace: str
    setup: SetupSpec = Field(default_factory=SetupSpec)
    cluster_resources: list[ClusterResource] = Field(default_factory=list)
    # Files/dirs (relative to the lab workspace) this mission's learner or solution creates.
    # Removed on every baseline restore so a retry never starts with stale artifacts.
    workspace_files: list[str] = Field(default_factory=list)
    objectives: list[Objective] = Field(min_length=1)
    hints: list[HintTier] = Field(min_length=3, max_length=3)
    solution_md: str
    # Reference solution (bash, run on the host) used by `cka selftest` to prove the mission is solvable.
    solution_script: str
    # Seconds `cka selftest` keeps re-checking after the solution (pods pulling images, HPA metrics, etc.)
    selftest_timeout: int = 180


class ObjectiveResult(BaseModel):
    id: str
    description: str
    passed: bool
    message: str
    weight: int = 1


class VerificationResult(BaseModel):
    mission_id: str
    passed: bool
    score_pct: int
    earned_xp: int
    par_bonus_xp: int = 0
    elapsed_seconds: int = 0
    overtime: bool = False
    objectives: list[ObjectiveResult]
    # Learner-facing pointer to what unlocks next (micro-check, quiz, next section), if any.
    next_step: str | None = None


class MissionProgress(BaseModel):
    mission_id: str
    completed: bool = False
    best_score_pct: int = 0
    best_time_seconds: int | None = None
    attempts: int = 0
    hints_unlocked: list[int] = Field(default_factory=list)
    xp_earned: int = 0
    completed_at: str | None = None


class QuizQuestion(BaseModel):
    """A multiple-choice question with a 0-based answer index and a one-line explanation.

    `see` names the primer heading to re-read when the learner answers wrong.
    """

    prompt: str
    options: list[str] = Field(min_length=3, max_length=5)
    answer_index: int = Field(ge=0)
    explanation: str
    see: str | None = None


class ChapterQuiz(BaseModel):
    """A chapter's question pool; each graded attempt draws a subset (see `cka_labs/quizzes.py`)."""

    chapter: int
    title: str
    questions: list[QuizQuestion] = Field(min_length=3)


def Q(prompt: str, options: list[str], answer: str, explanation: str, see: str | None = None) -> QuizQuestion:
    """Compact constructor for question banks; `answer` is the option letter ('a'..'e')."""
    return QuizQuestion(
        prompt=prompt, options=options, answer_index="abcde".index(answer), explanation=explanation, see=see
    )


class SectionProgress(BaseModel):
    """Persisted gate state for one chapter (see `cka_labs/gating.py`)."""

    chapter: int
    quiz_attempts: int = 0
    quiz_best_pct: int = 0
    quiz_passed_at: str | None = None
    review_attempts: int = 0
    review_passed_at: str | None = None
    checkpoint_passed_at: str | None = None
    tested_out: bool = False
    cleared_at: str | None = None


class MicroCheckProgress(BaseModel):
    """Persisted state of a mission's 2-question micro-check. `source` is 'quiz' or 'legacy'."""

    mission_id: str
    attempts: int = 0
    passed_at: str | None = None
    source: str = "quiz"


class UserProfile(BaseModel):
    total_xp: int
    rank: str
    next_rank: str | None
    next_rank_xp: int | None
    streak_days: int
    active_mission_id: str | None
    active_started_at: str | None
    failed_checks: int = 0
    completed_count: int
    total_missions: int
