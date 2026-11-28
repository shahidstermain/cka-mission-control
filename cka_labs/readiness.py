"""CKA readiness: one honest number for "could I pass the exam today?", plus a shareable badge.

The score weights your per-domain mastery by the real CKA exam weights and blends in your best
mock-exam result. Hints reduce the credit a mission is worth, because the exam has none.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from urllib.parse import quote

from .models import Mission, MissionProgress

REPO_URL = "https://github.com/shahidstermain/cka-mission-control"

# Public CKA curriculum weights (percent of the exam).
EXAM_WEIGHTS: dict[str, int] = {
    "Troubleshooting": 30,
    "Cluster Architecture, Installation & Configuration": 25,
    "Services & Networking": 20,
    "Workloads & Scheduling": 15,
    "Storage": 10,
}

# How much of the domain score vs. the best mock exam makes up readiness.
DOMAIN_SHARE = 0.8
MOCK_SHARE = 0.2

CREDIT_UNASSISTED = 1.0
CREDIT_TIER2 = 0.7
CREDIT_TIER3 = 0.4

VERDICTS = [
    (85, "Exam ready"),
    (70, "Almost there"),
    (40, "Getting there"),
    (0, "Building foundations"),
]


@dataclass
class DomainReadiness:
    domain: str
    weight: int
    mastery_pct: int
    completed: int
    total: int


@dataclass
class ReadinessReport:
    score: int
    verdict: str
    domains: list[DomainReadiness]
    best_mock_pct: int
    passed_mock_unassisted: bool
    weakest_domain: str | None
    next_mission_id: str | None
    next_mission_title: str | None
    badge_url: str
    share_markdown: str
    notes: list[str] = field(default_factory=list)


def mission_credit(progress: MissionProgress | None) -> float:
    """Credit a completed mission earns toward its domain, reduced by the strongest hint used."""
    if not progress or not progress.completed:
        return 0.0
    if 3 in progress.hints_unlocked:
        return CREDIT_TIER3
    if 2 in progress.hints_unlocked:
        return CREDIT_TIER2
    return CREDIT_UNASSISTED


def badge_color(score: int) -> str:
    if score >= 85:
        return "brightgreen"
    if score >= 70:
        return "green"
    if score >= 40:
        return "yellow"
    return "orange"


def badge_url(score: int) -> str:
    # shields.io static badge: "-" and "_" must be doubled, "%" must be encoded.
    label = quote("CKA readiness")
    message = quote(f"{score}%")
    return f"https://img.shields.io/badge/{label}-{message}-{badge_color(score)}?logo=kubernetes&logoColor=white"


def _verdict(score: int, passed_mock_unassisted: bool) -> str:
    for threshold, label in VERDICTS:
        if score >= threshold:
            # "Exam ready" also requires having passed a full mock without hints.
            if label == "Exam ready" and not passed_mock_unassisted:
                return "Almost there"
            return label
    return VERDICTS[-1][1]


def build_readiness(missions: list[Mission], progress: dict[str, MissionProgress]) -> ReadinessReport:
    domains: list[DomainReadiness] = []
    domain_score = 0.0
    for domain, weight in EXAM_WEIGHTS.items():
        in_domain = [m for m in missions if m.cka_domain == domain]
        credit = sum(mission_credit(progress.get(m.id)) for m in in_domain)
        mastery = credit / len(in_domain) if in_domain else 0.0
        domain_score += weight * mastery
        domains.append(
            DomainReadiness(
                domain=domain,
                weight=weight,
                mastery_pct=int(round(mastery * 100)),
                completed=sum(1 for m in in_domain if (p := progress.get(m.id)) and p.completed),
                total=len(in_domain),
            )
        )

    mocks = [m for m in missions if m.exam_mode and m.chapter == 11]
    best_mock = max((progress[m.id].best_score_pct for m in mocks if m.id in progress), default=0)
    passed_mock_unassisted = any(mission_credit(progress.get(m.id)) == CREDIT_UNASSISTED for m in mocks)

    score = int(round(DOMAIN_SHARE * domain_score + MOCK_SHARE * best_mock))
    score = max(0, min(100, score))

    # The weakest domain is the one where the most exam points are still on the table.
    gaps = sorted(
        (d for d in domains if d.mastery_pct < 100),
        key=lambda d: d.weight * (100 - d.mastery_pct),
        reverse=True,
    )
    weakest = gaps[0].domain if gaps else None

    next_mission = None
    if weakest:
        next_mission = next(
            (m for m in missions if m.cka_domain == weakest and mission_credit(progress.get(m.id)) < CREDIT_UNASSISTED),
            None,
        )
    if next_mission is None:
        next_mission = next(
            (m for m in missions if mission_credit(progress.get(m.id)) < CREDIT_UNASSISTED),
            None,
        )

    notes: list[str] = []
    if not mocks or best_mock == 0:
        notes.append("Take a Chapter 11 mock exam: it is 20% of your readiness score.")
    if weakest:
        notes.append(f"Most exam points still available in: {weakest}.")
    if score >= 85 and not passed_mock_unassisted:
        notes.append("Pass a mock exam without hints to reach 'Exam ready'.")

    url = badge_url(score)
    return ReadinessReport(
        score=score,
        verdict=_verdict(score, passed_mock_unassisted),
        domains=domains,
        best_mock_pct=best_mock,
        passed_mock_unassisted=passed_mock_unassisted,
        weakest_domain=weakest,
        next_mission_id=next_mission.id if next_mission else None,
        next_mission_title=next_mission.title if next_mission else None,
        badge_url=url,
        share_markdown=f"[![CKA readiness {score}%]({url})]({REPO_URL})",
        notes=notes,
    )
