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
}

export interface Chapter {
  chapter: number;
  title: string;
  learn?: string | null;
  missions: MissionSummary[];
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
