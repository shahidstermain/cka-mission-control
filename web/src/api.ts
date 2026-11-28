import type { QuizKind } from "./types";

/** Thin typed wrapper over the Mission Control REST API; surfaces FastAPI `detail` messages as Errors. */
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init);
  let body: unknown = null;
  try {
    body = await res.json();
  } catch {
    // non-JSON (e.g. proxy error): fall through to the generic message
  }
  if (!res.ok) {
    const detail =
      body && typeof body === "object" && "detail" in body ? String((body as { detail: unknown }).detail) : "";
    throw new Error(detail || `Request failed (${res.status})`);
  }
  return body as T;
}

export const post = <T>(path: string, body?: unknown): Promise<T> =>
  api<T>(
    path,
    body === undefined
      ? { method: "POST" }
      : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) },
  );

/** REST paths for each graded knowledge-check kind (chapter quiz, spaced review, mission micro-check). */
export function quizPath(kind: QuizKind, key: string): string {
  switch (kind) {
    case "chapter":
      return `/api/quiz/${key}`;
    case "review":
      return `/api/review/${key}`;
    case "microcheck":
      return `/api/microcheck/${encodeURIComponent(key)}`;
    default: {
      const unreachable: never = kind;
      throw new Error(`Unknown quiz kind: ${String(unreachable)}`);
    }
  }
}

export const errorText = (e: unknown): string => (e instanceof Error ? e.message : String(e));

export const fmtClock = (seconds: number): string => {
  const s = Math.max(0, Math.floor(seconds));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  const sec = s % 60;
  const mm = String(m).padStart(2, "0");
  const ss = String(sec).padStart(2, "0");
  return h > 0 ? `${h}:${mm}:${ss}` : `${mm}:${ss}`;
};

/** Official CKA exam weights per curriculum domain. */
export const DOMAIN_WEIGHTS: Record<string, number> = {
  "Troubleshooting": 30,
  "Cluster Architecture, Installation & Configuration": 25,
  "Services & Networking": 20,
  "Workloads & Scheduling": 15,
  "Storage": 10,
};
