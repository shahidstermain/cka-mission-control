import {
  BookOpen,
  CheckCircle2,
  ChevronRight,
  Circle,
  ClipboardCheck,
  Clock,
  FastForward,
  Lock,
  ShieldCheck,
  Trophy,
} from "lucide-react";
import type { ReactNode } from "react";
import { DOMAIN_WEIGHTS } from "../api";
import type { Chapter, MissionSummary, Overview, Readiness } from "../types";
import type { QuizTarget } from "./QuizPanel";
import ReadinessCard from "./ReadinessCard";

interface Props {
  overview: Overview | null;
  readiness: Readiness | null;
  selectedId: string;
  onSelect: (id: string) => void;
  onOpenPrimer: (chapter: number) => void;
  onOpenQuiz: (target: QuizTarget) => void;
  onTestOut: (chapter: number) => void;
}

export default function CampaignMap({
  overview,
  readiness,
  selectedId,
  onSelect,
  onOpenPrimer,
  onOpenQuiz,
  onTestOut,
}: Props) {
  const profile = overview?.profile;
  const chapters: Chapter[] = overview?.chapters ?? [];
  const domains = overview?.domains ?? {};
  const overallPct = profile?.total_missions ? Math.round((profile.completed_count / profile.total_missions) * 100) : 0;

  return (
    <aside className="lg:col-span-3 border-r border-slate-800 bg-slate-900/40 p-4 overflow-y-auto max-h-[calc(100vh-61px)]">
      <ReadinessCard readiness={readiness} onSelect={onSelect} />
      <div className="mb-4 p-3 rounded-xl bg-slate-900 border border-slate-800 space-y-3">
        <div>
          <div className="flex justify-between text-xs text-slate-400 mb-1.5">
            <span>Campaign progress</span>
            <span className="text-slate-200 font-semibold">
              {profile?.completed_count ?? 0}/{profile?.total_missions ?? 0} · {overallPct}%
            </span>
          </div>
          <div className="h-2 bg-slate-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-cyan-500 to-violet-500 transition-all"
              style={{ width: `${overallPct}%` }}
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <p className="text-[10px] uppercase tracking-wider text-slate-500">CKA domain mastery (exam weight)</p>
          {Object.entries(DOMAIN_WEIGHTS).map(([name, weight]) => {
            const stat = domains[name] ?? { total: 0, completed: 0 };
            const pct = stat.total ? (stat.completed / stat.total) * 100 : 0;
            return (
              <div key={name}>
                <div className="flex justify-between text-[11px] text-slate-400">
                  <span className="truncate pr-2">{name.split(",")[0]}</span>
                  <span>
                    {stat.completed}/{stat.total} · <span className="text-cyan-400">{weight}%</span>
                  </span>
                </div>
                <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden mt-0.5">
                  <div className="h-full bg-cyan-500 transition-all" style={{ width: `${pct}%` }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {profile && !profile.gating && (
        <p className="mb-3 px-1 text-[11px] text-slate-500">Section gating is off (CKA_GATING); every mission is open.</p>
      )}
      <div className="space-y-4">
        {chapters.map((ch) => (
          <SectionCard
            key={ch.chapter}
            chapter={ch}
            selectedId={selectedId}
            activeId={profile?.active_mission_id ?? null}
            onSelect={onSelect}
            onOpenPrimer={onOpenPrimer}
            onOpenQuiz={onOpenQuiz}
            onTestOut={onTestOut}
          />
        ))}
      </div>
    </aside>
  );
}

interface SectionProps {
  chapter: Chapter;
  selectedId: string;
  activeId: string | null;
  onSelect: (id: string) => void;
  onOpenPrimer: (chapter: number) => void;
  onOpenQuiz: (target: QuizTarget) => void;
  onTestOut: (chapter: number) => void;
}

/** One section on the locked path: status badge, requirement checklist, gate actions and its missions. */
function SectionCard({ chapter: ch, selectedId, activeId, onSelect, onOpenPrimer, onOpenQuiz, onTestOut }: SectionProps) {
  const sec = ch.section;
  const locked = sec ? !sec.unlocked : false;
  const cleared = sec?.cleared ?? false;
  const border = cleared ? "border-emerald-800/60" : locked ? "border-slate-800" : "border-amber-700/50";
  const needsReview = sec ? sec.unlocked && sec.review_required && !sec.review_passed && !cleared : false;
  const pendingMicro = new Set(sec?.microchecks_pending ?? []);

  return (
    <div className={`rounded-xl border ${border} bg-slate-900/60 p-2.5 ${locked ? "opacity-70" : ""}`} data-chapter={ch.chapter}>
      <div className="flex items-center justify-between gap-2 mb-1.5 px-1">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-300 truncate flex items-center gap-1.5">
          {cleared ? (
            <Trophy className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
          ) : locked ? (
            <Lock className="w-3.5 h-3.5 text-slate-500 shrink-0" />
          ) : (
            <ShieldCheck className="w-3.5 h-3.5 text-amber-400 shrink-0" />
          )}
          Ch {String(ch.chapter).padStart(2, "0")} · {ch.title}
        </h2>
        {ch.learn && (
          <button
            onClick={() => onOpenPrimer(ch.chapter)}
            title={`Open Chapter ${ch.chapter} concept primer (${ch.learn})`}
            className="text-[10px] text-cyan-400 hover:text-cyan-300 flex items-center gap-1 shrink-0 cursor-pointer"
          >
            <BookOpen className="w-3 h-3" />
            Learn
          </button>
        )}
      </div>

      {sec && (
        <div className="px-1 mb-2 space-y-1">
          <p
            className={`text-[10px] font-semibold uppercase tracking-wider ${
              cleared ? "text-emerald-400" : locked ? "text-slate-500" : "text-amber-300"
            }`}
          >
            {cleared ? (sec.tested_out ? "Cleared · tested out" : "Cleared") : locked ? "Locked" : "In progress"}
          </p>
          {!cleared && (
            <ul className="space-y-0.5" aria-label={`Chapter ${ch.chapter} requirements`}>
              {sec.requirements.map((r) => (
                <li key={r.label} className="flex items-start gap-1.5 text-[11px] text-slate-400">
                  {r.done ? (
                    <CheckCircle2 className="w-3 h-3 text-emerald-400 shrink-0 mt-0.5" />
                  ) : (
                    <Circle className="w-3 h-3 text-slate-600 shrink-0 mt-0.5" />
                  )}
                  <span className={r.done ? "text-slate-500 line-through" : ""}>{r.label}</span>
                </li>
              ))}
            </ul>
          )}
          {locked && sec.lock_reason && <p className="text-[11px] text-slate-500 italic">{sec.lock_reason}</p>}
          {!locked && (
            <div className="flex flex-wrap gap-1.5 pt-1">
              {needsReview && (
                <GateButton onClick={() => onOpenQuiz({ kind: "review", key: String(ch.chapter) })} tone="amber">
                  <ClipboardCheck className="w-3 h-3" /> Spaced review
                </GateButton>
              )}
              <GateButton onClick={() => onOpenQuiz({ kind: "chapter", key: String(ch.chapter) })} tone="violet">
                <ClipboardCheck className="w-3 h-3" />
                Quiz{sec.quiz_attempts ? ` · best ${sec.quiz_best_pct}%` : ""}
              </GateButton>
              {sec.can_test_out && (
                <GateButton onClick={() => onTestOut(ch.chapter)} tone="slate">
                  <FastForward className="w-3 h-3" /> Test out
                </GateButton>
              )}
            </div>
          )}
        </div>
      )}

      <div className="space-y-1">
        {ch.missions.map((m) => (
          <MissionRow
            key={m.id}
            mission={m}
            selected={m.id === selectedId}
            running={m.id === activeId}
            microPending={pendingMicro.has(m.id)}
            onSelect={onSelect}
            onMicrocheck={() => onOpenQuiz({ kind: "microcheck", key: m.id })}
          />
        ))}
      </div>
    </div>
  );
}

type Tone = "amber" | "violet" | "slate";

function GateButton({ onClick, tone, children }: { onClick: () => void; tone: Tone; children: ReactNode }) {
  const colors = {
    amber: "bg-amber-500/15 text-amber-200 border-amber-500/40 hover:bg-amber-500/25",
    violet: "bg-violet-500/15 text-violet-200 border-violet-500/40 hover:bg-violet-500/25",
    slate: "bg-slate-800 text-slate-300 border-slate-700 hover:bg-slate-700",
  }[tone];
  return (
    <button onClick={onClick} className={`text-[10px] px-2 py-0.5 rounded-md border flex items-center gap-1 cursor-pointer ${colors}`}>
      {children}
    </button>
  );
}

interface RowProps {
  mission: MissionSummary;
  selected: boolean;
  running: boolean;
  microPending: boolean;
  onSelect: (id: string) => void;
  onMicrocheck: () => void;
}

function MissionRow({ mission: m, selected, running, microPending, onSelect, onMicrocheck }: RowProps) {
  return (
    <div>
      <button
        onClick={() => onSelect(m.id)}
        title={m.locked && m.lock_reason ? m.lock_reason : undefined}
        className={`w-full text-left px-2.5 py-2 rounded-lg text-xs flex items-center justify-between gap-2 transition cursor-pointer ${
          selected
            ? "bg-cyan-500/15 border border-cyan-500/40 text-cyan-200"
            : `hover:bg-slate-800/70 border border-transparent ${m.locked ? "text-slate-500" : "text-slate-300"}`
        }`}
      >
        <div className="flex items-center gap-2 min-w-0">
          {m.completed ? (
            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
          ) : running ? (
            <Clock className="w-3.5 h-3.5 text-amber-400 shrink-0" />
          ) : m.skipped ? (
            <FastForward className="w-3.5 h-3.5 text-sky-400 shrink-0" />
          ) : m.locked ? (
            <Lock className="w-3.5 h-3.5 text-slate-600 shrink-0" />
          ) : m.checkpoint ? (
            <ShieldCheck className="w-3.5 h-3.5 text-rose-400/80 shrink-0" />
          ) : (
            <ChevronRight className="w-3.5 h-3.5 text-slate-600 shrink-0" />
          )}
          <span className="truncate">
            {m.title}
            {m.checkpoint && <span className="ml-1 text-[10px] text-rose-300/80">checkpoint</span>}
            {m.skipped && <span className="ml-1 text-[10px] text-sky-300/80">skipped via test-out</span>}
          </span>
        </div>
        <span className="text-[10px] text-slate-500 shrink-0">{m.xp}xp</span>
      </button>
      {microPending && (
        <button
          onClick={onMicrocheck}
          className="ml-7 mt-0.5 mb-1 text-[10px] px-2 py-0.5 rounded-md border border-violet-500/40 bg-violet-500/15 text-violet-200 hover:bg-violet-500/25 flex items-center gap-1 cursor-pointer"
        >
          <ClipboardCheck className="w-3 h-3" /> Micro-check pending: take it to open the next mission
        </button>
      )}
    </div>
  );
}
