from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from cka_labs.cli import app
from cka_labs.db import ProgressDB
from cka_labs.loader import get_mission_by_id, get_primer_for_chapter
from cka_labs.quizzes import (
    QUIZ_DRAW,
    QUIZZES,
    draw_quiz,
    draw_review,
    get_quiz,
    grade_attempt,
    normalize_choice,
)

runner = CliRunner()
LETTERS = "ABCDE"


def _perfect(attempt) -> list[str]:
    return [LETTERS[q.answer_index] for q in attempt.questions]


def test_every_chapter_1_to_11_has_a_question_pool():
    assert sorted(QUIZZES) == list(range(1, 12))
    for ch, quiz in QUIZZES.items():
        assert len(quiz.questions) >= 8, f"Chapter {ch} pool needs at least 8 questions"
        prompts = [q.prompt for q in quiz.questions]
        assert len(set(prompts)) == len(prompts), f"Chapter {ch} has duplicate prompts"
        for q in quiz.questions:
            assert 0 <= q.answer_index < len(q.options)
            assert q.prompt.strip() and q.explanation.strip() and q.see
            assert all(opt.strip() for opt in q.options)


def primer_headings(chapter: int) -> set[str]:
    primer = get_primer_for_chapter(chapter)
    assert primer, f"Chapter {chapter} has no primer"
    return {
        line.lstrip("#").strip()
        for line in primer[1].splitlines()
        if line.startswith("## ") or line.startswith("### ")
    }


def test_every_see_pointer_names_a_real_primer_heading():
    for ch, quiz in QUIZZES.items():
        headings = primer_headings(ch)
        for q in quiz.questions:
            assert q.see in headings, f"Chapter {ch} question {q.prompt[:40]!r}: no primer heading {q.see!r}"


def test_quiz_answers_are_not_clustered_on_one_letter():
    """Seeded option shuffling keeps the correct letter spread out across attempts."""
    counts = [0] * 5
    for seed in range(40):
        for q in draw_quiz(6, seed).questions:
            counts[q.answer_index] += 1
    assert max(counts) < 0.5 * sum(counts)


def test_draw_is_deterministic_per_seed_and_varies_across_seeds():
    a, b = draw_quiz(1, 7), draw_quiz(1, 7)
    assert a.model_dump() == b.model_dump()
    assert len(a.questions) == QUIZ_DRAW
    assert len({q.id for q in a.questions}) == QUIZ_DRAW
    variants = {tuple(q.id for q in draw_quiz(1, s).questions) for s in range(20)}
    assert len(variants) > 5
    assert "answer_index" not in str(a.public())


def test_grading_threshold_is_80_percent():
    attempt = draw_quiz(2, 11)
    answers = _perfect(attempt)
    assert grade_attempt(attempt, answers).passed
    four = answers[:4] + ["A" if answers[4] != "A" else "B"]
    res4 = grade_attempt(attempt, four)
    assert res4.score_pct == 80 and res4.passed
    three = answers[:3] + ["A" if a != "A" else "B" for a in answers[3:]]
    res3 = grade_attempt(attempt, three)
    assert res3.score_pct == 60 and not res3.passed
    missed = [f for f in res3.feedback if not f.correct]
    assert all(f.review_hint and "docs/learn/02-scheduling.md" in f.review_hint for f in missed)


def test_review_draws_only_from_earlier_chapters():
    assert draw_review(1) is None
    for seed in range(10):
        att = draw_review(4, seed)
        assert len(att.questions) == 3 and att.pass_correct == 2
        assert all(q.chapter < 4 for q in att.questions)


def test_normalize_choice():
    assert normalize_choice("A", 4) == 0
    assert normalize_choice(" b ", 4) == 1
    assert normalize_choice("4", 4) == 3
    assert normalize_choice("5", 4) is None
    assert normalize_choice("z", 4) is None
    assert normalize_choice("", 4) is None


def test_cli_quiz_is_graded_and_recorded(tmp_path: Path):
    attempt = draw_quiz(1, 42)
    res = runner.invoke(app, ["quiz", "1", "--seed", "42", "--answers", ",".join(_perfect(attempt))])
    assert res.exit_code == 0, res.stdout
    assert "PASSED" in res.stdout and "recorded" in res.stdout
    sp = ProgressDB().get_section_progress()[1]
    assert sp.quiz_attempts == 1 and sp.quiz_best_pct == 100 and sp.quiz_passed_at

    wrong = ["A" if a != "A" else "B" for a in _perfect(attempt)]
    res_bad = runner.invoke(app, ["quiz", "1", "--seed", "42", "--answers", ",".join(wrong)])
    assert res_bad.exit_code == 1
    assert "NOT PASSED" in res_bad.stdout and "Re-read" in res_bad.stdout
    sp = ProgressDB().get_section_progress()[1]
    assert sp.quiz_attempts == 2 and sp.quiz_best_pct == 100 and sp.quiz_passed_at


def test_cli_quiz_show_answers_is_study_mode_and_interactive_grades():
    res_show = runner.invoke(app, ["quiz", "1", "--show-answers"])
    assert res_show.exit_code == 0
    assert "Answer:" in res_show.stdout and "kube-apiserver" in res_show.stdout
    assert 1 not in ProgressDB().get_section_progress()

    attempt = draw_quiz(1, 5)
    res_int = runner.invoke(app, ["quiz", "1", "--seed", "5"], input="\n".join(_perfect(attempt)) + "\n")
    assert res_int.exit_code == 0
    assert f"{QUIZ_DRAW}/{QUIZ_DRAW}" in res_int.stdout


def test_cli_learn_and_start_surface_primer():
    learn_res = runner.invoke(app, ["learn", "1"])
    assert learn_res.exit_code == 0
    assert "Chapter 1 Primer (docs/learn/01-core-concepts.md)" in learn_res.stdout
    assert "kube-apiserver" in learn_res.stdout

    mission = get_mission_by_id("01-imperative-launchpad")
    assert mission is not None
    with patch("cka_labs.cli.get_cluster_power_state", return_value="running"), patch(
        "cka_labs.cli.LabRunner.start_mission", return_value=mission
    ):
        start_res = runner.invoke(app, ["start", "01-imperative-launchpad"])
    assert start_res.exit_code == 0
    assert "docs/learn/01-core-concepts.md" in start_res.stdout
    assert "cka learn 1" in start_res.stdout
