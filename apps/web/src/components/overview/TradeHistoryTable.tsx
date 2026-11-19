"use client";

import React from "react";
import Link from "next/link";
import { TradeHistoryItem } from "../../lib/types";

interface TradeHistoryTableProps {
  history?: TradeHistoryItem[];
}

export default function TradeHistoryTable({ history = [] }: TradeHistoryTableProps) {
  const th = "py-2.5 px-3 font-medium";

  return (
    <div className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl flex flex-col">
      <div className="flex items-center justify-between pb-3 border-b border-bordercol mb-3">
        <h3 className="font-semibold text-sm text-slate-200 flex items-center space-x-2">
          <i className="fa-solid fa-clock-rotate-left text-blue-500"></i>
          <span>Trade History (Closed, from MT5)</span>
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
              <th className={th}>Comment</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-bordercol/50">
            {history.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-6 text-center text-slate-500 italic">
                  No closed trades yet
                </td>
              </tr>
            ) : (
              history.map((t, idx) => {
                const pnl = +t.profit_total! || 0;
                return (
                  <tr key={idx} className="hover:bg-slate-800/30 transition-colors">
                    <td className="py-2.5 px-3 font-mono text-slate-300">{t.close_time}</td>
                    <td className="py-2.5 px-3 font-semibold text-white">{t.symbol}</td>
                    <td className="py-2.5 px-3">{t.direction}</td>
                    <td className="py-2.5 px-3 font-mono">{t.volume}</td>
                    <td
                      className={`py-2.5 px-3 text-right font-mono ${
                        pnl >= 0 ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {pnl >= 0 ? "+" : ""}
                      {pnl.toFixed(2)}
                    </td>
                    <td className="py-2.5 px-3 text-slate-400">{t.comment || ""}</td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
