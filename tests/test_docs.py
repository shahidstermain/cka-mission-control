import importlib.util

from cka_labs.loader import PROJECT_ROOT, load_missions

_spec = importlib.util.spec_from_file_location("gen_curriculum", PROJECT_ROOT / "scripts" / "gen_curriculum.py")
gen_curriculum = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gen_curriculum)


def test_generated_docs_are_up_to_date():
    """docs/curriculum.md and every primer's 'Next in Chapter N' list match missions/*.yaml."""
    assert gen_curriculum.main(["--check"]) == 0, "run: python scripts/gen_curriculum.py"


def test_curriculum_counts_and_images():
    missions = load_missions()
    text = gen_curriculum.render_curriculum(missions)
    assert f"{len(missions)} missions" in text
    assert "images/curriculum-roadmap.svg" in text and "images/exam-weights.svg" in text
    for m in missions:
        assert f"`{m.id}`" in text


def test_next_section_lists_labs_in_order_and_the_checkpoint():
    missions = load_missions()
    last = max(m.chapter for m in missions)
    for chapter in range(1, last + 1):
        ms = sorted((m for m in missions if m.chapter == chapter), key=lambda m: m.order)
        section = gen_curriculum.render_next_section(chapter, ms, last)
        positions = [section.index(f"`{m.id}`") for m in ms if not m.checkpoint]
        assert positions == sorted(positions), chapter
        checkpoint = next((m for m in ms if m.checkpoint), None)
        if checkpoint:
            assert f"cka start {checkpoint.id}" in section and f"cka testout {chapter}" in section
        assert ("cka review" in section) == (chapter > 1)
        assert f"cka quiz {chapter}" in section
