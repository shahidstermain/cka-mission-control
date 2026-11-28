from pathlib import Path
from unittest.mock import patch

from typer.testing import CliRunner

from cka_labs.cli import app
from cka_labs.loader import get_mission_by_id
from cka_labs.quizzes import QUIZZES, get_quiz, grade_quiz, normalize_choice


runner = CliRunner()


def test_every_chapter_1_to_11_has_valid_quiz():
    assert sorted(QUIZZES) == list(range(1, 12))
    for ch, quiz in QUIZZES.items():
        assert 3 <= len(quiz.questions) <= 5, f"Chapter {ch} quiz must have 3-5 questions"
        for q in quiz.questions:
            assert 0 <= q.answer_index < len(q.options)
            assert q.prompt.strip()
            assert q.explanation.strip()
            assert all(opt.strip() for opt in q.options)


def test_normalize_choice_and_grade_quiz():
    assert normalize_choice("A", 4) == 0
    assert normalize_choice(" b ", 4) == 1
    assert normalize_choice("4", 4) == 3
    assert normalize_choice("5", 4) is None
    assert normalize_choice("z", 4) is None
    assert normalize_choice("", 4) is None

    q1 = get_quiz(1)
    assert q1 is not None
    letters = "ABCD"
    perfect = [letters[q.answer_index] for q in q1.questions]
    res = grade_quiz(q1, perfect)
    assert res.correct_count == len(q1.questions)
    assert res.total_count == len(q1.questions)
    assert all(f.correct for f in res.feedback)

    wrong = ["A" if q.answer_index != 0 else "B" for q in q1.questions]
    res_wrong = grade_quiz(q1, wrong)
    assert res_wrong.correct_count == 0
    assert all(not f.correct and f.explanation for f in res_wrong.feedback)


def test_cli_quiz_answers_flag_and_no_db_write(tmp_path: Path, monkeypatch):
    db_path = tmp_path / "quiz_only.db"
    monkeypatch.setenv("CKA_DB_PATH", str(db_path))

    q1 = get_quiz(1)
    assert q1 is not None
    letters = "ABCD"
    answer_str = ",".join(letters[q.answer_index] for q in q1.questions)

    res = runner.invoke(app, ["quiz", "1", "--answers", answer_str])
    assert res.exit_code == 0
    assert "Core Concepts" in res.stdout
    assert f"Quiz score: {len(q1.questions)}/{len(q1.questions)}" in res.stdout
    assert "non-graded self-check" in res.stdout
    assert not db_path.exists(), "cka quiz must stay non-graded and not touch ProgressDB"


def test_cli_quiz_show_answers_and_interactive():
    res_show = runner.invoke(app, ["quiz", "1", "--show-answers"])
    assert res_show.exit_code == 0
    assert "Answer:" in res_show.stdout
    assert "kube-apiserver" in res_show.stdout

    q1 = get_quiz(1)
    assert q1 is not None
    letters = "ABCD"
    interactive_in = "\n".join(letters[q.answer_index] for q in q1.questions) + "\n"
    res_int = runner.invoke(app, ["quiz", "1"], input=interactive_in)
    assert res_int.exit_code == 0
    assert "Correct!" in res_int.stdout
    assert f"Quiz score: {len(q1.questions)}/{len(q1.questions)}" in res_int.stdout


def test_cli_learn_and_start_surface_primer(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("CKA_DB_PATH", str(tmp_path / "cli.db"))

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
