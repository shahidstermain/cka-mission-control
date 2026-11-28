from pathlib import Path
from cka_labs.loader import load_missions
from cka_labs.verifier import CHECK_REGISTRY


def test_all_missions_load_and_validate():
    missions = load_missions()
    # 29 curriculum missions + 2 full 120m mock exams = 31 missions
    assert len(missions) >= 28
    ids = [m.id for m in missions]
    assert len(ids) == len(set(ids)), "Duplicate mission IDs found"

    for m in missions:
        assert len(m.hints) == 3
        assert [h.tier for h in m.hints] == [1, 2, 3]
        assert len(m.objectives) >= 1
        assert m.solution_script.strip(), f"Missing solution_script in {m.id}"
        for obj in m.objectives:
            assert obj.check.type in CHECK_REGISTRY, f"Unknown check {obj.check.type} in {m.id}"
        assert m.solution_md.strip()
