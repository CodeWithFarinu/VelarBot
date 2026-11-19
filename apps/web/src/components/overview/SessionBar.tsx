"use client";

import React, { useEffect, useState } from "react";
import { get } from "../../lib/api";

interface SessionsData {
  utc_time: string;
  hour: number;
  tokyo: boolean;
  london: boolean;
  new_york: boolean;
  overlap: boolean;
  rollover: boolean;
  active_sessions: string[];
  is_prime_scalping: boolean;
}

export default function SessionBar() {
  const [sessions, setSessions] = useState<SessionsData | null>(null);

  const fetchSessions = async () => {
    try {
      const data = await get<SessionsData>("sessions");
      if (data) setSessions(data);
    } catch {
      // Fallback local UTC calculation if API fails
      const now = new Date();
      const hour = now.getUTCHours();
      const tokyo = hour >= 0 && hour < 9;
      const london = hour >= 7 && hour < 16;
      const ny = hour >= 12 && hour < 21;
      const overlap = hour >= 12 && hour < 16;
      setSessions({
        utc_time: now.toISOString().replace("T", " ").substring(0, 19) + " UTC",
        hour,
        tokyo,
        london,
        new_york: ny,
        overlap,
        rollover: (hour === 21 && now.getUTCMinutes() >= 30) || hour === 22,
        active_sessions: overlap
          ? ["London/NY Overlap"]
          : london
          ? ["London"]
          : ny
          ? ["New York"]
          : tokyo
          ? ["Tokyo"]
          : ["Off-Hours"],
        is_prime_scalping: overlap || (london && hour >= 8),
      });
    }
  };

  useEffect(() => {
    fetchSessions();
    const interval = setInterval(fetchSessions, 30000);
    return () => clearInterval(interval);
  }, []);

  return (
    <div className="bg-cardbg border border-bordercol rounded-xl p-3.5 shadow-sm flex flex-wrap items-center justify-between gap-3 text-xs">
      {/* Session indicators */}
      <div className="flex flex-wrap items-center gap-2">
        <span className="text-slate-400 font-medium flex items-center gap-1.5 mr-1">
          <i className="fa-solid fa-globe text-blue-400"></i>
          <span>Forex Sessions:</span>
        </span>

        {/* London / NY Overlap badge */}
        {sessions?.overlap && (
          <span className="px-2.5 py-1 rounded-md bg-amber-500/20 text-amber-300 font-semibold border border-amber-500/40 flex items-center gap-1.5 animate-pulse">
            <span className="w-2 h-2 rounded-full bg-amber-400"></span>
            <span>London/NY Overlap (Peak Volatility)</span>
          </span>
        )}

        {/* London */}
        <span
          className={`px-2.5 py-1 rounded-md border font-medium flex items-center gap-1.5 ${
            sessions?.london
              ? "bg-blue-600/20 text-blue-300 border-blue-500/40"
              : "bg-slate-900/40 text-slate-500 border-bordercol"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              sessions?.london ? "bg-blue-400 animate-pulse" : "bg-slate-600"
            }`}
          ></span>
          <span>London (07-16 UTC)</span>
        </span>

        {/* New York */}
        <span
          className={`px-2.5 py-1 rounded-md border font-medium flex items-center gap-1.5 ${
            sessions?.new_york
              ? "bg-emerald-600/20 text-emerald-300 border-emerald-500/40"
              : "bg-slate-900/40 text-slate-500 border-bordercol"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              sessions?.new_york ? "bg-emerald-400 animate-pulse" : "bg-slate-600"
            }`}
          ></span>
          <span>New York (12-21 UTC)</span>
        </span>

        {/* Tokyo */}
        <span
          className={`px-2.5 py-1 rounded-md border font-medium flex items-center gap-1.5 ${
            sessions?.tokyo
              ? "bg-purple-600/20 text-purple-300 border-purple-500/40"
              : "bg-slate-900/40 text-slate-500 border-bordercol"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              sessions?.tokyo ? "bg-purple-400 animate-pulse" : "bg-slate-600"
            }`}
          ></span>
          <span>Tokyo (00-09 UTC)</span>
        </span>

        {/* Rollover Warning */}
        {sessions?.rollover && (
          <span className="px-2.5 py-1 rounded-md bg-rose-500/20 text-rose-300 font-semibold border border-rose-500/40 flex items-center gap-1.5">
            <i className="fa-solid fa-triangle-exclamation"></i>
            <span>Rollover Blackout (Spreads Elevated)</span>
          </span>
        )}
      </div>

      {/* Live UTC Clock & Scalping Edge status */}
      <div className="flex items-center space-x-3 ml-auto">
        <div className="flex items-center space-x-1.5 text-slate-300 bg-slate-900/60 px-3 py-1 rounded-lg border border-bordercol">
          <i className="fa-regular fa-clock text-slate-400"></i>
          <span className="font-mono text-slate-200">{sessions?.utc_time || "Loading UTC..."}</span>
        </div>

        <span
          className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
            sessions?.is_prime_scalping
              ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
              : "bg-slate-800 text-slate-400 border border-bordercol"
          }`}
        >
          {sessions?.is_prime_scalping ? "PRIME LIQUIDITY" : "STANDARD REGIME"}
        </span>
      </div>
    </div>
  );
}
