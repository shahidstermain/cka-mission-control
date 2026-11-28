import { Brain, HelpCircle, Lock, Sparkles } from "lucide-react";
import type { MentorReport } from "../types";

interface Props {
  report: MentorReport | null;
  examMode: boolean;
  busy: boolean;
  onAsk: () => void;
}

const METER_COLORS = ["bg-slate-700", "bg-yellow-400", "bg-orange-400", "bg-rose-500"];

export default function MentorCard({ report, examMode, busy, onAsk }: Props) {
  return (
    <section className="p-5 rounded-xl bg-gradient-to-br from-violet-950/40 to-slate-900 border border-violet-800/40 space-y-3">
      <div className="flex items-center justify-between gap-2 flex-wrap">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <Brain className="w-4 h-4 text-violet-300" />
          The Mentor
          <span className="text-[11px] font-normal text-slate-400">reads your live cluster · no XP cost</span>
        </h3>
        <button
          onClick={onAsk}
          disabled={busy}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-violet-600 hover:bg-violet-500 disabled:opacity-50 flex items-center gap-1.5 cursor-pointer"
        >
          <Sparkles className="w-3.5 h-3.5" />
          {busy ? "Inspecting cluster…" : examMode ? "Ask anyway (forfeits unassisted run)" : "I'm stuck, help me think"}
        </button>
      </div>

      {!report && (
        <p className="text-xs text-slate-400">
          Instead of dumping the answer, the Mentor inspects what your cluster is actually doing, finds the first failing
          objective, and asks the question an expert would ask. The longer you're stuck, the more it offers.
        </p>
      )}

      {report && (
        <div className="space-y-3 text-xs">
          <div className="flex items-center gap-3">
            <div className="flex gap-1">
              {[1, 2, 3].map((i) => (
                <span
                  key={i}
                  className={`h-2 w-8 rounded-full ${i <= report.stuck_level ? METER_COLORS[report.stuck_level] : "bg-slate-800"}`}
                />
              ))}
            </div>
            <span className="text-slate-200 font-medium">{report.stuck_label}</span>
            {report.reasons.length > 0 && <span className="text-slate-500">({report.reasons.join(", ")})</span>}
          </div>

          {report.locked && (
            <p className="text-rose-300 flex items-center gap-1.5">
              <Lock className="w-3.5 h-3.5" /> {report.notes[0]}
            </p>
          )}

          {!report.locked && report.passed && (
            <p className="text-emerald-300 font-medium">Every objective passes. Hit Verify Now to bank your XP.</p>
          )}

          {!report.locked && !report.passed && report.focus && (
            <div className="space-y-2">
              <p className="text-slate-400">
                {report.total - report.remaining}/{report.total} objectives passing. Focus on:
              </p>
              <p className="text-slate-100 font-medium">{report.focus.description}</p>
              <p className="p-2 rounded bg-slate-950 border border-slate-800 font-mono text-[11px] text-rose-300">
                {report.focus.cluster_says}
              </p>
              <p className="p-2.5 rounded bg-violet-500/10 border border-violet-500/30 text-violet-100 flex gap-2">
                <HelpCircle className="w-4 h-4 shrink-0 mt-0.5" />
                {report.focus.ask_yourself}
              </p>
              <ol className="list-decimal list-inside text-slate-400 space-y-0.5">
                {report.ladder.map((step) => (
                  <li key={step}>{step}</li>
                ))}
              </ol>
              {report.free_hint && (
                <p className="p-2.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-100">
                  <strong>You've earned a free Tier 1 nudge:</strong> {report.free_hint}
                </p>
              )}
              {report.notes.map((n) => (
                <p key={n} className="italic text-slate-400">
                  {n}
                </p>
              ))}
              {report.next_hint_tier && (
                <p className="text-slate-500">
                  Next hint: Tier {report.next_hint_tier} ({report.next_hint_cost})
                </p>
              )}
            </div>
          )}
        </div>
      )}
    </section>
  );
}
