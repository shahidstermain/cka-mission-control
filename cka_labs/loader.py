from __future__ import annotations

from pathlib import Path
import yaml

from .models import Mission


DEFAULT_MISSIONS_DIR = Path(__file__).resolve().parent.parent / "missions"
PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_LEARN_DIR = PROJECT_ROOT / "docs" / "learn"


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


def resolve_learn_path(learn_ref: str, project_root: Path | None = None) -> Path | None:
    """Resolve a mission `learn` reference safely inside the project root."""
    if not learn_ref:
        return None
    root = (project_root or PROJECT_ROOT).resolve()
    candidate = (root / learn_ref).resolve()
    if root not in candidate.parents or not candidate.is_file():
        return None
    return candidate


def primer_path_for_chapter(chapter: int, learn_dir: Path | None = None) -> str | None:
    """Return the repo-relative path of a chapter primer (e.g. `docs/learn/06-security.md`), or `None`."""
    directory = learn_dir or DEFAULT_LEARN_DIR
    matches = sorted(directory.glob(f"{chapter:02d}-*.md")) if directory.exists() else []
    if not matches:
        return None
    try:
        return matches[0].resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        return matches[0].as_posix()


def get_primer_for_chapter(chapter: int, learn_dir: Path | None = None) -> tuple[str, str] | None:
    """Return `(repo_relative_path, markdown_text)` for a chapter primer under `docs/learn/`."""
    directory = learn_dir or DEFAULT_LEARN_DIR
    if not directory.exists():
        return None
    matches = sorted(directory.glob(f"{chapter:02d}-*.md"))
    if not matches:
        return None
    target = matches[0]
    try:
        rel = target.resolve().relative_to(PROJECT_ROOT.resolve()).as_posix()
    except ValueError:
        rel = target.as_posix()
    return rel, target.read_text(encoding="utf-8")
