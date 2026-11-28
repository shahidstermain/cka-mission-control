import { GraduationCap, Terminal, X } from "lucide-react";
import type { ChapterPrimer } from "../types";

interface Props {
  primer: ChapterPrimer;
  onClose: () => void;
}

type Block =
  | { type: "h1" | "h2" | "h3"; text: string }
  | { type: "code"; lang: string; text: string }
  | { type: "list"; items: string[] }
  | { type: "para"; text: string };

function parseBlocks(markdown: string): Block[] {
  const lines = markdown.split("\n");
  const blocks: Block[] = [];
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) {
      i++;
      continue;
    }
    if (line.startsWith("```")) {
      const lang = line.slice(3).trim();
      const codeLines: string[] = [];
      i++;
      while (i < lines.length && !lines[i].startsWith("```")) {
        codeLines.push(lines[i]);
        i++;
      }
      i++;
      blocks.push({ type: "code", lang, text: codeLines.join("\n") });
      continue;
    }
    if (line.startsWith("# ")) {
      blocks.push({ type: "h1", text: line.slice(2).trim() });
      i++;
      continue;
    }
    if (line.startsWith("## ")) {
      blocks.push({ type: "h2", text: line.slice(3).trim() });
      i++;
      continue;
    }
    if (line.startsWith("### ")) {
      blocks.push({ type: "h3", text: line.slice(4).trim() });
      i++;
      continue;
    }
    if (/^(\s*[-*]|\s*\d+\.)\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^(\s*[-*]|\s*\d+\.)\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^(\s*[-*]|\s*\d+\.)\s+/, ""));
        i++;
      }
      blocks.push({ type: "list", items });
      continue;
    }
    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].startsWith("#") &&
      !lines[i].startsWith("```") &&
      !/^(\s*[-*]|\s*\d+\.)\s+/.test(lines[i])
    ) {
      paraLines.push(lines[i]);
      i++;
    }
    blocks.push({ type: "para", text: paraLines.join(" ") });
  }
  return blocks;
}

export default function PrimerDrawer({ primer, onClose }: Props) {
  const blocks = parseBlocks(primer.markdown);

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex justify-end">
      <div className="w-full max-w-2xl bg-slate-900 border-l border-slate-800 h-full overflow-y-auto p-6 space-y-4">
        <div className="flex items-start justify-between gap-3 border-b border-slate-800 pb-3">
          <div>
            <h2 className="text-base font-bold flex items-center gap-2 text-slate-100">
              <GraduationCap className="w-4 h-4 text-cyan-400" />
              Chapter {primer.chapter} Concept Primer
            </h2>
            <p className="text-[11px] text-slate-400 mt-0.5 font-mono">{primer.path}</p>
          </div>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-800 cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>

        <div className="p-3 rounded-lg bg-cyan-500/10 border border-cyan-500/25 text-xs text-cyan-200 flex items-center gap-2">
          <Terminal className="w-4 h-4 shrink-0" />
          <span>
            In terminal: run <code className="px-1 py-0.5 rounded bg-slate-950">cka learn {primer.chapter}</code> and{" "}
            <code className="px-1 py-0.5 rounded bg-slate-950">cka quiz {primer.chapter}</code> before the labs.
          </span>
        </div>

        <div className="space-y-3 text-xs leading-relaxed text-slate-300">
          {blocks.map((block, idx) => {
            if (block.type === "h1") {
              return (
                <h3 key={idx} className="text-base font-bold text-slate-100 pt-1">
                  {block.text}
                </h3>
              );
            }
            if (block.type === "h2") {
              return (
                <h4 key={idx} className="text-sm font-semibold text-cyan-300 pt-2">
                  {block.text}
                </h4>
              );
            }
            if (block.type === "h3") {
              return (
                <h5 key={idx} className="text-xs font-semibold text-slate-200 uppercase tracking-wider pt-1">
                  {block.text}
                </h5>
              );
            }
            if (block.type === "code") {
              return (
                <div key={idx} className="rounded-lg bg-slate-950 border border-slate-800 p-3 overflow-x-auto">
                  {block.lang && (
                    <p className="text-[10px] uppercase tracking-wider text-slate-500 mb-1.5">{block.lang}</p>
                  )}
                  <pre className="text-[11px] font-mono text-emerald-300 whitespace-pre">{block.text}</pre>
                </div>
              );
            }
            if (block.type === "list") {
              return (
                <ul key={idx} className="list-disc pl-5 space-y-1 text-slate-300">
                  {block.items.map((item, j) => (
                    <li key={j}>{item}</li>
                  ))}
                </ul>
              );
            }
            return <p key={idx}>{block.text}</p>;
          })}
        </div>
      </div>
    </div>
  );
}
