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
from .gating import GATING_ENV, Gate, GatingError, MissionGate, SectionStatus
from .loader import get_mission_by_id, get_primer_for_chapter, load_missions
from .models import Mission
from .quizzes import QuizKind, get_quiz, normalize_choice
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


def _status_mark(gate: MissionGate, active_id: str | None, paused: bool) -> str:
    if active_id == gate.id:
        return "[yellow]PAUS[/yellow]" if paused else "[yellow]ACTV[/yellow]"
    if gate.completed:
        return "[green]PASS[/green]"
    if gate.skipped:
        return "[blue]SKIP[/blue]"
    if not gate.unlocked:
        return "[red]LOCK[/red]"
    return "[dim]TODO[/dim]"


def _section_badge(s: SectionStatus) -> str:
    if s.cleared:
        return "[green]CLEARED[/green]" + (" (tested out)" if s.tested_out else "")
    if not s.unlocked:
        return "[red]LOCKED[/red]"
    return "[yellow]IN PROGRESS[/yellow]"


@app.command("list")
def list_missions(chapter: Optional[int] = typer.Option(None, help="Filter by chapter number")) -> None:
    """List chapters (sections) with lock/clear status, and every mission with your progress."""
    db = ProgressDB()
    gate = Gate(db)
    missions = load_missions()
    by_id = {m.id: m for m in missions}
    profile = db.get_profile(len(missions))
    paused = db.is_paused()
    paused_tag = " [yellow](PAUSED)[/yellow]" if paused else ""
    gating_tag = "" if gate.enforce else f"   [dim]gating off ({GATING_ENV})[/dim]"

    console.print(
        Panel(
            f"[bold cyan]Rank:[/bold cyan] {profile.rank}   "
            f"[bold yellow]XP:[/bold yellow] {profile.total_xp}   "
            f"[bold green]Completed:[/bold green] {profile.completed_count}/{profile.total_missions}   "
            f"[bold magenta]Streak:[/bold magenta] {profile.streak_days}d{paused_tag}{gating_tag}",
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

    for s in gate.sections():
        if chapter is not None and s.chapter != chapter:
            continue
        table.add_section()
        table.add_row(
            "", f"[bold]{s.chapter}[/bold]", f"[bold]{s.title}[/bold]", _section_badge(s), "", "", "", end_section=True
        )
        for g in s.missions:
            m = by_id[g.id]
            title = m.title + (" [dim](checkpoint)[/dim]" if g.checkpoint else "")
            if g.skipped:
                title += " [dim](skipped via test-out)[/dim]"
            table.add_row(
                _status_mark(g, profile.active_mission_id, paused),
                str(m.chapter),
                m.id,
                title,
                m.cka_domain,
                f"{m.par_minutes}m",
                str(m.xp),
            )
    console.print(table)
    console.print(
        "[dim]Section loop: [bold]cka learn <ch>[/bold] -> missions (+ [bold]cka microcheck <id>[/bold]) "
        "-> [bold]cka quiz <ch>[/bold] (80%) -> checkpoint exam (66%, no hints). "
        "Details: [bold]cka sections[/bold][/dim]"
    )


@app.command("sections")
def sections(chapter: Optional[int] = typer.Argument(None, help="Show one chapter's checklist")) -> None:
    """Show each section's gate: what is done and what is still needed to unlock the next chapter."""
    gate = Gate(ProgressDB())
    for s in gate.sections():
        if chapter is not None and s.chapter != chapter:
            continue
        lines = [f"[green]✔[/green] {r.label}" if r.done else f"[red]✘[/red] {r.label}" for r in s.requirements]
        if not s.unlocked and s.lock_reason:
            lines.append(f"\n[dim]{s.lock_reason}[/dim]")
        elif not s.cleared:
            nxt = next((g for g in s.missions if g.unlocked and not g.completed), None)
            if nxt:
                lines.append(f"\n[cyan]Next: cka start {nxt.id}[/cyan]")
            pending = s.microchecks_pending[:1]
            if pending:
                lines.append(f"[cyan]Next: cka microcheck {pending[0]}[/cyan]")
            if s.checkpoint_id and not s.checkpoint_passed:
                lines.append(f"[dim]Already confident? Skip the missions: cka testout {s.chapter}[/dim]")
        console.print(
            Panel(
                "\n".join(lines),
                title=f"Chapter {s.chapter}: {s.title} · {_section_badge(s)}",
                border_style="green" if s.cleared else ("red" if not s.unlocked else "yellow"),
            )
        )
    if not gate.enforce:
        console.print(f"[dim]Gating is off ({GATING_ENV}); every mission can be started.[/dim]")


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


LETTERS = "ABCDE"


def _print_question(idx: int, prompt: str, options: list[str]) -> None:
    console.print(f"\n[bold]Q{idx}.[/bold] {prompt}")
    for opt_idx, opt in enumerate(options):
        console.print(f"    {LETTERS[opt_idx]}) {opt}")


def _run_graded_attempt(kind: QuizKind, key: str, seed: Optional[int], answers: Optional[str], retry_cmd: str) -> None:
    """Present a seeded attempt, collect answers (flag or prompt), grade and persist it."""
    gate = Gate(ProgressDB())
    try:
        attempt = gate.open_attempt(kind, key, seed)
    except (GatingError, LookupError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1)

    need = f"{attempt.pass_correct}/{attempt.total} correct to pass"
    console.print(
        Panel(
            f"[bold]{attempt.title}[/bold]  ({attempt.total} questions · {need} · seed {attempt.seed})",
            title="Knowledge Check (graded)",
            border_style="cyan",
        )
    )
    if answers is not None:
        raw_choices = [part.strip() for part in answers.split(",")]
        for idx, q in enumerate(attempt.questions, 1):
            _print_question(idx, q.prompt, q.options)
    else:
        raw_choices = []
        for idx, q in enumerate(attempt.questions, 1):
            _print_question(idx, q.prompt, q.options)
            while True:
                try:
                    raw = typer.prompt(f"Your answer (A-{LETTERS[len(q.options) - 1]})")
                except (EOFError, typer.Abort, KeyboardInterrupt):
                    console.print(
                        f"\n[yellow]Interactive input closed; nothing was recorded.[/yellow] Re-run with "
                        f"[bold]{retry_cmd} --seed {attempt.seed} --answers a,b,...[/bold]"
                    )
                    return
                if normalize_choice(raw, len(q.options)) is not None:
                    raw_choices.append(raw)
                    break
                console.print(f"  [yellow]Enter a letter A-{LETTERS[len(q.options) - 1]} (or 1-{len(q.options)}).[/yellow]")

    result = gate.submit_attempt(kind, key, attempt.seed, raw_choices)
    console.print("")
    for item in result.feedback:
        if item.correct:
            console.print(f"Q{item.index}. [bold green]PASS[/bold green]  [dim]{item.explanation}[/dim]")
        else:
            console.print(f"Q{item.index}. [bold red]MISS[/bold red]  {item.review_hint or 'Re-read the chapter primer.'}")
    color = "green" if result.passed else "red"
    verdict = "PASSED" if result.passed else "NOT PASSED"
    tail = "" if result.passed else f"\nReview the primer sections above, then retry: [bold]{retry_cmd}[/bold] (new questions/order)."
    console.print(
        Panel(
            f"[bold {color}]{verdict}[/bold {color}]: {result.correct_count}/{result.total_count} "
            f"({result.score_pct}%) · recorded{tail}",
            border_style=color,
        )
    )
    if result.passed and kind != "review":
        found = None
        if kind == "microcheck":
            found = gate.next_step_after(key)
        else:
            s = gate.section(int(key))
            if s and s.cleared:
                found = f"Chapter {s.chapter} cleared!"
            elif s and s.practice_ok and s.checkpoint_id and not s.checkpoint_passed:
                found = f"Next: the checkpoint exam, cka start {s.checkpoint_id}"
            elif s:
                found = s.missing_summary()
        if found:
            console.print(f"[cyan]{found}[/cyan]")
    if not result.passed:
        raise typer.Exit(1)


@app.command("quiz")
def quiz(
    chapter: int = typer.Argument(..., min=1, max=11, help="Chapter number (1-11)"),
    answers: Optional[str] = typer.Option(
        None,
        "--answers",
        "-a",
        help="Comma-separated answers (e.g. 'b,c,a,d,b') for non-interactive grading; pair with --seed",
    ),
    seed: Optional[int] = typer.Option(None, "--seed", help="Reproduce a specific attempt (printed in the header)"),
    show_answers: bool = typer.Option(
        False,
        "--show-answers",
        help="Study mode: print the whole question pool with answers. Never graded or recorded.",
    ),
) -> None:
    """Graded chapter quiz: 5 questions drawn from the chapter pool, 80% clears the quiz requirement."""
    if show_answers:
        pool = get_quiz(chapter)
        if not pool:
            console.print(f"[red]No quiz found for chapter {chapter}.[/red]")
            raise typer.Exit(1)
        console.print(
            Panel(
                f"[bold]Chapter {chapter}: {pool.title}[/bold] ({len(pool.questions)}-question pool · study mode, not recorded)",
                title="Quiz Pool",
                border_style="cyan",
            )
        )
        for idx, q in enumerate(pool.questions, 1):
            _print_question(idx, q.prompt, q.options)
            console.print(f"  [green]Answer: {LETTERS[q.answer_index]}[/green] — {q.explanation}")
        return
    _run_graded_attempt("chapter", str(chapter), seed, answers, f"cka quiz {chapter}")


@app.command("review")
def review(
    chapter: int = typer.Argument(..., min=2, max=11, help="Chapter you are about to start (2-11)"),
    answers: Optional[str] = typer.Option(None, "--answers", "-a", help="Comma-separated answers; pair with --seed"),
    seed: Optional[int] = typer.Option(None, "--seed", help="Reproduce a specific attempt"),
) -> None:
    """Spaced review: 3 questions from earlier chapters; 2 correct opens the chapter's first mission."""
    _run_graded_attempt("review", str(chapter), seed, answers, f"cka review {chapter}")


@app.command("microcheck")
def microcheck(
    mission_id: Optional[str] = typer.Argument(None, help="Completed mission ID (defaults to the active one)"),
    answers: Optional[str] = typer.Option(None, "--answers", "-a", help="Comma-separated answers; pair with --seed"),
    seed: Optional[int] = typer.Option(None, "--seed", help="Reproduce a specific attempt"),
) -> None:
    """Two-question check after a mission; both correct opens the next mission (unlimited retries)."""
    mid = _get_active_or_fail(ProgressDB(), mission_id)
    _run_graded_attempt("microcheck", mid, seed, answers, f"cka microcheck {mid}")


def _start_and_brief(mission_id: str, testout: bool = False) -> None:
    ensure_workspace_dir()
    runner = LabRunner()
    # Check the gate before waking a paused cluster, so a locked mission fails fast.
    try:
        runner.gate.check_start(mission_id, testout=testout)
    except GatingError as exc:
        console.print(f"[red]Locked:[/red] {exc}\n[dim]See what is missing: cka sections[/dim]")
        raise typer.Exit(1)
    if get_cluster_power_state() == "paused":
        console.print("[yellow]Cluster is currently paused — waking it up first...[/yellow]")
        resume_cluster(log=lambda m: console.print(f"[dim]{m}[/dim]"))

    with console.status(f"[cyan]Restoring baseline & seeding '{mission_id}'...[/cyan]") as st:
        try:
            mission = runner.start_mission(mission_id, log=lambda m: st.update(f"[cyan]{m}[/cyan]"), testout=testout)
        except GatingError as exc:
            console.print(f"[red]Locked:[/red] {exc}")
            raise typer.Exit(1)
        except Exception as exc:
            console.print(f"[red]Error:[/red] {exc}")
            raise typer.Exit(1)
    _print_briefing(mission, testout=testout)


@app.command("start")
def start(mission_id: str) -> None:
    """Restore clean baseline, seed the mission, and display the briefing (respects section gating)."""
    _start_and_brief(mission_id)


@app.command("testout")
def testout(chapter: int = typer.Argument(..., min=1, max=9, help="Chapter whose checkpoint to take cold (1-9)")) -> None:
    """Take a chapter's checkpoint exam cold; passing it unassisted clears the missions requirement."""
    cp = next((m for m in load_missions() if m.chapter == chapter and m.checkpoint), None)
    if not cp:
        console.print(f"[red]Chapter {chapter} has no checkpoint exam to test out with.[/red]")
        raise typer.Exit(1)
    console.print(
        f"[bold]Test-out:[/bold] pass [cyan]{cp.id}[/cyan] ({cp.pass_percentage}%+, inside par, no hints/Mentor/solution) "
        f"to skip Chapter {chapter}'s practice missions. Skipped missions earn no XP; the chapter quiz is still required."
    )
    _start_and_brief(cp.id, testout=True)


def _print_briefing(mission: Mission, testout: bool = False) -> None:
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
    if mission.checkpoint:
        exam_banner += (
            f"\n[bold]Checkpoint:[/bold] {mission.pass_percentage}%+ without hints, Mentor or solution clears this"
            + (" requirement (test-out)." if testout else " step of the section gate.")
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
        if rep.diagnostics:
            lines.append("\n[bold red]SRE Flight Recorder (Cluster Diagnostics):[/bold red]")
            for d in rep.diagnostics:
                lines.append(f"  • [bold]{d.get('headline')}[/bold]")
                lines.append(f"    [cyan]Run:[/cyan] {d.get('discovery_command')}")
                lines.append(f"    [dim]{d.get('insight')}[/dim]")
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
        if result.next_step:
            console.print(f"[bold cyan]Next:[/bold cyan] {result.next_step}")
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
        # Section gating never applies to selftest: it must be able to exercise every mission directly.
        runner = LabRunner(db=ProgressDB(Path(tmpdir) / "selftest.db"), enforce_gating=False)
        failures: list[tuple[str, str]] = []
        for idx, m in enumerate(missions, 1):
            console.print(f"[bold cyan][{idx}/{len(missions)}] Selftest:[/bold cyan] {m.id} ({m.title})")
            try:
                runner.start_mission(m.id)
                # Verify mission does NOT already pass before applying solution!
                # Missions that break the API server make verify raise here: that counts as "not passing".
                try:
                    pre = runner.verify_mission(m.id, record=False)
                except RuntimeError as exc:
                    console.print(f"  [dim]pre-check: cluster API unavailable as expected ({exc})[/dim]")
                    pre = None
                if pre and pre.passed:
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
                last_err = ""
                while time.time() < deadline:
                    try:
                        last_res = runner.verify_mission(m.id, record=False)
                    except RuntimeError as exc:
                        last_err = str(exc)
                        time.sleep(3)
                        continue
                    if last_res.passed:
                        break
                    time.sleep(3)
                if last_res is None and last_err:
                    raise RuntimeError(f"cluster never became verifiable after the solution: {last_err}")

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
