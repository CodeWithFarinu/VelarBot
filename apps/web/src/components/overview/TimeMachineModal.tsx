"use client";

import React, { useEffect, useState } from "react";
import { get, post } from "../../lib/api";

interface TimeMachineResponse {
  symbol: string;
  direction: "BUY" | "SELL";
  entry: number;
  stop_loss: number;
  take_profit: number;
  replays: number;
  bars_simulated: number;
  p_target: number;
  p_stop: number;
  p_neither: number;
  p_green: number;
  expected_r: number;
  target_r: number;
  median_close: number;
  p5_close: number;
  p95_close: number;
  verdict: string;
  edge_detected: boolean;
  confidence_score: number;
  bands: number[][];
  sample_paths: number[][];
}

interface NewsHeadline {
  title: string;
  link: string;
  pub_date: string;
  categories: string[];
  sentiment: "BULLISH" | "BEARISH" | "NEUTRAL";
  sentiment_score: number;
  impact: "HIGH" | "MEDIUM" | "LOW";
  is_high_impact: boolean;
}

interface NewsResponse {
  timestamp: string;
  count: number;
  headlines: NewsHeadline[];
}

interface TimeMachineModalProps {
  symbol: string;
  initialDirection?: "BUY" | "SELL";
  initialPrice?: number;
  onClose: () => void;
}

export default function TimeMachineModal({
  symbol,
  initialDirection = "BUY",
  initialPrice,
  onClose,
}: TimeMachineModalProps) {
  const [direction, setDirection] = useState<"BUY" | "SELL">(initialDirection);
  const [entry, setEntry] = useState<number>(initialPrice || 0);
  const [stopLoss, setStopLoss] = useState<number>(0);
  const [takeProfit, setTakeProfit] = useState<number>(0);
  const [replays, setReplays] = useState<number>(5000);
  const [activeTab, setActiveTab] = useState<"simulation" | "news">(
    "simulation",
  );

  const [loading, setLoading] = useState<boolean>(true);
  const [data, setData] = useState<TimeMachineResponse | null>(null);
  const [news, setNews] = useState<NewsHeadline[]>([]);
  const [newsLoading, setNewsLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const runSimulation = async () => {
    setLoading(true);
    setError(null);
    try {
      const payload: Record<string, any> = {
        symbol,
        direction: direction === "BUY" ? 1 : -1,
        replays,
      };
      if (entry > 0) payload.entry = entry;
      if (stopLoss > 0) payload.stop_loss = stopLoss;
      if (takeProfit > 0) payload.take_profit = takeProfit;

      const res = await post<TimeMachineResponse>(
        "analytics/timemachine/simulate",
        payload,
      );
      if (res) {
        setData(res);
        if (!entry) setEntry(res.entry);
        if (!stopLoss) setStopLoss(res.stop_loss);
        if (!takeProfit) setTakeProfit(res.take_profit);
      }
    } catch (e: any) {
      setError(e?.message || "Failed to execute Time Machine simulation");
    } finally {
      setLoading(false);
    }
  };

  const fetchNews = async () => {
    setNewsLoading(true);
    try {
      const res = await get<NewsResponse>("analytics/news/sentinel");
      if (res && res.headlines) {
        setNews(res.headlines);
      }
    } catch (e) {
      console.error("Failed to load news headlines", e);
    } finally {
      setNewsLoading(false);
    }
  };

  useEffect(() => {
    runSimulation();
    fetchNews();
  }, [symbol]);

  const isBuy = direction === "BUY";
  const pTargetPct = data ? Math.round(data.p_target * 1000) / 10 : 0;
  const pStopPct = data ? Math.round(data.p_stop * 1000) / 10 : 0;
  const pGreenPct = data ? Math.round(data.p_green * 1000) / 10 : 0;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-fadeIn">
      <div className="bg-cardbg border border-bordercol rounded-2xl w-full max-w-4xl max-h-[90vh] overflow-y-auto shadow-2xl flex flex-col">
        {/* Header */}
        <div className="p-5 border-b border-bordercol flex items-center justify-between sticky top-0 bg-cardbg/95 backdrop-blur z-10">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-500/20 to-purple-600/30 border border-indigo-500/40 flex items-center justify-center text-indigo-400 shadow-inner">
              <i className="fa-solid fa-clock-rotate-left text-lg"></i>
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-base font-bold text-white tracking-wide">
                  TIME MACHINE™ MONTE CARLO SIMULATOR
                </h3>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 font-bold">
                  {symbol}
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-0.5">
                Empirical 10,000-path session replay &amp; macro risk screening
                before placing trades
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={onClose}
              className="w-8 h-8 rounded-lg bg-slate-900 border border-bordercol text-slate-400 hover:text-white hover:bg-slate-800 transition flex items-center justify-center"
            >
              <i className="fa-solid fa-xmark"></i>
            </button>
          </div>
        </div>

        {/* Tab Selection */}
        <div className="flex items-center gap-2 px-5 pt-3 border-b border-bordercol text-xs bg-slate-900/50">
          <button
            type="button"
            onClick={() => setActiveTab("simulation")}
            className={`pb-2.5 px-3 font-semibold border-b-2 transition flex items-center gap-2 ${
              activeTab === "simulation"
                ? "border-indigo-500 text-indigo-300"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <i className="fa-solid fa-dice text-xs"></i>
            <span>Monte Carlo Outcome Engine</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("news")}
            className={`pb-2.5 px-3 font-semibold border-b-2 transition flex items-center gap-2 ${
              activeTab === "news"
                ? "border-indigo-500 text-indigo-300"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <i className="fa-solid fa-newspaper text-xs"></i>
            <span>Macro News Sentinel</span>
            {news.length > 0 && (
              <span className="text-[10px] px-1.5 py-0.2 rounded-full bg-blue-500/20 text-blue-300">
                {news.length}
              </span>
            )}
          </button>
        </div>

        {/* Body */}
        <div className="p-5 space-y-5 flex-1">
          {activeTab === "simulation" ? (
            <>
              {/* Controls bar */}
              <div className="grid grid-cols-2 sm:grid-cols-5 gap-3 p-3.5 rounded-xl bg-slate-900/70 border border-bordercol text-xs font-sans">
                {/* Direction Toggle */}
                <div>
                  <label className="text-[11px] text-slate-400 block mb-1">
                    Direction
                  </label>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      onClick={() => setDirection("BUY")}
                      className={`flex-1 py-1 rounded font-bold transition text-xs ${
                        isBuy
                          ? "bg-emerald-600 text-white shadow-sm"
                          : "bg-slate-800 text-slate-400 hover:bg-slate-700"
                      }`}
                    >
                      BUY
                    </button>
                    <button
                      type="button"
                      onClick={() => setDirection("SELL")}
                      className={`flex-1 py-1 rounded font-bold transition text-xs ${
                        !isBuy
                          ? "bg-rose-600 text-white shadow-sm"
                          : "bg-slate-800 text-slate-400 hover:bg-slate-700"
                      }`}
                    >
                      SELL
                    </button>
                  </div>
                </div>

                {/* Entry */}
                <div>
                  <label className="text-[11px] text-slate-400 block mb-1">
                    Entry Price
                  </label>
                  <input
                    type="number"
                    step="any"
                    value={entry || ""}
                    onChange={(e) => setEntry(parseFloat(e.target.value) || 0)}
                    placeholder="Auto Market"
                    className="w-full bg-slate-950 border border-bordercol rounded px-2.5 py-1 text-white font-mono text-xs focus:outline-none focus:border-indigo-500"
                  />
                </div>

                {/* Stop Loss */}
                <div>
                  <label className="text-[11px] text-slate-400 block mb-1">
                    Stop Loss
                  </label>
                  <input
                    type="number"
                    step="any"
                    value={stopLoss || ""}
                    onChange={(e) =>
                      setStopLoss(parseFloat(e.target.value) || 0)
                    }
                    placeholder="Auto 1.0 ATR"
                    className="w-full bg-slate-950 border border-bordercol rounded px-2.5 py-1 text-white font-mono text-xs focus:outline-none focus:border-indigo-500"
                  />
                </div>

                {/* Take Profit */}
                <div>
                  <label className="text-[11px] text-slate-400 block mb-1">
                    Take Profit
                  </label>
                  <input
                    type="number"
                    step="any"
                    value={takeProfit || ""}
                    onChange={(e) =>
                      setTakeProfit(parseFloat(e.target.value) || 0)
                    }
                    placeholder="Auto 1.35 ATR"
                    className="w-full bg-slate-950 border border-bordercol rounded px-2.5 py-1 text-white font-mono text-xs focus:outline-none focus:border-indigo-500"
                  />
                </div>

                {/* Run Button */}
                <div className="flex items-end">
                  <button
                    type="button"
                    onClick={runSimulation}
                    disabled={loading}
                    className="w-full py-1.5 px-3 rounded bg-indigo-600 hover:bg-indigo-500 text-white font-bold transition flex items-center justify-center gap-1.5 shadow-md shadow-indigo-600/30"
                  >
                    <i
                      className={`fa-solid fa-play text-xs ${loading ? "animate-spin" : ""}`}
                    ></i>
                    <span>{loading ? "Replaying..." : "Simulate"}</span>
                  </button>
                </div>
              </div>

              {/* Statistical Verdict Banner */}
              {data && (
                <div
                  className={`p-4 rounded-xl border flex flex-col sm:flex-row sm:items-center justify-between gap-3 ${
                    data.edge_detected
                      ? "bg-emerald-950/20 border-emerald-500/40 text-emerald-300"
                      : data.verdict === "LEANS TOWARD STOP"
                        ? "bg-rose-950/20 border-rose-500/40 text-rose-300"
                        : "bg-amber-950/20 border-amber-500/40 text-amber-300"
                  }`}
                >
                  <div className="flex items-center gap-3">
                    <div
                      className={`w-10 h-10 rounded-full flex items-center justify-center text-lg ${
                        data.edge_detected
                          ? "bg-emerald-500/20 text-emerald-400"
                          : data.verdict === "LEANS TOWARD STOP"
                            ? "bg-rose-500/20 text-rose-400"
                            : "bg-amber-500/20 text-amber-400"
                      }`}
                    >
                      <i
                        className={`fa-solid ${
                          data.edge_detected
                            ? "fa-shield-halved"
                            : data.verdict === "LEANS TOWARD STOP"
                              ? "fa-triangle-exclamation"
                              : "fa-scale-balanced"
                        }`}
                      ></i>
                    </div>
                    <div>
                      <div className="text-xs font-bold uppercase tracking-wider">
                        STATISTICAL VERDICT: {data.verdict}
                      </div>
                      <div className="text-[11px] text-slate-300 mt-0.5">
                        {data.edge_detected
                          ? `Mathematical edge confirmed across ${data.replays.toLocaleString()} empirical replays (Expected Value: +${data.expected_r}R)`
                          : `High loss probability or coin-flip expectancy detected (Expected Value: ${data.expected_r > 0 ? "+" : ""}${data.expected_r}R)`}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 self-end sm:self-auto">
                    <span
                      className={`text-xs font-bold px-3 py-1 rounded-full font-mono ${
                        data.edge_detected
                          ? "bg-emerald-500/30 text-emerald-200 border border-emerald-400"
                          : "bg-slate-800 text-slate-400 border border-slate-700"
                      }`}
                    >
                      {data.edge_detected
                        ? "TRADE APPROVED"
                        : "TRADE FILTERED OUT"}
                    </span>
                  </div>
                </div>
              )}

              {/* Outcome Probability Cards */}
              {data && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  {/* P(Target) */}
                  <div className="bg-slate-900/60 border border-bordercol rounded-xl p-3.5 space-y-1">
                    <span className="text-[11px] text-slate-400 font-sans">
                      Target First Hit
                    </span>
                    <div className="text-xl font-bold font-mono text-emerald-400">
                      {pTargetPct}%
                    </div>
                    <div className="text-[10px] text-slate-500">
                      Take-profit at {data.take_profit} ({data.target_r}R)
                    </div>
                  </div>

                  {/* P(Stop) */}
                  <div className="bg-slate-900/60 border border-bordercol rounded-xl p-3.5 space-y-1">
                    <span className="text-[11px] text-slate-400 font-sans">
                      Stop First Hit
                    </span>
                    <div className="text-xl font-bold font-mono text-rose-400">
                      {pStopPct}%
                    </div>
                    <div className="text-[10px] text-slate-500">
                      Conservative stop at {data.stop_loss}
                    </div>
                  </div>

                  {/* Expected Value */}
                  <div className="bg-slate-900/60 border border-bordercol rounded-xl p-3.5 space-y-1">
                    <span className="text-[11px] text-slate-400 font-sans">
                      Expected Return
                    </span>
                    <div
                      className={`text-xl font-bold font-mono ${
                        data.expected_r > 0
                          ? "text-emerald-400"
                          : "text-rose-400"
                      }`}
                    >
                      {data.expected_r > 0
                        ? `+${data.expected_r}`
                        : data.expected_r}
                      R
                    </div>
                    <div className="text-[10px] text-slate-500">
                      Average R-multiple outcome
                    </div>
                  </div>

                  {/* Green Session Odds */}
                  <div className="bg-slate-900/60 border border-bordercol rounded-xl p-3.5 space-y-1">
                    <span className="text-[11px] text-slate-400 font-sans">
                      Overall Green Odds
                    </span>
                    <div className="text-xl font-bold font-mono text-indigo-400">
                      {pGreenPct}%
                    </div>
                    <div className="text-[10px] text-slate-500">
                      Finish session in profit
                    </div>
                  </div>
                </div>
              )}

              {/* Quantile Fan Bands Breakdown */}
              {data && data.bands && data.bands.length > 0 && (
                <div className="bg-slate-900/50 border border-bordercol rounded-xl p-4 space-y-3">
                  <div className="flex items-center justify-between text-xs">
                    <span className="font-semibold text-white flex items-center gap-1.5">
                      <i className="fa-solid fa-chart-line text-indigo-400"></i>
                      <span>
                        Projected Price Evolution (Fan Bands across 36 Bars):
                      </span>
                    </span>
                    <span className="text-[11px] text-slate-400 font-mono">
                      Median Close: {data.median_close} | Range: [
                      {data.p5_close} - {data.p95_close}]
                    </span>
                  </div>

                  {/* Summary Bar Table */}
                  <div className="grid grid-cols-5 gap-2 text-center text-xs font-mono">
                    <div className="p-2 bg-slate-950/80 rounded border border-bordercol">
                      <div className="text-[10px] text-rose-400">
                        5th Percentile
                      </div>
                      <div className="font-bold text-slate-200 mt-0.5">
                        {data.p5_close}
                      </div>
                    </div>
                    <div className="p-2 bg-slate-950/80 rounded border border-bordercol">
                      <div className="text-[10px] text-amber-400">
                        25th Percentile
                      </div>
                      <div className="font-bold text-slate-200 mt-0.5">
                        {data.bands[data.bands.length - 1][1]}
                      </div>
                    </div>
                    <div className="p-2 bg-indigo-950/40 rounded border border-indigo-500/40">
                      <div className="text-[10px] text-indigo-300 font-bold">
                        Median (50th)
                      </div>
                      <div className="font-bold text-white mt-0.5">
                        {data.median_close}
                      </div>
                    </div>
                    <div className="p-2 bg-slate-950/80 rounded border border-bordercol">
                      <div className="text-[10px] text-emerald-400">
                        75th Percentile
                      </div>
                      <div className="font-bold text-slate-200 mt-0.5">
                        {data.bands[data.bands.length - 1][3]}
                      </div>
                    </div>
                    <div className="p-2 bg-slate-950/80 rounded border border-bordercol">
                      <div className="text-[10px] text-emerald-300">
                        95th Percentile
                      </div>
                      <div className="font-bold text-slate-200 mt-0.5">
                        {data.p95_close}
                      </div>
                    </div>
                  </div>
                </div>
              )}
            </>
          ) : (
            /* Macro News Sentinel Tab */
            <div className="space-y-3">
              <div className="flex items-center justify-between text-xs text-slate-400 pb-2 border-b border-bordercol">
                <span>
                  Breaking headlines &amp; volatility catalysts tagged for{" "}
                  {symbol}
                </span>
                <button
                  type="button"
                  onClick={fetchNews}
                  disabled={newsLoading}
                  className="hover:text-white flex items-center gap-1"
                >
                  <i
                    className={`fa-solid fa-rotate ${newsLoading ? "animate-spin" : ""}`}
                  ></i>
                  <span>Refresh Feed</span>
                </button>
              </div>

              <div className="space-y-2.5 max-h-[380px] overflow-y-auto pr-1">
                {news.map((item, idx) => {
                  const isBull = item.sentiment === "BULLISH";
                  const isBear = item.sentiment === "BEARISH";

                  return (
                    <div
                      key={idx}
                      className="p-3 bg-slate-900/60 border border-bordercol rounded-xl hover:bg-slate-800/40 transition space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          {item.categories.map((c) => (
                            <span
                              key={c}
                              className="text-[10px] font-mono px-2 py-0.2 rounded bg-slate-800 text-slate-300 border border-bordercol uppercase"
                            >
                              {c}
                            </span>
                          ))}
                          {item.is_high_impact && (
                            <span className="text-[10px] font-bold px-2 py-0.2 rounded bg-rose-500/20 text-rose-300 border border-rose-500/30 flex items-center gap-1">
                              <i className="fa-solid fa-bolt"></i>
                              <span>HIGH IMPACT</span>
                            </span>
                          )}
                        </div>
                        <span
                          className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                            isBull
                              ? "bg-emerald-500/15 text-emerald-300"
                              : isBear
                                ? "bg-rose-500/15 text-rose-300"
                                : "bg-slate-800 text-slate-400"
                          }`}
                        >
                          {item.sentiment}
                        </span>
                      </div>

                      <a
                        href={item.link}
                        target="_blank"
                        rel="noreferrer"
                        className="text-xs font-semibold text-slate-100 hover:text-indigo-400 transition block"
                      >
                        {item.title}
                      </a>

                      <div className="text-[10px] text-slate-500 font-mono">
                        {item.pub_date}
                      </div>
                    </div>
                  );
                })}

                {news.length === 0 && !newsLoading && (
                  <div className="p-8 text-center text-xs text-slate-500">
                    No breaking volatility catalysts detected for {symbol}.
                    Macro sentiment is stable.
                  </div>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
