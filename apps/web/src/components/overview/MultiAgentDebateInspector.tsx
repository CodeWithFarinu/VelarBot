"use client";

import React, { useEffect, useState } from "react";
import { get } from "../../lib/api";

interface AlphaFactors {
  momentum_score: number;
  reversion_score: number;
  volatility_score: number;
  flow_score: number;
  composite_alpha: number;
  regime: string;
  win_probability_est: number;
}

interface AgentEvaluation {
  symbol: string;
  action: string;
  conviction: number;
  confidence_pct: number;
  hurdle_passed: boolean;
  debate_status: string;
  macro_verdict: {
    bias: string;
    regime: string;
    summary: string;
  };
  technical_verdict: {
    trend: string;
    structure: string;
    key_level: number;
    summary: string;
  };
  sentiment_verdict: {
    sentiment: string;
    catalyst_impact: number;
    summary: string;
  };
  bull_analyst_case: string;
  bear_risk_challenger_case: string;
  cio_final_ruling: string;
  alpha_factors: AlphaFactors;
}

interface MultiAgentResponse {
  timestamp: string;
  count: number;
  agents_evaluations: AgentEvaluation[];
}

export default function MultiAgentDebateInspector() {
  const [data, setData] = useState<MultiAgentResponse | null>(null);
  const [selectedSymbol, setSelectedSymbol] = useState<string>("EURUSD");
  const [loading, setLoading] = useState(false);

  const fetchConsensus = async () => {
    try {
      setLoading(true);
      const res = await get<MultiAgentResponse>(
        "analytics/multi_agent/consensus",
      );
      if (res && res.agents_evaluations?.length) {
        setData(res);
        if (!res.agents_evaluations.find((e) => e.symbol === selectedSymbol)) {
          setSelectedSymbol(res.agents_evaluations[0].symbol);
        }
      }
    } catch (e) {
      console.error("Failed to load multi-agent consensus", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchConsensus();
    const interval = setInterval(fetchConsensus, 30000);
    return () => clearInterval(interval);
  }, []);

  const evaluations = data?.agents_evaluations || [];
  const activeEval =
    evaluations.find((e) => e.symbol === selectedSymbol) || evaluations[0];

  return (
    <div className="bg-[#0f172a]/95 border border-purple-500/30 rounded-xl p-5 shadow-lg relative overflow-hidden backdrop-blur-sm">
      {/* Background accent */}
      <div className="absolute top-0 right-0 w-80 h-36 bg-indigo-600/10 rounded-full blur-3xl pointer-events-none -mr-10 -mt-10"></div>

      {/* Header bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-3.5 mb-4">
        <div className="flex items-center space-x-3">
          <div className="w-9 h-9 rounded-lg bg-gradient-to-br from-indigo-500 to-purple-600 flex items-center justify-center text-white shadow-md shadow-indigo-900/40">
            <i className="fa-solid fa-users-gear text-base"></i>
          </div>
          <div>
            <div className="flex items-center space-x-2">
              <h3 className="text-sm font-bold text-white tracking-wide uppercase">
                Multi-Agent Adversarial Debate &amp; Qlib Alpha Engine
              </h3>
              <span className="text-[10px] px-2 py-0.5 rounded-full font-bold uppercase tracking-wider bg-purple-500/20 text-purple-300 border border-purple-500/40">
                Tauric AI Consensus
              </span>
            </div>
            <p className="text-[11px] text-slate-400 mt-0.5 font-sans">
              Macro &bull; Technical ICT &bull; FinGPT News Analyst &bull;
              Bull/Bear Adversarial Debate &bull; CIO Arbiter
            </p>
          </div>
        </div>

        <div className="flex items-center space-x-2">
          {data?.timestamp && (
            <span className="text-[10px] font-mono text-slate-400 hidden md:inline">
              Updated: {data.timestamp}
            </span>
          )}
          <button
            type="button"
            onClick={fetchConsensus}
            disabled={loading}
            className="text-xs px-2.5 py-1 rounded bg-slate-800/80 hover:bg-slate-700 text-slate-300 hover:text-white transition flex items-center space-x-1.5 border border-slate-700"
          >
            <i
              className={`fa-solid fa-rotate ${loading ? "animate-spin" : ""}`}
            ></i>
            <span className="text-[11px]">Re-Debate</span>
          </button>
        </div>
      </div>

      {/* Symbol Tabs */}
      <div className="flex items-center space-x-2 overflow-x-auto pb-2 mb-4 scrollbar-thin">
        {evaluations.map((ev) => {
          const isSelected = ev.symbol === selectedSymbol;
          const isBuy = ev.action === "BUY";
          const isSell = ev.action === "SELL";
          return (
            <button
              key={ev.symbol}
              onClick={() => setSelectedSymbol(ev.symbol)}
              type="button"
              className={`px-3 py-1.5 rounded-lg text-xs font-mono font-medium flex items-center space-x-2 border transition shrink-0 ${
                isSelected
                  ? "bg-purple-600/30 text-white border-purple-500 shadow-sm"
                  : "bg-slate-900/60 text-slate-400 border-slate-800 hover:text-slate-200 hover:bg-slate-800/60"
              }`}
            >
              <span>{ev.symbol}</span>
              <span
                className={`text-[9px] px-1 py-0.2 rounded font-bold ${
                  isBuy
                    ? "bg-emerald-500/20 text-emerald-300"
                    : isSell
                      ? "bg-rose-500/20 text-rose-300"
                      : "bg-amber-500/20 text-amber-300"
                }`}
              >
                {ev.action}
              </span>
              <span className="text-[10px] text-slate-400 font-sans">
                {ev.confidence_pct}%
              </span>
            </button>
          );
        })}
      </div>

      {/* Main Debate Panel for Selected Symbol */}
      {activeEval ? (
        <div className="space-y-4">
          {/* Top Banner: Action, Conviction, and Hurdle */}
          <div className="bg-slate-900/80 border border-slate-800 rounded-lg p-4 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center space-x-3">
              <span
                className={`text-xs px-2.5 py-1 rounded-md font-bold tracking-wide uppercase ${
                  activeEval.action === "BUY"
                    ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/40"
                    : activeEval.action === "SELL"
                      ? "bg-rose-500/20 text-rose-400 border border-rose-500/40"
                      : "bg-amber-500/20 text-amber-400 border border-amber-500/40"
                }`}
              >
                {activeEval.action}
              </span>
              <div>
                <div className="text-xs text-slate-400 font-mono">
                  Consensus Conviction:
                </div>
                <div className="text-lg font-bold font-mono text-white flex items-center gap-2">
                  <span>{activeEval.confidence_pct}%</span>
                  <span
                    className={`text-[10px] px-2 py-0.2 rounded ${
                      activeEval.hurdle_passed
                        ? "bg-emerald-500/20 text-emerald-300 font-bold"
                        : "bg-amber-500/20 text-amber-300"
                    }`}
                  >
                    {activeEval.hurdle_passed
                      ? "✓ PASSED 75% HURDLE"
                      : "✕ BLOCKED (< 75% HURDLE)"}
                  </span>
                </div>
              </div>
            </div>

            <div className="flex items-center space-x-4 text-xs font-mono">
              <div>
                <span className="text-slate-400 block text-[10px] uppercase">
                  Alpha Regime:
                </span>
                <span className="text-purple-300 font-semibold">
                  {activeEval.alpha_factors.regime}
                </span>
              </div>
              <div className="border-l border-slate-800 pl-4">
                <span className="text-slate-400 block text-[10px] uppercase">
                  Est. Win Prob:
                </span>
                <span className="text-emerald-400 font-bold">
                  {(activeEval.alpha_factors.win_probability_est * 100).toFixed(
                    1,
                  )}
                  %
                </span>
              </div>
              <div className="border-l border-slate-800 pl-4">
                <span className="text-slate-400 block text-[10px] uppercase">
                  Qlib Composite α:
                </span>
                <span
                  className={`font-bold ${
                    activeEval.alpha_factors.composite_alpha >= 0
                      ? "text-emerald-400"
                      : "text-rose-400"
                  }`}
                >
                  {activeEval.alpha_factors.composite_alpha > 0 ? "+" : ""}
                  {activeEval.alpha_factors.composite_alpha.toFixed(3)}
                </span>
              </div>
            </div>
          </div>

          {/* 3 Pillar Analysts Grid: Macro, Technical, Sentiment */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {/* Macro Analyst Card */}
            <div className="bg-slate-900/60 border border-slate-800/80 rounded-lg p-3 text-xs">
              <div className="flex items-center justify-between text-slate-300 mb-2 font-semibold">
                <span className="flex items-center gap-1.5 text-blue-400">
                  <i className="fa-solid fa-earth-americas"></i>
                  Macro Analyst
                </span>
                <span className="text-[10px] px-1.5 py-0.2 rounded bg-blue-500/10 text-blue-300 border border-blue-500/30">
                  {activeEval.macro_verdict.bias}
                </span>
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed font-sans">
                {activeEval.macro_verdict.summary}
              </p>
            </div>

            {/* Technical Analyst Card */}
            <div className="bg-slate-900/60 border border-slate-800/80 rounded-lg p-3 text-xs">
              <div className="flex items-center justify-between text-slate-300 mb-2 font-semibold">
                <span className="flex items-center gap-1.5 text-indigo-400">
                  <i className="fa-solid fa-chart-candlestick"></i>
                  Technical Analyst (ICT)
                </span>
                <span className="text-[10px] px-1.5 py-0.2 rounded bg-indigo-500/10 text-indigo-300 border border-indigo-500/30">
                  {activeEval.technical_verdict.trend}
                </span>
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed font-sans">
                {activeEval.technical_verdict.summary}
              </p>
            </div>

            {/* Sentiment Analyst Card */}
            <div className="bg-slate-900/60 border border-slate-800/80 rounded-lg p-3 text-xs">
              <div className="flex items-center justify-between text-slate-300 mb-2 font-semibold">
                <span className="flex items-center gap-1.5 text-amber-400">
                  <i className="fa-solid fa-newspaper"></i>
                  FinGPT Sentiment Analyst
                </span>
                <span className="text-[10px] px-1.5 py-0.2 rounded bg-amber-500/10 text-amber-300 border border-amber-500/30">
                  Impact {activeEval.sentiment_verdict.catalyst_impact}/10
                </span>
              </div>
              <p className="text-[11px] text-slate-400 leading-relaxed font-sans">
                {activeEval.sentiment_verdict.summary}
              </p>
            </div>
          </div>

          {/* Adversarial Debate Room: Bull Thesis vs Bear Challenger */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {/* Bull Analyst Argument */}
            <div className="bg-emerald-950/20 border border-emerald-500/30 rounded-lg p-3.5 text-xs">
              <div className="flex items-center space-x-2 text-emerald-400 font-bold mb-2">
                <i className="fa-solid fa-arrow-trend-up"></i>
                <span>Bull Lead Analyst Argument</span>
              </div>
              <p className="text-[11px] text-slate-300 leading-relaxed font-mono">
                &ldquo;{activeEval.bull_analyst_case}&rdquo;
              </p>
            </div>

            {/* Bear Risk Challenger Argument */}
            <div className="bg-rose-950/20 border border-rose-500/30 rounded-lg p-3.5 text-xs">
              <div className="flex items-center space-x-2 text-rose-400 font-bold mb-2">
                <i className="fa-solid fa-arrow-trend-down"></i>
                <span>Bear / Risk Challenger Critique</span>
              </div>
              <p className="text-[11px] text-slate-300 leading-relaxed font-mono">
                &ldquo;{activeEval.bear_risk_challenger_case}&rdquo;
              </p>
            </div>
          </div>

          {/* CIO Final Arbitration Ruling */}
          <div className="bg-purple-950/30 border border-purple-500/40 rounded-lg p-3.5 text-xs">
            <div className="flex items-center justify-between text-purple-300 font-bold mb-1.5">
              <span className="flex items-center gap-2">
                <i className="fa-solid fa-gavel"></i>
                <span>Chief Investment Officer (CIO) Arbitration Ruling</span>
              </span>
              <span className="text-[10px] font-mono uppercase bg-purple-500/20 px-2 py-0.5 rounded text-purple-200">
                {activeEval.debate_status}
              </span>
            </div>
            <p className="text-[12px] text-slate-200 leading-relaxed font-sans">
              {activeEval.cio_final_ruling}
            </p>
          </div>

          {/* Formulaic Alpha Factor Breakdown (Qlib) */}
          <div className="bg-slate-900/60 border border-slate-800 rounded-lg p-3 text-xs">
            <span className="text-[11px] font-semibold text-slate-400 block mb-2 font-mono uppercase">
              Microsoft Qlib Alpha Factor Decomposition
            </span>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2">
              <div className="bg-slate-950/60 p-2 rounded border border-slate-800/80">
                <span className="text-[10px] text-slate-400 block">
                  Momentum Factor:
                </span>
                <span
                  className={`font-mono font-bold ${
                    activeEval.alpha_factors.momentum_score >= 0
                      ? "text-emerald-400"
                      : "text-rose-400"
                  }`}
                >
                  {activeEval.alpha_factors.momentum_score > 0 ? "+" : ""}
                  {activeEval.alpha_factors.momentum_score.toFixed(3)}
                </span>
              </div>
              <div className="bg-slate-950/60 p-2 rounded border border-slate-800/80">
                <span className="text-[10px] text-slate-400 block">
                  Mean Reversion:
                </span>
                <span
                  className={`font-mono font-bold ${
                    activeEval.alpha_factors.reversion_score >= 0
                      ? "text-emerald-400"
                      : "text-rose-400"
                  }`}
                >
                  {activeEval.alpha_factors.reversion_score > 0 ? "+" : ""}
                  {activeEval.alpha_factors.reversion_score.toFixed(3)}
                </span>
              </div>
              <div className="bg-slate-950/60 p-2 rounded border border-slate-800/80">
                <span className="text-[10px] text-slate-400 block">
                  Volatility Penalty:
                </span>
                <span className="font-mono font-bold text-amber-400">
                  {activeEval.alpha_factors.volatility_score.toFixed(3)}
                </span>
              </div>
              <div className="bg-slate-950/60 p-2 rounded border border-slate-800/80">
                <span className="text-[10px] text-slate-400 block">
                  Order Flow / Pressure:
                </span>
                <span
                  className={`font-mono font-bold ${
                    activeEval.alpha_factors.flow_score >= 0
                      ? "text-emerald-400"
                      : "text-rose-400"
                  }`}
                >
                  {activeEval.alpha_factors.flow_score > 0 ? "+" : ""}
                  {activeEval.alpha_factors.flow_score.toFixed(3)}
                </span>
              </div>
            </div>
          </div>
        </div>
      ) : (
        <div className="text-center py-8 text-xs text-slate-500 font-sans">
          Awaiting multi-agent debate synthesis...
        </div>
      )}
    </div>
  );
}
