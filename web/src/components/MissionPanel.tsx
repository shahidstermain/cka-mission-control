import {
  AlertTriangle,
  BookMarked,
  BookOpen,
  CheckCircle2,
  Compass,
  Info,
  Lightbulb,
  Lock,
  Pause,
  Play,
  RotateCcw,
  Timer,
  XCircle,
} from "lucide-react";
import { fmtClock } from "../api";
import type { CheckResult, MentorReport, MissionDetail, MissionSummary } from "../types";
import type { QuizTarget } from "./QuizPanel";
import MentorCard from "./MentorCard";
import MissionFlow, { type FlowStage } from "./MissionFlow";
import XpLadder from "./XpLadder";

interface Props {
  detail: MissionDetail;
  checkResult: CheckResult | null;
  mentor: MentorReport | null;
  isActive: boolean;
  paused: boolean;
  elapsedSec: number;
  busy: string | null;
  errorMsg: string | null;
  onStart: () => void;
  onCheck: () => void;
  onMentor: () => void;
  onUnlockHint: (tier: number) => void;
  onOpenPrimer: (chapter: number) => void;
  /** Gate state for this mission from the overview (lock reason, micro-check status). */
  summary: MissionSummary | null;
  onOpenQuiz: (target: QuizTarget) => void;
}

const HINT_LABEL: Record<number, string> = {
  1: "Nudge · free",
  2: "Command pattern · −10% XP",
  3: "Full solution · −25% XP",
};

/** Map the learner's current state onto the Start → Fix → Check → Level up loop. */
function flowStage(detail: MissionDetail, checkResult: CheckResult | null, isActive: boolean): FlowStage {
  if (checkResult?.passed) return 3;
  if (!isActive) return detail.progress.completed ? 3 : 0;
  return checkResult ? 2 : 1;
}

export default function MissionPanel(props: Props) {
  const { detail, checkResult, mentor, isActive, paused, elapsedSec, busy, errorMsg } = props;
  const m = detail.mission;
  const parSec = m.par_minutes * 60;
  const overPar = isActive && elapsedSec > parSec;
  const remaining = parSec - elapsedSec;
  const locked = !isActive && (props.summary?.locked ?? false);
  const microPending =
    (props.summary?.completed ?? false) && props.summary?.microcheck_required && !props.summary?.microcheck_passed;

  return (
    <main className="lg:col-span-5 p-5 overflow-y-auto max-h-[calc(100vh-61px)] space-y-5">
      <MissionFlow stage={flowStage(detail, checkResult, isActive)} />
      <section
        className={`p-5 rounded-xl border space-y-3 ${
          m.exam_mode ? "bg-rose-950/20 border-rose-900/60" : "bg-slate-900 border-slate-800"
        }`}
      >
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex items-center gap-2 flex-wrap">
            <span className="text-xs px-2.5 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
              {m.cka_domain}
            </span>
            <span className="text-xs px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 capitalize">
              {m.difficulty}
            </span>
            {m.exam_mode && (
              <span className="text-xs px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-300 border border-rose-500/30 flex items-center gap-1">
                <Lock className="w-3 h-3" /> Exam Mode · pass {m.pass_percentage}%
              </span>
            )}
          </div>
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <span>Par {m.par_minutes}m</span>
            <span>·</span>
            <span className="text-amber-300 font-medium">{m.xp} XP</span>
          </div>
        </div>

        <h2 className="text-xl font-bold">{m.title}</h2>
        {m.learn && (
          <div className="flex items-center justify-between gap-2 px-3 py-2 rounded-lg bg-cyan-500/10 border border-cyan-500/25 text-xs">
            <div className="flex items-center gap-2 min-w-0 text-cyan-200">
              <BookOpen className="w-3.5 h-3.5 shrink-0 text-cyan-400" />
              <span className="truncate font-mono text-[11px]">{m.learn}</span>
            </div>
            <button
              onClick={() => props.onOpenPrimer(m.chapter)}
              className="px-2.5 py-1 rounded bg-cyan-600/30 hover:bg-cyan-600/50 text-cyan-100 font-semibold shrink-0 cursor-pointer"
            >
              Read Primer
            </button>
          </div>
        )}
        <p className="text-sm text-slate-300 whitespace-pre-line leading-relaxed">{m.story.trim()}</p>

        {m.grading_note && (
          <div className="p-3 rounded-lg bg-sky-500/10 border border-sky-500/25 text-xs text-sky-200 flex gap-2">
            <Info className="w-4 h-4 shrink-0 mt-0.5" />
            <span>
              <strong>Grading note:</strong> {m.grading_note}
            </span>
          </div>
        )}

        {isActive && (
          <div
            className={`flex items-center gap-2 text-sm font-mono px-3 py-2 rounded-lg border ${
              paused
                ? "bg-sky-500/10 border-sky-500/30 text-sky-200"
                : overPar
                  ? "bg-rose-500/10 border-rose-500/30 text-rose-300"
                  : "bg-slate-950 border-slate-800 text-cyan-300"
            }`}
          >
            {paused ? <Pause className="w-4 h-4" /> : <Timer className="w-4 h-4" />}
            <span>{fmtClock(elapsedSec)}</span>
            <span className="text-xs text-slate-400 font-sans">
              {paused
                ? "frozen while paused"
                : remaining >= 0
                  ? `${fmtClock(remaining)} to par`
                  : `${fmtClock(-remaining)} over par${m.exam_mode ? " · time expired" : ""}`}
            </span>
          </div>
        )}

        <div className="pt-2 flex items-center justify-between gap-3 flex-wrap border-t border-slate-800/80">
          <div className="text-xs text-slate-400">
            Namespace{" "}
            <code className="px-1.5 py-0.5 rounded bg-slate-800 text-amber-300">{m.namespace}</code>
            <span className="text-slate-500"> · default stays `default`, pass -n</span>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={props.onStart}
              disabled={busy !== null || locked}
              title={locked ? props.summary?.lock_reason ?? "Locked" : undefined}
              className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 flex items-center gap-1.5 cursor-pointer"
            >
              {isActive ? (
                <RotateCcw className="w-3.5 h-3.5" />
              ) : locked ? (
                <Lock className="w-3.5 h-3.5" />
              ) : (
                <Play className="w-3.5 h-3.5" />
              )}
              {busy === "start" ? "Preparing lab…" : isActive ? "Reset Lab" : locked ? "Locked" : "Start Mission"}
            </button>
            <button
              onClick={props.onCheck}
              disabled={busy !== null || paused}
              className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 flex items-center gap-1.5 cursor-pointer"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              {busy === "check" ? "Grading…" : "Verify Now"}
            </button>
          </div>
        </div>

        {locked && props.summary?.lock_reason && (
          <div className="p-3 rounded-lg bg-slate-800/60 border border-slate-700 text-xs text-slate-300 flex gap-2">
            <Lock className="w-4 h-4 shrink-0 text-slate-400" />
            <span>{props.summary.lock_reason}</span>
          </div>
        )}
        {props.summary?.skipped && !props.summary.completed && (
          <p className="text-xs text-sky-300">Skipped via test-out. Replay it any time; it earns XP once you complete it.</p>
        )}

        {errorMsg && (
          <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300 flex gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            {errorMsg}
          </div>
        )}
      </section>

      {(checkResult?.next_step || microPending) && (
        <div className="p-3 rounded-xl bg-violet-500/10 border border-violet-500/30 text-xs text-violet-100 flex items-center justify-between gap-3">
          <span>{checkResult?.next_step ?? "Pass this mission's 2-question micro-check to open the next mission."}</span>
          {microPending && (
            <button
              onClick={() => props.onOpenQuiz({ kind: "microcheck", key: m.id })}
              className="px-2.5 py-1 rounded bg-violet-600 hover:bg-violet-500 font-semibold shrink-0 cursor-pointer"
            >
              Take micro-check
            </button>
          )}
        </div>
      )}

      {checkResult?.overtime && (
        <div className="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-200">
          <strong>Time expired.</strong> Like the real exam, work after the clock runs out doesn't count. Raw score{" "}
          {checkResult.score_pct}%. Reset the lab to try again.
        </div>
      )}

      <section className="p-5 rounded-xl bg-slate-900 border border-slate-800 space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-semibold">Objectives</h3>
          {checkResult && (
            <span
              className={`text-xs font-semibold px-2.5 py-0.5 rounded-full ${
                checkResult.passed ? "bg-emerald-500/15 text-emerald-300" : "bg-rose-500/15 text-rose-300"
              }`}
            >
              Score {checkResult.score_pct}%
              {checkResult.earned_xp > 0 ? ` · +${checkResult.earned_xp} XP` : ""}
              {checkResult.par_bonus_xp > 0 ? ` (incl. +${checkResult.par_bonus_xp} speed bonus)` : ""}
            </span>
          )}
        </div>
        <div className="space-y-2">
          {m.objectives.map((obj) => {
            const res = checkResult?.objectives.find((o) => o.id === obj.id);
            return (
              <div
                key={obj.id}
                className="p-3 rounded-lg bg-slate-950/70 border border-slate-800 flex items-start gap-2.5"
              >
                {res ? (
                  res.passed ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                  ) : (
                    <XCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                  )
                ) : (
                  <div className="w-4 h-4 rounded-full border border-slate-700 shrink-0 mt-0.5" />
                )}
                <div className="text-xs space-y-1">
                  <p className="text-slate-200 font-medium">{obj.description}</p>
                  {res && <p className={res.passed ? "text-emerald-400" : "text-rose-400"}>{res.message}</p>}
                </div>
              </div>
            );
          })}
        </div>
      </section>

      {isActive && <MentorCard report={mentor} examMode={m.exam_mode} busy={busy === "mentor"} onAsk={props.onMentor} />}

      <section className="p-5 rounded-xl bg-slate-900 border border-slate-800 space-y-3">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <Lightbulb className="w-4 h-4 text-amber-400" />
          Progressive Hints
          {m.exam_mode && (
            <span className="text-[11px] font-normal text-rose-300 flex items-center gap-1">
              <Lock className="w-3 h-3" /> locked in Exam Mode
            </span>
          )}
        </h3>
        {!m.exam_mode && <XpLadder xp={m.xp} />}
        <div className="space-y-2">
          {m.hints.map((h) => (
            <div key={h.tier} className="p-3 rounded-lg bg-slate-950/70 border border-slate-800 text-xs">
              <div className="flex items-center justify-between mb-1">
                <span className="font-semibold text-amber-300">
                  Tier {h.tier} ({HINT_LABEL[h.tier]})
                </span>
                {!h.unlocked && (
                  <button
                    onClick={() => props.onUnlockHint(h.tier)}
                    className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 cursor-pointer"
                  >
                    {m.exam_mode ? "Forfeit & unlock" : "Unlock"}
                  </button>
                )}
              </div>
              {h.unlocked && h.text && (
                <pre className="whitespace-pre-wrap text-slate-300 font-sans mt-1">{h.text}</pre>
              )}
            </div>
          ))}
        </div>
      </section>

      {m.solution_md && (
        <section className="p-5 rounded-xl bg-slate-900 border border-emerald-900/50 space-y-2">
          <h3 className="text-sm font-semibold flex items-center gap-2">
            <BookMarked className="w-4 h-4 text-emerald-400" />
            Solution & Why It Works
          </h3>
          <pre className="whitespace-pre-wrap text-xs text-slate-300 font-sans leading-relaxed">{m.solution_md}</pre>
        </section>
      )}

      {!isActive && (
        <p className="text-xs text-slate-500 flex items-center gap-1.5">
          <Compass className="w-3.5 h-3.5" /> Start the mission to arm the Mentor and the live timer.
        </p>
      )}
    </main>
  );
}
