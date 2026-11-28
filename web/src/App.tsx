import { useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  CheckCircle2,
  ChevronRight,
  Clock,
  Copy,
  Flame,
  Lightbulb,
  Pause,
  Play,
  Power,
  RotateCcw,
  Server,
  ShieldAlert,
  Sparkles,
  Terminal,
  Trophy,
  X,
  XCircle,
} from "lucide-react";

interface MissionSummary {
  id: string;
  title: string;
  cka_domain: string;
  difficulty: string;
  par_minutes: number;
  xp: number;
  exam_mode: boolean;
  completed: boolean;
  best_score_pct: number;
}

interface Chapter {
  chapter: number;
  title: string;
  missions: MissionSummary[];
}

interface Profile {
  total_xp: number;
  rank: string;
  next_rank: string | null;
  next_rank_xp: number | null;
  streak_days: number;
  active_mission_id: string | null;
  active_started_at: string | null;
  completed_count: number;
  total_missions: number;
  paused: boolean;
  elapsed_seconds: number;
  power_state: "running" | "paused" | "missing" | "starting";
}

interface MissionDetail {
  mission: {
    id: string;
    chapter: number;
    chapter_title: string;
    title: string;
    cka_domain: string;
    difficulty: string;
    par_minutes: number;
    xp: number;
    exam_mode: boolean;
    pass_percentage: number;
    story: string;
    grading_note: string | null;
    namespace: string;
    objectives: { id: string; description: string; weight: number }[];
    hints: { tier: number; unlocked: boolean; text: string | null }[];
    solution_md: string | null;
  };
  progress: {
    completed: boolean;
    best_score_pct: number;
    attempts: number;
    xp_earned: number;
  };
}

interface CheckResult {
  passed: boolean;
  score_pct: number;
  earned_xp: number;
  par_bonus_xp: number;
  elapsed_seconds: number;
  overtime: boolean;
  objectives: { id: string; description: string; passed: boolean; message: string }[];
}

interface Topology {
  reachable: boolean;
  power_state: string;
  nodes: {
    name: string;
    roles: string[];
    ready: boolean;
    unschedulable: boolean;
    taints: string[];
  }[];
  pods: {
    name: string;
    namespace: string;
    node: string;
    phase: string;
    status_reason: string;
    ready: string;
    restarts: number;
  }[];
  services: { name: string; namespace: string; type: string; ports: string[] }[];
  pvcs: { name: string; namespace: string; status: string; capacity: string }[];
}

interface MentorReport {
  mission_id: string;
  stuck_level: number;
  stuck_label: string;
  reasons: string[];
  passed: boolean;
  focus: { objective_id: string; description: string; cluster_says: string; ask_yourself: string } | null;
  remaining: number;
  total: number;
  ladder: string[];
  free_hint: string | null;
  next_hint_tier: number | null;
  next_hint_cost: string | null;
  diagnostics?: { type: string; severity: string; headline: string; discovery_command: string; insight: string }[];
  locked: boolean;
  notes: string[];
}

interface CheatSection {
  id: string;
  title: string;
  items: { label: string; cmd: string }[];
}

export default function App() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [chapters, setChapters] = useState<Chapter[]>([]);
  const [domains, setDomains] = useState<Record<string, { total: number; completed: number }>>({});
  const [selectedId, setSelectedId] = useState<string>("01-imperative-launchpad");
  const [detail, setDetail] = useState<MissionDetail | null>(null);
  const [checkResult, setCheckResult] = useState<CheckResult | null>(null);
  const [topology, setTopology] = useState<Topology | null>(null);
  const [cheatsheet, setCheatsheet] = useState<CheatSection[]>([]);
  const [showCheat, setShowCheat] = useState(false);
  const [cheatFilter, setCheatFilter] = useState("");
  const [busy, setBusy] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [elapsedSec, setElapsedSec] = useState(0);
  const [mentorReport, setMentorReport] = useState<MentorReport | null>(null);
  const [loadingMentor, setLoadingMentor] = useState(false);

  const loadOverview = async () => {
    try {
      const res = await fetch("/api/overview");
      if (!res.ok) return;
      const data = await res.json();
      setProfile(data.profile);
      setChapters(data.chapters);
      setDomains(data.domains);
      if (data.profile.active_mission_id && !selectedId) {
        setSelectedId(data.profile.active_mission_id);
      }
    } catch {
      // ignore transient poll error
    }
  };

  const loadDetail = async (id: string) => {
    try {
      const res = await fetch(`/api/missions/${id}`);
      if (res.ok) {
        setDetail(await res.json());
      }
    } catch {
      // ignore
    }
  };

  const loadTopology = async () => {
    try {
      const res = await fetch("/api/cluster/topology");
      if (res.ok) setTopology(await res.json());
    } catch {
      // ignore
    }
  };

  useEffect(() => {
    loadOverview();
    loadTopology();
    fetch("/api/cheatsheet")
      .then((r) => r.json())
      .then(setCheatsheet)
      .catch(() => {});
    const poll = setInterval(() => {
      loadOverview();
      loadTopology();
    }, 4000);
    return () => clearInterval(poll);
  }, []);

  useEffect(() => {
    if (selectedId) {
      setCheckResult(null);
      setErrorMsg(null);
      setMentorReport(null);
      loadDetail(selectedId);
    }
  }, [selectedId]);

  useEffect(() => {
    if (!profile?.active_started_at || profile.active_mission_id !== selectedId || profile.paused) {
      setElapsedSec(profile?.elapsed_seconds ?? 0);
      return;
    }
    const update = () => {
      const diff = Math.max(0, Math.floor((Date.now() - Date.parse(profile.active_started_at!)) / 1000));
      setElapsedSec((profile.elapsed_seconds || 0) + diff);
    };
    update();
    const t = setInterval(update, 1000);
    return () => clearInterval(t);
  }, [profile?.active_started_at, profile?.active_mission_id, profile?.paused, profile?.elapsed_seconds, selectedId]);

  const handleStart = async () => {
    setBusy(true);
    setErrorMsg(null);
    setCheckResult(null);
    setStatusMsg("Restoring cluster baseline & seeding mission...");
    try {
      const res = await fetch(`/api/missions/${selectedId}/start`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to start mission");
      await Promise.all([loadOverview(), loadDetail(selectedId), loadTopology()]);
      setStatusMsg(null);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : String(e));
      setStatusMsg(null);
    } finally {
      setBusy(false);
    }
  };

  const handleCheck = async () => {
    setBusy(true);
    setErrorMsg(null);
    setStatusMsg("Evaluating cluster state & running connectivity checks...");
    try {
      const res = await fetch(`/api/missions/${selectedId}/check`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Verification failed");
      setCheckResult(data);
      await Promise.all([loadOverview(), loadDetail(selectedId)]);
      setStatusMsg(null);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : String(e));
      setStatusMsg(null);
    } finally {
      setBusy(false);
    }
  };

  const handleUnlockHint = async (tier: number, force: boolean = false) => {
    try {
      const res = await fetch(`/api/missions/${selectedId}/hint/${tier}?force=${force}`, { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to unlock hint");
      await loadDetail(selectedId);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : String(e));
    }
  };

  const handleFetchMentor = async (force: boolean = false) => {
    setLoadingMentor(true);
    try {
      const res = await fetch(`/api/missions/${selectedId}/mentor?force=${force}`);
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Mentor unavailable");
      setMentorReport(data);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : String(e));
    } finally {
      setLoadingMentor(false);
    }
  };

  const handlePause = async () => {
    setBusy(true);
    setStatusMsg("Hibernating Kind nodes & Podman VM to save 100% RAM/CPU...");
    try {
      const res = await fetch("/api/cluster/pause", { method: "POST" });
      if (!res.ok) throw new Error("Failed to pause cluster");
      await Promise.all([loadOverview(), loadTopology()]);
      setStatusMsg(null);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : String(e));
      setStatusMsg(null);
    } finally {
      setBusy(false);
    }
  };

  const handleResume = async () => {
    setBusy(true);
    setStatusMsg("Waking Podman VM & Kind cluster nodes (takes ~15s)...");
    try {
      const res = await fetch("/api/cluster/resume", { method: "POST" });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Failed to resume cluster");
      await Promise.all([loadOverview(), loadTopology()]);
      setStatusMsg(null);
    } catch (e: unknown) {
      setErrorMsg(e instanceof Error ? e.message : String(e));
      setStatusMsg(null);
    } finally {
      setBusy(false);
    }
  };

  const handleExit = async () => {
    if (!confirm("Pause cluster & exit Mission Control? Progress is saved and all 6 GB RAM will be freed.")) return;
    setBusy(true);
    setStatusMsg("Saving progress, stopping Podman VM, and exiting server...");
    try {
      await fetch("/api/system/exit", { method: "POST" });
      setStatusMsg("Mission Control server stopped cleanly. You can close this tab!");
    } catch {
      setStatusMsg("Mission Control server stopped. Close this tab!");
    }
  };

  const readyNodes = topology?.nodes.filter((n) => n.ready).length ?? 0;
  const totalNodes = topology?.nodes.length ?? 0;
  const isActive = profile?.active_mission_id === selectedId;

  const fmtTime = (s: number) =>
    `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;

  return (
    <div className="min-h-screen flex flex-col bg-slate-950 text-slate-100">
      {/* Top Status Bar */}
      <header className="border-b border-slate-800 bg-slate-900/90 backdrop-blur px-5 py-3 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-lg bg-cyan-500/15 border border-cyan-500/40 flex items-center justify-center text-cyan-400">
            <Terminal className="w-5 h-5" />
          </div>
          <div>
            <h1 className="font-bold tracking-tight text-base leading-none">K8s Mission Control</h1>
            <p className="text-xs text-slate-400 mt-1">KodeKloud CKA Certification Mastery Engine</p>
          </div>
        </div>

        <div className="flex items-center gap-3 flex-wrap">
          <div
            className={`px-3 py-1.5 rounded-full text-xs font-medium border flex items-center gap-1.5 ${
              profile?.power_state === "paused"
                ? "bg-amber-500/10 border-amber-500/30 text-amber-300"
                : topology?.reachable
                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-300"
                : "bg-rose-500/10 border-rose-500/30 text-rose-300"
            }`}
          >
            <Activity className="w-3.5 h-3.5" />
            {profile?.power_state === "paused"
              ? "Cluster Hibernated (0 GB RAM)"
              : topology?.reachable
              ? `Cluster Ready (${readyNodes}/${totalNodes} Nodes)`
              : "Cluster Offline"}
          </div>

          {profile?.power_state === "paused" ? (
            <button
              onClick={handleResume}
              disabled={busy}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 flex items-center gap-1.5 cursor-pointer shadow-lg shadow-emerald-950"
            >
              <Play className="w-3.5 h-3.5" />
              Resume Cluster
            </button>
          ) : (
            <button
              onClick={handlePause}
              disabled={busy}
              title="Pause Kind cluster and Podman VM to save 100% RAM & CPU"
              className="px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-amber-950/60 hover:text-amber-300 border border-slate-700 flex items-center gap-1.5 cursor-pointer"
            >
              <Pause className="w-3.5 h-3.5 text-amber-400" />
              Pause & Save RAM
            </button>
          )}

          {profile && (
            <>
              <div className="px-3 py-1.5 rounded-full text-xs font-medium bg-amber-500/10 border border-amber-500/30 text-amber-300 flex items-center gap-1.5">
                <Trophy className="w-3.5 h-3.5" />
                {profile.rank} · {profile.total_xp} XP
              </div>
              <div className="px-3 py-1.5 rounded-full text-xs font-medium bg-orange-500/10 border border-orange-500/30 text-orange-300 flex items-center gap-1.5">
                <Flame className="w-3.5 h-3.5" />
                {profile.streak_days}d Streak
              </div>
            </>
          )}

          <button
            onClick={() => setShowCheat(true)}
            className="px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 border border-slate-700 flex items-center gap-1.5 cursor-pointer"
          >
            <BookOpen className="w-3.5 h-3.5 text-cyan-400" />
            Field Manual
          </button>

          <button
            onClick={handleExit}
            disabled={busy}
            title="Graceful Pause & Exit server"
            className="p-1.5 rounded-lg text-xs text-slate-400 hover:text-rose-400 hover:bg-rose-950/30 border border-slate-800 cursor-pointer"
          >
            <Power className="w-4 h-4" />
          </button>
        </div>
      </header>

      {statusMsg && (
        <div className="bg-cyan-950/60 border-b border-cyan-800/50 px-5 py-2 text-xs text-cyan-200 flex items-center gap-2">
          <Activity className="w-3.5 h-3.5 animate-spin" />
          {statusMsg}
        </div>
      )}

      {/* Main 3-Column Layout */}
      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 min-h-0">
        {/* Left: Campaign Map */}
        <aside className="lg:col-span-3 border-r border-slate-800 bg-slate-900/40 p-4 overflow-y-auto max-h-[calc(100vh-61px)]">
          <div className="mb-4 p-3 rounded-xl bg-slate-900 border border-slate-800">
            <div className="flex justify-between text-xs text-slate-400 mb-2">
              <span>Curriculum Mastery</span>
              <span className="text-slate-200 font-semibold">
                {profile?.completed_count ?? 0}/{profile?.total_missions ?? 0}
              </span>
            </div>
            <div className="space-y-1.5">
              {Object.entries(domains).map(([name, stat]) => (
                <div key={name}>
                  <div className="flex justify-between text-[11px] text-slate-400">
                    <span className="truncate pr-2">{name.split(",")[0]}</span>
                    <span>
                      {stat.completed}/{stat.total}
                    </span>
                  </div>
                  <div className="h-1.5 bg-slate-800 rounded-full overflow-hidden mt-0.5">
                    <div
                      className="h-full bg-cyan-500 transition-all"
                      style={{ width: `${stat.total ? (stat.completed / stat.total) * 100 : 0}%` }}
                    />
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="space-y-4">
            {chapters.map((ch) => (
              <div key={ch.chapter}>
                <h2 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5 px-1">
                  Ch {String(ch.chapter).padStart(2, "0")} · {ch.title}
                </h2>
                <div className="space-y-1">
                  {ch.missions.map((m) => {
                    const active = m.id === selectedId;
                    const running = m.id === profile?.active_mission_id;
                    return (
                      <button
                        key={m.id}
                        onClick={() => setSelectedId(m.id)}
                        className={`w-full text-left px-2.5 py-2 rounded-lg text-xs flex items-center justify-between gap-2 transition cursor-pointer ${
                          active
                            ? "bg-cyan-500/15 border border-cyan-500/40 text-cyan-200"
                            : "hover:bg-slate-800/70 text-slate-300 border border-transparent"
                        }`}
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          {m.completed ? (
                            <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                          ) : running ? (
                            <Clock className="w-3.5 h-3.5 text-amber-400 shrink-0" />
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

        {/* Center: Mission Workspace */}
        <main className="lg:col-span-5 p-5 overflow-y-auto max-h-[calc(100vh-61px)] space-y-5">
          {detail && (
            <>
              <div className="p-5 rounded-xl bg-slate-900 border border-slate-800 space-y-3">
                <div className="flex items-center justify-between gap-2 flex-wrap">
                  <div className="flex items-center gap-2">
                    <span className="text-xs px-2.5 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                      {detail.mission.cka_domain}
                    </span>
                    {detail.mission.exam_mode && (
                      <span className="text-xs px-2 py-0.5 rounded-full bg-rose-500/20 text-rose-300 border border-rose-500/40 font-semibold">
                        EXAM MODE
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2 text-xs text-slate-400">
                    <span>Par: {detail.mission.par_minutes}m</span>
                    <span>·</span>
                    <span className="text-amber-300 font-medium">{detail.mission.xp} XP</span>
                    {isActive && (
                      <span className="ml-2 px-2 py-0.5 rounded bg-slate-800 text-cyan-300 font-mono">
                        {fmtTime(elapsedSec)}
                      </span>
                    )}
                  </div>
                </div>

                <h2 className="text-xl font-bold">{detail.mission.title}</h2>
                <p className="text-sm text-slate-300 whitespace-pre-line leading-relaxed">
                  {detail.mission.story}
                </p>

                {detail.mission.grading_note && (
                  <div className="p-3 rounded-lg bg-slate-950/80 border border-slate-800 text-xs text-slate-400 italic">
                    Note: {detail.mission.grading_note}
                  </div>
                )}

                <div className="pt-2 flex items-center justify-between gap-3 flex-wrap border-t border-slate-800">
                  <div className="text-xs text-slate-400">
                    Target Namespace:{" "}
                    <code className="px-1.5 py-0.5 rounded bg-slate-800 text-amber-300 font-mono">
                      {detail.mission.namespace}
                    </code>
                    <span className="text-slate-500 ml-2">(pass -n!)</span>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={handleStart}
                      disabled={busy}
                      className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 flex items-center gap-1.5 cursor-pointer"
                    >
                      {isActive ? <RotateCcw className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
                      {isActive ? "Reset Mission" : "Start Mission"}
                    </button>
                    <button
                      onClick={handleCheck}
                      disabled={busy}
                      className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 flex items-center gap-1.5 cursor-pointer"
                    >
                      <CheckCircle2 className="w-3.5 h-3.5" />
                      Verify Cluster State
                    </button>
                  </div>
                </div>

                {errorMsg && (
                  <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
                    {errorMsg}
                  </div>
                )}
              </div>

              {/* Objectives */}
              <div className="p-5 rounded-xl bg-slate-900 border border-slate-800 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold">Grading Objectives ({detail.mission.objectives.length})</h3>
                  {checkResult && (
                    <span
                      className={`text-xs font-semibold px-2.5 py-0.5 rounded-full ${
                        checkResult.passed
                          ? "bg-emerald-500/15 text-emerald-300"
                          : "bg-rose-500/15 text-rose-300"
                      }`}
                    >
                      Score: {checkResult.score_pct}% {checkResult.overtime ? "(OVERTIME)" : ""}
                      {checkResult.earned_xp > 0 ? ` (+${checkResult.earned_xp} XP)` : ""}
                    </span>
                  )}
                </div>

                <div className="space-y-2">
                  {detail.mission.objectives.map((obj) => {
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
                          <p className="text-slate-200 font-medium">
                            {detail.mission.exam_mode && `[${obj.weight}pt] `}
                            {obj.description}
                          </p>
                          {res && (
                            <p className={res.passed ? "text-emerald-400" : "text-rose-400"}>
                              {res.message}
                            </p>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>

              {/* 3-Tier Hints */}
              <div className="p-5 rounded-xl bg-slate-900 border border-slate-800 space-y-3">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold flex items-center gap-2">
                    <Lightbulb className="w-4 h-4 text-amber-400" />
                    Progressive Hints & SRE Copilot
                  </h3>
                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => handleFetchMentor(detail.mission.exam_mode)}
                      disabled={loadingMentor}
                      className="px-2.5 py-1 rounded bg-cyan-600/20 border border-cyan-500/40 text-cyan-300 hover:bg-cyan-600/30 text-xs font-medium flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                    >
                      <Sparkles className="w-3.5 h-3.5" />
                      {loadingMentor ? "Scanning Cluster..." : "SRE Mentor & Clues"}
                    </button>
                    {detail.mission.exam_mode && (
                      <span className="text-[11px] text-amber-400/90 flex items-center gap-1">
                        <AlertTriangle className="w-3 h-3" /> Exam Mode (Locked)
                      </span>
                    )}
                  </div>
                </div>

                {/* SRE Flight Recorder / Mentor Card */}
                {mentorReport && (
                  <div className="p-4 rounded-xl bg-slate-950/90 border border-cyan-500/40 space-y-3">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center gap-2">
                        <Sparkles className="w-4 h-4 text-cyan-400" />
                        <span className="text-xs font-semibold text-cyan-200">
                          Mentor Status: {mentorReport.stuck_label}
                        </span>
                      </div>
                      <span className="text-[11px] text-slate-400">
                        {mentorReport.reasons.join(" · ") || "On Track"}
                      </span>
                    </div>

                    {mentorReport.focus && (
                      <div className="p-3 rounded-lg bg-slate-900/80 border border-slate-800 text-xs space-y-1.5">
                        <div className="font-medium text-slate-200">
                          Focus: {mentorReport.focus.description}
                        </div>
                        <div className="text-slate-400">
                          <span className="text-slate-500">Live Observation:</span>{" "}
                          <span className="text-amber-300 font-mono text-[11px]">{mentorReport.focus.cluster_says}</span>
                        </div>
                        <div className="text-cyan-300 font-medium pt-1">
                          Coach Prompt: {mentorReport.focus.ask_yourself}
                        </div>
                      </div>
                    )}

                    {mentorReport.diagnostics && mentorReport.diagnostics.length > 0 && (
                      <div className="space-y-2">
                        <div className="text-xs font-semibold text-rose-400 flex items-center gap-1.5">
                          <Activity className="w-3.5 h-3.5" />
                          Flight Recorder: Active Cluster Anomalies
                        </div>
                        {mentorReport.diagnostics.map((diag, idx) => (
                          <div key={idx} className="p-2.5 rounded-lg bg-rose-950/20 border border-rose-900/40 text-xs space-y-1 font-mono">
                            <div className="font-semibold text-rose-300 font-sans">{diag.headline}</div>
                            <div className="flex items-center justify-between bg-black/40 px-2 py-1 rounded border border-slate-800">
                              <code className="text-cyan-300 text-[11px]">{diag.discovery_command}</code>
                              <button
                                onClick={() => navigator.clipboard.writeText(diag.discovery_command)}
                                className="text-[10px] text-slate-400 hover:text-white px-1.5 py-0.5 rounded bg-slate-800"
                              >
                                Copy
                              </button>
                            </div>
                            <div className="text-slate-400 font-sans text-[11px]">{diag.insight}</div>
                          </div>
                        ))}
                      </div>
                    )}

                    {mentorReport.free_hint && (
                      <div className="p-3 rounded-lg bg-amber-950/30 border border-amber-800/50 text-xs text-amber-200">
                        <strong>Earned Nudge:</strong> {mentorReport.free_hint}
                      </div>
                    )}
                  </div>
                )}

                <div className="space-y-2">
                  {detail.mission.hints.map((h) => (
                    <div
                      key={h.tier}
                      className="p-3 rounded-lg bg-slate-950/70 border border-slate-800 text-xs"
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-semibold text-amber-300">
                          Tier {h.tier}{" "}
                          {h.tier === 1 ? "(Conceptual Nudge)" : h.tier === 2 ? "(Command Pattern · -10% XP)" : "(Full Solution · -25% XP)"}
                        </span>
                        {!h.unlocked && (
                          <button
                            onClick={() => handleUnlockHint(h.tier, detail.mission.exam_mode)}
                            className="px-2 py-0.5 rounded bg-slate-800 hover:bg-slate-700 text-slate-200 cursor-pointer"
                          >
                            {detail.mission.exam_mode ? "Override & Unlock" : "Unlock"}
                          </button>
                        )}
                      </div>
                      {h.unlocked && h.text && (
                        <pre className="whitespace-pre-wrap text-slate-300 font-sans mt-1">{h.text}</pre>
                      )}
                    </div>
                  ))}
                </div>
              </div>

              {/* Architectural Solution */}
              {detail.mission.solution_md && (
                <div className="p-5 rounded-xl bg-slate-900 border border-slate-800 space-y-2">
                  <h3 className="text-sm font-semibold text-cyan-300">Architectural Solution & Debrief</h3>
                  <div className="text-xs text-slate-300 whitespace-pre-wrap leading-relaxed font-mono">
                    {detail.mission.solution_md}
                  </div>
                </div>
              )}
            </>
          )}
        </main>

        {/* Right: Live Cluster Topology */}
        <aside className="lg:col-span-4 border-l border-slate-800 bg-slate-900/30 p-4 overflow-y-auto max-h-[calc(100vh-61px)] space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold flex items-center gap-2">
              <Server className="w-4 h-4 text-cyan-400" />
              Live Cluster Topology
            </h3>
            <span className="text-[11px] text-slate-500">Auto-sync 4s</span>
          </div>

          {!topology?.reachable ? (
            <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 text-xs text-slate-400 space-y-2">
              <div className="flex items-center gap-2 text-rose-400 font-semibold">
                <ShieldAlert className="w-4 h-4" />
                Cluster Hibernated / Offline
              </div>
              <p>Click <strong className="text-cyan-300">Resume Cluster</strong> above or run <code className="text-cyan-300">cka resume</code> to wake the nodes and free resources when done.</p>
            </div>
          ) : (
            <div className="space-y-3">
              {topology.nodes.map((node) => {
                const nodePods = topology.pods.filter(
                  (p) =>
                    p.node === node.name &&
                    (p.namespace === detail?.mission.namespace ||
                      (detail?.mission.namespace === "default" && p.namespace === "default"))
                );
                return (
                  <div
                    key={node.name}
                    className="p-3.5 rounded-xl bg-slate-900 border border-slate-800 space-y-2.5"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span
                          className={`w-2 h-2 rounded-full ${
                            node.ready ? "bg-emerald-400" : "bg-rose-400"
                          }`}
                        />
                        <span className="text-xs font-semibold">{node.name}</span>
                      </div>
                      <div className="flex items-center gap-1">
                        {node.unschedulable && (
                          <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300">
                            Cordoned
                          </span>
                        )}
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-800 text-slate-400">
                          {node.roles.join(",")}
                        </span>
                      </div>
                    </div>

                    {node.taints.length > 0 && (
                      <div className="flex flex-wrap gap-1">
                        {node.taints.map((t) => (
                          <span
                            key={t}
                            className="text-[10px] px-1.5 py-0.5 rounded bg-rose-500/10 border border-rose-500/20 text-rose-300 font-mono"
                          >
                            {t}
                          </span>
                        ))}
                      </div>
                    )}

                    <div className="space-y-1">
                      {nodePods.length === 0 ? (
                        <p className="text-[11px] text-slate-600 italic">No target lab pods on this node</p>
                      ) : (
                        nodePods.map((pod) => (
                          <div
                            key={`${pod.namespace}/${pod.name}`}
                            className="px-2.5 py-1.5 rounded bg-slate-950 border border-slate-800 flex items-center justify-between text-[11px]"
                          >
                            <span className="truncate font-mono text-slate-200">{pod.name}</span>
                            <span
                              className={`shrink-0 ml-2 px-1.5 py-0.5 rounded text-[10px] ${
                                pod.phase === "Running" && pod.status_reason === "Running"
                                  ? "bg-emerald-500/15 text-emerald-300"
                                  : pod.phase === "Pending"
                                  ? "bg-amber-500/15 text-amber-300"
                                  : "bg-rose-500/15 text-rose-300"
                              }`}
                            >
                              {pod.status_reason} ({pod.ready})
                            </span>
                          </div>
                        ))
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </aside>
      </div>

      {/* SRE Field Manual Drawer */}
      {showCheat && (
        <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex justify-end">
          <div className="w-full max-w-xl bg-slate-900 border-l border-slate-800 h-full overflow-y-auto p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-base font-bold flex items-center gap-2">
                <BookOpen className="w-4 h-4 text-cyan-400" />
                CKA SRE Field Manual
              </h2>
              <button
                onClick={() => setShowCheat(false)}
                className="p-1.5 rounded-lg hover:bg-slate-800 cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <input
              type="text"
              placeholder="Filter commands (e.g. etcd, rbac, pause, drain)..."
              value={cheatFilter}
              onChange={(e) => setCheatFilter(e.target.value)}
              className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-xs focus:outline-none focus:border-cyan-500"
            />
            {cheatsheet.map((sec) => {
              const items = sec.items.filter(
                (i) =>
                  !cheatFilter ||
                  i.label.toLowerCase().includes(cheatFilter.toLowerCase()) ||
                  i.cmd.toLowerCase().includes(cheatFilter.toLowerCase()) ||
                  sec.title.toLowerCase().includes(cheatFilter.toLowerCase())
              );
              if (items.length === 0) return null;
              return (
                <div key={sec.id} className="space-y-2">
                  <h3 className="text-xs font-semibold text-cyan-300 uppercase tracking-wider">
                    {sec.title}
                  </h3>
                  {items.map((item) => (
                    <div
                      key={item.label}
                      className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1.5"
                    >
                      <div className="flex items-center justify-between">
                        <span className="text-xs font-medium text-slate-300">{item.label}</span>
                        <button
                          onClick={() => navigator.clipboard.writeText(item.cmd)}
                          className="text-[11px] text-slate-400 hover:text-cyan-300 flex items-center gap-1 cursor-pointer"
                        >
                          <Copy className="w-3 h-3" /> Copy
                        </button>
                      </div>
                      <pre className="text-[11px] font-mono text-emerald-300 overflow-x-auto whitespace-pre-wrap">
                        {item.cmd}
                      </pre>
                    </div>
                  ))}
                </div>
              );
            })}
          </div>
        </div>
      )}
    </div>
  );
}
