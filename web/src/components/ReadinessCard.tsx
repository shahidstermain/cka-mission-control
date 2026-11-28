import { Check, Copy, Target } from "lucide-react";
import { useState } from "react";
import type { Readiness } from "../types";

interface Props {
  readiness: Readiness | null;
  onSelect: (id: string) => void;
}

function scoreColor(score: number): string {
  if (score >= 85) return "#22c55e";
  if (score >= 70) return "#84cc16";
  if (score >= 40) return "#eab308";
  return "#f97316";
}

export default function ReadinessCard({ readiness, onSelect }: Props) {
  const [copied, setCopied] = useState(false);
  if (!readiness) return null;

  const { score, verdict } = readiness;
  const radius = 26;
  const circumference = 2 * Math.PI * radius;
  const color = scoreColor(score);

  const copyBadge = async () => {
    try {
      await navigator.clipboard.writeText(readiness.share_markdown);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      window.prompt("Copy this badge Markdown:", readiness.share_markdown);
    }
  };

  return (
    <div className="mb-4 p-3 rounded-xl bg-gradient-to-br from-slate-900 to-slate-900/60 border border-slate-800">
      <div className="flex items-center gap-3">
        <svg width="64" height="64" viewBox="0 0 64 64" className="shrink-0" aria-label={`CKA readiness ${score}%`}>
          <circle cx="32" cy="32" r={radius} fill="none" stroke="#1e293b" strokeWidth="6" />
          <circle
            cx="32"
            cy="32"
            r={radius}
            fill="none"
            stroke={color}
            strokeWidth="6"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={circumference * (1 - score / 100)}
            transform="rotate(-90 32 32)"
            className="transition-all duration-700"
          />
          <text x="32" y="37" textAnchor="middle" className="fill-slate-100 text-[15px] font-bold">
            {score}%
          </text>
        </svg>
        <div className="min-w-0">
          <p className="text-[10px] uppercase tracking-wider text-slate-500">CKA readiness</p>
          <p className="text-sm font-semibold" style={{ color }}>
            {verdict}
          </p>
          <p className="text-[11px] text-slate-400">
            Best mock exam {readiness.best_mock_pct}%{readiness.passed_mock_unassisted ? " · no hints" : ""}
          </p>
        </div>
      </div>

      {readiness.next_mission_id && (
        <button
          onClick={() => onSelect(readiness.next_mission_id!)}
          className="mt-3 w-full text-left px-2.5 py-2 rounded-lg bg-slate-800/70 hover:bg-slate-800 border border-slate-700 text-[11px] flex items-center gap-2 cursor-pointer"
          title={readiness.weakest_domain ? `Most exam points left in ${readiness.weakest_domain}` : undefined}
        >
          <Target className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
          <span className="truncate">
            <span className="text-slate-400">Next: </span>
            <span className="text-slate-100">{readiness.next_mission_title}</span>
          </span>
        </button>
      )}

      <button
        onClick={copyBadge}
        className="mt-2 w-full px-2.5 py-1.5 rounded-lg text-[11px] font-semibold bg-cyan-600/20 hover:bg-cyan-600/30 text-cyan-200 border border-cyan-700/40 flex items-center justify-center gap-1.5 cursor-pointer"
      >
        {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
        {copied ? "Badge copied: paste it in your README or LinkedIn" : "Copy my readiness badge"}
      </button>
    </div>
  );
}
