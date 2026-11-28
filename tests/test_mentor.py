from cka_labs.loader import get_mission_by_id
from cka_labs.mentor import (
    COACH_BY_CHECK,
    build_report,
    compute_stuck_level,
    locked_report,
)
from cka_labs.models import ObjectiveResult
from cka_labs.verifier import CHECK_REGISTRY


def _results(mission, failing_ids: set[str]) -> list[ObjectiveResult]:
    return [
        ObjectiveResult(
            id=o.id,
            description=o.description,
            passed=o.id not in failing_ids,
            message="live cluster message" if o.id in failing_ids else "ok",
            weight=o.weight,
        )
        for o in mission.objectives
    ]


def test_stuck_level_thresholds():
    assert compute_stuck_level(60, 8, 0)[0] == 0
    # 75% of par OR two failed checks -> slowing down
    assert compute_stuck_level(int(8 * 60 * 0.8), 8, 0)[0] == 1
    assert compute_stuck_level(10, 8, 2)[0] == 1
    # 125% of par OR four failed checks -> stuck
    assert compute_stuck_level(int(8 * 60 * 1.3), 8, 0)[0] == 2
    assert compute_stuck_level(10, 8, 4)[0] == 2
    # 2x par OR six failed checks -> really stuck
    assert compute_stuck_level(8 * 60 * 2, 8, 0)[0] == 3
    assert compute_stuck_level(10, 8, 6)[0] == 3


def test_stuck_reasons_are_human_readable():
    level, reasons = compute_stuck_level(8 * 60, 8, 3)
    assert level >= 1
    assert any("failed checks" in r for r in reasons)
    assert any("par time" in r for r in reasons)


def test_report_focuses_on_first_failing_objective_with_coach_question():
    mission = get_mission_by_id("01-imperative-launchpad")
    failing_id = mission.objectives[1].id
    report = build_report(mission, _results(mission, {failing_id}), 30, 0, [])

    assert not report.passed
    assert report.focus and report.focus["objective_id"] == failing_id
    assert report.focus["cluster_says"] == "live cluster message"
    spec = next(o for o in mission.objectives if o.id == failing_id)
    assert report.focus["ask_yourself"] == COACH_BY_CHECK[spec.check.type]
    assert report.remaining == 1 and report.total == len(mission.objectives)
    # Not stuck yet: no unsolicited hint text
    assert report.free_hint is None and report.stuck_level == 0
    assert report.next_hint_tier == 1


def test_free_tier1_hint_only_surfaces_when_stuck():
    mission = get_mission_by_id("01-imperative-launchpad")
    results = _results(mission, {mission.objectives[0].id})
    stuck = build_report(mission, results, 0, 4, [])
    assert stuck.stuck_level == 2
    assert stuck.free_hint == mission.hints[0].text
    # Tier 2/3 content is never pushed by the Mentor.
    assert all(h.text != stuck.free_hint for h in mission.hints[1:])


def test_passing_mission_reports_done():
    mission = get_mission_by_id("01-imperative-launchpad")
    report = build_report(mission, _results(mission, set()), 10, 0, [])
    assert report.passed and report.focus is None and report.remaining == 0


def test_next_hint_skips_unlocked_tiers():
    mission = get_mission_by_id("01-imperative-launchpad")
    results = _results(mission, {mission.objectives[0].id})
    report = build_report(mission, results, 10, 0, [1, 2])
    assert report.next_hint_tier == 3 and report.next_hint_cost == "-25% XP"
    done = build_report(mission, results, 10, 0, [1, 2, 3])
    assert done.next_hint_tier is None


def test_exam_mode_mentor_is_locked_and_reveals_nothing():
    mission = get_mission_by_id("11-cka-mock-exam-1")
    report = locked_report(mission, 600, 2)
    assert report.locked and report.focus is None and report.ladder == []
    assert report.free_hint is None


def test_every_check_type_has_a_coach_question():
    assert set(CHECK_REGISTRY) <= set(COACH_BY_CHECK), "add a Socratic question for each new check type"
