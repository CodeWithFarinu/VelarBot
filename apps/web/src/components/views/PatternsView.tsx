"use client";

import React, { useState, useEffect } from "react";
import { get } from "../../lib/api";
import {
  Candle,
  PatternOccurrence,
  BacktestResponse,
  LivePatternData,
} from "../../lib/types";
import PatternControls from "../patterns/PatternControls";
import PatternOccurrencesTable from "../patterns/PatternOccurrencesTable";
import PatternChart from "../patterns/PatternChart";
import { useNavigation } from "../../context/NavigationContext";

export default function PatternsView() {
  const { setActiveTab } = useNavigation();
  const [symbol, setSymbol] = useState<string>("");
  const [timeframe, setTimeframe] = useState<string>("M15");
  const [pattern, setPattern] = useState<string>("ALL");
  const [fromDate, setFromDate] = useState<string>("");
  const [toDate, setToDate] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const [candles, setCandles] = useState<Candle[]>([]);
  const [occurrences, setOccurrences] = useState<PatternOccurrence[]>([]);
  const [selectedOccurrence, setSelectedOccurrence] =
    useState<PatternOccurrence | null>(null);
  const [summary, setSummary] = useState<string>("");

  useEffect(() => {
    const to = new Date();
    const from = new Date(to.getTime() - 30 * 86400000);
    const fmt = (d: Date) => d.toISOString().slice(0, 10);
    setToDate(fmt(to));
    setFromDate(fmt(from));
  }, []);

  const handleRunBacktest = async () => {
    if (!symbol) return;
    setError(null);
    setLoading(true);
    try {
      const data = await get<BacktestResponse>("patterns/backtest", {
        symbol,
        timeframe,
        pattern,
        from: fromDate,
        to: toDate,
        max_hold: 100,
      });

      const candleList = data.candles || [];
      const occList = data.occurrences || [];
      setCandles(candleList);
      setOccurrences(occList);

      const s = data.summary || {};
      setSummary(
        `${s.trades ?? 0} patterns · win ${s.win_rate_pct ?? 0}% · net R ${s.net_r ?? 0}`,
      );

      if (occList.length > 0) {
        setSelectedOccurrence(occList[0]);
      } else {
        setSelectedOccurrence(null);
      }
    } catch (e: any) {
      setError(e.message || "Backtest failed");
    } finally {
      setLoading(false);
    }
  };

  const handleRunLive = async () => {
    if (!symbol) return;
    setError(null);
    setLoading(true);
    try {
      const data = await get<LivePatternData>("patterns/data", {
        symbol,
        timeframe,
        pattern,
        bars: 400,
      });

      const candleList = data.candles || [];
      const occs: PatternOccurrence[] = (data.patterns || [])
        .filter((p) => p.status === "CONFIRMED")
        .map((p, i) => ({
          ...p,
          id: `${p.pattern}-live-${p.confirmation_time || i}-${i}`,
          symbol,
          timeframe,
          confirmation_time:
            p.confirmation_time ||
            (p.points && p.points[p.points.length - 1]?.time),
        }));

      setCandles(candleList);
      setOccurrences(occs);
      setSummary(`${occs.length} confirmed on last ${data.bars} bars`);

      if (occs.length > 0) {
        setSelectedOccurrence(occs[0]);
      } else {
        setSelectedOccurrence(null);
      }
    } catch (e: any) {
      setError(e.message || "Live scan failed");
    } finally {
      setLoading(false);
    }
  };

  const handleLoadOlder = async (oldestTime: number): Promise<Candle[]> => {
    const data = await get<any>("patterns/history", {
      symbol,
      timeframe,
      before: String(oldestTime),
      bars: 500,
    });
    const older = data.candles || [];
    if (older.length > 0) {
      const map = new Map<number, Candle>();
      for (const c of older) map.set(c.time, c);
      for (const c of candles) map.set(c.time, c);
      const merged = Array.from(map.values()).sort((a, b) => a.time - b.time);
      setCandles(merged);
    }
    return older;
  };

  return (
    <div className="patterns-page">
      <header className="patterns-header">
        <div>
          <h1 className="font-bold text-white text-xl">Pattern Research</h1>
          <p className="muted">
            Detect Head &amp; Shoulders / Double Top on real MT5 history. Click
            a result to inspect with red overlays and drawing tools. Pan left to
            load older candles from MT5.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setActiveTab("overview")}
          className="btn ghost cursor-pointer"
        >
          &larr; Overview
        </button>
      </header>

      {/* Filter and execution controls */}
      <PatternControls
        symbol={symbol}
        timeframe={timeframe}
        pattern={pattern}
        fromDate={fromDate}
        toDate={toDate}
        loading={loading}
        onSymbolChange={setSymbol}
        onTimeframeChange={setTimeframe}
        onPatternChange={setPattern}
        onFromChange={setFromDate}
        onToChange={setToDate}
        onRunBacktest={handleRunBacktest}
        onRunLive={handleRunLive}
      />

      {/* Main split grid: Occurrences list on left, TradingView Chart on right */}
      <div className="patterns-grid">
        <PatternOccurrencesTable
          occurrences={occurrences}
          selectedId={selectedOccurrence?.id || null}
          summary={summary}
          error={error}
          onSelect={(occ) => setSelectedOccurrence(occ)}
        />

        <PatternChart
          candles={candles}
          symbol={symbol}
          timeframe={timeframe}
          selectedOccurrence={selectedOccurrence}
          onLoadOlder={handleLoadOlder}
        />
      </div>
    </div>
  );
}
