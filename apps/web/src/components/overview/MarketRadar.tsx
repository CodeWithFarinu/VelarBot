"use client";

import React, { useEffect, useState } from "react";
import { get } from "../../lib/api";

interface RadarPair {
  symbol: string;
  price: number;
  trend: string;
  trend_direction: number;
  adx: number;
  rsi: number;
  spread_points: number;
  session_optimal: boolean;
  session_status: string;
}

interface RadarResponse {
  timestamp: string;
  pairs: RadarPair[];
}

interface MarketRadarProps {
  isRunning?: boolean;
}

export default function MarketRadar({ isRunning = false }: MarketRadarProps) {
  const [data, setData] = useState<RadarResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);

  const fetchRadar = async () => {
    setLoading(true);
    try {
      const res = await get<RadarResponse>("scanner/radar");
      if (res) setData(res);
    } catch (e) {
      console.error("Failed to load radar data", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRadar();
    if (!isRunning) return;

    const interval = setInterval(fetchRadar, 20000);
    return () => clearInterval(interval);
  }, [isRunning]);

  return (
    <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-sm font-semibold tracking-wide text-white uppercase flex items-center gap-2">
            <i className="fa-solid fa-radar text-blue-400"></i>
            <span>Multi-Pair Market Radar &amp; Trend Scanner</span>
          </h2>
          <p className="text-xs text-slate-400 mt-0.5">
            Real-time multi-timeframe trend alignment, ADX trend strength &amp; session liquidity
          </p>
        </div>

        <div className="flex items-center space-x-2">
          <span
            className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
              isRunning
                ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                : "bg-slate-800 text-slate-400 border border-slate-700"
            }`}
          >
            {isRunning ? "Live Scan (20s)" : "Paused (Idle)"}
          </span>
          {data?.timestamp && (
            <span className="text-[11px] text-slate-400 font-mono hidden sm:inline">
              Updated: {data.timestamp}
            </span>
          )}
          <button
            type="button"
            onClick={fetchRadar}
            disabled={loading}
            className="p-1.5 px-2.5 rounded-lg bg-slate-900 border border-bordercol text-xs text-slate-300 hover:text-white hover:bg-slate-800 transition"
          >
            <i className={`fa-solid fa-rotate ${loading ? "animate-spin" : ""}`}></i>
          </button>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="border-b border-bordercol text-slate-400 font-semibold bg-slate-900/50">
              <th className="py-2.5 px-3">Symbol</th>
              <th className="py-2.5 px-3">Market Price</th>
              <th className="py-2.5 px-3">Trend Direction</th>
              <th className="py-2.5 px-3">ADX (Strength)</th>
              <th className="py-2.5 px-3">RSI (14)</th>
              <th className="py-2.5 px-3">Spread (Pips)</th>
              <th className="py-2.5 px-3">Session Liquidity</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-bordercol/60 font-mono">
            {data?.pairs?.map((p) => {
              const isBull = p.trend_direction === 1;
              const isBear = p.trend_direction === -1;

              return (
                <tr key={p.symbol} className="hover:bg-slate-800/40 transition">
                  <td className="py-2.5 px-3 font-bold font-sans text-slate-200">
                    {p.symbol}
                  </td>
                  <td className="py-2.5 px-3 text-white font-mono">
                    {p.price}
                  </td>
                  <td className="py-2.5 px-3">
                    <span
                      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-sans font-semibold ${
                        isBull
                          ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                          : isBear
                          ? "bg-rose-500/15 text-rose-400 border border-rose-500/30"
                          : "bg-slate-800 text-slate-400 border border-bordercol"
                      }`}
                    >
                      <i
                        className={`fa-solid ${
                          isBull
                            ? "fa-arrow-trend-up text-emerald-400"
                            : isBear
                            ? "fa-arrow-trend-down text-rose-400"
                            : "fa-minus text-slate-500"
                        }`}
                      ></i>
                      <span>{p.trend}</span>
                    </span>
                  </td>
                  <td className="py-2.5 px-3 font-mono">
                    <span
                      className={
                        p.adx >= 22
                          ? "text-emerald-400 font-bold"
                          : "text-slate-400"
                      }
                    >
                      {p.adx}
                    </span>
                    <span className="text-[10px] text-slate-500 ml-1 font-sans">
                      {p.adx >= 22 ? "Trend" : "Chop"}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 font-mono">
                    <span
                      className={
                        p.rsi >= 60
                          ? "text-emerald-400 font-semibold"
                          : p.rsi <= 40
                          ? "text-rose-400 font-semibold"
                          : "text-slate-300"
                      }
                    >
                      {p.rsi}
                    </span>
                  </td>
                  <td className="py-2.5 px-3 font-mono text-slate-300">
                    {p.spread_points}
                  </td>
                  <td className="py-2.5 px-3 font-sans">
                    <span
                      className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                        p.session_optimal
                          ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                          : "bg-slate-800 text-slate-400 border border-bordercol"
                      }`}
                      title={p.session_status}
                    >
                      {p.session_optimal ? "Prime Scalp Window" : "Off-Hours Liquidity"}
                    </span>
                  </td>
                </tr>
              );
            })}
            {(!data?.pairs || data.pairs.length === 0) && (
              <tr>
                <td colSpan={7} className="py-8 text-center text-slate-500 font-sans">
                  {loading ? "Scanning monitored pairs..." : "No pair scan data available."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
