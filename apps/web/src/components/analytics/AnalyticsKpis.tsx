"use client";

import React from "react";
import { AnalyticsSummary, AccountInfo } from "../../lib/types";
import {
  num,
  signed,
  pnlClass,
  duration,
  money,
  pct,
} from "../../lib/formatters";

interface AnalyticsKpisProps {
  summary?: AnalyticsSummary;
  account?: AccountInfo;
}

export default function AnalyticsKpis({
  summary,
  account = { balance: 0, equity: 0 },
}: AnalyticsKpisProps) {
  if (!summary) return null;

  const s = summary;
  const cur = account.currency ? ` ${account.currency}` : "";

  const profitFactor = s.profit_factor_infinite
    ? "∞"
    : s.profit_factor === null
      ? "–"
      : num(s.profit_factor, 2);

  const groups: [
    string,
    { label: string; value: React.ReactNode; cls?: string; hint?: string }[],
  ][] = [
    [
      "Performance",
      [
        {
          label: "Net profit",
          value: `${signed(s.net_profit)}${cur}`,
          cls: pnlClass(s.net_profit),
        },
        {
          label: "Return",
          value: s.return_pct === null ? "–" : `${signed(s.return_pct, 1)}%`,
          cls: pnlClass(s.return_pct),
        },
        {
          label: "Trades",
          value: (
            <span>
              {s.trades}{" "}
              <span className="text-slate-500 text-[10px]">
                {s.wins}W / {s.losses}L / {s.breakeven}BE
              </span>
            </span>
          ),
        },
        { label: "Win rate", value: pct(s.win_rate) },
        { label: "Profit factor", value: profitFactor },
        {
          label: "Expectancy / trade",
          value: signed(s.expectancy),
          cls: pnlClass(s.expectancy),
        },
        {
          label: "Payoff ratio",
          value: s.payoff_ratio === null ? "–" : num(s.payoff_ratio, 2),
        },
        {
          label: "Avg R-multiple",
          value: s.avg_r === null ? "–" : `${signed(s.avg_r, 2)}R`,
          cls: pnlClass(s.avg_r),
          hint: s.r_trades
            ? `${s.r_trades} trades with SL`
            : "needs original SL",
        },
      ],
    ],
    [
      "Risk",
      [
        {
          label: "Max drawdown",
          value: (
            <span>
              {money(s.max_drawdown)}{" "}
              <span className="text-slate-500 text-[10px]">
                {num(s.max_drawdown_pct, 1)}%
              </span>
            </span>
          ),
          cls: "text-rose-400",
        },
        {
          label: "Recovery factor",
          value: s.recovery_factor === null ? "–" : num(s.recovery_factor, 2),
        },
        {
          label: "Sharpe (daily)",
          value: s.sharpe_ratio === null ? "–" : num(s.sharpe_ratio, 2),
        },
        {
          label: "Sortino (daily)",
          value: s.sortino_ratio === null ? "–" : num(s.sortino_ratio, 2),
        },
        {
          label: "Largest loss",
          value: money(s.largest_loss),
          cls: "text-rose-400",
        },
        { label: "Avg loss", value: money(s.avg_loss), cls: "text-rose-400" },
        { label: "Max losing streak", value: s.max_consecutive_losses },
        {
          label: "Worst day",
          value: s.worst_day ? (
            <span>
              {money(s.worst_day.net)}{" "}
              <span className="text-slate-500 text-[10px]">
                {s.worst_day.date}
              </span>
            </span>
          ) : (
            "–"
          ),
          cls: "text-rose-400",
        },
      ],
    ],
    [
      "Activity & costs",
      [
        { label: "Avg win", value: money(s.avg_win), cls: "text-emerald-400" },
        {
          label: "Largest win",
          value: money(s.largest_win),
          cls: "text-emerald-400",
        },
        { label: "Max winning streak", value: s.max_consecutive_wins },
        {
          label: "Best day",
          value: s.best_day ? (
            <span>
              {money(s.best_day.net)}{" "}
              <span className="text-slate-500 text-[10px]">
                {s.best_day.date}
              </span>
            </span>
          ) : (
            "–"
          ),
          cls: "text-emerald-400",
        },
        { label: "Avg trade duration", value: duration(s.avg_duration_sec) },
        { label: "Volume (lots)", value: num(s.total_volume, 2) },
        {
          label: "Commission + fees",
          value: money((s.total_commission || 0) + (s.total_fees || 0)),
        },
        { label: "Swap", value: money(s.total_swap) },
        {
          label: "Trading days",
          value: (
            <span>
              {s.trading_days}{" "}
              <span className="text-slate-500 text-[10px]">
                {s.winning_days} green
              </span>
            </span>
          ),
        },
        {
          label: "Avg daily P/L",
          value: signed(s.avg_daily_pnl),
          cls: pnlClass(s.avg_daily_pnl),
        },
        { label: "Start balance", value: money(s.start_balance) },
        { label: "End balance", value: money(s.end_balance) },
      ],
    ],
  ];

  return (
    <section className="space-y-4">
      {groups.map(([title, cards]) => (
        <div key={title}>
          <h3 className="text-[11px] uppercase font-bold tracking-wider text-slate-500 mb-2">
            {title}
          </h3>
          <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 xl:grid-cols-8 gap-3">
            {cards.map((card, i) => (
              <div
                key={i}
                className="bg-cardbg border border-bordercol rounded-2xl p-3.5 shadow-xl hover:border-blue-500/30 transition-all"
                title={card.hint}
              >
                <div className="text-[11px] text-slate-400 font-medium mb-1">
                  {card.label}
                </div>
                <div
                  className={`text-base font-bold tracking-tight font-mono ${
                    card.cls || "text-white"
                  }`}
                >
                  {card.value}
                </div>
              </div>
            ))}
          </div>
        </div>
      ))}
    </section>
  );
}
