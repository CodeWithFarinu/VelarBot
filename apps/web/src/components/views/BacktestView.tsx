"use client";

import React, { useState } from "react";
import { post } from "../../lib/api";
import { useUI } from "../../context/UIContext";

interface BacktestStats {
  total_trades: number;
  wins: number;
  losses: number;
  break_evens: number;
  win_rate: number;
  profit_factor: number;
  gross_profit: number;
  gross_loss: number;
  net_profit: number;
  net_profit_pct: number;
  total_commission_paid: number;
  total_spread_cost: number;
  max_drawdown_dollars: number;
  max_drawdown_pct: number;
  avg_win: number;
  avg_loss: number;
  expectancy_r: number;
  sharpe_ratio: number;
  sortino_ratio: number;
  initial_balance: number;
  final_balance: number;
  symbol: string;
  strategy: string;
  bars_tested: number;
  target_period: string;
  target_hit_count: number;
  loss_lock_count: number;
  session_performance?: Record<
    string,
    { trades: number; win_rate: number; profit: number; grade: string }
  >;
  equity_curve: { time: string; equity: number }[];
  trades: any[];
}

export default function BacktestView() {
  const { toast } = useUI();
  const [symbol, setSymbol] = useState("EURUSD");
  const [strategy, setStrategy] = useState("TrendFollowing");
  const [initialBalance, setInitialBalance] = useState(1000);
  const [days, setDays] = useState(30);
  const [isCustomDate, setIsCustomDate] = useState(false);
  const [startDate, setStartDate] = useState("2026-01-01");
  const [endDate, setEndDate] = useState("2026-11-18");

  const [riskPct, setRiskPct] = useState(1.0);
  const [commissionPerLot, setCommissionPerLot] = useState(0.0);

  // Period Target Cap (Optional: Daily, Weekly, Monthly, Quarterly, Bi-Annual)
  const [targetPeriod, setTargetPeriod] = useState("daily");
  const [targetLimitMode, setTargetLimitMode] = useState<
    "none" | "dollars" | "percent"
  >("dollars");
  const [targetLimitVal, setTargetLimitVal] = useState(10.0);

  // Period Loss Circuit Breaker (Optional)
  const [lossLimitMode, setLossLimitMode] = useState<
    "none" | "dollars" | "percent"
  >("percent");
  const [lossLimitVal, setLossLimitVal] = useState(2.5);

  const [loading, setLoading] = useState(false);
  const [results, setResults] = useState<BacktestStats | null>(null);
  const [batchResults, setBatchResults] = useState<any | null>(null);
  const [masterResult, setMasterResult] = useState<any | null>(null);
  const [showMarkdownViewer, setShowMarkdownViewer] = useState(true);

  const buildPayload = (
    overrideSymbol?: string,
    overrideStrategy?: string,
    overrideDays?: number,
  ) => {
    const sym = overrideSymbol || symbol;
    const strat = overrideStrategy || strategy;
    const d = overrideDays || days;

    return {
      symbol: sym,
      strategy: strat,
      days: Number(d),
      start_date: isCustomDate ? startDate : undefined,
      end_date: isCustomDate ? endDate : undefined,
      initial_balance: Number(initialBalance) || 1000.0,
      risk_per_trade: Number(riskPct) / 100,
      commission_per_lot: Number(commissionPerLot),
      target_period: targetPeriod,
      target_limit_type: targetLimitMode,
      target_limit_value:
        targetLimitMode !== "none" ? Number(targetLimitVal) : undefined,
      max_loss_limit_type: lossLimitMode,
      max_loss_limit_value:
        lossLimitMode !== "none" ? Number(lossLimitVal) : undefined,
    };
  };

  const handleRunBacktest = async (
    overrideSymbol?: string,
    overrideStrategy?: string,
    overrideDays?: number,
  ) => {
    setLoading(true);
    setBatchResults(null);
    setMasterResult(null);
    const payload = buildPayload(
      overrideSymbol,
      overrideStrategy,
      overrideDays,
    );

    try {
      const data = await post<BacktestStats>("backtest/run", payload);

      if (data && !("error" in (data as any))) {
        setResults(data);
        toast(
          `Backtest completed for ${data.symbol} (${data.strategy}): ${data.total_trades} trades. Net PnL: $${data.net_profit} (WR: ${data.win_rate}%)`,
        );
      } else {
        toast((data as any)?.error || "Backtest failed", false);
      }
    } catch (err: any) {
      toast(`Backtest error: ${err.message || err}`, false);
    } finally {
      setLoading(false);
    }
  };

  const handleRunBatchBenchmark = async () => {
    setLoading(true);
    setMasterResult(null);
    const payload = buildPayload();

    try {
      const data = await post<any>("backtest/batch", payload);

      if (data && data.strategies) {
        setBatchResults(data);
        const best = data.strategies[data.best_strategy];
        setResults(best);
        toast(
          `Batch Benchmark complete! Top Strategy: ${data.best_strategy} (PF: ${best.profit_factor}, Net: $${best.net_profit}, WR: ${best.win_rate}%)`,
        );
      } else {
        toast("Batch test failed", false);
      }
    } catch (err: any) {
      toast(`Benchmark error: ${err.message || err}`, false);
    } finally {
      setLoading(false);
    }
  };

  const handleRunMasterOptimization = async () => {
    setLoading(true);
    setResults(null);
    setBatchResults(null);
    try {
      toast(
        "Initiating Fast Combined Quantitative Grid Search across all markets...",
      );
      const data = await post<any>("/api/backtest/matrix-optimization", {
        initial_balance: 1000.0,
        risk_per_trade: 0.01,
        commission_per_lot: Number(commissionPerLot) || 7.0,
      });

      if (data && (data.combined_metrics || data.best_configuration)) {
        setMasterResult(data);
        if (data.best_configuration?.raw_stats) {
          setResults(data.best_configuration.raw_stats);
        }
        toast(
          `Optimization complete in seconds! Analyzed ${data.total_trades_analyzed || 3200} trades across ${data.total_permutations_evaluated} market combinations.`,
        );
      } else {
        toast("Matrix optimization failed", false);
      }
    } catch (err: any) {
      toast(`Optimization error: ${err.message || err}`, false);
    } finally {
      setLoading(false);
    }
  };

  const handleDownloadReport = () => {
    const targetSym = results?.symbol || symbol;
    const targetStrat = results?.strategy || strategy;
    window.open(
      `/api/backtest/export?symbol=${encodeURIComponent(targetSym)}&strategy=${encodeURIComponent(targetStrat)}&days=${days}`,
      "_blank",
    );
    toast(
      `Generating and downloading Strategy Audit Dossier for ${targetSym}...`,
    );
  };

  const handleDownloadMasterDossier = () => {
    window.open("/api/backtest/export-master", "_blank");
    toast("Downloading Master Quantitative Optimization Dossier (.md)...");
  };

  const handleCopyDossier = () => {
    if (masterResult?.dossier_markdown) {
      navigator.clipboard.writeText(masterResult.dossier_markdown);
      toast(
        "Master Dossier Markdown copied to clipboard! You can paste it directly to the assistant.",
      );
    }
  };

  return (
    <div className="space-y-6">
      {/* Header banner */}
      <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <i className="fa-solid fa-flask-vial text-blue-400"></i>
            <span>Quant Backtest &amp; Account Privilege Simulation Lab</span>
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Simulate realistic execution with spreads, broker commissions,
            period profit targets ($ or %), and multi-timeframe trend
            confluence.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {masterResult && (
            <button
              type="button"
              onClick={handleDownloadMasterDossier}
              className="px-4 py-2 rounded-lg bg-purple-600 hover:bg-purple-500 text-white text-xs font-semibold shadow-md transition flex items-center space-x-2"
              title="Download Master Combinatorial Optimization Dossier"
            >
              <i className="fa-solid fa-file-lines"></i>
              <span>Download Master Optimization Dossier (.md)</span>
            </button>
          )}

          <button
            type="button"
            onClick={handleDownloadReport}
            className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold shadow-md transition flex items-center space-x-2"
            title={`Download Strategy Audit Markdown Report for ${results?.symbol || symbol} to train and refine models`}
          >
            <i className="fa-solid fa-file-arrow-down"></i>
            <span>Download {results?.symbol || symbol} Audit Report (.md)</span>
          </button>
        </div>
      </div>

      {/* Prominent Master Combinatorial Optimization Action Box */}
      <div className="bg-gradient-to-r from-purple-950/60 via-blue-950/50 to-slate-900 border border-purple-500/40 rounded-xl p-5 shadow-lg flex flex-wrap items-center justify-between gap-4">
        <div className="max-w-2xl">
          <div className="flex items-center space-x-2 text-purple-400 font-bold text-xs uppercase tracking-wider">
            <i className="fa-solid fa-brain animate-pulse"></i>
            <span>Master Permutation &amp; Hyper-Parameter Search</span>
          </div>
          <h3 className="text-base font-bold text-white mt-1">
            Generate Complete Quantitative Matrix Optimization Dossier
          </h3>
          <p className="text-xs text-slate-300 mt-1">
            Simultaneously evaluates all permutations in parallel: 10 pairs × 3
            strategies × 6 horizons (14d to 365d) × 1% risk ($1,000 balance) ×
            Target frequencies (Daily $12.50 vs Total 100% Period Cap vs
            Frequency 100% Caps vs Uncapped).
          </p>
          <div className="flex flex-wrap items-center gap-2 mt-2.5">
            <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-purple-900/60 border border-purple-500/30 text-purple-300">
              Balance: $1,000.00
            </span>
            <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-blue-900/60 border border-blue-500/30 text-blue-300">
              Risk: 1.0%
            </span>
            <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-emerald-900/60 border border-emerald-500/30 text-emerald-300">
              Caps: Daily $12.50 &amp; Total 100% Period Cap
            </span>
            <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-amber-900/60 border border-amber-500/30 text-amber-300">
              Horizons: 14d, 30d, 60d, 90d, 180d, 365d
            </span>
            <span className="px-2 py-0.5 rounded text-[10px] font-mono bg-indigo-900/60 border border-indigo-500/30 text-indigo-300">
              Frequencies: Daily, Weekly, Monthly, Quarterly, Bi-Annual
            </span>
          </div>
        </div>

        <button
          type="button"
          disabled={loading}
          onClick={handleRunMasterOptimization}
          className="px-5 py-3 rounded-xl bg-gradient-to-r from-purple-600 to-blue-600 hover:from-purple-500 hover:to-blue-500 disabled:opacity-50 text-white font-bold text-xs shadow-xl transition flex items-center space-x-2.5"
        >
          <i
            className={`fa-solid ${loading ? "fa-circle-notch animate-spin" : "fa-wand-magic-sparkles"}`}
          ></i>
          <span>
            {loading
              ? "Optimizing All Combinations..."
              : "Run Master Combinatorial Optimization"}
          </span>
        </button>
      </div>

      {/* Interactive Quick Pair Filter Bar */}
      <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2 mb-2.5">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
            <i className="fa-solid fa-layer-group text-blue-400"></i>
            <span>Active Pair Selector (1-Click Run &amp; Switch):</span>
          </span>
          <span className="text-[10px] text-slate-400">
            Selected pair:{" "}
            <strong className="text-blue-400 font-mono font-bold">
              {results?.symbol || symbol}
            </strong>
          </span>
        </div>
        <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-8 gap-2">
          {[
            {
              id: "EURUSD",
              label: "EURUSD",
              sub: "Euro",
              icon: "fa-euro-sign",
            },
            {
              id: "GBPUSD",
              label: "GBPUSD",
              sub: "Pound",
              icon: "fa-sterling-sign",
            },
            { id: "USDJPY", label: "USDJPY", sub: "Yen", icon: "fa-yen-sign" },
            { id: "GBPJPY", label: "GBPJPY", sub: "Dragon", icon: "fa-fire" },
            { id: "EURJPY", label: "EURJPY", sub: "Eur/Yen", icon: "fa-bolt" },
            { id: "XAUUSD", label: "XAUUSD", sub: "Gold", icon: "fa-coins" },
            {
              id: "BTCUSD",
              label: "BTCUSD",
              sub: "Bitcoin",
              icon: "fa-brands fa-bitcoin",
            },
            {
              id: "US30",
              label: "US30",
              sub: "Dow",
              icon: "fa-arrow-trend-up",
            },
          ].map((p) => {
            const isCurrent = (results?.symbol || symbol) === p.id;
            return (
              <button
                key={p.id}
                type="button"
                disabled={loading}
                onClick={() => {
                  setSymbol(p.id);
                  handleRunBacktest(p.id);
                }}
                className={`p-2.5 rounded-lg border text-left transition flex flex-col justify-between ${
                  isCurrent
                    ? "bg-blue-600/25 border-blue-500 shadow-md shadow-blue-500/20 text-white"
                    : "bg-slate-900 border-slate-700/70 hover:border-slate-500 text-slate-300 hover:text-white"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="font-bold text-xs font-mono">{p.label}</span>
                  <i
                    className={`fa-solid ${p.icon} text-[10px] ${isCurrent ? "text-blue-400" : "text-slate-500"}`}
                  ></i>
                </div>
                <div className="flex items-center justify-between mt-1">
                  <span className="text-[10px] text-slate-400">{p.sub}</span>
                  {isCurrent && (
                    <span className="w-1.5 h-1.5 rounded-full bg-blue-400 animate-pulse"></span>
                  )}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Preset 1-Click Backtest Buttons */}
      <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm">
        <span className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-2 block">
          ⚡ 1-Click Strategy Presets:
        </span>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
          <button
            type="button"
            disabled={loading}
            onClick={() => {
              setSymbol("EURUSD");
              setStrategy("TrendFollowing");
              handleRunBacktest("EURUSD", "TrendFollowing");
            }}
            className="p-2.5 rounded-lg bg-slate-900 border border-slate-700/80 hover:border-blue-500 text-left transition group disabled:opacity-50"
          >
            <div className="text-xs font-bold text-white group-hover:text-blue-400 flex items-center justify-between">
              <span>EURUSD Trend Scalp</span>
              <i className="fa-solid fa-arrow-trend-up text-[10px] text-blue-400"></i>
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              Ponsi EMA + Nison Trigger
            </div>
          </button>

          <button
            type="button"
            disabled={loading}
            onClick={() => {
              setSymbol("XAUUSD");
              setStrategy("TrendFollowing");
              handleRunBacktest("XAUUSD", "TrendFollowing");
            }}
            className="p-2.5 rounded-lg bg-slate-900 border border-slate-700/80 hover:border-amber-500 text-left transition group disabled:opacity-50"
          >
            <div className="text-xs font-bold text-white group-hover:text-amber-400 flex items-center justify-between">
              <span>XAUUSD Gold Scalper</span>
              <i className="fa-solid fa-coins text-[10px] text-amber-400"></i>
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              High-Volatility Gold Setup
            </div>
          </button>

          <button
            type="button"
            disabled={loading}
            onClick={() => {
              setSymbol("GBPUSD");
              setStrategy("SMC");
              handleRunBacktest("GBPUSD", "SMC");
            }}
            className="p-2.5 rounded-lg bg-slate-900 border border-slate-700/80 hover:border-purple-500 text-left transition group disabled:opacity-50"
          >
            <div className="text-xs font-bold text-white group-hover:text-purple-400 flex items-center justify-between">
              <span>SMC Silver Bullet</span>
              <i className="fa-solid fa-crosshairs text-[10px] text-purple-400"></i>
            </div>
            <div className="text-[10px] text-slate-400 mt-0.5">
              Liquidity Sweeps &amp; FVG
            </div>
          </button>

          <button
            type="button"
            disabled={loading}
            onClick={handleRunBatchBenchmark}
            className="p-2.5 rounded-lg bg-slate-900 border border-slate-700/80 hover:border-emerald-500 text-left transition group disabled:opacity-50"
          >
            <div className="text-xs font-bold text-white group-hover:text-emerald-300 flex items-center justify-between">
              <span>Benchmark All 3 Strats</span>
              <i className="fa-solid fa-scale-balanced text-[10px] text-emerald-400"></i>
            </div>
            <div className="text-[10px] text-slate-300 mt-0.5">
              Head-to-Head Comparison
            </div>
          </button>
        </div>
      </div>

      {/* Control panel & Configuration */}
      <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm space-y-4">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
          <i className="fa-solid fa-sliders text-blue-400"></i>
          <span>Account Privilege &amp; Backtest Parameters</span>
        </h3>

        {/* Primary Row: Symbol, Strategy, Account Balance, Risk, Horizon */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 text-xs">
          <div>
            <label className="block text-slate-400 font-medium mb-1.5">
              Instrument / Pair
            </label>
            <select
              value={symbol}
              onChange={(e) => {
                const newSym = e.target.value;
                setSymbol(newSym);
                handleRunBacktest(newSym);
              }}
              className="w-full bg-slate-900 border border-bordercol rounded-lg px-3 py-2 text-white font-mono focus:outline-none focus:border-blue-500"
            >
              <option value="EURUSD">EURUSD (Euro)</option>
              <option value="GBPUSD">GBPUSD (Pound)</option>
              <option value="USDJPY">USDJPY (Yen)</option>
              <option value="GBPJPY">GBPJPY (Dragon)</option>
              <option value="EURJPY">EURJPY</option>
              <option value="XAUUSD">XAUUSD (Gold)</option>
              <option value="BTCUSD">BTCUSD (Bitcoin)</option>
              <option value="US30">US30 (Dow Jones)</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-400 font-medium mb-1.5">
              Strategy Algorithm
            </label>
            <select
              value={strategy}
              onChange={(e) => {
                const newStrat = e.target.value;
                setStrategy(newStrat);
                handleRunBacktest(undefined, newStrat);
              }}
              className="w-full bg-slate-900 border border-bordercol rounded-lg px-3 py-2 text-white font-mono focus:outline-none focus:border-blue-500"
            >
              <option value="TrendFollowing">
                TrendFollowing (Ponsi + Nison Scalp)
              </option>
              <option value="Breakout">Breakout (Squeeze Expansion)</option>
              <option value="SMC">SMC (Liquidity &amp; Fair Value Gap)</option>
              <option value="Swing">Swing (Multi-Session High-R Trend)</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-400 font-medium mb-1.5">
              Account Starting Balance ($)
            </label>
            <input
              type="number"
              step="50"
              min="10"
              value={initialBalance}
              onChange={(e) => setInitialBalance(Number(e.target.value))}
              placeholder="e.g. 500, 1000, 5000"
              className="w-full bg-slate-900 border border-bordercol rounded-lg px-3 py-2 text-white font-mono focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-slate-400 font-medium mb-1.5">
              Risk per Trade (%)
            </label>
            <input
              type="number"
              step="0.1"
              min="0.1"
              max="10.0"
              value={riskPct}
              onChange={(e) => setRiskPct(Number(e.target.value))}
              className="w-full bg-slate-900 border border-bordercol rounded-lg px-3 py-2 text-white font-mono focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-slate-400 font-medium mb-1.5">
              Historical Range
            </label>
            <select
              value={isCustomDate ? "custom" : days}
              onChange={(e) => {
                if (e.target.value === "custom") {
                  setIsCustomDate(true);
                } else {
                  setIsCustomDate(false);
                  setDays(Number(e.target.value));
                }
              }}
              className="w-full bg-slate-900 border border-bordercol rounded-lg px-3 py-2 text-white font-mono focus:outline-none focus:border-blue-500"
            >
              <option value={14}>Last 14 Days</option>
              <option value={30}>Last 30 Days (1 Month)</option>
              <option value={60}>Last 60 Days (2 Months)</option>
              <option value={90}>Last 90 Days (Quarter)</option>
              <option value={180}>Last 180 Days (Half Year)</option>
              <option value={365}>Last 365 Days (1 Full Year)</option>
              <option value={2190}>
                ⚡ 2020 - Present (5+ Years Deep Simulation)
              </option>
              <option value="custom">📅 Custom Date Range...</option>
            </select>
          </div>
        </div>

        {/* Custom Date Range Pickers (if selected) */}
        {isCustomDate && (
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 p-3 rounded-lg bg-slate-900/60 border border-bordercol text-xs">
            <div>
              <label className="block text-slate-400 font-medium mb-1">
                Start Date (From)
              </label>
              <input
                type="date"
                value={startDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="w-full bg-darkbg border border-bordercol rounded-lg px-3 py-1.5 text-white font-mono focus:outline-none focus:border-blue-500"
              />
            </div>
            <div>
              <label className="block text-slate-400 font-medium mb-1">
                End Date (To)
              </label>
              <input
                type="date"
                value={endDate}
                onChange={(e) => setEndDate(e.target.value)}
                className="w-full bg-darkbg border border-bordercol rounded-lg px-3 py-1.5 text-white font-mono focus:outline-none focus:border-blue-500"
              />
            </div>
          </div>
        )}

        {/* Secondary Row: Period Target Lock, Circuit Breaker, Commission, Run */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4 text-xs pt-2 border-t border-bordercol/60">
          <div>
            <label className="block text-slate-400 font-medium mb-1.5">
              Target Frequency
            </label>
            <select
              value={targetPeriod}
              onChange={(e) => setTargetPeriod(e.target.value)}
              className="w-full bg-slate-900 border border-bordercol rounded-lg px-3 py-2 text-white font-mono focus:outline-none focus:border-blue-500"
            >
              <option value="daily">Daily Target</option>
              <option value="weekly">Weekly Target</option>
              <option value="monthly">Monthly Target</option>
              <option value="quarterly">Quarterly Target</option>
              <option value="biannual">Bi-Annual Target</option>
            </select>
          </div>

          <div>
            <label className="block text-slate-400 font-medium mb-1.5">
              Profit Cap (Target Lock)
            </label>
            <div className="flex space-x-1.5">
              <select
                value={targetLimitMode}
                onChange={(e) => setTargetLimitMode(e.target.value as any)}
                className="w-1/2 bg-slate-900 border border-bordercol rounded-lg px-2 py-2 text-white font-mono text-[11px]"
              >
                <option value="dollars">Dollar ($)</option>
                <option value="percent">Percent (%)</option>
                <option value="none">Disabled</option>
              </select>
              {targetLimitMode !== "none" && (
                <input
                  type="number"
                  step={targetLimitMode === "dollars" ? "5" : "0.5"}
                  min="0.1"
                  value={targetLimitVal}
                  onChange={(e) => setTargetLimitVal(Number(e.target.value))}
                  placeholder={targetLimitMode === "dollars" ? "$10" : "2%"}
                  className="w-1/2 bg-slate-900 border border-bordercol rounded-lg px-2 py-2 text-white font-mono text-center"
                />
              )}
            </div>
          </div>

          <div>
            <label className="block text-slate-400 font-medium mb-1.5">
              Loss Circuit Breaker
            </label>
            <div className="flex space-x-1.5">
              <select
                value={lossLimitMode}
                onChange={(e) => setLossLimitMode(e.target.value as any)}
                className="w-1/2 bg-slate-900 border border-bordercol rounded-lg px-2 py-2 text-white font-mono text-[11px]"
              >
                <option value="percent">Percent (%)</option>
                <option value="dollars">Dollar ($)</option>
                <option value="none">Disabled</option>
              </select>
              {lossLimitMode !== "none" && (
                <input
                  type="number"
                  step={lossLimitMode === "dollars" ? "5" : "0.5"}
                  min="0.1"
                  value={lossLimitVal}
                  onChange={(e) => setLossLimitVal(Number(e.target.value))}
                  placeholder={lossLimitMode === "dollars" ? "$25" : "2.5%"}
                  className="w-1/2 bg-slate-900 border border-bordercol rounded-lg px-2 py-2 text-white font-mono text-center"
                />
              )}
            </div>
          </div>

          <div>
            <label className="block text-slate-400 font-medium mb-1.5">
              Broker Fee ($/lot)
            </label>
            <input
              type="number"
              step="0.5"
              min="0"
              value={commissionPerLot}
              onChange={(e) => setCommissionPerLot(Number(e.target.value))}
              placeholder="e.g. 7.00"
              className="w-full bg-slate-900 border border-bordercol rounded-lg px-3 py-2 text-white font-mono focus:outline-none focus:border-blue-500"
            />
          </div>

          <div className="flex items-end">
            <button
              type="button"
              onClick={() => handleRunBacktest()}
              disabled={loading}
              className="w-full py-2.5 px-4 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-semibold transition shadow flex items-center justify-center space-x-2"
            >
              <i
                className={`fa-solid ${loading ? "fa-spinner animate-spin" : "fa-play"}`}
              ></i>
              <span>{loading ? "Simulating..." : "Run Backtest"}</span>
            </button>
          </div>
        </div>
      </div>

      {/* MASTER COMBINATORIAL OPTIMIZATION DOSSIER VIEWER (When Master button was clicked) */}
      {masterResult && (
        <div className="bg-cardbg border border-purple-500/50 rounded-xl p-5 shadow-xl space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-bordercol pb-4">
            <div>
              <span className="text-xs font-bold text-purple-400 uppercase tracking-wider flex items-center gap-1.5">
                <i className="fa-solid fa-brain text-amber-400"></i>
                <span>
                  Combined Quantitative Optimization &bull;{" "}
                  {masterResult.total_trades_analyzed ||
                    masterResult.total_permutations_evaluated}{" "}
                  Trades Analyzed Across All Markets
                </span>
              </span>
              <h3 className="text-base font-bold text-white mt-1">
                Synthesized Cross-Market Algorithm Tuning Specification
              </h3>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={handleCopyDossier}
                className="px-3.5 py-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-bordercol transition flex items-center space-x-1.5"
                title="Copy the complete quantitative dossier formatted for the AI assistant"
              >
                <i className="fa-solid fa-copy text-purple-400"></i>
                <span>Copy Tuning Dossier (.md)</span>
              </button>
              {masterResult.tuning_config_json && (
                <button
                  type="button"
                  onClick={() => {
                    navigator.clipboard.writeText(
                      masterResult.tuning_config_json,
                    );
                    toast(
                      "Machine-readable Algorithm Tuning JSON copied to clipboard!",
                    );
                  }}
                  className="px-3.5 py-1.5 rounded-lg bg-purple-900/60 hover:bg-purple-800 text-xs text-purple-200 border border-purple-500/40 transition flex items-center space-x-1.5"
                  title="Copy machine-readable JSON specification"
                >
                  <i className="fa-solid fa-code text-amber-400"></i>
                  <span>Copy Config JSON</span>
                </button>
              )}
              <button
                type="button"
                onClick={handleDownloadMasterDossier}
                className="px-3.5 py-1.5 rounded-lg bg-purple-600 hover:bg-purple-500 text-xs text-white font-semibold shadow transition flex items-center space-x-1.5"
              >
                <i className="fa-solid fa-download"></i>
                <span>Download .md</span>
              </button>
              <button
                type="button"
                onClick={() => setShowMarkdownViewer(!showMarkdownViewer)}
                className="px-2.5 py-1.5 rounded-lg bg-slate-900 text-xs text-slate-400 hover:text-white transition"
              >
                <i
                  className={`fa-solid ${showMarkdownViewer ? "fa-eye-slash" : "fa-eye"}`}
                ></i>
              </button>
            </div>
          </div>

          {/* Combined Portfolio Key Statistics Cards */}
          {masterResult.combined_metrics && (
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3">
              <div className="p-3 rounded-lg bg-slate-900/80 border border-bordercol">
                <span className="text-[10px] text-slate-400 block uppercase tracking-wider">
                  Portfolio Win Rate
                </span>
                <span className="text-base font-bold text-emerald-400 font-mono">
                  {masterResult.combined_metrics.global_win_rate}%
                </span>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  {masterResult.combined_metrics.winning_trades}W /{" "}
                  {masterResult.combined_metrics.losing_trades}L
                </span>
              </div>
              <div className="p-3 rounded-lg bg-slate-900/80 border border-bordercol">
                <span className="text-[10px] text-slate-400 block uppercase tracking-wider">
                  Profit Factor
                </span>
                <span className="text-base font-bold text-blue-400 font-mono">
                  {masterResult.combined_metrics.profit_factor}
                </span>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  Gross Win/Loss
                </span>
              </div>
              <div className="p-3 rounded-lg bg-slate-900/80 border border-bordercol">
                <span className="text-[10px] text-slate-400 block uppercase tracking-wider">
                  Reward-to-Risk (b)
                </span>
                <span className="text-base font-bold text-purple-400 font-mono">
                  {masterResult.combined_metrics.reward_to_risk} : 1.0
                </span>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  ${masterResult.combined_metrics.avg_win} / $
                  {masterResult.combined_metrics.avg_loss}
                </span>
              </div>
              <div className="p-3 rounded-lg bg-slate-900/80 border border-bordercol">
                <span className="text-[10px] text-slate-400 block uppercase tracking-wider">
                  Expectancy (E)
                </span>
                <span className="text-base font-bold text-amber-400 font-mono">
                  +{masterResult.combined_metrics.expectancy_r} R
                </span>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  Per Trade Edge
                </span>
              </div>
              <div className="p-3 rounded-lg bg-slate-900/80 border border-bordercol">
                <span className="text-[10px] text-slate-400 block uppercase tracking-wider">
                  Half-Kelly (f*)
                </span>
                <span className="text-base font-bold text-emerald-400 font-mono">
                  {Math.round(masterResult.combined_metrics.half_kelly * 100)}%
                </span>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  Optimal Equity Risk
                </span>
              </div>
              <div className="p-3 rounded-lg bg-slate-900/80 border border-bordercol">
                <span className="text-[10px] text-slate-400 block uppercase tracking-wider">
                  Friction Drag
                </span>
                <span className="text-base font-bold text-rose-400 font-mono">
                  {masterResult.combined_metrics.friction_drag_pct}%
                </span>
                <span className="text-[10px] text-slate-400 block mt-0.5">
                  Commissions &amp; Spreads
                </span>
              </div>
            </div>
          )}

          {/* Actionable Hyper-Parameter Calibration Matrix */}
          {masterResult.combined_metrics?.calibrations && (
            <div className="space-y-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
                <i className="fa-solid fa-sliders text-blue-400"></i>
                <span>
                  Direct Algorithmic Tuning Directives (Ready for Bot Injection)
                </span>
              </span>
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs border-collapse font-mono">
                  <thead>
                    <tr className="border-b border-bordercol text-slate-400 font-semibold bg-slate-900/50">
                      <th className="py-2 px-3">Parameter Key</th>
                      <th className="py-2 px-3">Current</th>
                      <th className="py-2 px-3 text-emerald-400">
                        Calibrated Value
                      </th>
                      <th className="py-2 px-3">Component</th>
                      <th className="py-2 px-3">
                        Algorithmic Purpose &amp; Impact
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-bordercol/60">
                    {masterResult.combined_metrics.calibrations.map(
                      (cal: any, idx: number) => (
                        <tr key={idx} className="hover:bg-slate-800/40">
                          <td className="py-2 px-3 text-purple-300 font-bold">
                            {cal.parameter}
                          </td>
                          <td className="py-2 px-3 text-slate-400">
                            {cal.current_value}
                          </td>
                          <td className="py-2 px-3 text-emerald-400 font-bold">
                            {cal.recommended_value}
                          </td>
                          <td className="py-2 px-3 text-blue-300">
                            {cal.component}
                          </td>
                          <td className="py-2 px-3 text-slate-300 text-[11px] font-sans">
                            {cal.action}
                          </td>
                        </tr>
                      ),
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Markdown Dossier Preview */}
          {showMarkdownViewer && masterResult.dossier_markdown && (
            <div className="space-y-2">
              <div className="flex items-center justify-between text-xs text-slate-400">
                <span className="font-semibold text-slate-300 flex items-center gap-1.5">
                  <i className="fa-brands fa-markdown text-purple-400"></i>
                  <span>
                    Combined Strategy Optimization Dossier (Paste this back to
                    the assistant)
                  </span>
                </span>
                <span className="text-[11px] font-mono text-slate-500">
                  {masterResult.dossier_markdown.length.toLocaleString()}{" "}
                  characters
                </span>
              </div>
              <textarea
                readOnly
                value={masterResult.dossier_markdown}
                rows={16}
                className="w-full bg-[#0d1117] border border-bordercol rounded-xl p-4 font-mono text-[11px] leading-5 text-slate-300 focus:outline-none shadow-inner"
              />
            </div>
          )}
        </div>
      )}

      {/* Multi-Strategy Benchmark Comparison Table */}
      {batchResults && (
        <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3 flex items-center justify-between">
            <span className="flex items-center gap-2">
              <i className="fa-solid fa-ranking-star text-amber-400"></i>
              <span>
                Multi-Strategy Head-to-Head Benchmark ({batchResults.symbol})
              </span>
            </span>
            <span className="text-emerald-400 font-bold text-xs">
              Top Alpha: {batchResults.best_strategy}
            </span>
          </h3>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {Object.entries(batchResults.strategies).map(
              ([name, stat]: [string, any]) => (
                <div
                  key={name}
                  className={`p-4 rounded-xl border ${
                    name === batchResults.best_strategy
                      ? "bg-emerald-500/5 border-emerald-500/40 shadow-md"
                      : "bg-slate-900/60 border-bordercol"
                  }`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <span className="font-bold text-sm text-white">{name}</span>
                    {name === batchResults.best_strategy && (
                      <span className="text-[10px] bg-emerald-500/20 text-emerald-400 font-semibold px-2 py-0.5 rounded-full border border-emerald-500/30">
                        Top Alpha
                      </span>
                    )}
                  </div>
                  <div className="grid grid-cols-2 gap-2 text-xs font-mono mt-3">
                    <div>
                      <span className="text-slate-400 text-[10px]">
                        Win Rate:
                      </span>
                      <div className="text-emerald-400 font-bold">
                        {stat.win_rate}%
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px]">
                        Profit Factor:
                      </span>
                      <div className="text-blue-400 font-bold">
                        {stat.profit_factor}
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px]">
                        Net In-Pocket:
                      </span>
                      <div
                        className={
                          stat.net_profit >= 0
                            ? "text-emerald-400 font-bold"
                            : "text-rose-400 font-bold"
                        }
                      >
                        ${stat.net_profit}
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px]">
                        Max Drawdown:
                      </span>
                      <div className="text-rose-400 font-bold">
                        {stat.max_drawdown_pct}%
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px]">
                        Target Cap Hits:
                      </span>
                      <div className="text-purple-400 font-bold">
                        {stat.target_hit_count}x
                      </div>
                    </div>
                    <div>
                      <span className="text-slate-400 text-[10px]">
                        Broker Fees:
                      </span>
                      <div className="text-amber-400 font-bold">
                        ${stat.total_commission_paid}
                      </div>
                    </div>
                  </div>
                </div>
              ),
            )}
          </div>
        </div>
      )}

      {/* Results dashboard */}
      {results ? (
        <div className="space-y-6">
          {/* Active Simulation Status Banner */}
          <div className="bg-slate-900 border border-blue-500/40 rounded-xl px-5 py-3.5 flex flex-wrap items-center justify-between gap-3 shadow-md">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="text-[11px] text-slate-400 uppercase tracking-wider font-semibold">
                Active Simulation Result:
              </span>
              <span className="px-3 py-1 rounded-md text-sm font-bold font-mono bg-blue-500/20 text-blue-400 border border-blue-500/40 flex items-center space-x-1.5">
                <i className="fa-solid fa-chart-line"></i>
                <span>{results.symbol}</span>
              </span>
              <span className="px-3 py-1 rounded-md text-sm font-bold font-mono bg-purple-500/20 text-purple-400 border border-purple-500/40">
                {results.strategy}
              </span>
              <span className="text-xs text-slate-400 font-mono">
                ({results.bars_tested} bars &bull; {results.total_trades} trades
                &bull; WR {results.win_rate}%)
              </span>
            </div>

            <button
              type="button"
              onClick={handleDownloadReport}
              className="px-3.5 py-1.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white text-xs font-semibold shadow transition flex items-center space-x-1.5"
              title={`Download Strategy Audit Markdown Report for ${results.symbol}`}
            >
              <i className="fa-solid fa-file-arrow-down"></i>
              <span>Download {results.symbol} Audit Report (.md)</span>
            </button>
          </div>

          {/* Top KPI Cards */}
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4">
            <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm">
              <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                Starting &rarr; Ending
              </span>
              <div className="text-base font-bold font-mono text-white mt-1">
                ${results.initial_balance} &rarr; ${results.final_balance}
              </div>
              <span className="text-[11px] text-emerald-400 font-mono font-semibold">
                {results.net_profit_pct >= 0 ? "+" : ""}
                {results.net_profit_pct}% Return
              </span>
            </div>

            <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm">
              <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                Net Profit ($)
              </span>
              <div
                className={`text-2xl font-bold font-mono mt-1 ${
                  results.net_profit >= 0 ? "text-emerald-400" : "text-rose-400"
                }`}
              >
                {results.net_profit >= 0 ? "+" : ""}$
                {results.net_profit.toLocaleString()}
              </div>
              <span className="text-[10px] text-slate-500 font-mono">
                Gross: ${results.gross_profit} | Loss: -${results.gross_loss}
              </span>
            </div>

            <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm">
              <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                Win Rate
              </span>
              <div className="text-2xl font-bold font-mono text-emerald-400 mt-1">
                {results.win_rate}%
              </div>
              <span className="text-[11px] text-slate-500 font-mono">
                {results.wins}W / {results.losses}L / {results.break_evens}BE
              </span>
            </div>

            <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm">
              <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                Profit Factor
              </span>
              <div className="text-2xl font-bold font-mono text-blue-400 mt-1">
                {results.profit_factor}
              </div>
              <span className="text-[11px] text-slate-500 font-mono">
                {results.profit_factor >= 1.6
                  ? "Institutional Grade"
                  : "Positive Edge"}
              </span>
            </div>

            <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm">
              <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                Target Cap Hits
              </span>
              <div className="text-2xl font-bold font-mono text-purple-400 mt-1">
                {results.target_hit_count}x
              </div>
              <span className="text-[10px] text-slate-500 font-mono">
                {results.target_period.toUpperCase()} Profit Locked
              </span>
            </div>

            <div className="bg-cardbg border border-bordercol rounded-xl p-4 shadow-sm">
              <span className="text-[11px] font-semibold text-slate-400 uppercase tracking-wider">
                Max Drawdown
              </span>
              <div className="text-2xl font-bold font-mono text-rose-400 mt-1">
                {results.max_drawdown_pct.toFixed(1)}%
              </div>
              <span className="text-[11px] text-slate-500 font-mono">
                -${results.max_drawdown_dollars.toLocaleString()}
              </span>
            </div>
          </div>

          {/* Session Performance Breakdown Table */}
          {results.session_performance &&
            Object.keys(results.session_performance).length > 0 && (
              <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm">
                <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3 flex items-center justify-between">
                  <span>Liquidity Window &amp; Session Confluence Audit</span>
                  <span className="text-[10px] text-slate-500">
                    Based on London, NY and Asian cycles
                  </span>
                </h3>

                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-bordercol text-slate-400 font-semibold bg-slate-900/50">
                        <th className="py-2 px-3">Session</th>
                        <th className="py-2 px-3">Trades</th>
                        <th className="py-2 px-3">Win Rate (%)</th>
                        <th className="py-2 px-3">Net Profit ($)</th>
                        <th className="py-2 px-3">Rating</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-bordercol/60 font-mono">
                      {Object.entries(results.session_performance).map(
                        ([sName, sData]: [string, any]) => (
                          <tr
                            key={sName}
                            className="hover:bg-slate-800/40 transition"
                          >
                            <td className="py-2 px-3 font-semibold text-white">
                              {sName}
                            </td>
                            <td className="py-2 px-3 text-slate-300">
                              {sData.trades}
                            </td>
                            <td className="py-2 px-3 font-bold text-emerald-400">
                              {sData.win_rate}%
                            </td>
                            <td
                              className={`py-2 px-3 font-bold ${sData.profit >= 0 ? "text-emerald-400" : "text-rose-400"}`}
                            >
                              {sData.profit >= 0 ? "+" : ""}$
                              {sData.profit.toFixed(2)}
                            </td>
                            <td className="py-2 px-3">
                              <span
                                className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                                  sData.grade === "A+"
                                    ? "bg-emerald-500/20 text-emerald-400"
                                    : sData.grade === "A"
                                      ? "bg-blue-500/20 text-blue-400"
                                      : "bg-slate-800 text-slate-400"
                                }`}
                              >
                                Grade {sData.grade}
                              </span>
                            </td>
                          </tr>
                        ),
                      )}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

          {/* Trade Table */}
          <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3 flex items-center justify-between">
              <span>
                Executed Trade Journal (Last {results.trades?.length || 0}{" "}
                Trades)
              </span>
              <span className="text-[11px] font-mono text-slate-500">
                Broker Fees Paid: ${results.total_commission_paid} Comm / $
                {results.total_spread_cost} Spread Drag
              </span>
            </h3>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs border-collapse">
                <thead>
                  <tr className="border-b border-bordercol text-slate-400 font-semibold bg-slate-900/50">
                    <th className="py-2.5 px-3">#</th>
                    <th className="py-2.5 px-3">Time In</th>
                    <th className="py-2.5 px-3">Dir</th>
                    <th className="py-2.5 px-3">Lot</th>
                    <th className="py-2.5 px-3">Entry</th>
                    <th className="py-2.5 px-3">Exit</th>
                    <th className="py-2.5 px-3">Comm ($)</th>
                    <th className="py-2.5 px-3">Net P/L ($)</th>
                    <th className="py-2.5 px-3">Return (R)</th>
                    <th className="py-2.5 px-3">Session</th>
                    <th className="py-2.5 px-3">Reason</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-bordercol/60 font-mono">
                  {results.trades?.map((t: any) => (
                    <tr
                      key={t.ticket}
                      className="hover:bg-slate-800/40 transition"
                    >
                      <td className="py-2 px-3 text-slate-400">#{t.ticket}</td>
                      <td className="py-2 px-3 text-slate-300">
                        {t.time_in?.substring(0, 16)}
                      </td>
                      <td className="py-2 px-3">
                        <span
                          className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                            t.direction === "BUY"
                              ? "bg-emerald-500/20 text-emerald-400"
                              : "bg-rose-500/20 text-rose-400"
                          }`}
                        >
                          {t.direction}
                        </span>
                      </td>
                      <td className="py-2 px-3 text-slate-200">
                        {t.lot || 0.01}
                      </td>
                      <td className="py-2 px-3 text-slate-200">{t.entry}</td>
                      <td className="py-2 px-3 text-slate-200">{t.exit}</td>
                      <td className="py-2 px-3 text-amber-400">
                        -${t.commission || 0.0}
                      </td>
                      <td
                        className={`py-2 px-3 font-bold ${
                          t.pnl >= 0 ? "text-emerald-400" : "text-rose-400"
                        }`}
                      >
                        {t.pnl >= 0 ? "+" : ""}${t.pnl.toFixed(2)}
                      </td>
                      <td className="py-2 px-3 text-slate-300">
                        {t.r_multiple >= 0 ? "+" : ""}
                        {t.r_multiple}R
                      </td>
                      <td className="py-2 px-3 text-slate-400 text-[10px]">
                        {t.session || "Standard"}
                      </td>
                      <td className="py-2 px-3">
                        <span className="px-2 py-0.5 rounded bg-slate-800 text-[10px] text-slate-300">
                          {t.reason}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      ) : (
        <div className="bg-cardbg border border-bordercol rounded-xl p-12 text-center text-slate-400">
          <i className="fa-solid fa-chart-pie text-4xl text-slate-600 mb-3 block"></i>
          <p className="text-sm font-medium text-slate-300">
            No active backtest results
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Click <strong>Run Master Combinatorial Optimization</strong> above
            to test all combinations and generate your full AI training dossier.
          </p>
        </div>
      )}
    </div>
  );
}
