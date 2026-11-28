from __future__ import annotations

import os
import signal
import threading
import time
from dataclasses import asdict
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .cheatsheet import CHEATSHEET_SECTIONS
from .db import ProgressDB
from .k8s import get_cluster_power_state, get_cluster_topology, pause_cluster, resume_cluster
from .gating import Gate, GatingError, gating_enabled
from .loader import get_mission_by_id, get_primer_for_chapter, load_missions
from .quizzes import QuizKind
from .readiness import build_readiness
from .runner import LabRunner

app = FastAPI(title="K8s Mission Control API", version="0.2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

WEB_DIST = Path(__file__).resolve().parent.parent / "web" / "dist"


@app.get("/api/overview")
def api_overview() -> dict:
    db = ProgressDB()
    missions = load_missions()
    prog_map = db.get_all_progress()
    profile = db.get_profile(len(missions))
    sections = {s.chapter: s for s in Gate(db, missions=missions).sections()}
    gates = {g.id: g for s in sections.values() for g in s.missions}

    domain_totals: dict[str, dict[str, int]] = {}
    chapters: dict[int, dict] = {}
    for m in missions:
        dom = m.cka_domain
        if dom != "Mixed":
            entry = domain_totals.setdefault(dom, {"total": 0, "completed": 0})
            entry["total"] += 1
            if prog_map.get(m.id) and prog_map[m.id].completed:
                entry["completed"] += 1

        ch = chapters.setdefault(
            m.chapter,
            {
                "chapter": m.chapter,
                "title": m.chapter_title,
                "learn": (primer[0] if (primer := get_primer_for_chapter(m.chapter)) else m.learn),
                "section": sections[m.chapter].to_dict() if m.chapter in sections else None,
                "missions": [],
            },
        )
        p = prog_map.get(m.id)
        g = gates.get(m.id)
        ch["missions"].append(
            {
                "id": m.id,
                "title": m.title,
                "learn": m.learn,
                "cka_domain": m.cka_domain,
                "difficulty": m.difficulty,
                "par_minutes": m.par_minutes,
                "xp": m.xp,
                "exam_mode": m.exam_mode,
                "completed": p.completed if p else False,
                "best_score_pct": p.best_score_pct if p else 0,
                "best_time_seconds": p.best_time_seconds if p else None,
                "checkpoint": m.checkpoint,
                "locked": bool(g and not g.unlocked),
                "lock_reason": g.lock_reason if g else None,
                "skipped": bool(g and g.skipped),
                "microcheck_required": bool(g and g.microcheck_required),
                "microcheck_passed": bool(g and g.microcheck_passed),
            }
        )

    return {
        "profile": {
            **profile.model_dump(),
            "paused": db.is_paused(),
            "elapsed_seconds": db.get_elapsed_seconds(),
            "power_state": get_cluster_power_state(),
            "gating": gating_enabled(),
        },
        "domains": domain_totals,
        "chapters": [chapters[k] for k in sorted(chapters)],
    }


@app.get("/api/readiness")
def api_readiness() -> dict:
    """Exam-weighted readiness score, weakest domain, next mission and a shareable badge."""
    return asdict(build_readiness(load_missions(), ProgressDB().get_all_progress()))


@app.get("/api/missions/{mission_id}")
def api_mission_detail(mission_id: str) -> dict:
    m = get_mission_by_id(mission_id)
    if not m:
        raise HTTPException(status_code=404, detail="Mission not found")
    db = ProgressDB()
    prog = db.get_mission_progress(mission_id)

    # In exam_mode, NO hints are unlocked automatically (not even Tier 1)!
    hints_out = []
    for h in m.hints:
        auto_free = (h.tier == 1) and (not m.exam_mode)
        unlocked = (h.tier in prog.hints_unlocked) or auto_free
        hints_out.append(
            {
                "tier": h.tier,
                "unlocked": unlocked,
                "text": h.text if unlocked else None,
            }
        )

    show_solution = prog.completed or (3 in prog.hints_unlocked and not m.exam_mode)

    return {
        "mission": {
            "id": m.id,
            "chapter": m.chapter,
            "chapter_title": m.chapter_title,
            "title": m.title,
            "learn": m.learn,
            "cka_domain": m.cka_domain,
            "difficulty": m.difficulty,
            "par_minutes": m.par_minutes,
            "xp": m.xp,
            "exam_mode": m.exam_mode,
            "pass_percentage": m.pass_percentage,
            "story": m.story,
            "grading_note": m.grading_note,
            "namespace": m.namespace,
            "objectives": [{"id": o.id, "description": o.description, "weight": o.weight} for o in m.objectives],
            "hints": hints_out,
            "solution_md": m.solution_md if show_solution else None,
        },
        "progress": prog.model_dump(),
    }


@app.post("/api/missions/{mission_id}/start")
def api_start_mission(mission_id: str) -> dict:
    """Start a mission; 403 with what is missing if section gating locks it."""
    runner = LabRunner()
    try:
        runner.gate.check_start(mission_id)
    except GatingError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    if get_cluster_power_state() == "paused":
        resume_cluster()
    try:
        m = runner.start_mission(mission_id)
        return {"ok": True, "mission_id": m.id, "namespace": m.namespace}
    except GatingError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/missions/{mission_id}/reset")
def api_reset_mission(mission_id: str) -> dict:
    runner = LabRunner()
    try:
        m = runner.reset_mission(mission_id)
        return {"ok": True, "mission_id": m.id}
    except GatingError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/missions/{mission_id}/check")
def api_check_mission(mission_id: str) -> dict:
    runner = LabRunner()
    if runner.db.is_paused():
        raise HTTPException(status_code=400, detail="Session is paused. Resume the cluster first.")
    try:
        res = runner.verify_mission(mission_id)
        return res.model_dump()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/missions/{mission_id}/hint/{tier}")
def api_unlock_hint(mission_id: str, tier: int, force: bool = False) -> dict:
    m = get_mission_by_id(mission_id)
    if not m or tier not in (1, 2, 3):
        raise HTTPException(status_code=404, detail="Mission or hint tier not found")
    if m.exam_mode and not force:
        raise HTTPException(
            status_code=403,
            detail="Hints are locked in Exam Mode. Confirm override if you want to forfeit unassisted status.",
        )
    db = ProgressDB()
    unlocked = db.unlock_hint(mission_id, tier)
    h = next(item for item in m.hints if item.tier == tier)
    return {
        "tier": tier,
        "text": h.text,
        "unlocked": unlocked,
        "solution_md": m.solution_md if (tier == 3 and not m.exam_mode) else None,
    }


@app.post("/api/missions/{mission_id}/mentor")
def api_mentor(mission_id: str, force: bool = False) -> dict:
    """Live-cluster-aware coaching; in Exam Mode it only reports pacing unless `force` is set."""
    runner = LabRunner()
    if runner.db.is_paused():
        raise HTTPException(status_code=400, detail="Session is paused. Resume the cluster first.")
    try:
        return asdict(runner.mentor(mission_id, force=force))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/cluster/pause")
def api_cluster_pause() -> dict:
    db = ProgressDB()
    acc = db.pause_session()
    info = pause_cluster(stop_vm=True)
    return {"ok": True, "elapsed_seconds": acc, **info}


@app.post("/api/cluster/resume")
def api_cluster_resume() -> dict:
    db = ProgressDB()
    try:
        info = resume_cluster()
        acc = db.resume_session()
        return {"ok": True, "elapsed_seconds": acc, **info}
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/system/exit")
def api_system_exit() -> dict:
    """Save timer state, hibernate Kind + Podman VM, and gracefully terminate the UI server."""
    db = ProgressDB()
    acc = db.pause_session()
    pause_cluster(stop_vm=True)

    def _shutdown() -> None:
        time.sleep(0.4)
        os.kill(os.getpid(), signal.SIGTERM)

    threading.Thread(target=_shutdown, daemon=True).start()
    return {"ok": True, "elapsed_seconds": acc, "message": "Progress saved, cluster hibernated, UI server exiting."}


@app.get("/api/cluster/topology")
def api_cluster_topology() -> dict:
    return get_cluster_topology()


@app.get("/api/cheatsheet")
def api_cheatsheet() -> list[dict]:
    return CHEATSHEET_SECTIONS


@app.get("/api/learn/{chapter}")
def api_learn_chapter(chapter: int) -> dict:
    """Return the concept primer Markdown for a curriculum chapter."""
    primer = get_primer_for_chapter(chapter)
    if not primer:
        raise HTTPException(status_code=404, detail=f"Primer for chapter {chapter} not found")
    rel_path, content = primer
    return {"chapter": chapter, "path": rel_path, "markdown": content}


# ---------------------------------------------------------------------- section gating
class AttemptSubmission(BaseModel):
    """Answers for a seeded attempt; the server re-derives the questions from `seed` to grade them."""

    seed: int
    answers: list[str]


def _open(kind: QuizKind, key: str, seed: int | None) -> dict:
    try:
        return Gate(ProgressDB()).open_attempt(kind, key, seed).public()
    except GatingError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


def _submit(kind: QuizKind, key: str, body: AttemptSubmission) -> dict:
    gate = Gate(ProgressDB())
    try:
        result = gate.submit_attempt(kind, key, body.seed, body.answers)
    except GatingError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    out = result.model_dump()
    if kind == "microcheck":
        out["next_step"] = gate.next_step_after(key) if result.passed else None
    else:
        section = gate.section(int(key))
        out["section"] = section.to_dict() if section else None
    return out


@app.get("/api/sections")
def api_sections() -> dict:
    """Every chapter's gate: unlocked/cleared, requirement checklist and per-mission lock reasons."""
    return {
        "gating": gating_enabled(),
        "sections": [s.to_dict() for s in Gate(ProgressDB()).sections()],
    }


@app.post("/api/sections/{chapter}/testout")
def api_testout(chapter: int) -> dict:
    """Start the chapter checkpoint cold; an unassisted pass clears the missions requirement."""
    cp = next((m for m in load_missions() if m.chapter == chapter and m.checkpoint), None)
    if not cp:
        raise HTTPException(status_code=404, detail=f"Chapter {chapter} has no checkpoint exam")
    runner = LabRunner()
    try:
        runner.gate.check_start(cp.id, testout=True)
    except GatingError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    if get_cluster_power_state() == "paused":
        resume_cluster()
    try:
        m = runner.start_mission(cp.id, testout=True)
    except GatingError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "mission_id": m.id, "namespace": m.namespace}


@app.get("/api/quiz/{chapter}")
def api_quiz(chapter: int, seed: int | None = None) -> dict:
    """Draw a graded chapter-quiz attempt (no answers included)."""
    return _open("chapter", str(chapter), seed)


@app.post("/api/quiz/{chapter}/submit")
def api_quiz_submit(chapter: int, body: AttemptSubmission) -> dict:
    return _submit("chapter", str(chapter), body)


@app.get("/api/review/{chapter}")
def api_review(chapter: int, seed: int | None = None) -> dict:
    """Draw the spaced-review attempt that opens a chapter's first mission."""
    return _open("review", str(chapter), seed)


@app.post("/api/review/{chapter}/submit")
def api_review_submit(chapter: int, body: AttemptSubmission) -> dict:
    return _submit("review", str(chapter), body)


@app.get("/api/microcheck/{mission_id}")
def api_microcheck(mission_id: str, seed: int | None = None) -> dict:
    """Draw a completed mission's two-question micro-check."""
    return _open("microcheck", mission_id, seed)


@app.post("/api/microcheck/{mission_id}/submit")
def api_microcheck_submit(mission_id: str, body: AttemptSubmission) -> dict:
    return _submit("microcheck", mission_id, body)


if WEB_DIST.exists():
    assets_dir = WEB_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        candidate = WEB_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(WEB_DIST / "index.html")
