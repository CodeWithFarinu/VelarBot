"use client";

import React, { useEffect, useState } from "react";
import { get } from "../../lib/api";
import PropFirmGuardianCard from "../overview/PropFirmGuardianCard";
import MultiAgentDebateInspector from "../overview/MultiAgentDebateInspector";

interface IntelligenceData {
  total_recorded: number;
  win_rate: number;
  profit_factor: number;
  session_performance: Record<
    string,
    { trades: number; win_rate: number; profit: number; grade: string }
  >;
  pair_performance: Record<
    string,
    { trades: number; win_rate: number; profit: number }
  >;
  loss_causes: Record<string, number>;
  adaptive_recommendations: string[];
  recent_trades?: any[];
}

export default function IntelligenceView() {
  const [data, setData] = useState<IntelligenceData | null>(null);
  const [loading, setLoading] = useState(false);

  const fetchInsights = async () => {
    setLoading(true);
    try {
      const res = await get<IntelligenceData>("learning/insights");
      if (res) setData(res);
    } catch (e) {
      console.error("Failed to load intelligence insights", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchInsights();
  }, []);

  const sessions = data?.session_performance || {};
  const pairs = data?.pair_performance || {};
  const lossCauses = data?.loss_causes || {};
  const recommendations = data?.adaptive_recommendations || [];

  return (
    <div className="space-y-6">
      {/* Header banner */}
      <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white flex items-center gap-2">
            <i className="fa-solid fa-brain text-purple-400"></i>
            <span>Trade Intelligence &amp; AI Post-Mortem Diagnostics</span>
          </h2>
          <p className="text-xs text-slate-400 mt-1">
            Continuous self-analysis engine diagnosing trade outcomes, isolating
            loss root-causes, and refining execution edge across market
            sessions.
          </p>
        </div>

        <button
          type="button"
          onClick={fetchInsights}
          disabled={loading}
          className="px-3.5 py-1.5 rounded-lg bg-slate-900 border border-bordercol text-xs text-slate-300 hover:text-white transition flex items-center space-x-1.5"
        >
          <i
            className={`fa-solid fa-rotate ${loading ? "animate-spin" : ""}`}
          ></i>
          <span>Refresh Intelligence</span>
        </button>
      </div>

      {/* Adaptive AI Feedback Recommendations */}
      <div className="bg-cardbg border border-purple-500/30 rounded-xl p-5 shadow-sm bg-gradient-to-r from-purple-950/20 to-transparent">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-purple-400 mb-3 flex items-center gap-2">
          <i className="fa-solid fa-lightbulb"></i>
          <span>Adaptive Strategy Recommendations &amp; Safeguards</span>
        </h3>

        <div className="space-y-2">
          {recommendations.map((rec, idx) => (
            <div
              key={idx}
              className="flex items-start space-x-2.5 text-xs text-slate-200 bg-slate-900/60 p-2.5 rounded-lg border border-bordercol/80"
            >
              <i className="fa-solid fa-circle-check text-emerald-400 mt-0.5 text-xs"></i>
              <span>{rec}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Prop Firm Challenge Guardian */}
      <PropFirmGuardianCard />

      {/* Multi-Agent Adversarial Debate & Qlib Alpha Engine */}
      <MultiAgentDebateInspector />

      {/* Performance by Session & by Loss Cause Grid */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Session Edge Breakdown */}
        <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-4 flex items-center gap-2">
            <i className="fa-solid fa-clock text-blue-400"></i>
            <span>Session Profitability &amp; Win Rate</span>
          </h3>

          <div className="space-y-3">
            {Object.keys(sessions).length > 0 ? (
              Object.entries(sessions).map(([sName, sData]) => (
                <div
                  key={sName}
                  className="bg-slate-900/50 border border-bordercol p-3 rounded-lg flex items-center justify-between text-xs"
                >
                  <div>
                    <div className="font-semibold text-white flex items-center gap-2">
                      <span>{sName}</span>
                      <span
                        className={`px-1.5 py-0.2 rounded text-[10px] font-bold ${
                          sData.grade === "A+"
                            ? "bg-emerald-500/20 text-emerald-400"
                            : sData.grade === "B"
                              ? "bg-blue-500/20 text-blue-400"
                              : "bg-rose-500/20 text-rose-400"
                        }`}
                      >
                        Grade {sData.grade}
                      </span>
                    </div>
                    <div className="text-[11px] text-slate-400 mt-0.5 font-mono">
                      {sData.trades} trades executed
                    </div>
                  </div>

                  <div className="text-right">
                    <div className="font-bold text-sm font-mono text-emerald-400">
                      {sData.win_rate}% Win
                    </div>
                    <div
                      className={`text-[11px] font-mono ${
                        sData.profit >= 0 ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {sData.profit >= 0 ? "+" : ""}${sData.profit.toFixed(2)}
                    </div>
                  </div>
                </div>
              ))
            ) : (
              <div className="text-xs text-slate-500 py-6 text-center">
                Session data will populate as trades close.
              </div>
            )}
          </div>
        </div>

        {/* Loss Root-Cause Breakdown */}
        <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-4 flex items-center gap-2">
            <i className="fa-solid fa-magnifying-glass-chart text-rose-400"></i>
            <span>Loss Root-Cause Classification</span>
          </h3>

          <div className="space-y-3">
            {Object.keys(lossCauses).length > 0 ? (
              Object.entries(lossCauses).map(([cause, count]) => (
                <div
                  key={cause}
                  className="bg-slate-900/50 border border-bordercol p-3 rounded-lg flex items-center justify-between text-xs"
                >
                  <div className="flex items-center space-x-2">
                    <i className="fa-solid fa-triangle-exclamation text-amber-400"></i>
                    <span className="font-medium text-slate-200">
                      {cause.replace(/_/g, " ")}
                    </span>
                  </div>

                  <div className="font-mono text-xs font-bold text-rose-400 px-2 py-0.5 rounded bg-rose-500/10 border border-rose-500/20">
                    {count} occurrence(s)
                  </div>
                </div>
              ))
            ) : (
              <div className="text-xs text-slate-500 py-6 text-center">
                No recent losses logged.
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Pair Performance Table */}
      <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-4 flex items-center gap-2">
          <i className="fa-solid fa-coins text-amber-400"></i>
          <span>Asset &amp; Pair Historical Efficiency</span>
        </h3>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="border-b border-bordercol text-slate-400 font-semibold bg-slate-900/50">
                <th className="py-2.5 px-3">Symbol</th>
                <th className="py-2.5 px-3">Trades</th>
                <th className="py-2.5 px-3">Win Rate</th>
                <th className="py-2.5 px-3">Net Realized P/L</th>
                <th className="py-2.5 px-3">Algorithmic Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bordercol/60 font-mono">
              {Object.entries(pairs).map(([sym, pData]) => (
                <tr key={sym} className="hover:bg-slate-800/40 transition">
                  <td className="py-2.5 px-3 font-bold text-slate-200 font-sans">
                    {sym}
                  </td>
                  <td className="py-2.5 px-3 text-slate-300">{pData.trades}</td>
                  <td className="py-2.5 px-3 font-bold text-emerald-400">
                    {pData.win_rate}%
                  </td>
                  <td
                    className={`py-2.5 px-3 font-bold ${
                      pData.profit >= 0 ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {pData.profit >= 0 ? "+" : ""}${pData.profit.toFixed(2)}
                  </td>
                  <td className="py-2.5 px-3 font-sans">
                    <span
                      className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                        pData.win_rate >= 50
                          ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                          : "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                      }`}
                    >
                      {pData.win_rate >= 50
                        ? "Edge Confirmed"
                        : "Under Observation"}
                    </span>
                  </td>
                </tr>
              ))}
              {Object.keys(pairs).length === 0 && (
                <tr>
                  <td
                    colSpan={5}
                    className="py-6 text-center text-slate-500 font-sans"
                  >
                    Pair metrics will aggregate as trades execute.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
