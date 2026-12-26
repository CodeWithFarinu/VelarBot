"use client";

import React from "react";
import { PipelineStage } from "../../lib/types";

interface PipelineStagesProps {
  stages?: Record<string, PipelineStage>;
}

const ORDER = ["connection", "sync", "manage", "scan", "execute", "logs"];

const STYLE: Record<string, [string, string]> = {
  ok: [
    "border-emerald-500/60 bg-emerald-950/10 text-emerald-400",
    "fa-circle-check text-emerald-400",
  ],
  bad: [
    "border-rose-500/60 bg-rose-950/10 text-rose-400",
    "fa-circle-exclamation text-rose-400",
  ],
  paused: [
    "border-amber-500/60 bg-amber-950/10 text-amber-400",
    "fa-circle-pause text-amber-400",
  ],
  idle: [
    "border-bordercol bg-slate-900/30 text-slate-400",
    "fa-clock text-slate-500",
  ],
};

function getKind(st?: string): string {
  if (st === "ok") return "ok";
  if (st === "error" || st === "down") return "bad";
  if (st === "paused") return "paused";
  return "idle";
}

export default function PipelineStages({ stages = {} }: PipelineStagesProps) {
  return (
    <section className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl">
      <div className="flex items-center justify-between mb-3">
        <h2 className="text-xs uppercase font-bold tracking-wider text-slate-400 flex items-center space-x-2">
          <i className="fa-solid fa-network-wired text-blue-500"></i>
          <span>Pipeline Execution Stages</span>
        </h2>
        <span className="text-xs text-slate-500 italic">
          Auto-syncs every 2s
        </span>
      </div>

      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
        {ORDER.map((k) => {
          const g = stages[k] || { status: "idle" };
          const [box, icon] = STYLE[getKind(g.status)] || STYLE.idle;

          return (
            <div
              key={k}
              className={`border rounded-xl p-3 flex flex-col justify-between space-y-2 ${box} backdrop-blur-sm transition-all hover:border-blue-500/40`}
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-xs uppercase tracking-wider text-slate-200">
                  {k}
                </span>
                <i className={`fa-solid ${icon}`}></i>
              </div>
              <span
                className="text-xs text-slate-300 truncate font-mono"
                title={g.detail || "-"}
              >
                {g.detail || "-"}
              </span>
              <div className="flex items-center justify-between text-[10px] text-slate-400 pt-1 border-t border-bordercol/40">
                <span>{g.at || ""}</span>
                <span className="font-mono">
                  {g.ms != null ? `${g.ms} ms` : ""}
                </span>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
