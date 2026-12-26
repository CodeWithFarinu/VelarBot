"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import { FilterOptions } from "../../lib/types";

export interface FilterState {
  preset: string;
  from: string;
  to: string;
  symbol: string[];
  strategy: string[];
  direction: string[];
  outcome: string[];
  source: string[];
  exit_reason: string[];
}

const PRESETS: [string, string][] = [
  ["today", "Today"],
  ["yesterday", "Yesterday"],
  ["7d", "7 days"],
  ["30d", "30 days"],
  ["90d", "90 days"],
  ["mtd", "Month"],
  ["ytd", "Year"],
  ["1y", "1 year"],
  ["all", "All time"],
];

const FIXED: Record<string, string[]> = {
  direction: ["LONG", "SHORT"],
  outcome: ["win", "loss", "breakeven"],
  source: ["bot", "manual"],
};

const DEFAULT_STATE = (): FilterState => ({
  preset: "90d",
  from: "",
  to: "",
  symbol: [],
  strategy: [],
  direction: [],
  outcome: [],
  source: [],
  exit_reason: [],
});

interface AnalyticsFiltersProps {
  options?: FilterOptions;
  brokerTime?: string;
  error?: string | null;
  onChange: (params: Record<string, any>) => void;
}

export default function AnalyticsFilters({
  options = {},
  brokerTime,
  error,
  onChange,
}: AnalyticsFiltersProps) {
  const [filters, setFilters] = useState<FilterState>(() => {
    if (typeof window === "undefined") return DEFAULT_STATE();
    const q = new URLSearchParams(window.location.search);
    const v = DEFAULT_STATE();
    if (q.get("from") || q.get("to")) {
      v.preset = "";
      v.from = q.get("from") || "";
      v.to = q.get("to") || "";
    } else if (q.get("preset")) {
      v.preset = q.get("preset") || "90d";
    }
    const multiKeys = [
      "symbol",
      "strategy",
      "direction",
      "outcome",
      "source",
      "exit_reason",
    ] as const;
    for (const k of multiKeys) {
      const val = q.get(k);
      if (val) v[k] = val.split(",").filter(Boolean);
    }
    return v;
  });

  const timerRef = useRef<NodeJS.Timeout | null>(null);

  const getParams = useCallback((f: FilterState) => {
    const p: Record<string, any> = {};
    if (f.from || f.to) {
      if (f.from) p.from = f.from;
      if (f.to) p.to = f.to;
    } else {
      p.preset = f.preset || "90d";
    }
    const multiKeys = [
      "symbol",
      "strategy",
      "direction",
      "outcome",
      "source",
      "exit_reason",
    ] as const;
    for (const k of multiKeys) {
      if (f[k].length > 0) p[k] = f[k];
    }
    return p;
  }, []);

  const triggerChange = useCallback(
    (nextState: FilterState) => {
      setFilters(nextState);
      const params = getParams(nextState);

      // Mirror state to URL
      if (typeof window !== "undefined") {
        const q = new URLSearchParams();
        for (const [k, v] of Object.entries(params)) {
          q.set(k, Array.isArray(v) ? v.join(",") : String(v));
        }
        window.history.replaceState(
          null,
          "",
          window.location.pathname + (q.toString() ? "?" + q.toString() : ""),
        );
      }

      if (timerRef.current) clearTimeout(timerRef.current);
      timerRef.current = setTimeout(() => {
        onChange(params);
      }, 250);
    },
    [getParams, onChange],
  );

  const handlePreset = (preset: string) => {
    triggerChange({
      ...filters,
      preset,
      from: "",
      to: "",
    });
  };

  const handleDateChange = (from: string, to: string) => {
    triggerChange({
      ...filters,
      from,
      to,
      preset: from || to ? "" : "90d",
    });
  };

  const toggleMulti = (key: keyof FilterState, val: string) => {
    const list = [...(filters[key] as string[])];
    const idx = list.indexOf(val);
    if (idx >= 0) list.splice(idx, 1);
    else list.push(val);
    triggerChange({
      ...filters,
      [key]: list,
    });
  };

  const handleReset = () => {
    triggerChange(DEFAULT_STATE());
  };

  const handleApply = () => {
    onChange(getParams(filters));
  };

  const renderMultiChips = (key: keyof FilterState) => {
    const fixedOpts = FIXED[key as string] || [];
    const serverOpts = options[key as keyof FilterOptions] || [];
    const current = (filters[key] as string[]) || [];
    const all = Array.from(new Set([...fixedOpts, ...serverOpts, ...current]));

    if (all.length === 0) {
      return <span className="text-slate-600 italic">none yet</span>;
    }

    return (
      <div className="flex flex-wrap gap-1">
        {all.map((item) => {
          const isSelected = current.includes(item);
          return (
            <button
              key={item}
              type="button"
              onClick={() => toggleMulti(key, item)}
              className={`chip ${isSelected ? "on" : ""}`}
            >
              {item}
            </button>
          );
        })}
      </div>
    );
  };

  return (
    <section className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-xs uppercase font-bold tracking-wider text-slate-400 flex items-center space-x-2">
          <i className="fa-solid fa-filter text-blue-500"></i>
          <span>Filters</span>
          {brokerTime && (
            <span className="text-[10px] normal-case font-normal text-slate-500">
              · broker time {brokerTime}
            </span>
          )}
        </h2>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={handleReset}
            className="px-3 py-1.5 rounded-md text-xs font-semibold bg-slate-800 text-slate-300 hover:bg-slate-700 border border-bordercol transition-all"
          >
            Reset
          </button>
          <button
            type="button"
            onClick={handleApply}
            className="px-3 py-1.5 rounded-md text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition-all shadow-lg shadow-blue-600/30"
          >
            Apply
          </button>
        </div>
      </div>

      {/* Preset pills */}
      <div className="flex flex-wrap gap-1.5">
        {PRESETS.map(([key, label]) => (
          <button
            key={key}
            type="button"
            onClick={() => handlePreset(key)}
            className={`chip ${filters.preset === key ? "on" : ""}`}
          >
            {label}
          </button>
        ))}
      </div>

      {/* Filter fields */}
      <div className="grid grid-cols-2 md:grid-cols-4 lg:grid-cols-8 gap-3 text-xs">
        <label className="space-y-1">
          <span className="text-slate-400">From</span>
          <input
            type="date"
            value={filters.from}
            onChange={(e) => handleDateChange(e.target.value, filters.to)}
            className="fld w-full"
          />
        </label>
        <label className="space-y-1">
          <span className="text-slate-400">To</span>
          <input
            type="date"
            value={filters.to}
            onChange={(e) => handleDateChange(filters.from, e.target.value)}
            className="fld w-full"
          />
        </label>

        <div className="space-y-1 col-span-2">
          <span className="text-slate-400">Symbols</span>
          {renderMultiChips("symbol")}
        </div>

        <div className="space-y-1 col-span-2">
          <span className="text-slate-400">Strategies</span>
          {renderMultiChips("strategy")}
        </div>

        <div className="space-y-1">
          <span className="text-slate-400">Direction</span>
          {renderMultiChips("direction")}
        </div>

        <div className="space-y-1">
          <span className="text-slate-400">Outcome</span>
          {renderMultiChips("outcome")}
        </div>

        <div className="space-y-1">
          <span className="text-slate-400">Source</span>
          {renderMultiChips("source")}
        </div>

        <div className="space-y-1 col-span-2">
          <span className="text-slate-400">Exit reason</span>
          {renderMultiChips("exit_reason")}
        </div>
      </div>

      {error && <div className="text-xs text-rose-400">{error}</div>}
    </section>
  );
}
