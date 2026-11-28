import { Moon } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, errorText, post } from "./api";
import CampaignMap from "./components/CampaignMap";
import FieldManual from "./components/FieldManual";
import Header from "./components/Header";
import MissionPanel from "./components/MissionPanel";
import PrimerDrawer from "./components/PrimerDrawer";
import QuizPanel, { type QuizTarget } from "./components/QuizPanel";
import TopologyPanel from "./components/TopologyPanel";
import type {
  ChapterPrimer,
  CheatSection,
  CheckResult,
  MentorReport,
  MissionDetail,
  Overview,
  Readiness,
  Topology,
} from "./types";

type Busy = "start" | "check" | "mentor" | "pause" | "resume" | "exit" | null;

export default function App() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [readiness, setReadiness] = useState<Readiness | null>(null);
  const [selectedId, setSelectedId] = useState<string>("");
  const [detail, setDetail] = useState<MissionDetail | null>(null);
  const [checkResult, setCheckResult] = useState<CheckResult | null>(null);
  const [mentor, setMentor] = useState<MentorReport | null>(null);
  const [topology, setTopology] = useState<Topology | null>(null);
  const [cheatsheet, setCheatsheet] = useState<CheatSection[]>([]);
  const [showManual, setShowManual] = useState(false);
  const [activePrimer, setActivePrimer] = useState<ChapterPrimer | null>(null);
  const [quizTarget, setQuizTarget] = useState<QuizTarget | null>(null);
  const [busy, setBusy] = useState<Busy>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [exited, setExited] = useState(false);
  const [now, setNow] = useState(() => Date.now());
  const overviewAt = useRef(Date.now());

  const loadOverview = useCallback(async () => {
    const [data, ready] = await Promise.all([api<Overview>("/api/overview"), api<Readiness>("/api/readiness")]);
    overviewAt.current = Date.now();
    setOverview(data);
    setReadiness(ready);
    // First load: land on the active mission, else the first unfinished one.
    setSelectedId((prev) => {
      if (prev) return prev;
      if (data.profile.active_mission_id) return data.profile.active_mission_id;
      const all = data.chapters.flatMap((c) => c.missions);
      return (all.find((m) => !m.completed && !m.locked) ?? all[0])?.id ?? "";
    });
  }, []);

  const loadDetail = useCallback(async (id: string) => {
    setDetail(await api<MissionDetail>(`/api/missions/${id}`));
  }, []);

  const loadTopology = useCallback(async () => {
    try {
      setTopology(await api<Topology>("/api/cluster/topology"));
    } catch {
      // transient poll errors are expected while the cluster starts or stops
    }
  }, []);

  useEffect(() => {
    loadOverview().catch((e) => setErrorMsg(errorText(e)));
    loadTopology();
    api<CheatSection[]>("/api/cheatsheet").then(setCheatsheet).catch(() => undefined);
    const topo = setInterval(loadTopology, 3500);
    const over = setInterval(() => loadOverview().catch(() => undefined), 6000);
    const tick = setInterval(() => setNow(Date.now()), 1000);
    return () => {
      clearInterval(topo);
      clearInterval(over);
      clearInterval(tick);
    };
  }, [loadOverview, loadTopology]);

  useEffect(() => {
    if (!selectedId) return;
    setCheckResult(null);
    setMentor(null);
    setErrorMsg(null);
    loadDetail(selectedId).catch((e) => setErrorMsg(errorText(e)));
  }, [selectedId, loadDetail]);

  const run = async (label: Exclude<Busy, null>, fn: () => Promise<void>) => {
    setBusy(label);
    setErrorMsg(null);
    try {
      await fn();
    } catch (e) {
      setErrorMsg(errorText(e));
    } finally {
      setBusy(null);
    }
  };

  const refreshAll = () => Promise.all([loadOverview(), loadDetail(selectedId), loadTopology()]);

  const profile = overview?.profile ?? null;
  const selectedSummary = overview?.chapters.flatMap((c) => c.missions).find((m) => m.id === selectedId) ?? null;
  const isActive = profile?.active_mission_id === selectedId;
  const paused = profile?.paused ?? false;
  // Server gives the authoritative elapsed seconds; tick locally between polls, frozen while paused.
  const elapsedSec = profile
    ? paused
      ? profile.elapsed_seconds
      : profile.elapsed_seconds + Math.max(0, Math.floor((now - overviewAt.current) / 1000))
    : 0;

  const handleStart = () =>
    run("start", async () => {
      setCheckResult(null);
      setMentor(null);
      await post(`/api/missions/${selectedId}/start`);
      await refreshAll();
    });

  const handleCheck = () =>
    run("check", async () => {
      setCheckResult(await post<CheckResult>(`/api/missions/${selectedId}/check`));
      await Promise.all([loadOverview(), loadDetail(selectedId)]);
    });

  const handleMentor = () =>
    run("mentor", async () => {
      const examMode = detail?.mission.exam_mode ?? false;
      if (examMode && !window.confirm("Using the Mentor in Exam Mode forfeits your unassisted run. Continue?")) {
        return;
      }
      setMentor(await post<MentorReport>(`/api/missions/${selectedId}/mentor${examMode ? "?force=true" : ""}`));
    });

  const handleUnlockHint = async (tier: number) => {
    const examMode = detail?.mission.exam_mode ?? false;
    if (examMode && !window.confirm("Unlocking a hint in Exam Mode forfeits unassisted status. Continue?")) return;
    try {
      await post(`/api/missions/${selectedId}/hint/${tier}${examMode ? "?force=true" : ""}`);
      await loadDetail(selectedId);
    } catch (e) {
      setErrorMsg(errorText(e));
    }
  };

  const handlePause = () =>
    run("pause", async () => {
      await post("/api/cluster/pause");
      await Promise.all([loadOverview(), loadTopology()]);
    });

  const handleResume = () =>
    run("resume", async () => {
      await post("/api/cluster/resume");
      await Promise.all([loadOverview(), loadTopology()]);
    });

  const handleOpenPrimer = async (chapter: number) => {
    try {
      setActivePrimer(await api<ChapterPrimer>(`/api/learn/${chapter}`));
    } catch (e) {
      setErrorMsg(errorText(e));
    }
  };

  const handleTestOut = (chapter: number) => {
    const cp = overview?.chapters.find((c) => c.chapter === chapter)?.section?.checkpoint_id;
    if (!cp) return;
    const ok = window.confirm(
      `Test out of Chapter ${chapter}? This starts its checkpoint exam cold. Pass it without hints, Mentor or ` +
        "solution to skip the practice missions (they earn no XP). The chapter quiz is still required.",
    );
    if (!ok) return;
    setSelectedId(cp);
    return run("start", async () => {
      setCheckResult(null);
      setMentor(null);
      await post(`/api/sections/${chapter}/testout`);
      await Promise.all([loadOverview(), loadDetail(cp), loadTopology()]);
    });
  };

  const handleExit = () => {
    if (!window.confirm("Save progress, hibernate the cluster and shut down this dashboard?")) return;
    return run("exit", async () => {
      await post("/api/system/exit");
      setExited(true);
    });
  };

  if (exited) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-slate-950 text-slate-100">
        <div className="max-w-md text-center space-y-3 p-8">
          <Moon className="w-10 h-10 mx-auto text-sky-300" />
          <h1 className="text-xl font-bold">See you next session</h1>
          <p className="text-sm text-slate-400">
            Progress saved, mission timer frozen, and the cluster and Podman VM are hibernated (0 GB RAM in use). Run{" "}
            <code className="text-cyan-300">cka resume</code> and <code className="text-cyan-300">cka ui</code> to
            continue.
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-950 text-slate-100">
      <Header
        profile={profile}
        topology={topology}
        busy={busy}
        onPause={handlePause}
        onResume={handleResume}
        onExit={handleExit}
        onOpenManual={() => setShowManual(true)}
      />

      {paused && (
        <div className="px-5 py-2 bg-sky-500/10 border-b border-sky-500/30 text-xs text-sky-200 flex items-center gap-2">
          <Moon className="w-3.5 h-3.5" />
          Session paused: the mission timer is frozen and the cluster is hibernated. Press Resume when you're back.
        </div>
      )}

      <div className="flex-1 grid grid-cols-1 lg:grid-cols-12 min-h-0">
        <CampaignMap
          overview={overview}
          readiness={readiness}
          selectedId={selectedId}
          onSelect={setSelectedId}
          onOpenPrimer={handleOpenPrimer}
          onOpenQuiz={setQuizTarget}
          onTestOut={handleTestOut}
        />
        {detail ? (
          <MissionPanel
            detail={detail}
            checkResult={checkResult}
            mentor={mentor}
            isActive={isActive}
            paused={paused}
            elapsedSec={elapsedSec}
            busy={busy}
            errorMsg={errorMsg}
            onStart={handleStart}
            onCheck={handleCheck}
            onMentor={handleMentor}
            onUnlockHint={handleUnlockHint}
            onOpenPrimer={handleOpenPrimer}
            summary={selectedSummary}
            onOpenQuiz={setQuizTarget}
          />
        ) : (
          <main className="lg:col-span-5 p-5 text-sm text-slate-500">
            {errorMsg ?? "Loading campaign…"}
          </main>
        )}
        <TopologyPanel topology={topology} namespace={detail?.mission.namespace} />
      </div>

      {showManual && <FieldManual sections={cheatsheet} onClose={() => setShowManual(false)} />}
      {quizTarget && (
        <QuizPanel
          target={quizTarget}
          onClose={() => setQuizTarget(null)}
          onGraded={() => loadOverview().catch(() => undefined)}
          onOpenPrimer={(chapter) => {
            setQuizTarget(null);
            handleOpenPrimer(chapter);
          }}
        />
      )}
      {activePrimer && <PrimerDrawer primer={activePrimer} onClose={() => setActivePrimer(null)} />}
    </div>
  );
}
