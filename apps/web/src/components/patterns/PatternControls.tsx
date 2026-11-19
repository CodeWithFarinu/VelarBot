"use client";

import React, { useEffect, useState } from "react";
import { get } from "../../lib/api";
import { Mt5SymbolItem } from "../../lib/types";

const TIMEFRAMES = ["M1", "M5", "M15", "M30", "H1", "H4", "D1"];

const PATTERNS = [
  { value: "ALL", label: "All" },
  { value: "AscendingTriangle", label: "Ascending Triangle" },
  { value: "BearishFlag", label: "Bearish Flag" },
  { value: "BroadeningTop", label: "Broadening Top" },
  { value: "BullishFlag", label: "Bullish Flag" },
  { value: "CupAndHandle", label: "Cup & Handle" },
  { value: "DescendingTriangle", label: "Descending Triangle" },
  { value: "DoubleBottom", label: "Double Bottom" },
  { value: "DoubleTop", label: "Double Top" },
  { value: "HeadAndShoulders", label: "Head & Shoulders" },
  { value: "InverseCupAndHandle", label: "Inverse Cup & Handle" },
  { value: "RectangleBottom", label: "Rectangle Bottom" },
  { value: "RoundedBottom", label: "Rounded Bottom" },
  { value: "TripleBottom", label: "Triple Bottom" },
  { value: "TripleTop", label: "Triple Top" },
];

interface PatternControlsProps {
  symbol: string;
  timeframe: string;
  pattern: string;
  fromDate: string;
  toDate: string;
  loading: boolean;
  onSymbolChange: (s: string) => void;
  onTimeframeChange: (tf: string) => void;
  onPatternChange: (p: string) => void;
  onFromChange: (d: string) => void;
  onToChange: (d: string) => void;
  onRunBacktest: () => void;
  onRunLive: () => void;
}

export default function PatternControls({
  symbol,
  timeframe,
  pattern,
  fromDate,
  toDate,
  loading,
  onSymbolChange,
  onTimeframeChange,
  onPatternChange,
  onFromChange,
  onToChange,
  onRunBacktest,
  onRunLive,
}: PatternControlsProps) {
  const [symbolsList, setSymbolsList] = useState<Mt5SymbolItem[]>([]);
  const [symbolsLoading, setSymbolsLoading] = useState<boolean>(true);

  useEffect(() => {
    const fetchSymbols = async () => {
      setSymbolsLoading(true);
      try {
        const data = await get<any>("patterns/symbols", { visible: 1 });
        const list: Mt5SymbolItem[] = data.symbols || [];
        setSymbolsList(list);

        if (list.length > 0 && !symbol) {
          const prefer =
            list.find((s) => /XAU|GOLD/i.test(s.name)) || list[0];
          onSymbolChange(prefer.name);
        }
      } catch (_) {
        // fallback
      } finally {
        setSymbolsLoading(false);
      }
    };

    fetchSymbols();
  }, []);

  return (
    <section className="patterns-controls card">
      <div className="field">
        <label htmlFor="pat-symbol">Symbol (from MT5)</label>
        <select
          id="pat-symbol"
          value={symbol}
          onChange={(e) => onSymbolChange(e.target.value)}
          disabled={symbolsLoading}
        >
          {symbolsLoading ? (
            <option value="">Loading symbols…</option>
          ) : symbolsList.length === 0 ? (
            <option value="">No visible MT5 symbols</option>
          ) : (
            symbolsList.map((s) => (
              <option key={s.name} value={s.name}>
                {s.description ? `${s.name} — ${s.description}` : s.name}
              </option>
            ))
          )}
        </select>
      </div>

      <div className="field">
        <label htmlFor="pat-tf">Timeframe</label>
        <select
          id="pat-tf"
          value={timeframe}
          onChange={(e) => onTimeframeChange(e.target.value)}
        >
          {TIMEFRAMES.map((tf) => (
            <option key={tf} value={tf}>
              {tf}
            </option>
          ))}
        </select>
      </div>

      <div className="field">
        <label htmlFor="pat-pattern">Pattern</label>
        <select
          id="pat-pattern"
          value={pattern}
          onChange={(e) => onPatternChange(e.target.value)}
        >
          {PATTERNS.map((p) => (
            <option key={p.value} value={p.value}>
              {p.label}
            </option>
          ))}
        </select>
      </div>

      <div className="field">
        <label htmlFor="pat-from">From</label>
        <input
          type="date"
          id="pat-from"
          value={fromDate}
          onChange={(e) => onFromChange(e.target.value)}
        />
      </div>

      <div className="field">
        <label htmlFor="pat-to">To</label>
        <input
          type="date"
          id="pat-to"
          value={toDate}
          onChange={(e) => onToChange(e.target.value)}
        />
      </div>

      <div className="field actions">
        <button
          type="button"
          onClick={onRunBacktest}
          disabled={loading || !symbol}
          className="btn primary"
        >
          {loading ? "Running…" : "Run backtest"}
        </button>
        <button
          type="button"
          onClick={onRunLive}
          disabled={loading || !symbol}
          className="btn"
        >
          Live scan
        </button>
      </div>
    </section>
  );
}
