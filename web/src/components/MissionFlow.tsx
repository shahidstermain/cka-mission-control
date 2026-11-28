import { Check, CheckCircle2, Play, Terminal, Trophy } from "lucide-react";
import type { ComponentType } from "react";

/** Where the learner is in the Start → Fix → Check → Level up loop. */
export type FlowStage = 0 | 1 | 2 | 3;

interface Step {
  title: string;
  hint: string;
  Icon: ComponentType<{ className?: string }>;
}

const STEPS: Step[] = [
  { title: "Start", hint: "Seeds a real fault in your cluster", Icon: Play },
  { title: "Fix", hint: "Use kubectl in your own terminal", Icon: Terminal },
  { title: "Check", hint: "Verify Now grades the live cluster", Icon: CheckCircle2 },
  { title: "Level up", hint: "XP and a higher readiness score", Icon: Trophy },
];

interface Props {
  stage: FlowStage;
}

/** Four-step progress strip that shows the learner where they are in the mission loop. */
export default function MissionFlow({ stage }: Props) {
  return (
    <ol
      className="flex items-start gap-1 px-1"
      aria-label="Mission loop: start, fix, check, level up"
    >
      {STEPS.map((step, i) => {
        const done = i < stage || stage === 3;
        const current = i === stage && stage !== 3;
        const { Icon } = step;
        return (
          <li key={step.title} className="flex-1 min-w-0" aria-current={current ? "step" : undefined}>
            <div className="flex items-center">
              <span
                className={`w-7 h-7 shrink-0 rounded-full flex items-center justify-center border transition ${
                  done
                    ? "bg-emerald-500/20 border-emerald-400 text-emerald-300"
                    : current
                      ? "bg-cyan-500/20 border-cyan-400 text-cyan-200 ring-4 ring-cyan-500/15"
                      : "bg-slate-900 border-slate-700 text-slate-500"
                }`}
              >
                {done ? <Check className="w-3.5 h-3.5" /> : <Icon className="w-3.5 h-3.5" />}
              </span>
              {i < STEPS.length - 1 && (
                <span className={`h-0.5 flex-1 mx-1.5 rounded ${i < stage || stage === 3 ? "bg-emerald-400/60" : "bg-slate-800"}`} />
              )}
            </div>
            <p className={`mt-1.5 text-[11px] font-semibold ${current ? "text-cyan-200" : done ? "text-emerald-300" : "text-slate-500"}`}>
              {step.title}
            </p>
            <p className="hidden sm:block pr-2 text-[10px] leading-snug text-slate-500">{step.hint}</p>
          </li>
        );
      })}
    </ol>
  );
}
