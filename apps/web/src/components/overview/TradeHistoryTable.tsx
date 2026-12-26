"use client";

import React, { useState } from "react";
import Link from "next/link";
import { TradeHistoryItem } from "../../lib/types";
import TradeDetailModal from "./TradeDetailModal";

interface TradeHistoryTableProps {
  history?: TradeHistoryItem[];
}

export default function TradeHistoryTable({
  history = [],
}: TradeHistoryTableProps) {
  const [selectedTrade, setSelectedTrade] = useState<TradeHistoryItem | null>(
    null,
  );
  const th = "py-2.5 px-3 font-medium";

  return (
    <div className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl flex flex-col">
      <div className="flex items-center justify-between pb-3 border-b border-bordercol mb-3">
        <h3 className="font-semibold text-sm text-slate-200 flex items-center space-x-2">
          <i className="fa-solid fa-clock-rotate-left text-blue-500"></i>
          <span>Trade History (Closed, from MT5)</span>
          <span className="text-[10px] text-slate-400 font-normal ml-2 hidden sm:inline">
            (Click any trade for AI diagnosis &amp; confluence)
          </span>
        </h3>
        <div className="flex items-center space-x-2">
          <Link
            href="/analytics"
            className="text-xs text-blue-400 hover:text-blue-300 transition-colors"
          >
            Full analytics &rarr;
          </Link>
          <span className="text-xs bg-slate-800 text-slate-300 px-2.5 py-0.5 rounded-full border border-bordercol">
            {history.length}
          </span>
        </div>
      </div>

      <div className="overflow-x-auto max-h-[420px]">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="text-slate-400 border-b border-bordercol bg-slate-900/40 sticky top-0">
              <th className={th}>Close Time</th>
              <th className={th}>Symbol</th>
              <th className={th}>Dir</th>
              <th className={th}>Vol</th>
              <th className={`${th} text-right`}>P/L</th>
              <th className={th}>Analysis</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-bordercol/50">
            {history.length === 0 ? (
              <tr>
                <td
                  colSpan={6}
                  className="py-6 text-center text-slate-500 italic"
                >
                  No closed trades yet
                </td>
              </tr>
            ) : (
              history.map((t, idx) => {
                const pnl = +t.profit_total! || 0;
                return (
                  <tr
                    key={idx}
                    onClick={() => setSelectedTrade(t)}
                    className="hover:bg-slate-800/60 cursor-pointer transition-colors group"
                    title="Click to view full execution breakdown & AI post-mortem"
                  >
                    <td className="py-2.5 px-3 font-mono text-slate-300">
                      {t.close_time}
                    </td>
                    <td className="py-2.5 px-3 font-semibold text-white group-hover:text-blue-400 transition-colors">
                      {t.symbol}
                    </td>
                    <td className="py-2.5 px-3">
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] font-bold ${
                          t.direction === "BUY" || t.direction === "LONG"
                            ? "bg-emerald-500/10 text-emerald-400"
                            : "bg-rose-500/10 text-rose-400"
                        }`}
                      >
                        {t.direction}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 font-mono">{t.volume}</td>
                    <td
                      className={`py-2.5 px-3 text-right font-mono font-semibold ${
                        pnl >= 0 ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {pnl >= 0 ? "+" : ""}
                      {pnl.toFixed(2)}
                    </td>
                    <td className="py-2.5 px-3">
                      <span className="text-[10px] font-medium text-slate-400 group-hover:text-cyan-400 flex items-center space-x-1.5 transition-colors">
                        <i className="fa-solid fa-chart-line text-[10px]"></i>
                        <span>Inspect &rarr;</span>
                      </span>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {selectedTrade && (
        <TradeDetailModal
          trade={selectedTrade}
          onClose={() => setSelectedTrade(null)}
        />
      )}
    </div>
  );
}
