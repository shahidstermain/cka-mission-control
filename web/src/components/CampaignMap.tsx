import { BookOpen, CheckCircle2, ChevronRight, Clock, Lock } from "lucide-react";
import { DOMAIN_WEIGHTS } from "../api";
import type { Chapter, Overview, Readiness } from "../types";
import ReadinessCard from "./ReadinessCard";

interface Props {
  overview: Overview | null;
  readiness: Readiness | null;
  selectedId: string;
  onSelect: (id: string) => void;
  onOpenPrimer: (chapter: number) => void;
}

export default function CampaignMap({ overview, readiness, selectedId, onSelect, onOpenPrimer }: Props) {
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

      <div className="space-y-4">
        {chapters.map((ch) => (
          <div key={ch.chapter}>
            <div className="flex items-center justify-between gap-2 mb-1.5 px-1">
              <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400 truncate">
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
            <div className="space-y-1">
              {ch.missions.map((m) => {
                const selected = m.id === selectedId;
                const running = m.id === profile?.active_mission_id;
                return (
                  <button
                    key={m.id}
                    onClick={() => onSelect(m.id)}
                    className={`w-full text-left px-2.5 py-2 rounded-lg text-xs flex items-center justify-between gap-2 transition cursor-pointer ${
                      selected
                        ? "bg-cyan-500/15 border border-cyan-500/40 text-cyan-200"
                        : "hover:bg-slate-800/70 text-slate-300 border border-transparent"
                    }`}
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      {m.completed ? (
                        <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                      ) : running ? (
                        <Clock className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                      ) : m.exam_mode ? (
                        <Lock className="w-3.5 h-3.5 text-rose-400/80 shrink-0" />
                      ) : (
                        <ChevronRight className="w-3.5 h-3.5 text-slate-600 shrink-0" />
                      )}
                      <span className="truncate">{m.title}</span>
                    </div>
                    <span className="text-[10px] text-slate-500 shrink-0">{m.xp}xp</span>
                  </button>
                );
              })}
            </div>
          </div>
        ))}
      </div>
    </aside>
  );
}
