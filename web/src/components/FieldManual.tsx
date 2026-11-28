import { BookOpen, Copy, X } from "lucide-react";
import { useState } from "react";
import type { CheatSection } from "../types";

interface Props {
  sections: CheatSection[];
  onClose: () => void;
}

export default function FieldManual({ sections, onClose }: Props) {
  const [filter, setFilter] = useState("");
  const q = filter.toLowerCase();

  return (
    <div className="fixed inset-0 bg-black/60 backdrop-blur-sm z-50 flex justify-end">
      <div className="w-full max-w-xl bg-slate-900 border-l border-slate-800 h-full overflow-y-auto p-5 space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-base font-bold flex items-center gap-2">
            <BookOpen className="w-4 h-4 text-cyan-400" />
            CKA SRE Field Manual
          </h2>
          <button onClick={onClose} className="p-1.5 rounded-lg hover:bg-slate-800 cursor-pointer">
            <X className="w-4 h-4" />
          </button>
        </div>
        <input
          type="text"
          autoFocus
          placeholder="Filter commands (e.g. etcd, rbac, expose, taint)…"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
          className="w-full px-3 py-2 rounded-lg bg-slate-950 border border-slate-800 text-xs focus:outline-none focus:border-cyan-500"
        />
        {sections.map((sec) => {
          const items = sec.items.filter(
            (i) =>
              !q ||
              i.label.toLowerCase().includes(q) ||
              i.cmd.toLowerCase().includes(q) ||
              sec.title.toLowerCase().includes(q),
          );
          if (items.length === 0) return null;
          return (
            <div key={sec.id} className="space-y-2">
              <h3 className="text-xs font-semibold text-cyan-300 uppercase tracking-wider">{sec.title}</h3>
              {items.map((item) => (
                <div key={item.label} className="p-3 rounded-lg bg-slate-950 border border-slate-800 space-y-1.5">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-medium text-slate-300">{item.label}</span>
                    <button
                      onClick={() => navigator.clipboard.writeText(item.cmd)}
                      className="text-[11px] text-slate-400 hover:text-cyan-300 flex items-center gap-1 cursor-pointer"
                    >
                      <Copy className="w-3 h-3" /> Copy
                    </button>
                  </div>
                  <pre className="text-[11px] font-mono text-emerald-300 overflow-x-auto">{item.cmd}</pre>
                </div>
              ))}
            </div>
          );
        })}
      </div>
    </div>
  );
}
