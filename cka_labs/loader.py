from __future__ import annotations

from pathlib import Path
import yaml

from .models import Mission


DEFAULT_MISSIONS_DIR = Path(__file__).resolve().parent.parent / "missions"


def load_missions(missions_dir: Path | None = None) -> list[Mission]:
    root = missions_dir or DEFAULT_MISSIONS_DIR
    missions: list[Mission] = []
    if not root.exists():
        return missions

    for path in sorted(root.rglob("*.yaml")):
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        if not raw:
            continue
        missions.append(Mission.model_validate(raw))

    missions.sort(key=lambda m: (m.chapter, m.order, m.id))
    return missions


def get_mission_by_id(mission_id: str, missions_dir: Path | None = None) -> Mission | None:
    for m in load_missions(missions_dir):
        if m.id == mission_id:
            return m
    return None
