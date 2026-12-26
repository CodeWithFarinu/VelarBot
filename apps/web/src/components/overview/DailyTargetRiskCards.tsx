"use client";

import React, { useEffect, useState } from "react";
import { get } from "../../lib/api";

interface RiskSummary {
  day_start_equity: number;
  current_equity: number;
  current_balance: number;
  daily_pnl: number;
  daily_pnl_pct: number;
  daily_drawdown_pct: number;
  daily_base_target_pct?: number;
  daily_base_target_dollars?: number;
  daily_profit_target_pct: number;
  daily_profit_target_dollars: number;
  daily_target_progress_pct?: number;
  daily_recovery_needed?: number;
  daily_recovery_addon?: number;
  daily_recovery_days?: number;
  lag_alloc_pct?: number;
  expected_balance_if_on_track?: number;
  expected_today_target_if_on_track?: number;
  trading_days_elapsed?: number;
  profit_protection_scale?: number;
  daily_target_reached: boolean;
  daily_loss_limit_pct: number;
  daily_locked: boolean;
  daily_limit_enabled?: boolean;
  open_positions: number;
  open_risk_money: number;
  open_risk_pct: number;
  max_open_risk_pct: number;
}

export default function DailyTargetRiskCards({
  state,
  isRunning = false,
}: {
  state: any;
  isRunning?: boolean;
}) {
  const [riskData, setRiskData] = useState<RiskSummary | null>(null);

  const fetchRisk = async () => {
    try {
      const data = await get<RiskSummary>("risk/summary");
      if (data) setRiskData(data);
    } catch {
      // Fallback calculation from state
      const bal = state?.account?.balance || 1000.0;
      const eq = state?.account?.equity || bal;
      const pnl = state?.pnl?.today || 0.0;
      const baseCapital = 1000.0;
      const rate = 0.025;

      const effectiveStart = Math.min(bal, eq);
      let targetDollars = bal * rate;
      let targetPct = 2.5;
      if (effectiveStart < baseCapital) {
        const deficit = baseCapital - effectiveStart;
        const days = deficit <= 25 ? 3 : deficit <= 80 ? 4 : 5;
        const addon = Math.min(deficit / days, baseCapital * rate);
        targetDollars = baseCapital * rate + addon;
        targetPct = (targetDollars / effectiveStart) * 100;
      }

      setRiskData({
        day_start_equity: bal,
        current_equity: eq,
        current_balance: bal,
        daily_pnl: pnl,
        daily_pnl_pct: (pnl / bal) * 100,
        daily_drawdown_pct: Math.max(0, (bal - eq) / bal) * 100,
        daily_profit_target_pct: targetPct,
        daily_profit_target_dollars: targetDollars,
        daily_target_reached: pnl >= targetDollars,
        daily_loss_limit_pct: 5.0,
        daily_locked: false,
        open_positions: state?.positions?.length || 0,
        open_risk_money: 0,
        open_risk_pct: 0,
        max_open_risk_pct: 15.0,
      });
    }
  };

  useEffect(() => {
    fetchRisk();
    if (!isRunning) return;

    const interval = setInterval(fetchRisk, 20000);
    return () => clearInterval(interval);
  }, [state?.account?.balance, state?.account?.equity, isRunning]);

  const rawTodayPnl = riskData?.daily_pnl;
  const historyToday = Number(state?.pnl?.today) || 0.0;
  // Prefer the live MT5 history value if risk summary is stale or smaller when positive
  const pnl =
    rawTodayPnl === undefined
      ? historyToday
      : Math.abs(historyToday) > Math.abs(rawTodayPnl)
        ? historyToday
        : rawTodayPnl;
  const startCapital = riskData?.day_start_equity ?? 1000.0;
  const pnlPct =
    startCapital > 0
      ? (pnl / startCapital) * 100
      : (riskData?.daily_pnl_pct ?? 0.0);
  const currentBal = riskData?.current_balance ?? startCapital;
  const baseCapital = 1000.0;
  const rate = (riskData?.daily_base_target_pct ?? 2.5) / 100;
  const recoveryAddon = riskData?.daily_recovery_addon ?? 0;
  const recoveryDays = riskData?.daily_recovery_days ?? 0;
  const isRecovering =
    recoveryAddon > 0 || Math.min(startCapital, currentBal) < baseCapital;

  let dynamicTargetDollars = riskData?.daily_profit_target_dollars;
  if (!dynamicTargetDollars || dynamicTargetDollars <= 0) {
    const effectiveStart = Math.min(startCapital, currentBal);
    if (effectiveStart < baseCapital) {
      const deficit = baseCapital - effectiveStart;
      const days = deficit <= 25 ? 3 : deficit <= 80 ? 4 : 5;
      const addon = Math.min(deficit / days, baseCapital * rate);
      dynamicTargetDollars = baseCapital * rate + addon;
    } else {
      dynamicTargetDollars = startCapital * rate;
    }
  }

  const targetDollars = dynamicTargetDollars;
  const targetProgress = Math.min(
    100,
    Math.max(0, (pnl / (targetDollars || 1)) * 100),
  );
  const goalAchieved =
    pnl >= targetDollars || Boolean(riskData?.daily_target_reached);

  const ddPct = riskData?.daily_drawdown_pct ?? 0.0;
  const maxLossPct = riskData?.daily_loss_limit_pct || 3.0;
  const lossProgress = Math.min(100, Math.max(0, (ddPct / maxLossPct) * 100));

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      {/* 1. Daily Profit Target Tracker */}
      <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm flex flex-col justify-between">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
            <i className="fa-solid fa-bullseye text-emerald-400"></i>
            <span>Daily Profit Target</span>
          </span>
          {goalAchieved ? (
            <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
              GOAL ACHIEVED
            </span>
          ) : (
            <span className="text-xs font-mono text-slate-400">
              Target: +${targetDollars.toFixed(2)} (
              {isRecovering && recoveryDays > 0
                ? `+2.5% + $${recoveryAddon.toFixed(2)}/${recoveryDays}d recov`
                : isRecovering
                  ? "+2.5% + Recov"
                  : "+2.5%"}
              )
            </span>
          )}
        </div>

        <div className="my-2 flex items-baseline justify-between">
          <div className="flex items-baseline space-x-2">
            <span
              className={`text-2xl font-bold font-mono ${
                pnl >= 0 ? "text-emerald-400" : "text-rose-400"
              }`}
            >
              {pnl >= 0 ? "+" : ""}${pnl.toFixed(2)}
            </span>
            <span
              className={`text-xs font-semibold ${
                pnl >= 0 ? "text-emerald-400" : "text-rose-400"
              }`}
            >
              ({pnlPct >= 0 ? "+" : ""}
              {pnlPct.toFixed(2)}%)
            </span>
          </div>
          <div className="text-right">
            <span className="text-xs font-mono font-semibold text-slate-200">
              {targetProgress.toFixed(0)}%
            </span>
            <span className="text-[11px] font-mono text-slate-400 block">
              Range: $0 &rarr; ${targetDollars.toFixed(2)}
            </span>
          </div>
        </div>

        {/* Dynamic Target Range Bar */}
        <div className="space-y-1 mt-1">
          <div className="w-full bg-slate-800 rounded-full h-2.5 overflow-hidden p-0.5">
            <div
              className={`h-full rounded-full transition-all duration-500 ${
                goalAchieved
                  ? "bg-gradient-to-r from-emerald-500 to-teal-400 shadow-sm shadow-emerald-500/50"
                  : pnl >= 0
                    ? "bg-gradient-to-r from-blue-600 to-emerald-400"
                    : "bg-gradient-to-r from-rose-500 to-amber-500"
              }`}
              style={{ width: `${Math.max(2, targetProgress)}%` }}
            ></div>
          </div>
          <div className="flex justify-between items-center text-[10px] font-mono text-slate-500 px-0.5">
            <span>$0.00</span>
            <span className="text-slate-400 font-semibold">
              ${(targetDollars * 0.5).toFixed(2)}
            </span>
            <span className="text-emerald-400 font-semibold">
              ${targetDollars.toFixed(2)}
            </span>
          </div>
          {riskData?.expected_today_target_if_on_track ? (
            <div className="mt-1.5 pt-1.5 border-t border-bordercol/60 flex flex-wrap justify-between gap-1 text-[10px] font-mono text-slate-400">
              <span title="What today's 2.5% target would be if compounded 5 trading days/wk with zero losses">
                On-Track Target:{" "}
                <strong className="text-slate-200">
                  ${riskData.expected_today_target_if_on_track.toFixed(2)}
                </strong>
              </span>
              {isRecovering && (riskData.daily_recovery_needed ?? 0) > 0 && (
                <span>
                  Lag:{" "}
                  <strong className="text-amber-300">
                    ${riskData.daily_recovery_needed?.toFixed(2)}
                  </strong>{" "}
                  ({riskData.lag_alloc_pct?.toFixed(1) ?? "0"}% = +$
                  {recoveryAddon.toFixed(2)} today)
                </span>
              )}
            </div>
          ) : null}
        </div>
      </div>

      {/* 2. Daily Loss Circuit Breaker */}
      <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm flex flex-col justify-between">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
            <i className="fa-solid fa-shield-halved text-rose-400"></i>
            <span>Daily Loss Circuit Breaker</span>
          </span>
          <span
            className={`px-2 py-0.5 rounded text-[11px] font-bold ${
              riskData?.daily_limit_enabled === false
                ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                : riskData?.daily_locked
                  ? "bg-rose-500/20 text-rose-400 border border-rose-500/30 animate-pulse"
                  : "bg-slate-800 text-slate-400 border border-bordercol"
            }`}
          >
            {riskData?.daily_limit_enabled === false
              ? "OVERRIDDEN (OFF)"
              : riskData?.daily_locked
                ? "CIRCUIT LOCKED"
                : "PROTECTED"}
          </span>
        </div>

        <div className="my-2 flex items-baseline justify-between">
          <div className="flex items-baseline space-x-2">
            <span className="text-2xl font-bold font-mono text-slate-200">
              {ddPct.toFixed(2)}%
            </span>
            <span className="text-xs text-slate-400 font-mono">
              / max {maxLossPct.toFixed(1)}% limit
            </span>
          </div>
          <span className="text-xs font-mono text-slate-400">
            {lossProgress.toFixed(0)}% consumed
          </span>
        </div>

        {/* Drawdown risk meter */}
        <div className="w-full bg-slate-800 rounded-full h-2 overflow-hidden mt-1">
          <div
            className={`h-full transition-all duration-500 ${
              lossProgress > 75
                ? "bg-rose-500"
                : lossProgress > 40
                  ? "bg-amber-500"
                  : "bg-emerald-500"
            }`}
            style={{ width: `${Math.max(2, lossProgress)}%` }}
          ></div>
        </div>
      </div>

      {/* 3. Dynamic Sizing & Portfolio Exposure */}
      <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm flex flex-col justify-between">
        <div className="flex items-center justify-between mb-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
            <i className="fa-solid fa-scale-balanced text-blue-400"></i>
            <span>Dynamic Sizing &amp; Margin</span>
          </span>
          <span className="px-2 py-0.5 rounded text-[11px] font-bold bg-blue-500/20 text-blue-400 border border-blue-500/30">
            TARGET-AWARE SIZER
          </span>
        </div>

        <div className="my-2 flex items-baseline justify-between">
          <div>
            <div className="text-xs text-slate-400">Open Risk / Cap:</div>
            <span className="text-xl font-bold font-mono text-white">
              {riskData?.open_risk_pct.toFixed(1) || "0.0"}%
              <span className="text-xs text-slate-400 font-normal">
                {" "}
                / {riskData?.max_open_risk_pct.toFixed(0) || "15"}%
              </span>
            </span>
          </div>

          <div className="text-right">
            <div className="text-xs text-slate-400">Open Trades:</div>
            <span className="text-xl font-bold font-mono text-emerald-400">
              {riskData?.open_positions ?? 0}
            </span>
          </div>
        </div>

        <div className="text-[11px] text-slate-400 flex items-center justify-between border-t border-slate-800/80 pt-1.5">
          <span>
            Starting Equity: $
            {riskData?.day_start_equity.toFixed(2) || "1,000.00"}
          </span>
          <span>
            Adaptive Scaling: <strong className="text-slate-300">ACTIVE</strong>
          </span>
        </div>
      </div>
    </div>
  );
}
