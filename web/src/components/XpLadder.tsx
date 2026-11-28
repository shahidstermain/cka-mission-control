interface Props {
  /** Base XP of the mission. */
  xp: number;
}

/** Python-style rounding (half to even) so the numbers match the XP the backend actually awards. */
function roundHalfEven(value: number): number {
  const floor = Math.floor(value);
  const diff = value - floor;
  if (diff < 0.5) return floor;
  if (diff > 0.5) return floor + 1;
  return floor % 2 === 0 ? floor : floor + 1;
}

const ROWS = [
  { label: "No hint or Tier 1", penalty: 0, credit: 100, bar: "bg-emerald-500", pill: "text-emerald-300" },
  { label: "Tier 2 pattern", penalty: 0.1, credit: 70, bar: "bg-amber-400", pill: "text-amber-300" },
  { label: "Tier 3 solution", penalty: 0.25, credit: 40, bar: "bg-orange-500", pill: "text-orange-300" },
];

/** Bars showing what each hint tier costs for this mission, in XP and in readiness credit. */
export default function XpLadder({ xp }: Props) {
  const bonus = roundHalfEven(xp * 0.2);
  return (
    <div className="p-3 rounded-lg bg-slate-950/70 border border-slate-800 space-y-2" aria-label="What hints cost">
      <div className="flex items-center justify-between text-[10px] uppercase tracking-wider text-slate-500">
        <span>What a hint costs</span>
        <span>XP · readiness credit</span>
      </div>
      {ROWS.map((row) => {
        const earned = roundHalfEven(xp * (1 - row.penalty));
        return (
          <div key={row.label} className="space-y-1">
            <div className="flex items-center justify-between text-[11px]">
              <span className="text-slate-300">{row.label}</span>
              <span className="text-slate-400">
                <span className="text-slate-100 font-semibold">{earned} XP</span> ·{" "}
                <span className={`font-semibold ${row.pill}`}>{row.credit}%</span>
              </span>
            </div>
            <div className="h-1.5 rounded-full bg-slate-800 overflow-hidden">
              <div className={`h-full rounded-full ${row.bar}`} style={{ width: `${(earned / xp) * 100}%` }} />
            </div>
          </div>
        );
      })}
      <p className="text-[10px] text-slate-500">Finish within par for +{bonus} XP on top. The real exam has no hints.</p>
    </div>
  );
}
