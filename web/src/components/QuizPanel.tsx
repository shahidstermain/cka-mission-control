import { BookOpen, CheckCircle2, ClipboardCheck, RotateCcw, X, XCircle } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { api, errorText, post, quizPath } from "../api";
import type { QuizAttempt, QuizKind, QuizResult } from "../types";

export interface QuizTarget {
  kind: QuizKind;
  key: string;
}

interface Props {
  target: QuizTarget;
  onClose: () => void;
  /** Called after every graded submission so the campaign map can refresh its gates. */
  onGraded: (result: QuizResult) => void;
  onOpenPrimer: (chapter: number) => void;
}

const LETTERS = "ABCDE";

const KIND_LABEL: Record<QuizKind, string> = {
  chapter: "Chapter quiz · 80% to pass",
  review: "Spaced review · 2 of 3 to pass",
  microcheck: "Micro-check · both correct to pass",
};

/** Graded knowledge check: draws a seeded attempt, collects one answer per question, submits for grading. */
export default function QuizPanel({ target, onClose, onGraded, onOpenPrimer }: Props) {
  const [attempt, setAttempt] = useState<QuizAttempt | null>(null);
  const [choices, setChoices] = useState<(number | null)[]>([]);
  const [result, setResult] = useState<QuizResult | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const draw = useCallback(async () => {
    setResult(null);
    setError(null);
    try {
      const next = await api<QuizAttempt>(quizPath(target.kind, target.key));
      setAttempt(next);
      setChoices(next.questions.map(() => null));
    } catch (e) {
      setError(errorText(e));
    }
  }, [target]);

  useEffect(() => {
    draw();
  }, [draw]);

  const submit = async () => {
    if (!attempt) return;
    setSubmitting(true);
    setError(null);
    try {
      const graded = await post<QuizResult>(`${quizPath(target.kind, target.key)}/submit`, {
        seed: attempt.seed,
        answers: choices.map((c) => (c === null ? "" : LETTERS[c])),
      });
      setResult(graded);
      onGraded(graded);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setSubmitting(false);
    }
  };

  const answered = choices.every((c) => c !== null);
  const primerChapter = attempt?.questions[0]?.chapter;

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex justify-end" data-testid="quiz-panel">
      <div className="w-full max-w-2xl bg-slate-900 border-l border-slate-800 h-full overflow-y-auto p-6 space-y-4">
        <div className="flex items-start justify-between gap-3 border-b border-slate-800 pb-3">
          <div>
            <h2 className="text-base font-bold flex items-center gap-2 text-slate-100">
              <ClipboardCheck className="w-4 h-4 text-violet-400" />
              {attempt?.title ?? "Knowledge check"}
            </h2>
            <p className="text-[11px] text-slate-400 mt-0.5">
              {KIND_LABEL[target.kind]} · graded and recorded
              {attempt ? ` · attempt seed ${attempt.seed}` : ""}
            </p>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-800 cursor-pointer" aria-label="Close quiz">
            <X className="w-4 h-4" />
          </button>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">{error}</div>
        )}

        {result && (
          <div
            className={`p-4 rounded-xl border text-sm ${
              result.passed
                ? "bg-emerald-500/10 border-emerald-500/30 text-emerald-200"
                : "bg-rose-500/10 border-rose-500/30 text-rose-200"
            }`}
          >
            <p className="font-semibold">
              {result.passed ? "Passed" : "Not passed yet"}: {result.correct_count}/{result.total_count} ({result.score_pct}%)
            </p>
            {result.next_step && <p className="text-xs mt-1">{result.next_step}</p>}
            {result.section && !result.section.cleared && <p className="text-xs mt-1">{result.section.summary}</p>}
            {result.section?.cleared && <p className="text-xs mt-1">Chapter {result.section.chapter} cleared.</p>}
            {!result.passed && (
              <p className="text-xs mt-1 opacity-90">Re-read the sections below, then retry with fresh questions.</p>
            )}
          </div>
        )}

        {attempt && (
          <ol className="space-y-4">
            {attempt.questions.map((q, qi) => {
              const fb = result?.feedback[qi];
              return (
                <li key={q.id} className="p-4 rounded-xl bg-slate-950/70 border border-slate-800 space-y-2">
                  <p className="text-sm text-slate-100 font-medium">
                    {qi + 1}. {q.prompt}
                  </p>
                  <div className="space-y-1.5">
                    {q.options.map((opt, oi) => {
                      const picked = choices[qi] === oi;
                      return (
                        <label
                          key={oi}
                          className={`flex items-start gap-2 px-3 py-2 rounded-lg border text-xs cursor-pointer ${
                            picked ? "border-violet-500/60 bg-violet-500/10 text-violet-100" : "border-slate-800 text-slate-300"
                          } ${result ? "cursor-default" : "hover:border-slate-600"}`}
                        >
                          <input
                            type="radio"
                            name={q.id}
                            className="mt-0.5 accent-violet-500"
                            checked={picked}
                            disabled={result !== null}
                            onChange={() => setChoices((prev) => prev.map((c, i) => (i === qi ? oi : c)))}
                          />
                          <span>
                            <strong className="mr-1">{LETTERS[oi]})</strong>
                            {opt}
                          </span>
                        </label>
                      );
                    })}
                  </div>
                  {fb && (
                    <p className={`text-xs flex gap-1.5 ${fb.correct ? "text-emerald-300" : "text-rose-300"}`}>
                      {fb.correct ? (
                        <CheckCircle2 className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                      ) : (
                        <XCircle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                      )}
                      {fb.correct ? fb.explanation : fb.review_hint ?? "Re-read the chapter primer."}
                    </p>
                  )}
                </li>
              );
            })}
          </ol>
        )}

        <div className="flex items-center justify-between gap-2 pt-2 border-t border-slate-800">
          {primerChapter !== undefined && target.kind !== "review" ? (
            <button
              onClick={() => onOpenPrimer(primerChapter)}
              className="text-xs text-cyan-400 hover:text-cyan-300 flex items-center gap-1 cursor-pointer"
            >
              <BookOpen className="w-3.5 h-3.5" /> Open Chapter {primerChapter} primer
            </button>
          ) : (
            <span />
          )}
          {result ? (
            result.passed ? (
              <button
                onClick={onClose}
                className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-emerald-600 hover:bg-emerald-500 cursor-pointer"
              >
                Continue
              </button>
            ) : (
              <button
                onClick={draw}
                className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-violet-600 hover:bg-violet-500 flex items-center gap-1.5 cursor-pointer"
              >
                <RotateCcw className="w-3.5 h-3.5" /> Retry with new questions
              </button>
            )
          ) : (
            <button
              onClick={submit}
              disabled={!attempt || !answered || submitting}
              className="px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-violet-600 hover:bg-violet-500 disabled:opacity-50 cursor-pointer"
            >
              {submitting ? "Grading…" : answered ? "Submit answers" : "Answer every question"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
