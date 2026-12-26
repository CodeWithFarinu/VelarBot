"use client";

import React, { useEffect, useState } from "react";
import { get } from "../../lib/api";

interface SessionsData {
  utc_time: string;
  hour: number;
  minute?: number;
  is_forex_open?: boolean;
  forex_status_text?: string;
  sydney?: boolean;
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
      const day = now.getUTCDay(); // 0 is Sunday, 5 is Friday, 6 is Saturday
      const isForexOpen = !(
        day === 6 ||
        (day === 5 && hour >= 22) ||
        (day === 0 && hour < 22)
      );

      const sydney = hour >= 21 || hour < 6;
      const tokyo = hour >= 0 && hour < 9;
      const london = hour >= 7 && hour < 16;
      const ny = hour >= 12 && hour < 21;
      const overlap = hour >= 12 && hour < 16;
      setSessions({
        utc_time: now.toISOString().replace("T", " ").substring(0, 19) + " UTC",
        hour,
        minute: now.getUTCMinutes(),
        is_forex_open: isForexOpen,
        forex_status_text: isForexOpen
          ? "Global FX Open"
          : "Weekend Closed (Opens Sun 22:00 UTC)",
        sydney: isForexOpen && sydney,
        tokyo: isForexOpen && tokyo,
        london: isForexOpen && london,
        new_york: isForexOpen && ny,
        overlap: isForexOpen && overlap,
        rollover: (hour === 21 && now.getUTCMinutes() >= 30) || hour === 22,
        active_sessions: !isForexOpen
          ? ["Weekend Standby"]
          : overlap
            ? ["London/NY Overlap"]
            : london
              ? ["London"]
              : ny
                ? ["New York"]
                : tokyo
                  ? ["Tokyo"]
                  : sydney
                    ? ["Sydney"]
                    : ["Off-Hours"],
        is_prime_scalping: isForexOpen && (overlap || (london && hour >= 8)),
      });
    }
  };

  useEffect(() => {
    fetchSessions();
    const interval = setInterval(fetchSessions, 15000);
    return () => clearInterval(interval);
  }, []);

  const isForexOpen = sessions?.is_forex_open ?? true;

  return (
    <div className="bg-cardbg border border-bordercol rounded-xl p-3.5 shadow-sm flex flex-wrap items-center justify-between gap-3 text-xs">
      {/* Session indicators & Market Open/Closed Status */}
      <div className="flex flex-wrap items-center gap-2">
        {/* Global Market Open/Closed Master Indicator */}
        <div
          className={`px-3 py-1 rounded-md border font-semibold flex items-center gap-2 ${
            isForexOpen
              ? "bg-emerald-500/15 text-emerald-300 border-emerald-500/30"
              : "bg-amber-500/15 text-amber-300 border-amber-500/30"
          }`}
          title={
            sessions?.forex_status_text ||
            (isForexOpen ? "Forex Market Live" : "Forex Market Closed")
          }
        >
          <span
            className={`w-2 h-2 rounded-full ${
              isForexOpen ? "bg-emerald-400 animate-pulse" : "bg-amber-400"
            }`}
          ></span>
          <span>
            {isForexOpen
              ? "FOREX MARKET: OPEN"
              : "FOREX MARKET: CLOSED (WEEKEND)"}
          </span>
        </div>

        {/* Crypto 24/7 status */}
        <span className="px-2 py-1 rounded-md bg-cyan-500/10 text-cyan-400 border border-cyan-500/20 font-medium flex items-center gap-1.5 hidden sm:inline-flex">
          <span className="w-1.5 h-1.5 rounded-full bg-cyan-400"></span>
          <span>Crypto: 24/7 Live</span>
        </span>

        {/* London / NY Overlap badge */}
        {sessions?.overlap && isForexOpen && (
          <span className="px-2.5 py-1 rounded-md bg-amber-500/20 text-amber-300 font-semibold border border-amber-500/40 flex items-center gap-1.5 animate-pulse">
            <span className="w-2 h-2 rounded-full bg-amber-400"></span>
            <span>London/NY Overlap (Peak Volatility)</span>
          </span>
        )}

        {/* London */}
        <span
          className={`px-2.5 py-1 rounded-md border font-medium flex items-center gap-1.5 ${
            sessions?.london && isForexOpen
              ? "bg-blue-600/20 text-blue-300 border-blue-500/40"
              : "bg-slate-900/40 text-slate-500 border-bordercol"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              sessions?.london && isForexOpen
                ? "bg-blue-400 animate-pulse"
                : "bg-slate-600"
            }`}
          ></span>
          <span>
            London {sessions?.london && isForexOpen ? "(OPEN)" : "(CLOSED)"}
          </span>
        </span>

        {/* New York */}
        <span
          className={`px-2.5 py-1 rounded-md border font-medium flex items-center gap-1.5 ${
            sessions?.new_york && isForexOpen
              ? "bg-emerald-600/20 text-emerald-300 border-emerald-500/40"
              : "bg-slate-900/40 text-slate-500 border-bordercol"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              sessions?.new_york && isForexOpen
                ? "bg-emerald-400 animate-pulse"
                : "bg-slate-600"
            }`}
          ></span>
          <span>
            New York {sessions?.new_york && isForexOpen ? "(OPEN)" : "(CLOSED)"}
          </span>
        </span>

        {/* Tokyo */}
        <span
          className={`px-2.5 py-1 rounded-md border font-medium flex items-center gap-1.5 ${
            sessions?.tokyo && isForexOpen
              ? "bg-purple-600/20 text-purple-300 border-purple-500/40"
              : "bg-slate-900/40 text-slate-500 border-bordercol"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              sessions?.tokyo && isForexOpen
                ? "bg-purple-400 animate-pulse"
                : "bg-slate-600"
            }`}
          ></span>
          <span>
            Tokyo {sessions?.tokyo && isForexOpen ? "(OPEN)" : "(CLOSED)"}
          </span>
        </span>

        {/* Sydney */}
        <span
          className={`px-2.5 py-1 rounded-md border font-medium flex items-center gap-1.5 hidden md:inline-flex ${
            sessions?.sydney && isForexOpen
              ? "bg-teal-600/20 text-teal-300 border-teal-500/40"
              : "bg-slate-900/40 text-slate-500 border-bordercol"
          }`}
        >
          <span
            className={`w-1.5 h-1.5 rounded-full ${
              sessions?.sydney && isForexOpen
                ? "bg-teal-400 animate-pulse"
                : "bg-slate-600"
            }`}
          ></span>
          <span>
            Sydney {sessions?.sydney && isForexOpen ? "(OPEN)" : "(CLOSED)"}
          </span>
        </span>

        {/* Rollover Warning */}
        {sessions?.rollover && isForexOpen && (
          <span className="px-2.5 py-1 rounded-md bg-rose-500/20 text-rose-300 font-semibold border border-rose-500/40 flex items-center gap-1.5">
            <i className="fa-solid fa-triangle-exclamation"></i>
            <span>Rollover Blackout</span>
          </span>
        )}
      </div>

      {/* Live UTC Clock & Scalping Edge status */}
      <div className="flex items-center space-x-3 ml-auto">
        <div className="flex items-center space-x-1.5 text-slate-300 bg-slate-900/60 px-3 py-1 rounded-lg border border-bordercol">
          <i className="fa-regular fa-clock text-slate-400"></i>
          <span className="font-mono text-slate-200">
            {sessions?.utc_time || "Loading UTC..."}
          </span>
        </div>

        <span
          className={`px-2.5 py-1 rounded-md text-[11px] font-bold ${
            sessions?.is_prime_scalping
              ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 animate-pulse"
              : "bg-slate-800 text-slate-400 border border-bordercol"
          }`}
        >
          {sessions?.is_prime_scalping ? "PRIME LIQUIDITY" : "STANDARD REGIME"}
        </span>
      </div>
    </div>
  );
}
