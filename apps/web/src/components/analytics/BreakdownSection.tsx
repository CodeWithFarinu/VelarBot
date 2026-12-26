"use client";

import React, { useState } from "react";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
} from "chart.js";
import { Bar } from "react-chartjs-2";
import { BreakdownRow } from "../../lib/types";
import { num, signed, pnlClass } from "../../lib/formatters";

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
);

const TABS: [string, string][] = [
  ["symbol", "Symbol"],
  ["strategy", "Strategy"],
  ["direction", "Direction"],
  ["exit_reason", "Exit reason"],
  ["source", "Source"],
  ["weekday", "Weekday"],
  ["hour", "Hour"],
  ["month", "Month"],
];

const GRID = "rgba(148,163,184,0.12)";
const TICK = "#94a3b8";

interface BreakdownSectionProps {
  breakdowns?: Record<string, BreakdownRow[]>;
}

export default function BreakdownSection({
  breakdowns = {},
}: BreakdownSectionProps) {
  const [currentTab, setCurrentTab] = useState<string>("symbol");
  const rows = breakdowns[currentTab] || [];

  const th = "py-2.5 px-3 font-medium";

  const formattedRows = rows.map((r) => ({
    ...r,
    displayKey:
      currentTab === "hour"
        ? String(r.key).padStart(2, "0") + ":00"
        : String(r.key),
  }));

  const chartData = {
    labels: formattedRows.map((r) => r.displayKey),
    datasets: [
      {
        label: "Net P/L",
        data: formattedRows.map((r) => r.net),
        backgroundColor: formattedRows.map((r) =>
          r.net >= 0 ? "rgba(16,185,129,.7)" : "rgba(239,68,68,.7)",
        ),
        borderRadius: 3,
      },
    ],
  };

  const chartOptions: any = {
    indexAxis: "y" as const,
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    plugins: {
      legend: { display: false },
    },
    scales: {
      x: {
        ticks: { color: TICK, maxTicksLimit: 6, font: { size: 10 } },
        grid: { color: GRID },
      },
      y: {
        ticks: { color: TICK, font: { size: 10 } },
        grid: { color: GRID },
      },
    },
  };

  const currentTabLabel =
    TABS.find((t) => t[0] === currentTab)?.[1] || "Symbol";

  return (
    <section className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <h3 className="font-semibold text-sm text-slate-200 flex items-center space-x-2">
          <i className="fa-solid fa-table-cells text-blue-500"></i>
          <span>Breakdown</span>
        </h3>
        <div className="flex flex-wrap gap-1.5">
          {TABS.map(([k, label]) => (
            <button
              key={k}
              type="button"
              onClick={() => setCurrentTab(k)}
              className={`chip ${k === currentTab ? "on" : ""}`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8 overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="text-slate-400 border-b border-bordercol bg-slate-900/40">
                <th className={th}>{currentTabLabel}</th>
                <th className={th}>Trades</th>
                <th className={th}>Win rate</th>
                <th className={`${th} text-right`}>Net</th>
                <th className={`${th} text-right`}>PF</th>
                <th className={`${th} text-right`}>Avg / trade</th>
                <th className={`${th} text-right`}>Avg R</th>
                <th className={`${th} text-right`}>Lots</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bordercol/50">
              {formattedRows.length === 0 ? (
                <tr>
                  <td
                    colSpan={8}
                    className="py-6 text-center text-slate-500 italic"
                  >
                    No trades match the filters
                  </td>
                </tr>
              ) : (
                formattedRows.map((r, i) => (
                  <tr
                    key={i}
                    className="hover:bg-slate-800/30 transition-colors"
                  >
                    <td className="py-2.5 px-3 font-semibold text-slate-200">
                      {r.displayKey}
                    </td>
                    <td className="py-2.5 px-3 font-mono">
                      {r.trades}{" "}
                      <span className="text-slate-500">
                        ({r.wins}W/{r.losses}L)
                      </span>
                    </td>
                    <td className="py-2.5 px-3 font-mono">
                      {num(r.win_rate, 1)}%
                    </td>
                    <td
                      className={`py-2.5 px-3 font-mono text-right ${pnlClass(r.net)}`}
                    >
                      {signed(r.net)}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-right">
                      {r.profit_factor === null ? "–" : num(r.profit_factor, 2)}
                    </td>
                    <td
                      className={`py-2.5 px-3 font-mono text-right ${pnlClass(
                        r.avg_net,
                      )}`}
                    >
                      {signed(r.avg_net)}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-right">
                      {r.avg_r === null ? "–" : signed(r.avg_r, 2)}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-right">
                      {num(r.volume, 2)}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        <div className="lg:col-span-4">
          <div style={{ height: "260px" }}>
            {formattedRows.length > 0 ? (
              <Bar data={chartData} options={chartOptions} />
            ) : (
              <div className="h-full flex items-center justify-center text-slate-500 italic text-xs">
                No breakdown data
              </div>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}
