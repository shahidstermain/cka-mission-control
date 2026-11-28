export type PowerState = "running" | "paused" | "missing" | "starting";

export interface MissionSummary {
  id: string;
  title: string;
  learn?: string | null;
  cka_domain: string;
  difficulty: string;
  par_minutes: number;
  xp: number;
  exam_mode: boolean;
  completed: boolean;
  best_score_pct: number;
  best_time_seconds: number | null;
  checkpoint: boolean;
  locked: boolean;
  lock_reason: string | null;
  skipped: boolean;
  microcheck_required: boolean;
  microcheck_passed: boolean;
}

/** One chapter's gate state from the server (see cka_labs/gating.py). */
export interface SectionInfo {
  chapter: number;
  title: string;
  unlocked: boolean;
  cleared: boolean;
  tested_out: boolean;
  lock_reason: string | null;
  practice_total: number;
  practice_done: number;
  microchecks_pending: string[];
  quiz_best_pct: number;
  quiz_attempts: number;
  quiz_passed: boolean;
  quiz_pass_pct: number;
  review_required: boolean;
  review_passed: boolean;
  checkpoint_id: string | null;
  checkpoint_passed: boolean;
  can_test_out: boolean;
  summary: string;
  requirements: { label: string; done: boolean }[];
}

export interface Chapter {
  chapter: number;
  title: string;
  learn?: string | null;
  section: SectionInfo | null;
  missions: MissionSummary[];
}

export type QuizKind = "chapter" | "review" | "microcheck";

/** A seeded attempt as served to the browser (no answer keys). */
export interface QuizAttempt {
  kind: QuizKind;
  key: string;
  seed: number;
  title: string;
  pass_correct: number;
  total: number;
  questions: { id: string; chapter: number; prompt: string; options: string[] }[];
}

export interface QuizResult {
  kind: QuizKind;
  key: string;
  seed: number;
  title: string;
  correct_count: number;
  total_count: number;
  score_pct: number;
  passed: boolean;
  feedback: {
    index: number;
    id: string;
    correct: boolean;
    explanation: string;
    review_hint: string | null;
  }[];
  next_step?: string | null;
  section?: SectionInfo | null;
}

export interface Profile {
  total_xp: number;
  rank: string;
  next_rank: string | null;
  next_rank_xp: number | null;
  streak_days: number;
  active_mission_id: string | null;
  active_started_at: string | null;
  failed_checks: number;
  completed_count: number;
  total_missions: number;
  paused: boolean;
  elapsed_seconds: number;
  power_state: PowerState;
  gating: boolean;
}

export interface Overview {
  profile: Profile;
  domains: Record<string, { total: number; completed: number }>;
  chapters: Chapter[];
}

export interface Hint {
  tier: number;
  unlocked: boolean;
  text: string | null;
}

export interface MissionDetail {
  mission: {
    id: string;
    chapter: number;
    chapter_title: string;
    title: string;
    learn?: string | null;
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
    hints: Hint[];
    solution_md: string | null;
  };
  progress: {
    completed: boolean;
    best_score_pct: number;
    attempts: number;
    xp_earned: number;
    hints_unlocked: number[];
  };
}

export interface CheckResult {
  passed: boolean;
  score_pct: number;
  earned_xp: number;
  par_bonus_xp: number;
  elapsed_seconds: number;
  overtime: boolean;
  objectives: { id: string; description: string; passed: boolean; message: string }[];
  next_step: string | null;
}

export interface MentorReport {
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

export interface TopologyNode {
  name: string;
  roles: string[];
  ready: boolean;
  unschedulable: boolean;
  taints: string[];
}

export interface TopologyPod {
  name: string;
  namespace: string;
  node: string;
  phase: string;
  status_reason: string;
  ready: string;
  restarts: number;
}

export interface Topology {
  reachable: boolean;
  power_state: PowerState;
  nodes: TopologyNode[];
  pods: TopologyPod[];
  services: { name: string; namespace: string; type: string; ports: string[] }[];
  pvcs: { name: string; namespace: string; status: string; capacity: string }[];
}

export interface DomainReadiness {
  domain: string;
  weight: number;
  mastery_pct: number;
  completed: number;
  total: number;
}

export interface Readiness {
  score: number;
  verdict: string;
  domains: DomainReadiness[];
  best_mock_pct: number;
  passed_mock_unassisted: boolean;
  weakest_domain: string | null;
  next_mission_id: string | null;
  next_mission_title: string | null;
  badge_url: string;
  share_markdown: string;
  notes: string[];
}

export interface CheatSection {
  id: string;
  title: string;
  items: { label: string; cmd: string }[];
}

export interface ChapterPrimer {
  chapter: number;
  path: string;
  markdown: string;
}
