"use client";

import React, { useEffect, useMemo, useRef, useState } from "react";
import { get } from "../../lib/api";
import TimeMachineModal from "./TimeMachineModal";

export interface RadarPair {
  symbol: string;
  price: number;
  trend: string;
  trend_direction: number;
  signal_bias?: "BUY" | "SELL" | "WATCHING";
  adx: number;
  rsi: number;
  atr?: number;
  spread_points: number;
  session_optimal: boolean;
  session_status: string;
  market_open?: boolean;
  market_status_text?: string;
  readiness_pct?: number;
  setup_stage?: string;
  distance_to_trigger?: string;
  rank?: number;
}

interface RadarResponse {
  timestamp: string;
  global_sessions?: {
    is_forex_open?: boolean;
    forex_status_text?: string;
    tokyo?: boolean;
    london?: boolean;
    new_york?: boolean;
    overlap?: boolean;
  };
  pairs: RadarPair[];
}

interface MarketRadarProps {
  isRunning?: boolean;
}

export default function MarketRadar({ isRunning = false }: MarketRadarProps) {
  const [data, setData] = useState<RadarResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [filter, setFilter] = useState<
    "all" | "open" | "forex" | "metals_crypto"
  >("all");
  const [priceFlash, setPriceFlash] = useState<Record<string, "up" | "down">>(
    {},
  );
  const [countdown, setCountdown] = useState<number>(isRunning ? 5 : 12);
  const [selectedSymbolForTM, setSelectedSymbolForTM] =
    useState<RadarPair | null>(null);
  const prevPrices = useRef<Record<string, number>>({});

  const fetchRadar = async () => {
    try {
      setLoading(true);
      const res = await get<RadarResponse>("scanner/radar");
      if (res && res.pairs) {
        // Detect price flash changes
        const flashes: Record<string, "up" | "down"> = {};
        res.pairs.forEach((p) => {
          const old = prevPrices.current[p.symbol];
          if (old !== undefined && old !== p.price) {
            flashes[p.symbol] = p.price > old ? "up" : "down";
          }
          prevPrices.current[p.symbol] = p.price;
        });

        if (Object.keys(flashes).length > 0) {
          setPriceFlash(flashes);
          setTimeout(() => setPriceFlash({}), 1800);
        }

        setData(res);
        setCountdown(isRunning ? 5 : 12);
      }
    } catch (e) {
      console.error("Failed to load radar hierarchy", e);
    } finally {
      setLoading(false);
    }
  };

  // Polling loop
  useEffect(() => {
    fetchRadar();
    const intervalSec = isRunning ? 5000 : 12000;
    const interval = setInterval(fetchRadar, intervalSec);
    return () => clearInterval(interval);
  }, [isRunning]);

  // Visual countdown timer
  useEffect(() => {
    const timer = setInterval(() => {
      setCountdown((prev) => (prev > 1 ? prev - 1 : isRunning ? 5 : 12));
    }, 1000);
    return () => clearInterval(timer);
  }, [isRunning]);

  // Filter and dynamic hierarchy sorting
  const processedPairs = useMemo(() => {
    if (!data?.pairs) return [];

    let list = [...data.pairs];

    if (filter === "open") {
      list = list.filter((p) => p.market_open !== false);
    } else if (filter === "forex") {
      list = list.filter((p) =>
        ["EURUSD", "GBPUSD", "USDJPY", "GBPJPY", "EURJPY"].includes(p.symbol),
      );
    } else if (filter === "metals_crypto") {
      list = list.filter((p) =>
        ["XAUUSD", "BTCUSD", "ETHUSD", "US30", "USOIL"].includes(p.symbol),
      );
    }

    // Always sort by hierarchy: Market Open first, then Execution Readiness Score descending
    return list.sort((a, b) => {
      const openA = a.market_open !== false ? 1 : 0;
      const openB = b.market_open !== false ? 1 : 0;
      if (openA !== openB) return openB - openA;
      return (b.readiness_pct ?? 0) - (a.readiness_pct ?? 0);
    });
  }, [data?.pairs, filter]);

  // Top 3 Imminent Candidates (Spotlight)
  const topCandidates = useMemo(() => {
    if (!data?.pairs) return [];
    return [...data.pairs]
      .filter((p) => p.market_open !== false)
      .sort((a, b) => (b.readiness_pct ?? 0) - (a.readiness_pct ?? 0))
      .slice(0, 3);
  }, [data?.pairs]);

  return (
    <div className="bg-cardbg border border-bordercol rounded-xl p-5 shadow-sm space-y-5">
      {/* Header bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-bordercol pb-4">
        <div>
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-lg bg-blue-500/15 border border-blue-500/30 flex items-center justify-center text-blue-400">
              <i className="fa-solid fa-radar animate-pulse text-sm"></i>
            </div>
            <div>
              <h2 className="text-sm font-bold tracking-wide text-white uppercase flex items-center gap-2">
                <span>Real-Time Execution Hierarchy &amp; Market Radar</span>
                <span className="text-[10px] px-2 py-0.5 rounded-full font-bold bg-amber-500/15 text-amber-400 border border-amber-500/30">
                  DYNAMIC STACK
                </span>
              </h2>
              <p className="text-xs text-slate-400 mt-0.5">
                Markets dynamically stacked by algorithmic trigger proximity
                &amp; institutional readiness (Highest Tendency #1)
              </p>
            </div>
          </div>
        </div>

        {/* Live Status Controls */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-slate-900 border border-bordercol text-slate-300">
            <span
              className={`w-2 h-2 rounded-full ${
                isRunning ? "bg-emerald-400 animate-ping" : "bg-blue-400"
              }`}
            ></span>
            <span className="font-mono text-[11px] text-slate-300">
              {isRunning ? `Live Stream (${countdown}s)` : "Standard Polling"}
            </span>
          </div>

          {data?.timestamp && (
            <span className="text-[11px] text-slate-400 font-mono hidden sm:inline">
              {data.timestamp}
            </span>
          )}

          <button
            type="button"
            onClick={fetchRadar}
            disabled={loading}
            className="flex items-center gap-1.5 px-3 py-1 rounded-lg bg-slate-900 border border-bordercol text-xs text-slate-300 hover:text-white hover:bg-slate-800 transition"
            title="Force immediate radar rescan"
          >
            <i
              className={`fa-solid fa-rotate ${loading ? "animate-spin" : ""}`}
            ></i>
            <span className="hidden sm:inline">Rescan</span>
          </button>
        </div>
      </div>

      {/* Top 3 Imminent Execution Spotlight Cards (Podium) */}
      {topCandidates.length > 0 && (
        <div>
          <div className="flex items-center justify-between mb-2.5">
            <span className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
              <i className="fa-solid fa-crosshairs text-amber-400"></i>
              <span>Imminent Execution Targets (Top Hierarchy):</span>
            </span>
            <span className="text-[11px] text-slate-500">
              Ordered by proximity to EMA value zone &amp; trigger confluence
            </span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            {topCandidates.map((c, idx) => {
              const isFirst = idx === 0;
              const isSecond = idx === 1;
              const isBuy = c.signal_bias === "BUY";
              const isSell = c.signal_bias === "SELL";

              const badgeColor = isFirst
                ? "border-amber-500/50 bg-gradient-to-br from-amber-500/10 via-slate-900 to-slate-950"
                : isSecond
                  ? "border-slate-400/40 bg-gradient-to-br from-slate-400/10 via-slate-900 to-slate-950"
                  : "border-amber-700/40 bg-gradient-to-br from-amber-800/10 via-slate-900 to-slate-950";

              return (
                <div
                  key={c.symbol}
                  className={`border rounded-xl p-3.5 relative overflow-hidden transition-all duration-300 ${badgeColor} shadow-md`}
                >
                  <div className="flex items-center justify-between mb-2">
                    <div className="flex items-center gap-2">
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                          isFirst
                            ? "bg-amber-400 text-slate-950 font-black"
                            : isSecond
                              ? "bg-slate-300 text-slate-950 font-bold"
                              : "bg-amber-600 text-white font-bold"
                        }`}
                      >
                        RANK #{idx + 1}
                      </span>
                      <span className="text-sm font-bold text-white font-sans">
                        {c.symbol}
                      </span>
                    </div>

                    {/* Bias Badge */}
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded flex items-center gap-1 ${
                        isBuy
                          ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                          : isSell
                            ? "bg-rose-500/20 text-rose-300 border border-rose-500/30"
                            : "bg-slate-800 text-slate-400 border border-bordercol"
                      }`}
                    >
                      <i
                        className={`fa-solid ${
                          isBuy
                            ? "fa-arrow-up"
                            : isSell
                              ? "fa-arrow-down"
                              : "fa-minus"
                        }`}
                      ></i>
                      <span>{c.signal_bias || "WATCH"}</span>
                    </span>
                  </div>

                  {/* Readiness Progress Bar */}
                  <div className="space-y-1 mb-2.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-slate-400 text-[11px]">
                        Execution Readiness
                      </span>
                      <span className="font-mono font-bold text-amber-300">
                        {c.readiness_pct}%
                      </span>
                    </div>
                    <div className="w-full h-2 bg-slate-950 rounded-full overflow-hidden border border-slate-800">
                      <div
                        className="h-full bg-gradient-to-r from-blue-500 via-amber-400 to-emerald-400 rounded-full transition-all duration-500"
                        style={{
                          width: `${Math.min(100, Math.max(5, c.readiness_pct ?? 0))}%`,
                        }}
                      ></div>
                    </div>
                  </div>

                  {/* Stage & Distance */}
                  <div className="bg-slate-950/70 border border-bordercol/60 rounded-lg p-2 space-y-1 text-[11px]">
                    <div className="flex items-center justify-between">
                      <span className="text-slate-400">Setup Stage:</span>
                      <span
                        className="font-semibold text-emerald-400 truncate max-w-[170px]"
                        title={c.setup_stage}
                      >
                        {c.setup_stage}
                      </span>
                    </div>
                    <div className="flex items-center justify-between">
                      <span className="text-slate-400">Trigger Dist:</span>
                      <span className="font-mono text-slate-200">
                        {c.distance_to_trigger || "At Key Level"}
                      </span>
                    </div>
                    <div className="flex items-center justify-between pt-0.5 border-t border-slate-800/80">
                      <span className="text-slate-400">Market Price:</span>
                      <span className="font-mono font-bold text-white">
                        {c.price}
                      </span>
                    </div>

                    <button
                      type="button"
                      onClick={() => setSelectedSymbolForTM(c)}
                      className="w-full mt-2 py-1.5 px-2.5 rounded-lg bg-indigo-600/25 hover:bg-indigo-600/40 text-indigo-200 border border-indigo-500/40 text-[11px] font-sans font-bold transition flex items-center justify-center gap-1.5 shadow-sm"
                      title="Run Monte Carlo 10,000-path simulation before execution"
                    >
                      <i className="fa-solid fa-clock-rotate-left text-xs text-indigo-400"></i>
                      <span>Time Machine Replay</span>
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Filter Tabs & Hierarchy Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
        <div className="flex items-center gap-1.5 p-1 bg-slate-900 rounded-lg border border-bordercol text-xs">
          <button
            type="button"
            onClick={() => setFilter("all")}
            className={`px-3 py-1 rounded-md font-medium transition ${
              filter === "all"
                ? "bg-blue-600 text-white shadow-sm"
                : "text-slate-400 hover:text-white"
            }`}
          >
            All Markets ({data?.pairs?.length || 0})
          </button>
          <button
            type="button"
            onClick={() => setFilter("open")}
            className={`px-3 py-1 rounded-md font-medium transition flex items-center gap-1.5 ${
              filter === "open"
                ? "bg-emerald-600 text-white shadow-sm"
                : "text-slate-400 hover:text-white"
            }`}
          >
            <span className="w-1.5 h-1.5 rounded-full bg-emerald-400"></span>
            <span>Open Only</span>
          </button>
          <button
            type="button"
            onClick={() => setFilter("forex")}
            className={`px-3 py-1 rounded-md font-medium transition ${
              filter === "forex"
                ? "bg-blue-600 text-white shadow-sm"
                : "text-slate-400 hover:text-white"
            }`}
          >
            Forex Majors
          </button>
          <button
            type="button"
            onClick={() => setFilter("metals_crypto")}
            className={`px-3 py-1 rounded-md font-medium transition ${
              filter === "metals_crypto"
                ? "bg-blue-600 text-white shadow-sm"
                : "text-slate-400 hover:text-white"
            }`}
          >
            Metals, Indices &amp; Crypto
          </button>
        </div>

        <div className="flex items-center gap-2 text-xs text-slate-400">
          <span className="flex items-center gap-1">
            <i className="fa-solid fa-arrow-down-wide-short text-amber-400"></i>
            <span>Sorted by Execution Tendency (#1 Highest Probability)</span>
          </span>
        </div>
      </div>

      {/* Dynamic Hierarchy Stack Table */}
      <div className="overflow-x-auto rounded-lg border border-bordercol">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="border-b border-bordercol text-slate-400 font-semibold bg-slate-900/80">
              <th className="py-2.5 px-3">Rank &amp; Market</th>
              <th className="py-2.5 px-3">Market Status</th>
              <th className="py-2.5 px-3">Execution Readiness</th>
              <th className="py-2.5 px-3">Signal Bias</th>
              <th className="py-2.5 px-3">Live Price</th>
              <th className="py-2.5 px-3">Trend Structure</th>
              <th className="py-2.5 px-3">RSI (14)</th>
              <th className="py-2.5 px-3">ADX Strength</th>
              <th className="py-2.5 px-3">Trigger Proximity</th>
              <th className="py-2.5 px-3">Spread</th>
              <th className="py-2.5 px-3 text-center">Time Machine</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-bordercol/60 font-mono">
            {processedPairs.map((p, idx) => {
              const isOpen = p.market_open !== false;
              const isBull = p.trend_direction === 1;
              const isBear = p.trend_direction === -1;
              const readiness = p.readiness_pct ?? 0;
              const flash = priceFlash[p.symbol];

              // Color coding for readiness
              let readinessBadge =
                "bg-slate-800 text-slate-400 border-bordercol";
              let readinessBar = "bg-slate-600";
              if (isOpen) {
                if (readiness >= 80) {
                  readinessBadge =
                    "bg-emerald-500/20 text-emerald-300 border-emerald-500/40";
                  readinessBar = "bg-emerald-400";
                } else if (readiness >= 65) {
                  readinessBadge =
                    "bg-amber-500/20 text-amber-300 border-amber-500/40";
                  readinessBar = "bg-amber-400";
                } else if (readiness >= 45) {
                  readinessBadge =
                    "bg-blue-500/20 text-blue-300 border-blue-500/40";
                  readinessBar = "bg-blue-400";
                }
              }

              return (
                <tr
                  key={p.symbol}
                  className={`hover:bg-slate-800/50 transition-all duration-200 ${
                    !isOpen ? "opacity-60 bg-slate-950/40" : ""
                  }`}
                >
                  {/* Rank & Market Symbol */}
                  <td className="py-2.5 px-3 font-sans">
                    <div className="flex items-center gap-2">
                      <span
                        className={`text-[10px] w-6 h-6 rounded-md font-mono font-bold flex items-center justify-center ${
                          idx === 0 && isOpen
                            ? "bg-amber-400 text-slate-950"
                            : idx === 1 && isOpen
                              ? "bg-slate-300 text-slate-950"
                              : idx === 2 && isOpen
                                ? "bg-amber-600 text-white"
                                : "bg-slate-800 text-slate-400 border border-bordercol"
                        }`}
                      >
                        #{idx + 1}
                      </span>
                      <div>
                        <span className="font-bold text-slate-100">
                          {p.symbol}
                        </span>
                        <div className="text-[10px] text-slate-500 font-sans">
                          {p.symbol.includes("XAU")
                            ? "Gold Spot"
                            : p.symbol.includes("BTC") ||
                                p.symbol.includes("ETH")
                              ? "Crypto 24/7"
                              : p.symbol.includes("US30") ||
                                  p.symbol.includes("USOIL")
                                ? "Index / Commodity"
                                : "Forex Major"}
                        </div>
                      </div>
                    </div>
                  </td>

                  {/* Market Open / Closed Status */}
                  <td className="py-2.5 px-3 font-sans">
                    <span
                      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-semibold ${
                        isOpen
                          ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                          : "bg-rose-500/15 text-rose-300 border border-rose-500/30"
                      }`}
                      title={
                        p.market_status_text ||
                        (isOpen ? "Market Live" : "Market Closed")
                      }
                    >
                      <span
                        className={`w-1.5 h-1.5 rounded-full ${
                          isOpen
                            ? "bg-emerald-400 animate-pulse"
                            : "bg-rose-400"
                        }`}
                      ></span>
                      <span>{isOpen ? "OPEN" : "CLOSED"}</span>
                    </span>
                    <div
                      className="text-[10px] text-slate-500 mt-0.5 max-w-[130px] truncate"
                      title={p.market_status_text}
                    >
                      {p.market_status_text ||
                        (isOpen ? "Active Session" : "Weekend")}
                    </div>
                  </td>

                  {/* Execution Readiness Score & Stage */}
                  <td className="py-2.5 px-3">
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-2 py-0.5 rounded text-[11px] font-mono font-bold border ${readinessBadge}`}
                      >
                        {readiness}%
                      </span>
                      <div className="w-16 h-1.5 bg-slate-900 rounded-full overflow-hidden border border-slate-800 hidden sm:block">
                        <div
                          className={`h-full ${readinessBar} rounded-full transition-all duration-300`}
                          style={{
                            width: `${Math.min(100, Math.max(5, readiness))}%`,
                          }}
                        ></div>
                      </div>
                    </div>
                    <div
                      className="text-[10px] text-slate-400 font-sans mt-0.5 max-w-[160px] truncate"
                      title={p.setup_stage}
                    >
                      {p.setup_stage || "Analyzing..."}
                    </div>
                  </td>

                  {/* Signal Bias */}
                  <td className="py-2.5 px-3 font-sans">
                    <span
                      className={`inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-bold ${
                        p.signal_bias === "BUY"
                          ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/30"
                          : p.signal_bias === "SELL"
                            ? "bg-rose-500/20 text-rose-300 border border-rose-500/30"
                            : "bg-slate-800 text-slate-400 border border-bordercol"
                      }`}
                    >
                      <i
                        className={`fa-solid ${
                          p.signal_bias === "BUY"
                            ? "fa-arrow-up"
                            : p.signal_bias === "SELL"
                              ? "fa-arrow-down"
                              : "fa-minus"
                        }`}
                      ></i>
                      <span>{p.signal_bias || "WATCH"}</span>
                    </span>
                  </td>

                  {/* Live Price with Micro-Tick Flash */}
                  <td className="py-2.5 px-3 font-mono">
                    <span
                      className={`px-1 py-0.5 rounded transition-colors duration-500 font-bold ${
                        flash === "up"
                          ? "bg-emerald-500/30 text-emerald-300"
                          : flash === "down"
                            ? "bg-rose-500/30 text-rose-300"
                            : "text-white"
                      }`}
                    >
                      {p.price}
                    </span>
                  </td>

                  {/* Trend Structure */}
                  <td className="py-2.5 px-3 font-sans">
                    <span
                      className={`inline-flex items-center gap-1.5 px-2 py-0.5 rounded text-[11px] font-semibold ${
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

                  {/* RSI (14) */}
                  <td className="py-2.5 px-3 font-mono">
                    <span
                      className={`font-semibold ${
                        p.rsi >= 40 && p.rsi <= 60
                          ? "text-emerald-400 font-bold"
                          : p.rsi > 70
                            ? "text-rose-400"
                            : p.rsi < 30
                              ? "text-amber-400"
                              : "text-slate-300"
                      }`}
                      title={
                        p.rsi >= 40 && p.rsi <= 60
                          ? "Prime Pullback Retest Zone (40-60)"
                          : p.rsi > 70
                            ? "Overbought"
                            : "Oversold"
                      }
                    >
                      {p.rsi}
                    </span>
                  </td>

                  {/* ADX Strength */}
                  <td className="py-2.5 px-3 font-mono">
                    <span
                      className={
                        p.adx >= 25
                          ? "text-emerald-400 font-bold"
                          : p.adx >= 20
                            ? "text-amber-300"
                            : "text-slate-500"
                      }
                    >
                      {p.adx}
                    </span>
                    <span className="text-[10px] text-slate-500 ml-1 font-sans">
                      {p.adx >= 25 ? "Trend" : p.adx >= 20 ? "Mild" : "Chop"}
                    </span>
                  </td>

                  {/* Trigger Proximity */}
                  <td className="py-2.5 px-3 font-sans text-slate-300">
                    <span
                      className={`text-[11px] ${
                        p.distance_to_trigger?.includes("At Value")
                          ? "text-emerald-300 font-semibold"
                          : "text-slate-300"
                      }`}
                    >
                      {p.distance_to_trigger || "Testing Structure"}
                    </span>
                  </td>

                  {/* Spread */}
                  <td className="py-2.5 px-3 font-mono text-slate-300">
                    <span>{p.spread_points}</span>
                    <span className="text-[10px] text-slate-500 ml-1 font-sans">
                      pts
                    </span>
                  </td>

                  {/* Time Machine Trigger Button */}
                  <td className="py-2.5 px-3 text-center">
                    <button
                      type="button"
                      onClick={() => setSelectedSymbolForTM(p)}
                      className="p-1 px-2.5 rounded bg-indigo-600/20 hover:bg-indigo-600/35 text-indigo-300 border border-indigo-500/30 text-[11px] font-sans font-semibold transition inline-flex items-center gap-1.5 shadow-sm"
                      title={`Run 5,000-10,000 Monte Carlo path simulations for ${p.symbol}`}
                    >
                      <i className="fa-solid fa-clock-rotate-left text-xs text-indigo-400"></i>
                      <span>Simulate</span>
                    </button>
                  </td>
                </tr>
              );
            })}

            {processedPairs.length === 0 && (
              <tr>
                <td
                  colSpan={11}
                  className="py-8 text-center text-slate-500 font-sans"
                >
                  {loading
                    ? "Scanning market hierarchy..."
                    : "No markets match the selected filter."}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Time Machine Monte Carlo & News Modal */}
      {selectedSymbolForTM && (
        <TimeMachineModal
          symbol={selectedSymbolForTM.symbol}
          initialPrice={selectedSymbolForTM.price}
          initialDirection={
            selectedSymbolForTM.signal_bias === "SELL" ? "SELL" : "BUY"
          }
          onClose={() => setSelectedSymbolForTM(null)}
        />
      )}
    </div>
  );
}
