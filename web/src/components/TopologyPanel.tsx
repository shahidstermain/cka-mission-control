import { Database, Moon, Network, Server, ShieldAlert } from "lucide-react";
import type { Topology } from "../types";

interface Props {
  topology: Topology | null;
  namespace: string | undefined;
}

const podBadge = (phase: string, reason: string): string =>
  phase === "Running" && reason === "Running"
    ? "bg-emerald-500/15 text-emerald-300"
    : phase === "Pending"
      ? "bg-amber-500/15 text-amber-300"
      : "bg-rose-500/15 text-rose-300";

export default function TopologyPanel({ topology, namespace }: Props) {
  const inNs = <T extends { namespace: string }>(items: T[]) => items.filter((i) => i.namespace === namespace);
  const unscheduled = topology ? inNs(topology.pods).filter((p) => p.node === "unscheduled") : [];
  const services = topology ? inNs(topology.services) : [];
  const pvcs = topology ? inNs(topology.pvcs) : [];

  return (
    <aside className="lg:col-span-4 border-l border-slate-800 bg-slate-900/30 p-4 overflow-y-auto max-h-[calc(100vh-61px)] space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold flex items-center gap-2">
          <Server className="w-4 h-4 text-cyan-400" />
          Live Cluster Topology
        </h3>
        <span className="text-[11px] text-slate-500">
          ns <code className="text-amber-300">{namespace ?? "—"}</code> · sync 3.5s
        </span>
      </div>

      {!topology?.reachable ? (
        <div className="p-4 rounded-xl bg-slate-900 border border-slate-800 text-xs text-slate-400 space-y-2">
          {topology?.power_state === "paused" ? (
            <>
              <div className="flex items-center gap-2 text-sky-300 font-semibold">
                <Moon className="w-4 h-4" />
                Cluster is hibernated
              </div>
              <p>
                Pods, ETCD state and your mission timer are saved. Press <strong>Resume</strong> (or run{" "}
                <code className="text-cyan-300">cka resume</code>) to wake it up.
              </p>
            </>
          ) : (
            <>
              <div className="flex items-center gap-2 text-rose-400 font-semibold">
                <ShieldAlert className="w-4 h-4" />
                Cluster not connected
              </div>
              <p>
                Run <code className="text-cyan-300">cka cluster up</code> to create the 3-node Kind cluster.
              </p>
            </>
          )}
        </div>
      ) : (
        <div className="space-y-3">
          {topology.nodes.map((node) => {
            const nodePods = inNs(topology.pods).filter((p) => p.node === node.name);
            return (
              <div key={node.name} className="p-3.5 rounded-xl bg-slate-900 border border-slate-800 space-y-2.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className={`w-2 h-2 rounded-full ${node.ready ? "bg-emerald-400" : "bg-rose-400"}`} />
                    <span className="text-xs font-semibold">{node.name}</span>
                    {!node.ready && <span className="text-[10px] text-rose-300">NotReady</span>}
                  </div>
                  <div className="flex items-center gap-1">
                    {node.unschedulable && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-amber-500/20 text-amber-300">Cordoned</span>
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
                    <p className="text-[11px] text-slate-600 italic">No pods from this lab on this node</p>
                  ) : (
                    nodePods.map((pod) => (
                      <div
                        key={`${pod.namespace}/${pod.name}`}
                        className="px-2.5 py-1.5 rounded bg-slate-950 border border-slate-800 flex items-center justify-between text-[11px]"
                      >
                        <span className="truncate font-mono text-slate-200">{pod.name}</span>
                        <span className={`shrink-0 ml-2 px-1.5 py-0.5 rounded text-[10px] ${podBadge(pod.phase, pod.status_reason)}`}>
                          {pod.status_reason} ({pod.ready}){pod.restarts > 0 ? ` ↻${pod.restarts}` : ""}
                        </span>
                      </div>
                    ))
                  )}
                </div>
              </div>
            );
          })}

          {unscheduled.length > 0 && (
            <div className="p-3 rounded-xl bg-amber-500/10 border border-amber-500/30 space-y-1.5">
              <p className="text-xs font-semibold text-amber-300">Unscheduled (Pending) pods</p>
              {unscheduled.map((p) => (
                <div key={p.name} className="text-[11px] font-mono text-amber-200">
                  {p.name}
                </div>
              ))}
            </div>
          )}

          {services.length > 0 && (
            <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 space-y-1.5">
              <p className="text-xs font-semibold flex items-center gap-1.5">
                <Network className="w-3.5 h-3.5 text-cyan-400" /> Services
              </p>
              {services.map((s) => (
                <div key={s.name} className="text-[11px] font-mono text-slate-300 flex justify-between">
                  <span>{s.name}</span>
                  <span className="text-slate-500">
                    {s.type} · {s.ports.join(",")}
                  </span>
                </div>
              ))}
            </div>
          )}

          {pvcs.length > 0 && (
            <div className="p-3 rounded-xl bg-slate-900 border border-slate-800 space-y-1.5">
              <p className="text-xs font-semibold flex items-center gap-1.5">
                <Database className="w-3.5 h-3.5 text-cyan-400" /> PersistentVolumeClaims
              </p>
              {pvcs.map((p) => (
                <div key={p.name} className="text-[11px] font-mono text-slate-300 flex justify-between">
                  <span>{p.name}</span>
                  <span className={p.status === "Bound" ? "text-emerald-400" : "text-amber-300"}>
                    {p.status} {p.capacity}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </aside>
  );
}
