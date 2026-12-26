"use client";

import React from "react";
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
import { DailyPoint } from "../../lib/types";

ChartJS.register(
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
);

interface DailyPnlChartProps {
  days?: DailyPoint[];
}

const GRID = "rgba(148,163,184,0.12)";
const TICK = "#94a3b8";

export default function DailyPnlChart({ days = [] }: DailyPnlChartProps) {
  const chartData = {
    labels: days.map((d) => d.date),
    datasets: [
      {
        label: "Daily P/L",
        data: days.map((d) => d.net),
        backgroundColor: days.map((d) =>
          d.net >= 0 ? "rgba(16,185,129,.7)" : "rgba(239,68,68,.7)",
        ),
        borderRadius: 3,
      },
    ],
  };

  const options: any = {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    plugins: {
      legend: { display: false },
      tooltip: {
        callbacks: {
          label: (ctx: any) => {
            const v = ctx.parsed.y;
            return `P/L: ${v >= 0 ? "+" : ""}${Number(v).toFixed(2)}`;
          },
        },
      },
    },
    scales: {
      x: {
        ticks: { color: TICK, maxTicksLimit: 8, font: { size: 10 } },
        grid: { color: GRID },
      },
      y: {
        ticks: { color: TICK, maxTicksLimit: 8, font: { size: 10 } },
        grid: { color: GRID },
      },
    },
  };

  return (
    <div className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl">
      <h3 className="font-semibold text-sm text-slate-200 mb-3 flex items-center space-x-2">
        <i className="fa-solid fa-calendar-day text-blue-500"></i>
        <span>Daily P/L</span>
      </h3>
      <div style={{ height: "300px" }}>
        {days.length > 0 ? (
          <Bar data={chartData} options={options} />
        ) : (
          <div className="h-full flex items-center justify-center text-slate-500 italic text-xs">
            No daily metrics available
          </div>
        )}
      </div>
    </div>
  );
}
