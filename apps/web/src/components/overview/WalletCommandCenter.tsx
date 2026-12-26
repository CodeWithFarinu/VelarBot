"use client";

import React, { useEffect, useState } from "react";
import { BotState } from "../../lib/types";
import { pnlClass } from "../../lib/formatters";
import { get, post } from "../../lib/api";

interface WalletCommandCenterProps {
  state: BotState | null;
  isRunning: boolean;
  isPaused: boolean;
  isBusy: boolean;
  onStart: () => void;
  onStop: () => void;
  onTogglePause: () => void;
}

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
  daily_profit_target_dollars?: number;
  daily_target_progress_pct?: number;
  daily_recovery_needed?: number;
  daily_recovery_addon?: number;
  daily_recovery_days?: number;
  lag_alloc_pct?: number;
  total_excess?: number;
  excess_reduction_amount?: number;
  excess_reduction_pct?: number;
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

export default function WalletCommandCenter({
  state,
  isRunning,
  isPaused,
  isBusy,
  onStart,
  onStop,
  onTogglePause,
}: WalletCommandCenterProps) {
  const [riskData, setRiskData] = useState<RiskSummary | null>(null);
  const [dailyLimitEnabled, setDailyLimitEnabled] = useState(true);
  const [isTogglingLimit, setIsTogglingLimit] = useState(false);

  const fetchRisk = async () => {
    try {
      const data = await get<RiskSummary>("risk/summary");
      if (data) {
        setRiskData(data);
        if (data.daily_limit_enabled !== undefined) {
          setDailyLimitEnabled(data.daily_limit_enabled);
        }
      }
    } catch {
      // Fallback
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
        const days = deficit <= 25 ? 3 : deficit <= 80 ? 5 : 10;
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
        daily_limit_enabled: dailyLimitEnabled,
        open_positions: state?.positions?.length || 0,
        open_risk_money: 0,
        open_risk_pct: 0,
        max_open_risk_pct: 5.0,
      });
    }
  };

  const handleToggleDailyLimit = async () => {
    setIsTogglingLimit(true);
    const nextState = !dailyLimitEnabled;
    try {
      const res = await post<{
        ok: boolean;
        daily_limit_enabled: boolean;
        daily_locked: boolean;
      }>("risk/daily-limit-toggle", { enabled: nextState });
      if (res && res.ok) {
        setDailyLimitEnabled(res.daily_limit_enabled);
        await fetchRisk();
      }
    } catch (err) {
      console.error("Failed to toggle daily limit:", err);
    } finally {
      setIsTogglingLimit(false);
    }
  };

  useEffect(() => {
    fetchRisk();
    if (!isRunning) return;
    const interval = setInterval(fetchRisk, 15000);
    return () => clearInterval(interval);
  }, [state?.account?.balance, state?.account?.equity, isRunning]);

  const acc = state?.account || {
    balance: 1000.0,
    equity: 1000.0,
    margin: 0,
    free_margin: 1000.0,
  };
  const positions = state?.positions || [];
  const floating = positions.reduce((sum, p) => sum + (+p.profit! || 0), 0);
  const pnl = state?.pnl || { trades: 0, win_rate: 0, net: 0, today: 0 };

  const balance = Number(acc.balance) || 1000.0;
  const equity = Number(acc.equity) || balance;
  const freeMargin = Number(acc.free_margin) || balance;
  const margin = Number(acc.margin) || 0;
  const netProfit = Number(pnl.net) || 0;
  const rawTodayPnl = riskData?.daily_pnl;
  const historyToday = Number(pnl.today) || 0;
  const todayProfit =
    rawTodayPnl === undefined
      ? historyToday
      : Math.abs(historyToday) > Math.abs(rawTodayPnl)
        ? historyToday
        : rawTodayPnl;

  // Dynamic 2.5% + Amortized Lag Target Calculations
  const startCapital = riskData?.day_start_equity ?? balance;
  const currentBal = riskData?.current_balance ?? balance;
  const baseCapital = 1000.0;
  const rate = (riskData?.daily_base_target_pct ?? 2.5) / 100;
  const recoveryAddon = riskData?.daily_recovery_addon ?? 0;
  const recoveryDays = riskData?.daily_recovery_days ?? 0;
  const isRecovering =
    recoveryAddon > 0 || Math.min(startCapital, currentBal) < baseCapital;

  let dynamicDailyTarget = riskData?.daily_profit_target_dollars;
  if (!dynamicDailyTarget || dynamicDailyTarget <= 0) {
    const effectiveStart = Math.min(startCapital, currentBal);
    if (effectiveStart < baseCapital) {
      const deficit = baseCapital - effectiveStart;
      const days = deficit <= 25 ? 3 : deficit <= 80 ? 5 : 10;
      const addon = Math.min(deficit / days, baseCapital * rate);
      dynamicDailyTarget = baseCapital * rate + addon;
    } else {
      dynamicDailyTarget = startCapital * rate;
    }
  }

  const dailyTarget = dynamicDailyTarget;
  const dailyProgress = Math.min(
    100,
    Math.max(0, (todayProfit / (dailyTarget || 1)) * 100),
  );
  const macroGoal = 700.0;
  const macroProgress = Math.min(
    100,
    Math.max(0, (netProfit / macroGoal) * 100),
  );

  return (
    <div className="bg-cardbg border border-bordercol rounded-2xl p-5 shadow-xl space-y-5">
      {/* Top Bar: Engine Status & Bot Control Actions */}
      <div className="flex flex-wrap items-center justify-between gap-4 pb-4 border-b border-bordercol">
        <div className="flex items-center space-x-3">
          <div className="w-10 h-10 rounded-xl bg-blue-600/20 border border-blue-500/40 flex items-center justify-center text-blue-400">
            <i className="fa-solid fa-robot text-lg"></i>
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h2 className="text-base font-bold text-white">
                Bot Command Center &amp; Wallet
              </h2>
              <span
                className={`px-2.5 py-0.5 rounded-full text-[10px] font-bold uppercase tracking-wider ${
                  isRunning
                    ? isPaused
                      ? "bg-amber-500/20 text-amber-300 border border-amber-500/30"
                      : "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30 animate-pulse"
                    : "bg-rose-500/20 text-rose-300 border border-rose-500/30"
                }`}
              >
                {isRunning
                  ? isPaused
                    ? "Paused"
                    : "Live Trading"
                  : "Engine Stopped"}
              </span>
            </div>
            <p className="text-xs text-slate-400 mt-0.5">
              Dual-Horizon Scalp (M5) &amp; Swing (H1) &bull; London &amp; NY
              Overlap Sessions &bull; JustMarkets Standard
            </p>
          </div>
        </div>

        {/* Action Controls */}
        <div className="flex flex-wrap items-center gap-2.5">
          {/* Daily Limit On/Off Toggle Button */}
          <button
            type="button"
            onClick={handleToggleDailyLimit}
            disabled={isTogglingLimit}
            title={
              dailyLimitEnabled
                ? "Daily trading limit is ACTIVE (Bot stops when daily target or loss limit is reached). Click to turn OFF."
                : "Daily trading limit is OFF (Bot trades continuously without daily cap). Click to turn ON."
            }
            className={`px-3.5 py-2.5 rounded-xl text-xs font-bold transition flex items-center space-x-2 border shadow-sm ${
              dailyLimitEnabled
                ? "bg-slate-900 hover:bg-slate-800 text-emerald-400 border-emerald-500/40"
                : "bg-amber-950/40 hover:bg-amber-900/40 text-amber-300 border-amber-500/50 animate-pulse"
            }`}
          >
            <i
              className={`fa-solid ${dailyLimitEnabled ? "fa-shield-halved text-emerald-400" : "fa-bolt text-amber-400"}`}
            ></i>
            <span>Daily Limit: {dailyLimitEnabled ? "ON" : "OFF"}</span>
            <span
              className={`w-2 h-2 rounded-full ${
                dailyLimitEnabled ? "bg-emerald-400" : "bg-amber-400"
              }`}
            ></span>
          </button>

          {!isRunning ? (
            <button
              type="button"
              onClick={onStart}
              disabled={isBusy}
              className="px-5 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs shadow-lg shadow-emerald-950 transition flex items-center space-x-2 disabled:opacity-50"
            >
              <i className="fa-solid fa-play"></i>
              <span>Start Bot</span>
            </button>
          ) : (
            <>
              <button
                type="button"
                onClick={onTogglePause}
                disabled={isBusy}
                className={`px-4 py-2.5 rounded-xl text-xs font-bold transition flex items-center space-x-2 border ${
                  isPaused
                    ? "bg-emerald-600 hover:bg-emerald-500 text-white border-emerald-500"
                    : "bg-amber-600/30 hover:bg-amber-600 text-amber-200 border-amber-500/40"
                }`}
              >
                <i
                  className={`fa-solid ${isPaused ? "fa-play" : "fa-pause"}`}
                ></i>
                <span>{isPaused ? "Resume" : "Pause"}</span>
              </button>

              <button
                type="button"
                onClick={onStop}
                disabled={isBusy}
                className="px-4 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-500 text-white font-bold text-xs shadow-lg shadow-rose-950 transition flex items-center space-x-2 disabled:opacity-50"
              >
                <i className="fa-solid fa-stop"></i>
                <span>Stop Bot</span>
              </button>
            </>
          )}
        </div>
      </div>

      {/* Primary Wallet & Metric Cards Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3.5">
        {/* Balance Card */}
        <div className="bg-slate-900/90 border border-slate-700/70 rounded-xl p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider">
              Account Balance
            </span>
            <i className="fa-solid fa-wallet text-slate-500 text-xs"></i>
          </div>
          <div className="mt-2">
            <span className="text-xl font-bold font-mono text-white tracking-tight">
              $
              {balance.toLocaleString(undefined, {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2,
              })}
            </span>
            <span className="text-[10px] text-slate-400 block mt-0.5 font-mono">
              Base: $1,000.00
            </span>
          </div>
        </div>

        {/* Live Equity Card */}
        <div className="bg-slate-900/90 border border-slate-700/70 rounded-xl p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider">
              Live Equity
            </span>
            <i className="fa-solid fa-chart-line text-blue-400 text-xs"></i>
          </div>
          <div className="mt-2">
            <span
              className={`text-xl font-bold font-mono tracking-tight ${equity >= balance ? "text-emerald-400" : "text-rose-400"}`}
            >
              $
              {equity.toLocaleString(undefined, {
                minimumFractionDigits: 2,
                maximumFractionDigits: 2,
              })}
            </span>
            <span className="text-[10px] text-slate-400 block mt-0.5 font-mono">
              {(equity - balance) / balance >= 0 ? "+" : ""}
              {(((equity - balance) / balance) * 100).toFixed(2)}% Return
            </span>
          </div>
        </div>

        {/* Floating PnL Card */}
        <div className="bg-slate-900/90 border border-slate-700/70 rounded-xl p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider">
              Floating P/L
            </span>
            <i className="fa-solid fa-wave-square text-purple-400 text-xs"></i>
          </div>
          <div className="mt-2">
            <span
              className={`text-xl font-bold font-mono tracking-tight ${pnlClass(floating)}`}
            >
              {floating >= 0 ? "+" : ""}${floating.toFixed(2)}
            </span>
            <span className="text-[10px] text-slate-400 block mt-0.5 font-mono">
              {positions.length} Open Position
              {positions.length === 1 ? "" : "s"}
            </span>
          </div>
        </div>

        {/* Today's PnL Card */}
        <div className="bg-slate-900/90 border border-slate-700/70 rounded-xl p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider">
              Today's P/L
            </span>
            <i className="fa-solid fa-calendar-day text-amber-400 text-xs"></i>
          </div>
          <div className="mt-2">
            <span
              className={`text-xl font-bold font-mono tracking-tight ${pnlClass(todayProfit)}`}
            >
              {todayProfit >= 0 ? "+" : ""}${todayProfit.toFixed(2)}
            </span>
            <span className="text-[10px] text-slate-400 block mt-0.5 font-mono">
              {!dailyLimitEnabled
                ? "⚡ Daily Limit: OFF (Continuous)"
                : riskData?.daily_locked
                  ? "🔒 Daily Target Locked"
                  : `⚡ Target: +$${dailyTarget.toFixed(2)}/day`}
            </span>
          </div>
        </div>

        {/* Win Rate & Trades */}
        <div className="bg-slate-900/90 border border-slate-700/70 rounded-xl p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider">
              Performance
            </span>
            <i className="fa-solid fa-trophy text-amber-400 text-xs"></i>
          </div>
          <div className="mt-2">
            <span className="text-xl font-bold font-mono text-emerald-400 tracking-tight">
              {pnl.win_rate}% WR
            </span>
            <span className="text-[10px] text-slate-400 block mt-0.5 font-mono">
              {pnl.trades} Closed Trades
            </span>
          </div>
        </div>

        {/* Free Margin Card */}
        <div className="bg-slate-900/90 border border-slate-700/70 rounded-xl p-3.5 flex flex-col justify-between">
          <div className="flex items-center justify-between">
            <span className="text-[11px] font-medium text-slate-400 uppercase tracking-wider">
              Margin Shield
            </span>
            <i className="fa-solid fa-shield-halved text-emerald-400 text-xs"></i>
          </div>
          <div className="mt-2">
            <span className="text-xl font-bold font-mono text-white tracking-tight">
              $
              {freeMargin.toLocaleString(undefined, {
                maximumFractionDigits: 0,
              })}
            </span>
            <span className="text-[10px] text-slate-400 block mt-0.5 font-mono">
              Used Margin: ${margin.toFixed(2)}
            </span>
          </div>
        </div>
      </div>

      {/* Target Progress Bar Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 pt-2 border-t border-bordercol/60">
        {/* Daily Profit Target Card */}
        <div className="bg-slate-900/60 border border-bordercol rounded-xl p-3.5">
          <div className="flex items-center justify-between text-xs mb-1.5">
            <span className="font-semibold text-slate-300 flex items-center space-x-1.5">
              <i className="fa-solid fa-bullseye text-blue-400"></i>
              <span>
                Daily Target (
                {isRecovering && recoveryDays > 0
                  ? `+2.5% + $${recoveryAddon.toFixed(2)}/${recoveryDays}d recov: +$${dailyTarget.toFixed(2)}`
                  : isRecovering
                    ? `Recov + 2.5%: +$${dailyTarget.toFixed(2)}`
                    : `+2.5%: +$${dailyTarget.toFixed(2)}`}
                )
              </span>
            </span>
            <span className="font-mono font-bold text-blue-400">
              ${Math.max(0, todayProfit).toFixed(2)} / ${dailyTarget.toFixed(2)}{" "}
              ({dailyProgress.toFixed(0)}%)
            </span>
          </div>
          <div className="w-full bg-slate-800 rounded-full h-2.5 overflow-hidden p-0.5">
            <div
              className={`h-full rounded-full transition-all duration-500 ${
                riskData?.daily_target_reached
                  ? "bg-gradient-to-r from-emerald-500 to-teal-400 shadow-sm shadow-emerald-500/50"
                  : todayProfit >= 0
                    ? "bg-gradient-to-r from-blue-500 to-emerald-400"
                    : "bg-gradient-to-r from-rose-500 to-amber-500"
              }`}
              style={{ width: `${Math.max(2, dailyProgress)}%` }}
            ></div>
          </div>
          <div className="flex justify-between items-center text-[10px] font-mono text-slate-500 px-0.5 mt-1">
            <span>$0.00</span>
            <span className="text-slate-400 font-semibold">
              ${(dailyTarget * 0.5).toFixed(2)}
            </span>
            <span className="text-emerald-400 font-semibold">
              ${dailyTarget.toFixed(2)}
            </span>
          </div>
          {riskData?.expected_today_target_if_on_track ? (
            <div className="mt-1.5 pt-1.5 border-t border-bordercol/60 flex flex-wrap justify-between gap-1 text-[10px] font-mono text-slate-400">
              <span>
                On-Track (5d/wk):{" "}
                <strong className="text-slate-200">
                  ${riskData.expected_today_target_if_on_track.toFixed(2)}
                </strong>
              </span>
              {(riskData.daily_recovery_needed ?? 0) > 0 && (
                <span>
                  Lag:{" "}
                  <strong className="text-amber-300">
                    ${riskData.daily_recovery_needed?.toFixed(2)}
                  </strong>{" "}
                  ({riskData.lag_alloc_pct?.toFixed(1) ?? "0"}% = +$
                  {recoveryAddon.toFixed(2)} today)
                </span>
              )}
              {(riskData.total_excess ?? 0) > 0 && (
                <span>
                  Excess:{" "}
                  <strong className="text-emerald-300">
                    +${riskData.total_excess?.toFixed(2)}
                  </strong>{" "}
                  (-${riskData.excess_reduction_amount?.toFixed(2) ?? "0.00"}{" "}
                  today)
                </span>
              )}
            </div>
          ) : null}
          <div className="flex items-center justify-between text-[10px] text-slate-400 mt-1.5 font-mono">
            <span>
              {!dailyLimitEnabled ? (
                <span className="text-amber-400 font-semibold flex items-center gap-1">
                  <i className="fa-solid fa-bolt"></i> Limit OFF: Continuous
                  Trading
                </span>
              ) : (
                `Circuit Breaker: ${(riskData?.daily_loss_limit_pct ?? 5.0).toFixed(1)}% Max Daily Loss`
              )}
            </span>
            <span>
              {!dailyLimitEnabled ? (
                <span className="text-amber-300 font-semibold">
                  Continuous Mode
                </span>
              ) : riskData?.daily_locked ? (
                <span className="text-emerald-400 font-semibold">
                  Target Achieved &amp; Locked
                </span>
              ) : (
                "Trading Window Active"
              )}
            </span>
          </div>
        </div>

        {/* Growth Goal Progress Card */}
        <div className="bg-slate-900/60 border border-bordercol rounded-xl p-3.5">
          <div className="flex items-center justify-between text-xs mb-1.5">
            <span className="font-semibold text-slate-300 flex items-center space-x-1.5">
              <i className="fa-solid fa-seedling text-emerald-400"></i>
              <span>Account Expansion Target ($700.00 Goal)</span>
            </span>
            <span className="font-mono font-bold text-emerald-400">
              +${Math.max(0, netProfit).toFixed(2)} / +$700.00 (
              {macroProgress.toFixed(0)}%)
            </span>
          </div>
          <div className="w-full bg-slate-800 rounded-full h-2.5 overflow-hidden">
            <div
              className="bg-gradient-to-r from-purple-500 via-blue-500 to-emerald-400 h-full rounded-full transition-all duration-500"
              style={{ width: `${macroProgress}%` }}
            ></div>
          </div>
          <div className="flex items-center justify-between text-[10px] text-slate-400 mt-1.5 font-mono">
            <span>Ponsi Scalp + Swing Dual Engine</span>
            <span>$1,000 &rarr; $1,700 Compound Objective</span>
          </div>
        </div>
      </div>
    </div>
  );
}
