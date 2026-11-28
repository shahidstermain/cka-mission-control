import { Activity, BookOpen, Flame, LogOut, Moon, Power, Sun, Terminal, Trophy } from "lucide-react";
import type { Profile, Topology } from "../types";

interface Props {
  profile: Profile | null;
  topology: Topology | null;
  busy: string | null;
  onPause: () => void;
  onResume: () => void;
  onExit: () => void;
  onOpenManual: () => void;
}

const POWER_STYLE: Record<string, string> = {
  running: "bg-emerald-500/10 border-emerald-500/30 text-emerald-300",
  starting: "bg-amber-500/10 border-amber-500/30 text-amber-300",
  paused: "bg-sky-500/10 border-sky-500/30 text-sky-300",
  missing: "bg-rose-500/10 border-rose-500/30 text-rose-300",
};

export default function Header({ profile, topology, busy, onPause, onResume, onExit, onOpenManual }: Props) {
  const power = profile?.power_state ?? "missing";
  const readyNodes = topology?.nodes.filter((n) => n.ready).length ?? 0;
  const totalNodes = topology?.nodes.length ?? 0;
  const pct =
    profile && profile.next_rank_xp ? Math.min(100, Math.round((profile.total_xp / profile.next_rank_xp) * 100)) : 100;

  const powerLabel =
    power === "running"
      ? `Cluster Ready (${readyNodes}/${totalNodes} nodes)`
      : power === "paused"
        ? "Hibernated · 0 GB RAM"
        : power === "starting"
          ? "Cluster starting…"
          : "No cluster (run: cka cluster up)";

  return (
    <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur px-5 py-3 flex flex-wrap items-center justify-between gap-4">
      <div className="flex items-center gap-3">
        <div className="h-10 w-10 rounded-xl bg-gradient-to-br from-cyan-500/30 to-violet-500/30 border border-cyan-500/40 flex items-center justify-center text-cyan-300">
          <Terminal className="w-5 h-5" />
        </div>
        <div>
          <h1 className="font-bold tracking-tight text-base leading-none">K8s Mission Control</h1>
          <p className="text-xs text-slate-400 mt-1">NebulaOps CKA Certification Campaign</p>
        </div>
      </div>

      <div className="flex items-center gap-2.5 flex-wrap">
        <div
          className={`px-3 py-1.5 rounded-full text-xs font-medium border flex items-center gap-1.5 ${POWER_STYLE[power]}`}
        >
          {power === "paused" ? <Moon className="w-3.5 h-3.5" /> : <Activity className="w-3.5 h-3.5" />}
          {powerLabel}
        </div>

        {profile && (
          <>
            <div className="px-3 py-1.5 rounded-full text-xs font-medium bg-amber-500/10 border border-amber-500/30 text-amber-300 flex items-center gap-2">
              <Trophy className="w-3.5 h-3.5" />
              <span>
                {profile.rank} · {profile.total_xp} XP
              </span>
              {profile.next_rank && (
                <span className="hidden md:flex items-center gap-1.5 text-amber-200/70">
                  <span className="w-16 h-1.5 bg-amber-950 rounded-full overflow-hidden">
                    <span className="block h-full bg-amber-400" style={{ width: `${pct}%` }} />
                  </span>
                  {profile.next_rank}
                </span>
              )}
            </div>
            <div className="px-3 py-1.5 rounded-full text-xs font-medium bg-orange-500/10 border border-orange-500/30 text-orange-300 flex items-center gap-1.5">
              <Flame className="w-3.5 h-3.5" />
              {profile.streak_days}d streak
            </div>
          </>
        )}

        <button
          onClick={onOpenManual}
          className="px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 border border-slate-700 flex items-center gap-1.5 cursor-pointer"
        >
          <BookOpen className="w-3.5 h-3.5 text-cyan-400" />
          Field Manual
        </button>

        {power === "paused" ? (
          <button
            onClick={onResume}
            disabled={busy !== null}
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-sky-600 hover:bg-sky-500 disabled:opacity-50 flex items-center gap-1.5 cursor-pointer"
          >
            <Sun className="w-3.5 h-3.5" />
            {busy === "resume" ? "Waking…" : "Resume"}
          </button>
        ) : (
          <button
            onClick={onPause}
            disabled={busy !== null || power === "missing"}
            title="Freeze your mission timer and stop the cluster + Podman VM to reclaim RAM and CPU"
            className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-700 border border-slate-700 disabled:opacity-40 flex items-center gap-1.5 cursor-pointer"
          >
            <Power className="w-3.5 h-3.5 text-sky-300" />
            {busy === "pause" ? "Hibernating…" : "Pause & Save RAM"}
          </button>
        )}
        <button
          onClick={onExit}
          disabled={busy !== null}
          title="Save progress, hibernate the cluster, and shut down this dashboard"
          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-rose-900/60 border border-slate-700 disabled:opacity-40 flex items-center gap-1.5 cursor-pointer"
        >
          <LogOut className="w-3.5 h-3.5 text-rose-300" />
          {busy === "exit" ? "Saving…" : "Pause & Exit"}
        </button>
      </div>
    </header>
  );
}
