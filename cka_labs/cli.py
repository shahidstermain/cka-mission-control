from __future__ import annotations

import os
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Optional

import typer
import uvicorn
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table

from .cheatsheet import CHEATSHEET_SECTIONS
from .db import ProgressDB
from .k8s import (
    KUBE_CONTEXT,
    NODES,
    WORKSPACE_DIR,
    destroy_cluster,
    ensure_workspace_dir,
    get_cluster_power_state,
    is_cluster_reachable,
    pause_cluster,
    resume_cluster,
    run_kubectl,
)
from .loader import get_mission_by_id, get_primer_for_chapter, load_missions
from .quizzes import ChapterQuiz, get_quiz, grade_quiz, normalize_choice
from .readiness import build_readiness
from .runner import LabRunner

app = typer.Typer(
    name="cka",
    help="K8s Mission Control — Interactive CKA Hands-On Lab Platform",
    no_args_is_help=True,
)
cluster_app = typer.Typer(help="Manage the local 3-node Kind-on-Podman cluster")
app.add_typer(cluster_app, name="cluster")

console = Console()
PROJECT_ROOT = Path(__file__).resolve().parent.parent


def _get_active_or_fail(db: ProgressDB, mission_id: str | None) -> str:
    if mission_id:
        return mission_id
    active, _ = db.get_active_mission()
    if not active:
        console.print("[red]No active mission.[/red] Run [bold]cka list[/bold] and [bold]cka start <id>[/bold].")
        raise typer.Exit(1)
    return active


@cluster_app.command("up")
def cluster_up() -> None:
    """Provision (or start) the 3-node Kind-on-Podman CKA cluster."""
    script = PROJECT_ROOT / "cluster" / "bootstrap.sh"
    res = subprocess.run(["bash", str(script)], check=False)
    if res.returncode != 0:
        raise typer.Exit(res.returncode)


@cluster_app.command("down")
def cluster_down(
    keep_vm: bool = typer.Option(False, "--keep-vm", help="Keep Podman VM running after deleting cluster"),
) -> None:
    """Delete the local cka Kind cluster (and stop Podman VM unless --keep-vm)."""
    destroy_cluster(stop_vm=not keep_vm, log=lambda m: console.print(f"[yellow]-> {m}[/yellow]"))
    console.print("[green]Cluster deleted.[/green]")


@cluster_app.command("pause")
def cluster_pause_cmd() -> None:
    """Alias for 'cka pause'."""
    pause()


@cluster_app.command("resume")
def cluster_resume_cmd() -> None:
    """Alias for 'cka resume'."""
    resume()


@cluster_app.command("status")
def cluster_status() -> None:
    """Show cluster power state, reachability, and node status."""
    power = get_cluster_power_state()
    if power == "paused":
        console.print(
            Panel(
                "[yellow]Cluster is PAUSED (0 GB RAM / 0 CPU in use).[/yellow]\n"
                "Run [bold cyan]cka resume[/bold cyan] to wake the cluster and resume your mission timer.",
                title="Cluster: Hibernated",
                border_style="yellow",
            )
        )
        return
    if not is_cluster_reachable():
        console.print("[red]Cluster 'kind-cka' is NOT reachable.[/red] Run [bold]cka cluster up[/bold].")
        raise typer.Exit(1)
    res = run_kubectl(["get", "nodes", "-o", "wide"], check=False)
    console.print(Panel(res.stdout.strip(), title=f"Cluster: {KUBE_CONTEXT} (Running)", border_style="green"))


@app.command("pause")
def pause(
    keep_vm: bool = typer.Option(False, "--keep-vm", help="Stop Kind containers only, keep Podman VM warm"),
) -> None:
    """Freeze active mission timer and hibernate Kind nodes + Podman VM to save 100% RAM/CPU."""
    db = ProgressDB()
    acc = db.pause_session()
    mins, secs = divmod(acc, 60)
    with console.status("[yellow]Hibernating K8s cluster & Podman VM...[/yellow]"):
        pause_cluster(stop_vm=not keep_vm, log=lambda m: console.print(f"[dim]{m}[/dim]"))
    active_id, _ = db.get_active_mission()
    timer_msg = f"Active mission [cyan]{active_id}[/cyan] frozen at [magenta]{mins}m {secs}s[/magenta]." if active_id else "No active mission timer."
    console.print(
        Panel(
            f"[bold green]Learning session paused cleanly.[/bold green]\n"
            f"{timer_msg}\n"
            f"All cluster pods/ETCD state are preserved on disk; RAM & CPU freed.\n"
            f"Run [bold cyan]cka resume[/bold cyan] whenever you're ready to continue!",
            title="Graceful Pause Complete",
            border_style="green",
        )
    )


@app.command("resume")
def resume() -> None:
    """Wake the Podman VM + Kind cluster and resume your frozen mission timer."""
    db = ProgressDB()
    with console.status("[cyan]Waking Podman VM & 3-node Kind cluster...[/cyan]"):
        try:
            resume_cluster(log=lambda m: console.print(f"[dim]{m}[/dim]"))
        except Exception as exc:
            console.print(f"[red]Resume failed:[/red] {exc}")
            raise typer.Exit(1)
    acc = db.resume_session()
    active_id, _ = db.get_active_mission()
    mins, secs = divmod(acc, 60)
    msg = (
        f"Resumed mission [bold cyan]{active_id}[/bold cyan] from [magenta]{mins}m {secs}s[/magenta]."
        if active_id
        else "Cluster is Ready! Run [bold]cka list[/bold] or [bold]cka start <id>[/bold]."
    )
    console.print(Panel(f"[bold green]Cluster is awake and Ready![/bold green]\n{msg}", border_style="green"))


@app.command("exit")
def exit_session(
    destroy: bool = typer.Option(False, "--destroy", help="Destroy the Kind cluster completely instead of hibernating"),
) -> None:
    """Save progress, hibernate (or --destroy) the cluster & Podman VM, and exit cleanly."""
    db = ProgressDB()
    acc = db.pause_session()
    if destroy:
        destroy_cluster(stop_vm=True, log=lambda m: console.print(f"[yellow]-> {m}[/yellow]"))
        console.print("[bold green]Progress saved, cluster destroyed, and Podman VM stopped. Goodbye![/bold green]")
    else:
        pause_cluster(stop_vm=True, log=lambda m: console.print(f"[dim]{m}[/dim]"))
        mins, secs = divmod(acc, 60)
        console.print(
            Panel(
                f"[bold green]Progress saved & resources released (0 GB RAM active).[/bold green]\n"
                f"Timer frozen at {mins}m {secs}s. Run [bold cyan]cka resume[/bold cyan] next time you study!",
                title="See You Next Session",
                border_style="cyan",
            )
        )


@app.command("ssh")
def ssh_node(
    node: str = typer.Argument("cka-control-plane", help="Node name: cka-control-plane, cka-worker, or cka-worker2"),
) -> None:
    """Open an interactive root shell on a cluster node (mirrors 'ssh <node>' in the CKA exam)."""
    if node not in NODES:
        console.print(f"[red]Unknown node '{node}'.[/red] Choose from: {', '.join(NODES)}")
        raise typer.Exit(1)
    os.execvp("podman", ["podman", "exec", "-it", node, "bash"])


@app.command("env")
def print_env() -> None:
    """Print CKA exam shell aliases & exports (eval \"$(cka env)\")."""
    ensure_workspace_dir()
    console.print(
        "# Run: eval \"$(cka env)\"\n"
        "alias k=kubectl\n"
        "export do='--dry-run=client -o yaml'\n"
        "export now='--force --grace-period=0'\n"
        f"export CKA_WS='{WORKSPACE_DIR}'\n"
        "nssh() { podman exec -it \"${1:-cka-control-plane}\" bash; }\n"
        f"kubectl config use-context {KUBE_CONTEXT} >/dev/null 2>&1 || true"
    )


@app.command("list")
def list_missions(chapter: Optional[int] = typer.Option(None, help="Filter by chapter number")) -> None:
    """List all CKA campaign chapters, missions, and your completion status."""
    db = ProgressDB()
    missions = load_missions()
    prog_map = db.get_all_progress()
    profile = db.get_profile(len(missions))
    paused_tag = " [yellow](PAUSED)[/yellow]" if db.is_paused() else ""

    console.print(
        Panel(
            f"[bold cyan]Rank:[/bold cyan] {profile.rank}   "
            f"[bold yellow]XP:[/bold yellow] {profile.total_xp}   "
            f"[bold green]Completed:[/bold green] {profile.completed_count}/{profile.total_missions}   "
            f"[bold magenta]Streak:[/bold magenta] {profile.streak_days}d{paused_tag}",
            title="NebulaOps SRE Profile",
            border_style="cyan",
        )
    )

    table = Table(show_header=True, header_style="bold magenta")
    table.add_column("Status", width=6, justify="center")
    table.add_column("Ch", width=4, justify="right")
    table.add_column("Mission ID", style="cyan")
    table.add_column("Title")
    table.add_column("CKA Domain")
    table.add_column("Par", width=6, justify="right")
    table.add_column("XP", width=6, justify="right")

    for m in missions:
        if chapter is not None and m.chapter != chapter:
            continue
        p = prog_map.get(m.id)
        mark = "[green]PASS[/green]" if (p and p.completed) else "[dim]TODO[/dim]"
        if profile.active_mission_id == m.id:
            mark = "[yellow]PAUS[/yellow]" if db.is_paused() else "[yellow]ACTV[/yellow]"
        table.add_row(
            mark,
            str(m.chapter),
            m.id,
            m.title,
            m.cka_domain,
            f"{m.par_minutes}m",
            str(m.xp),
        )
    console.print(table)
    console.print(
        "[dim]Learning loop: [bold]cka learn <chapter>[/bold] -> [bold]cka quiz <chapter>[/bold] "
        "-> [bold]cka start <mission-id>[/bold] -> chapter checkpoint exam[/dim]"
    )


@app.command("learn")
def learn(
    chapter: int = typer.Argument(..., min=1, max=11, help="Chapter number (1-11)"),
) -> None:
    """Read the concept primer for a chapter before starting its practice labs."""
    primer = get_primer_for_chapter(chapter)
    if not primer:
        console.print(f"[red]No concept primer found for chapter {chapter}.[/red]")
        raise typer.Exit(1)
    rel_path, content = primer
    console.print(Panel(Markdown(content), title=f"Chapter {chapter} Primer ({rel_path})", border_style="cyan"))
    console.print(
        f"[dim]Next: run [bold]cka quiz {chapter}[/bold] to check understanding, "
        f"or [bold]cka list --chapter {chapter}[/bold] to pick a lab.[/dim]"
    )


def _render_quiz_summary(quiz: ChapterQuiz, raw_choices: list[str]) -> None:
    result = grade_quiz(quiz, raw_choices)
    letters = "ABCDE"
    for item in result.feedback:
        q = quiz.questions[item.index - 1]
        correct_letter = letters[item.correct_index]
        correct_text = q.options[item.correct_index]
        if item.correct:
            status = "[bold green]PASS[/bold green]"
        else:
            sel = letters[item.selected_index] if item.selected_index is not None else "invalid"
            status = f"[bold red]MISS[/bold red] (you chose {sel}; answer: {correct_letter}) {correct_text})"
        console.print(f"Q{item.index}. {status}\n    [dim]{item.explanation}[/dim]")
    color = "green" if result.correct_count == result.total_count else "yellow"
    console.print(
        Panel(
            f"[bold {color}]Quiz score: {result.correct_count}/{result.total_count}[/bold {color}] "
            "(non-graded self-check; does not affect XP or readiness).",
            border_style=color,
        )
    )


@app.command("quiz")
def quiz(
    chapter: int = typer.Argument(..., min=1, max=11, help="Chapter number (1-11)"),
    answers: Optional[str] = typer.Option(
        None,
        "--answers",
        "-a",
        help="Comma-separated answer letters or numbers (e.g. 'b,c,b,b') for non-interactive checking",
    ),
    show_answers: bool = typer.Option(
        False,
        "--show-answers",
        help="Print all questions, correct answers, and one-line explanations without prompting",
    ),
) -> None:
    """Take a quick non-graded multiple-choice concept check for a chapter."""
    chapter_quiz = get_quiz(chapter)
    if not chapter_quiz:
        console.print(f"[red]No quiz found for chapter {chapter}.[/red]")
        raise typer.Exit(1)

    console.print(
        Panel(
            f"[bold]Chapter {chapter_quiz.chapter}: {chapter_quiz.title}[/bold]  "
            f"({len(chapter_quiz.questions)} questions · non-graded self-check)",
            title="Concept Quiz",
            border_style="cyan",
        )
    )
    letters = "ABCDE"

    if show_answers:
        for idx, q in enumerate(chapter_quiz.questions, 1):
            console.print(f"\n[bold]Q{idx}.[/bold] {q.prompt}")
            for opt_idx, opt in enumerate(q.options):
                marker = "[green]*[/green]" if opt_idx == q.answer_index else " "
                console.print(f"  {marker} {letters[opt_idx]}) {opt}")
            console.print(f"  [green]Answer: {letters[q.answer_index]}[/green] — {q.explanation}")
        return

    if answers is not None:
        raw_choices = [part.strip() for part in answers.split(",")]
        for idx, q in enumerate(chapter_quiz.questions, 1):
            console.print(f"\n[bold]Q{idx}.[/bold] {q.prompt}")
            for opt_idx, opt in enumerate(q.options):
                console.print(f"    {letters[opt_idx]}) {opt}")
        console.print("")
        _render_quiz_summary(chapter_quiz, raw_choices)
        return

    choices: list[str] = []
    for idx, q in enumerate(chapter_quiz.questions, 1):
        console.print(f"\n[bold]Q{idx}.[/bold] {q.prompt}")
        for opt_idx, opt in enumerate(q.options):
            console.print(f"    {letters[opt_idx]}) {opt}")
        while True:
            try:
                raw = typer.prompt(f"Your answer (A-{letters[len(q.options) - 1]})")
            except (EOFError, typer.Abort, KeyboardInterrupt):
                console.print(
                    f"\n[yellow]Interactive input closed.[/yellow] Run [bold]cka quiz {chapter} --show-answers[/bold] "
                    f"or [bold]cka quiz {chapter} --answers b,c,b,b[/bold]."
                )
                return
            choice_idx = normalize_choice(raw, len(q.options))
            if choice_idx is not None:
                choices.append(raw)
                if choice_idx == q.answer_index:
                    console.print(f"  [green]Correct![/green] {q.explanation}")
                else:
                    console.print(
                        f"  [red]Not quite.[/red] Answer is [bold]{letters[q.answer_index]}[/bold]. {q.explanation}"
                    )
                break
            console.print(f"  [yellow]Enter a letter A-{letters[len(q.options) - 1]} (or 1-{len(q.options)}).[/yellow]")

    console.print("")
    _render_quiz_summary(chapter_quiz, choices)


@app.command("start")
def start(mission_id: str) -> None:
    """Restore clean baseline, seed the mission, and display the briefing."""
    ensure_workspace_dir()
    if get_cluster_power_state() == "paused":
        console.print("[yellow]Cluster is currently paused — waking it up first...[/yellow]")
        resume_cluster(log=lambda m: console.print(f"[dim]{m}[/dim]"))

    runner = LabRunner()
    with console.status(f"[cyan]Restoring baseline & seeding '{mission_id}'...[/cyan]") as st:
        try:
            mission = runner.start_mission(mission_id, log=lambda m: st.update(f"[cyan]{m}[/cyan]"))
        except Exception as exc:
            console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(1)

    obj_lines = "\n".join(
        f"  [ ] {f'[{o.weight}pt] ' if mission.exam_mode else ''}{o.description}" for o in mission.objectives
    )
    note_block = f"\n\n[dim italic]Grading note: {mission.grading_note}[/dim italic]" if mission.grading_note else ""
    learn_line = (
        f"\nPrimer: [cyan]{mission.learn}[/cyan] ([dim]cka learn {mission.chapter} · cka quiz {mission.chapter}[/dim])"
        if mission.learn
        else ""
    )
    exam_banner = (
        "\n[bold red]EXAM MODE:[/bold red] Hints & solutions are locked; strict timer enforced!"
        if mission.exam_mode
        else ""
    )
    console.print(
        Panel(
            f"[bold]{mission.title}[/bold]  ([cyan]{mission.cka_domain}[/cyan])\n"
            f"Target Namespace: [yellow]{mission.namespace}[/yellow] (default ns stays 'default' — pass -n!) | "
            f"Par: [magenta]{mission.par_minutes}m[/magenta] | XP: [green]{mission.xp}[/green]"
            f"{learn_line}"
            f"{exam_banner}\n\n"
            f"{mission.story.strip()}{note_block}\n\n"
            f"[bold]Objectives:[/bold]\n{obj_lines}",
            title=f"Mission Started: {mission.id}",
            border_style="red" if mission.exam_mode else "cyan",
        )
    )


@app.command("status")
def status() -> None:
    """Show the currently active mission, pause state, and elapsed time."""
    db = ProgressDB()
    active_id = _get_active_or_fail(db, None)
    mission = get_mission_by_id(active_id)
    elapsed = db.get_elapsed_seconds()
    mins, secs = divmod(elapsed, 60)
    paused_str = " [bold yellow](PAUSED)[/bold yellow]" if db.is_paused() else ""
    console.print(
        Panel(
            f"Active Mission: [bold cyan]{active_id}[/bold cyan] — {mission.title if mission else ''}\n"
            f"Target Namespace: [yellow]{mission.namespace if mission else ''}[/yellow]\n"
            f"Elapsed: [magenta]{mins}m {secs}s[/magenta]{paused_str} (Par: {mission.par_minutes if mission else '?'}m)",
            title="Mission Status",
        )
    )


@app.command("readiness")
def readiness(
    share: bool = typer.Option(False, "--share", help="Print only the Markdown badge to paste into a README or profile"),
) -> None:
    """How ready are you for the real CKA? Exam-weighted score, weakest domain and a shareable badge."""
    report = build_readiness(load_missions(), ProgressDB().get_all_progress())
    if share:
        typer.echo(report.share_markdown)
        return

    table = Table(show_header=True, header_style="bold")
    table.add_column("Domain")
    table.add_column("Exam weight", justify="right")
    table.add_column("Mastery", justify="right")
    table.add_column("Missions", justify="right")
    for d in report.domains:
        color = "green" if d.mastery_pct >= 80 else "yellow" if d.mastery_pct >= 40 else "red"
        table.add_row(d.domain, f"{d.weight}%", f"[{color}]{d.mastery_pct}%[/{color}]", f"{d.completed}/{d.total}")

    lines = [
        f"[bold]CKA readiness: {report.score}%[/bold] · {report.verdict}",
        f"Best mock exam: {report.best_mock_pct}%"
        + (" (passed without hints)" if report.passed_mock_unassisted else ""),
    ]
    if report.next_mission_id:
        lines.append(f"Next up: [cyan]cka start {report.next_mission_id}[/cyan] ({report.next_mission_title})")
    lines.extend(f"[dim]{n}[/dim]" for n in report.notes)
    console.print(Panel("\n".join(lines), title="Readiness", border_style="cyan"))
    console.print(table)
    console.print("\nShare it: [bold]cka readiness --share[/bold] prints a badge for your README or LinkedIn.")


@app.command("hint")
def hint(
    tier: int = typer.Argument(1, min=1, max=3, help="Hint tier (1=Nudge, 2=Pattern -10% XP, 3=Solution -25% XP)"),
    mission_id: Optional[str] = typer.Option(None, help="Mission ID (defaults to active)"),
    force: bool = typer.Option(False, "--force", help="Unlock hint even in Exam Mode"),
) -> None:
    """Unlock a progressive hint for the active mission."""
    db = ProgressDB()
    mid = _get_active_or_fail(db, mission_id)
    mission = get_mission_by_id(mid)
    if not mission:
        console.print(f"[red]Mission '{mid}' not found.[/red]")
        raise typer.Exit(1)
    if mission.exam_mode and not force:
        console.print(
            "[red]Exam Mode is active:[/red] hints are locked during Lightning Labs & Mock Exams.\n"
            "Pass [bold]--force[/bold] if you want to forfeit unassisted status and view the hint."
        )
        raise typer.Exit(1)
    db.unlock_hint(mid, tier)
    h = next((item for item in mission.hints if item.tier == tier), None)
    if h:
        console.print(Panel(h.text, title=f"Hint Tier {tier} ({mid})", border_style="yellow"))


@app.command("mentor")
def mentor(
    mission_id: Optional[str] = typer.Option(None, help="Mission ID (defaults to active)"),
    force: bool = typer.Option(False, "--force", help="Use the Mentor even in Exam Mode (forfeits unassisted status)"),
) -> None:
    """Live coaching: inspects YOUR cluster, finds what's failing, and asks the right question (no XP cost)."""
    runner = LabRunner()
    mid = _get_active_or_fail(runner.db, mission_id)
    if runner.db.is_paused():
        console.print("[yellow]Session is paused. Run 'cka resume' first.[/yellow]")
        raise typer.Exit(1)
    with console.status("[cyan]The Mentor is inspecting your cluster...[/cyan]"):
        try:
            rep = runner.mentor(mid, force=force)
        except Exception as exc:
            console.print(f"[red]Mentor error:[/red] {exc}")
            raise typer.Exit(1)

    meter = "".join("█" if i < rep.stuck_level else "░" for i in range(3))
    reasons = f" ({', '.join(rep.reasons)})" if rep.reasons else ""
    lines = [f"[bold]Stuck-o-meter:[/bold] [yellow]{meter}[/yellow] {rep.stuck_label}{reasons}"]
    if rep.locked:
        lines.append("")
        lines.extend(f"[red]{n}[/red]" for n in rep.notes)
        console.print(Panel("\n".join(lines), title=f"Mentor — {mid}", border_style="red"))
        return
    if rep.passed:
        lines.append("\n[bold green]Every objective passes. Run `cka check` to bank your XP![/bold green]")
    else:
        lines.append(f"\n[bold]Progress:[/bold] {rep.total - rep.remaining}/{rep.total} objectives passing")
        if rep.focus:
            lines.append(f"[bold]Focus:[/bold] {rep.focus['description']}")
            lines.append(f"[bold]Your cluster says:[/bold] [dim]{rep.focus['cluster_says']}[/dim]")
            lines.append(f"[bold cyan]Ask yourself:[/bold cyan] {rep.focus['ask_yourself']}")
        lines.append("\n[bold]Debug ladder:[/bold]")
        lines.extend(f"  {i}. {step}" for i, step in enumerate(rep.ladder, 1))
        if rep.free_hint:
            lines.append(f"\n[bold yellow]Free Tier 1 nudge (you've earned it):[/bold yellow] {rep.free_hint}")
        lines.extend(f"\n[italic]{n}[/italic]" for n in rep.notes)
        if rep.next_hint_tier:
            lines.append(f"[dim]Next hint: `cka hint {rep.next_hint_tier}` ({rep.next_hint_cost})[/dim]")
    console.print(Panel("\n".join(lines), title=f"Mentor — {mid}", border_style="magenta"))


@app.command("check")
def check(mission_id: Optional[str] = typer.Option(None, help="Mission ID (defaults to active)")) -> None:
    """Verify objectives for the active mission and award XP."""
    runner = LabRunner()
    mid = _get_active_or_fail(runner.db, mission_id)
    if runner.db.is_paused():
        console.print("[yellow]Session is paused. Run 'cka resume' before checking.[/yellow]")
        raise typer.Exit(1)
    with console.status(f"[cyan]Verifying mission '{mid}'...[/cyan]"):
        try:
            result = runner.verify_mission(mid)
        except Exception as exc:
            console.print(f"[red]Verification error:[/red] {exc}")
            raise typer.Exit(1)

    table = Table(show_header=True, header_style="bold")
    table.add_column("Result", width=8, justify="center")
    table.add_column("Objective")
    table.add_column("Details")

    for o in result.objectives:
        badge = "[green]PASS[/green]" if o.passed else "[red]FAIL[/red]"
        table.add_row(badge, o.description, o.message)

    console.print(table)
    mins, secs = divmod(result.elapsed_seconds, 60)
    if result.overtime:
        console.print(
            Panel(
                f"[bold red]TIME EXPIRED (OVERTIME)![/bold red] Raw score: {result.score_pct}% in {mins}m {secs}s.\n"
                f"In Exam Mode, you must finish within the time limit. Run [bold]cka reset[/bold] to try again!",
                border_style="red",
            )
        )
        raise typer.Exit(1)
    if result.passed:
        console.print(
            Panel(
                f"[bold green]MISSION ACCOMPLISHED![/bold green] Score: [bold]{result.score_pct}%[/bold] | "
                f"Time: {mins}m {secs}s | XP Gained: [bold yellow]+{result.earned_xp}[/bold yellow]"
                + (f" (includes +{result.par_bonus_xp} Par Speed Bonus!)" if result.par_bonus_xp else ""),
                border_style="green",
            )
        )
    else:
        console.print(
            Panel(
                f"[bold red]Not quite yet.[/bold red] Score: {result.score_pct}% — fix the failing objectives and run [bold]cka check[/bold] again.",
                border_style="red",
            )
        )
        raise typer.Exit(1)


@app.command("solution")
def solution(
    mission_id: Optional[str] = typer.Option(None, help="Mission ID (defaults to active)"),
    reveal: bool = typer.Option(False, "--reveal", help="Reveal solution even before completing an Exam Mode mission"),
) -> None:
    """View the full solution and architectural explanation."""
    db = ProgressDB()
    mid = _get_active_or_fail(db, mission_id)
    mission = get_mission_by_id(mid)
    if not mission:
        raise typer.Exit(1)
    prog = db.get_mission_progress(mid)
    if mission.exam_mode and not prog.completed and not reveal:
        console.print(
            "[red]Solution is locked during Exam Mode until you pass.[/red]\n"
            "Pass [bold]--reveal[/bold] (unlocks Tier 3 hint penalty) if you want to inspect the solution now."
        )
        raise typer.Exit(1)
    if reveal and not prog.completed:
        db.unlock_hint(mid, 3)
    console.print(Panel(Markdown(mission.solution_md), title=f"Solution: {mid}", border_style="blue"))


@app.command("reset")
def reset(mission_id: Optional[str] = typer.Option(None, help="Mission ID (defaults to active)")) -> None:
    """Reset the active mission to a clean baseline + starting state."""
    runner = LabRunner()
    mid = _get_active_or_fail(runner.db, mission_id)
    with console.status(f"[yellow]Resetting mission '{mid}'...[/yellow]") as st:
        runner.reset_mission(mid, log=lambda m: st.update(f"[yellow]{m}[/yellow]"))
    console.print(f"[green]Mission '{mid}' has been reset cleanly.[/green]")


@app.command("selftest")
def selftest(
    mission_id: Optional[str] = typer.Argument(None, help="Specific mission ID (or omit to test ALL missions)"),
    chapter: Optional[int] = typer.Option(None, help="Run selftest only for a specific chapter"),
) -> None:
    """End-to-end automated verification of missions against the live Kind cluster (uses an isolated temp DB)."""
    ensure_workspace_dir()
    missions = load_missions()
    if mission_id:
        missions = [m for m in missions if m.id == mission_id]
    elif chapter is not None:
        missions = [m for m in missions if m.chapter == chapter]

    if not missions:
        console.print("[red]No matching missions found.[/red]")
        raise typer.Exit(1)

    with tempfile.TemporaryDirectory() as tmpdir:
        runner = LabRunner(db=ProgressDB(Path(tmpdir) / "selftest.db"))
        failures: list[tuple[str, str]] = []
        for idx, m in enumerate(missions, 1):
            console.print(f"[bold cyan][{idx}/{len(missions)}] Selftest:[/bold cyan] {m.id} ({m.title})")
            try:
                runner.start_mission(m.id)
                # Verify mission does NOT already pass before applying solution!
                pre = runner.verify_mission(m.id, record=False)
                if pre.passed:
                    failures.append((m.id, "Mission passed BEFORE solution_script ran (broken setup/weak check)!"))
                    console.print(f"  [red]FAIL:[/red] Passed before solution ran!")
                    continue

                env = {**os.environ, "CKA_WS": str(WORKSPACE_DIR)}
                sol = subprocess.run(
                    ["bash", "-euo", "pipefail", "-c", m.solution_script],
                    text=True,
                    capture_output=True,
                    env=env,
                    timeout=180,
                )
                if sol.returncode != 0:
                    msg = (sol.stderr or sol.stdout).strip()[-300:]
                    failures.append((m.id, f"solution_script exited {sol.returncode}: {msg}"))
                    console.print(f"  [red]FAIL (script):[/red] {msg}")
                    continue

                deadline = time.time() + m.selftest_timeout
                last_res = None
                while time.time() < deadline:
                    last_res = runner.verify_mission(m.id, record=False)
                    if last_res.passed:
                        break
                    time.sleep(3)

                if last_res and last_res.passed:
                    console.print(f"  [green]PASS[/green] ({last_res.score_pct}%)")
                else:
                    bad = [f"{o.id}: {o.message}" for o in (last_res.objectives if last_res else []) if not o.passed]
                    failures.append((m.id, "; ".join(bad)))
                    console.print(f"  [red]FAIL (verify):[/red] {'; '.join(bad)}")
            except Exception as exc:
                failures.append((m.id, str(exc)))
                console.print(f"  [red]ERROR:[/red] {exc}")

        runner.restore_baseline()

        if failures:
            console.print(f"\n[bold red]{len(failures)} mission(s) failed selftest:[/bold red]")
            for mid, reason in failures:
                console.print(f" - [bold]{mid}[/bold]: {reason}")
            raise typer.Exit(1)
        console.print(f"\n[bold green]ALL {len(missions)} MISSION(S) PASSED LIVE SELFTEST![/bold green]")


@app.command("cheat")
def cheat(topic: Optional[str] = typer.Argument(None, help="Optional search filter")) -> None:
    """Display the CKA SRE Field Manual cheat sheet."""
    for sec in CHEATSHEET_SECTIONS:
        if topic and topic.lower() not in sec["title"].lower() and not any(
            topic.lower() in i["label"].lower() or topic.lower() in i["cmd"].lower()
            for i in sec["items"]
        ):
            continue
        body = "\n\n".join(f"[bold cyan]{i['label']}[/bold cyan]\n{i['cmd']}" for i in sec["items"])
        console.print(Panel(body, title=sec["title"], border_style="magenta"))


@app.command("ui")
def launch_ui(
    port: int = typer.Option(3847, help="Local port for Mission Control UI"),
    pause_on_exit: bool = typer.Option(
        False,
        "--pause-on-exit",
        help="Automatically pause the Kind cluster & Podman VM when you press Ctrl+C",
    ),
) -> None:
    """Start the K8s Mission Control local web dashboard."""
    console.print(
        f"[bold green]K8s Mission Control UI[/bold green] -> [link=http://localhost:{port}]http://localhost:{port}[/link]\n"
        f"[dim]Tip: Use the 'Pause & Save RAM' or 'Pause & Exit' buttons in the UI (or run 'cka pause') when done studying.[/dim]"
    )
    try:
        uvicorn.run("cka_labs.server:app", host="127.0.0.1", port=port, log_level="warning")
    finally:
        if pause_on_exit and get_cluster_power_state() == "running":
            console.print("\n[yellow]--pause-on-exit set: hibernating cluster & Podman VM...[/yellow]")
            ProgressDB().pause_session()
            pause_cluster(stop_vm=True)
            console.print("[green]Cluster paused (0 GB RAM in use).[/green]")
        elif get_cluster_power_state() == "running":
            console.print(
                "\n[yellow]Note:[/yellow] Your 3-node Kind cluster is still running in the background.\n"
                "Run [bold cyan]cka pause[/bold cyan] (or [bold cyan]cka exit[/bold cyan]) to freeze your timer and reclaim 6 GB RAM!"
            )
