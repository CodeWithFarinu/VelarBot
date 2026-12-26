"use client";

import React, { useEffect, useRef } from "react";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler,
} from "chart.js";
import { Line } from "react-chartjs-2";
import { EquityPoint } from "../../lib/types";

ChartJS.register(
  CategoryScale,
  LinearScale,
  PointElement,
  LineElement,
  Title,
  Tooltip,
  Legend,
  Filler,
);

interface EquityChartProps {
  points?: EquityPoint[];
}

const GRID = "rgba(148,163,184,0.12)";
const TICK = "#94a3b8";

export default function EquityChart({ points = [] }: EquityChartProps) {
  const chartData = {
    labels: points.map((p) => p.t),
    datasets: [
      {
        label: "Balance",
        data: points.map((p) => p.balance),
        borderColor: "#3b82f6",
        backgroundColor: "rgba(59,130,246,.12)",
        fill: true,
        pointRadius: 0,
        borderWidth: 2,
        tension: 0.15,
        yAxisID: "y",
      },
      {
        label: "Drawdown %",
        data: points.map((p) => -p.drawdown_pct),
        borderColor: "#ef4444",
        backgroundColor: "rgba(239,68,68,.18)",
        fill: true,
        pointRadius: 0,
        borderWidth: 1.5,
        yAxisID: "y1",
      },
    ],
  };

  const options: any = {
    responsive: true,
    maintainAspectRatio: false,
    animation: false,
    interaction: {
      mode: "index" as const,
      intersect: false,
    },
    plugins: {
      legend: {
        labels: {
          color: TICK,
          boxWidth: 10,
          font: { size: 11 },
        },
      },
    },
    scales: {
      x: {
        ticks: { color: TICK, maxTicksLimit: 8, font: { size: 10 } },
        grid: { color: GRID },
      },
      y: {
        position: "left" as const,
        ticks: { color: TICK, maxTicksLimit: 8, font: { size: 10 } },
        grid: { color: GRID },
      },
      y1: {
        position: "right" as const,
        max: 0,
        ticks: { color: TICK, maxTicksLimit: 8, font: { size: 10 } },
        grid: { drawOnChartArea: false },
      },
    },
  };

  return (
    <div className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl">
      <h3 className="font-semibold text-sm text-slate-200 mb-3 flex items-center space-x-2">
        <i className="fa-solid fa-chart-line text-blue-500"></i>
        <span>Balance curve &amp; drawdown</span>
      </h3>
      <div style={{ height: "300px" }}>
        {points.length > 0 ? (
          <Line data={chartData} options={options} />
        ) : (
          <div className="h-full flex items-center justify-center text-slate-500 italic text-xs">
            No equity history recorded
          </div>
        )}
      </div>
    </div>
  );
}
