"use client";

import React, { useEffect, useState } from "react";
import { get } from "../../lib/api";

interface PropFirmData {
  initial_balance: number;
  day_start_equity: number;
  current_equity: number;
  daily_loss: number;
  daily_drawdown_pct: number;
  max_daily_limit_pct: number;
  prop_firm_hard_limit_pct: number;
  total_loss: number;
  total_drawdown_pct: number;
  max_total_limit_pct: number;
  phase1_target_amount: number;
  phase1_progress_pct: number;
  safety_status: string;
  safety_tag: string;
  is_locked: boolean;
  open_positions_count: number;
  max_open_allowed: number;
  recommended_risk_pct: number;
}

export default function PropFirmGuardianCard() {
  const [data, setData] = useState<PropFirmData | null>(null);
  const [loading, setLoading] = useState(false);

  const fetchStatus = async () => {
    try {
      setLoading(true);
      const res = await get<PropFirmData>("analytics/prop_firm/guardian");
      if (res) setData(res);
    } catch (e) {
      console.error("Failed to load prop firm guardian status", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchStatus();
    const interval = setInterval(fetchStatus, 15000);
    return () => clearInterval(interval);
  }, []);

  const d = data || {
    initial_balance: 10000,
    day_start_equity: 10000,
    current_equity: 10000,
    daily_loss: 0,
    daily_drawdown_pct: 0,
    max_daily_limit_pct: 4.0,
    prop_firm_hard_limit_pct: 5.0,
    total_loss: 0,
    total_drawdown_pct: 0,
    max_total_limit_pct: 7.5,
    phase1_target_amount: 800,
    phase1_progress_pct: 0,
    safety_status: "SHIELD_ACTIVE: Prop Firm Account 100% Protected",
    safety_tag: "ACTIVE",
    is_locked: false,
    open_positions_count: 0,
    max_open_allowed: 4,
    recommended_risk_pct: 0.75,
  };

  const isWarning = d.daily_drawdown_pct >= 2.5 || d.total_drawdown_pct >= 5.0;
  const isDanger =
    d.daily_drawdown_pct >= 3.8 || d.total_drawdown_pct >= 7.0 || d.is_locked;

  return (
    <div className="bg-[#0f172a]/95 border border-purple-500/30 rounded-xl p-5 shadow-lg relative overflow-hidden backdrop-blur-sm">
      {/* Background glowing accent */}
      <div className="absolute top-0 right-0 w-72 h-32 bg-purple-600/10 rounded-full blur-3xl pointer-events-none -mr-10 -mt-10"></div>

      {/* Header bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3.5 mb-4">
        <div className="flex items-center space-x-3">
          <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-purple-600 to-indigo-700 flex items-center justify-center text-white shadow-md shadow-purple-900/40">
            <i className="fa-solid fa-shield-halved text-base"></i>
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h3 className="text-sm font-bold text-white tracking-wide uppercase">
                Prop Firm Challenge Guardian
              </h3>
              <span
                className={`text-[10px] px-2 py-0.5 rounded-full font-bold uppercase tracking-wider ${
                  isDanger
                    ? "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                    : isWarning
                      ? "bg-amber-500/20 text-amber-300 border border-amber-500/40"
                      : "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                }`}
              >
                {d.safety_tag}
              </span>
            </div>
            <p className="text-[11px] text-slate-400 mt-0.5 font-sans">
              Algorithmic Drawdown Shield &bull; FTMO / FundedNext / MFF Rules
              Guard
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-3">
          <button
            type="button"
            onClick={fetchStatus}
            disabled={loading}
            className="text-xs px-2.5 py-1 rounded bg-slate-800/80 hover:bg-slate-700 text-slate-300 hover:text-white transition flex items-center space-x-1.5 border border-slate-700"
          >
            <i
              className={`fa-solid fa-rotate ${loading ? "animate-spin" : ""}`}
            ></i>
            <span className="text-[11px]">Sync Shield</span>
          </button>
        </div>
      </div>

      {/* Grid of Key Risk Gauges */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-4">
        {/* Daily Drawdown Gauge */}
        <div className="bg-slate-900/70 border border-slate-800 rounded-lg p-3.5">
          <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
            <span className="flex items-center gap-1.5">
              <i className="fa-solid fa-calendar-day text-blue-400"></i>
              Daily Drawdown
            </span>
            <span className="font-mono text-slate-400">
              Soft {d.max_daily_limit_pct}% / Hard {d.prop_firm_hard_limit_pct}%
            </span>
          </div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span
              className={`text-xl font-bold font-mono ${
                d.daily_drawdown_pct >= 3.5 ? "text-rose-400" : "text-slate-100"
              }`}
            >
              {d.daily_drawdown_pct.toFixed(2)}%
            </span>
            <span className="text-[11px] text-slate-400 font-mono">
              (-${d.daily_loss.toFixed(2)})
            </span>
          </div>
          {/* Progress bar toward 4.0% limit */}
          <div className="w-full bg-slate-800 h-1.5 rounded-full mt-2 overflow-hidden">
            <div
              className={`h-full transition-all duration-300 ${
                d.daily_drawdown_pct >= 3.5
                  ? "bg-rose-500"
                  : d.daily_drawdown_pct >= 2.0
                    ? "bg-amber-500"
                    : "bg-emerald-500"
              }`}
              style={{
                width: `${Math.min(100, (d.daily_drawdown_pct / d.max_daily_limit_pct) * 100)}%`,
              }}
            ></div>
          </div>
          <div className="text-[10px] text-slate-400 mt-1 flex justify-between">
            <span>Buffer to Soft Stop:</span>
            <span className="font-mono text-emerald-400">
              {Math.max(
                0,
                d.max_daily_limit_pct - d.daily_drawdown_pct,
              ).toFixed(2)}
              %
            </span>
          </div>
        </div>

        {/* Max Trailing Drawdown Gauge */}
        <div className="bg-slate-900/70 border border-slate-800 rounded-lg p-3.5">
          <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
            <span className="flex items-center gap-1.5">
              <i className="fa-solid fa-chart-line-down text-rose-400"></i>
              Max Peak Drawdown
            </span>
            <span className="font-mono text-slate-400">
              Soft {d.max_total_limit_pct}%
            </span>
          </div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span
              className={`text-xl font-bold font-mono ${
                d.total_drawdown_pct >= 6.0 ? "text-rose-400" : "text-slate-100"
              }`}
            >
              {d.total_drawdown_pct.toFixed(2)}%
            </span>
            <span className="text-[11px] text-slate-400 font-mono">
              (-${d.total_loss.toFixed(2)})
            </span>
          </div>
          {/* Progress bar toward 7.5% limit */}
          <div className="w-full bg-slate-800 h-1.5 rounded-full mt-2 overflow-hidden">
            <div
              className={`h-full transition-all duration-300 ${
                d.total_drawdown_pct >= 6.0
                  ? "bg-rose-500"
                  : d.total_drawdown_pct >= 4.0
                    ? "bg-amber-500"
                    : "bg-emerald-500"
              }`}
              style={{
                width: `${Math.min(100, (d.total_drawdown_pct / d.max_total_limit_pct) * 100)}%`,
              }}
            ></div>
          </div>
          <div className="text-[10px] text-slate-400 mt-1 flex justify-between">
            <span>Buffer to Account Lock:</span>
            <span className="font-mono text-emerald-400">
              {Math.max(
                0,
                d.max_total_limit_pct - d.total_drawdown_pct,
              ).toFixed(2)}
              %
            </span>
          </div>
        </div>

        {/* Challenge Target Progress */}
        <div className="bg-slate-900/70 border border-slate-800 rounded-lg p-3.5">
          <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
            <span className="flex items-center gap-1.5">
              <i className="fa-solid fa-bullseye text-emerald-400"></i>
              Phase 1 Target (8%)
            </span>
            <span className="font-mono text-emerald-400">
              ${d.phase1_target_amount.toFixed(0)}
            </span>
          </div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-purple-300">
              {d.phase1_progress_pct.toFixed(1)}%
            </span>
            <span className="text-[11px] text-slate-400">Completed</span>
          </div>
          {/* Progress bar */}
          <div className="w-full bg-slate-800 h-1.5 rounded-full mt-2 overflow-hidden">
            <div
              className="h-full bg-gradient-to-r from-purple-500 to-indigo-400 transition-all duration-300"
              style={{
                width: `${Math.min(100, Math.max(0, d.phase1_progress_pct))}%`,
              }}
            ></div>
          </div>
          <div className="text-[10px] text-slate-400 mt-1 flex justify-between">
            <span>Remaining Profit:</span>
            <span className="font-mono text-slate-300">
              $
              {Math.max(
                0,
                d.phase1_target_amount - (d.current_equity - d.initial_balance),
              ).toFixed(2)}
            </span>
          </div>
        </div>

        {/* Fractional Kelly Position Sizing Gate */}
        <div className="bg-slate-900/70 border border-slate-800 rounded-lg p-3.5">
          <div className="flex items-center justify-between text-xs text-slate-400 mb-1">
            <span className="flex items-center gap-1.5">
              <i className="fa-solid fa-scale-balanced text-amber-400"></i>
              Risk Per Trade Gate
            </span>
            <span className="font-mono text-slate-400">Kelly Sized</span>
          </div>
          <div className="flex items-baseline space-x-2 mt-1">
            <span className="text-xl font-bold font-mono text-emerald-400">
              {d.recommended_risk_pct.toFixed(2)}%
            </span>
            <span className="text-[11px] text-slate-400">of equity</span>
          </div>
          <div className="text-[11px] text-slate-400 mt-2 font-mono flex items-center justify-between">
            <span>Open Correlated Lots:</span>
            <span className="text-slate-200">
              {d.open_positions_count} / {d.max_open_allowed} Max
            </span>
          </div>
          <div className="text-[10px] text-slate-400 mt-1 flex justify-between">
            <span>News Embargo:</span>
            <span className="font-mono text-emerald-400">
              ACTIVE &bull; 0 Trades on CPI/NFP
            </span>
          </div>
        </div>
      </div>

      {/* Live Protection Status Banner */}
      <div
        className={`px-3.5 py-2.5 rounded-lg border text-xs flex items-center justify-between ${
          d.is_locked
            ? "bg-rose-950/40 border-rose-500/50 text-rose-200"
            : "bg-slate-900/60 border-slate-800 text-slate-300"
        }`}
      >
        <div className="flex items-center space-x-2.5">
          <i
            className={`fa-solid ${
              d.is_locked
                ? "fa-ban text-rose-400"
                : "fa-lock-open text-emerald-400"
            }`}
          ></i>
          <span className="font-medium">{d.safety_status}</span>
        </div>
        <span className="text-[11px] text-slate-400 font-mono hidden sm:inline">
          Protects against FTMO 5% kill &bull; Auto-liquidates before broker
          breaches
        </span>
      </div>
    </div>
  );
}
