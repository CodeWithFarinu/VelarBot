"use client";

import React from "react";
import { BotState } from "../../lib/types";
import { dur, pnlClass } from "../../lib/formatters";

interface KpiCardsProps {
  state: BotState | null;
}

export default function KpiCards({ state }: KpiCardsProps) {
  const acc = state?.account || { balance: 0, equity: 0 };
  const pnl = state?.pnl || { trades: 0, win_rate: 0, net: 0, today: 0 };
  const positions = state?.positions || [];
  const floating = positions.reduce((sum, p) => sum + (+p.profit! || 0), 0);

  const balanceVal = (acc.balance ?? 0).toFixed(2);
  const equityVal = (acc.equity ?? 0).toFixed(2);
  const equityCls =
    (acc.equity ?? 0) >= (acc.balance ?? 0)
      ? "text-emerald-400"
      : "text-rose-400";

  const rows: [string, string | number, string][] = [
    ["Balance", balanceVal, "text-white"],
    ["Equity", equityVal, equityCls],
    ["Open Positions", positions.length, "text-white"],
    [
      "Floating P/L",
      `${floating >= 0 ? "+" : ""}${floating.toFixed(2)}`,
      pnlClass(floating),
    ],
    ["Closed Trades", pnl.trades, "text-white"],
    ["Win Rate", `${pnl.win_rate}%`, "text-white"],
    [
      "Net Profit",
      `${pnl.net >= 0 ? "+" : ""}${pnl.net.toFixed(2)}`,
      pnlClass(pnl.net),
    ],
    [
      "Today's P/L",
      `${pnl.today >= 0 ? "+" : ""}${pnl.today.toFixed(2)}`,
      pnlClass(pnl.today),
    ],
    ["Uptime", state?.running ? dur(state.uptime) : "-", "text-white"],
  ];

  return (
    <section className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-9 gap-3">
      {rows.map(([label, val, cls]) => (
        <div
          key={label}
          className="bg-cardbg border border-bordercol rounded-2xl p-4 shadow-xl flex flex-col justify-between hover:border-blue-500/30 transition-all"
        >
          <span className="text-xs text-slate-400 font-medium mb-1">
            {label}
          </span>
          <span className={`text-lg font-bold tracking-tight font-mono ${cls}`}>
            {val}
          </span>
        </div>
      ))}
    </section>
  );
}
