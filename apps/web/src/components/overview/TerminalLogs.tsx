"use client";

import React, { useState, useEffect, useRef } from "react";
import { get, post } from "../../lib/api";
import { useUI } from "../../context/UIContext";

function lineClass(line: string): string {
  const l = line.toLowerCase();
  if (/error|failed|exception/.test(l)) return "text-rose-400";
  if (/warning|blocked|skip/.test(l)) return "text-amber-400";
  if (/success|opened|filled|restored/.test(l)) return "text-emerald-400";
  if (/order|ticket|signal/.test(l)) return "text-blue-400";
  return "text-slate-300";
}

interface TerminalLogsProps {
  isRunning?: boolean;
}

export default function TerminalLogs({ isRunning = false }: TerminalLogsProps) {
  const [logs, setLogs] = useState<string[]>([]);
  const [query, setQuery] = useState<string>("");
  const [clearing, setClearing] = useState<boolean>(false);
  const [loading, setLoading] = useState<boolean>(false);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const { toast, confirmModal } = useUI();

  const fetchLogs = async () => {
    try {
      const data = await get<string[]>("logs", { n: 100, q: query });
      setLogs(data || []);
    } catch (_) {
      // transient
    } finally {
      setLoading(false);
    }
  };

  // Only poll continuously (every 2s) when the bot is actively RUNNING
  useEffect(() => {
    fetchLogs();
    if (!isRunning) return;

    const interval = setInterval(fetchLogs, 2000);
    return () => clearInterval(interval);
  }, [query, isRunning]);

  useEffect(() => {
    const el = containerRef.current;
    if (el) {
      const isNearBottom =
        el.scrollTop + el.clientHeight >= el.scrollHeight - 60;
      if (isNearBottom) {
        el.scrollTop = el.scrollHeight;
      }
    }
  }, [logs]);

  const handleClear = async () => {
    const ok = await confirmModal(
      "Clear Logs",
      "Are you sure you want to clear the terminal logs?",
    );
    if (!ok) return;

    setClearing(true);
    try {
      const res = await post<any>("clear-logs");
      toast(res.error || "Logs cleared", !res.error);
      await fetchLogs();
    } catch (_) {
      toast("Failed to clear logs", false);
    } finally {
      setClearing(false);
    }
  };

  const handleManualRefresh = () => {
    setLoading(true);
    fetchLogs();
  };

  return (
    <div className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl flex flex-col h-[640px]">
      <div className="flex items-center justify-between pb-3 border-b border-bordercol mb-3 flex-shrink-0">
        <div className="flex items-center space-x-2">
          <h3 className="font-semibold text-sm text-slate-200 flex items-center space-x-2">
            <i className="fa-solid fa-terminal text-blue-500"></i>
            <span>Terminal Logs</span>
            <span className="text-[10px] text-slate-500 font-normal">
              (last 100)
            </span>
          </h3>
          <span
            className={`text-[10px] px-2 py-0.5 rounded-full font-semibold ${
              isRunning
                ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 animate-pulse"
                : "bg-slate-800 text-slate-400 border border-slate-700"
            }`}
          >
            {isRunning ? "Live Stream (2s)" : "Paused (Idle)"}
          </span>
        </div>

        <div className="flex items-center space-x-2">
          <button
            type="button"
            onClick={handleManualRefresh}
            disabled={loading}
            className="px-2.5 py-1 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-300 border border-bordercol transition-all flex items-center space-x-1.5 disabled:opacity-50"
            title="Refresh logs"
          >
            <i
              className={`fa-solid fa-arrows-rotate text-slate-400 ${loading ? "animate-spin" : ""}`}
            ></i>
            <span>Refresh</span>
          </button>
          <button
            type="button"
            onClick={handleClear}
            disabled={clearing}
            className="px-2.5 py-1 rounded-lg text-xs font-medium bg-slate-800 hover:bg-slate-700 text-slate-300 border border-bordercol transition-all flex items-center space-x-1.5 disabled:opacity-50"
          >
            <i className="fa-solid fa-trash-can text-slate-400"></i>
            <span>{clearing ? "Clearing..." : "Clear"}</span>
          </button>
        </div>
      </div>

      <div className="mb-3 flex-shrink-0">
        <div className="relative">
          <span className="absolute inset-y-0 left-0 flex items-center pl-3 pointer-events-none text-slate-500">
            <i className="fa-solid fa-magnifying-glass text-xs"></i>
          </span>
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter logs..."
            className="w-full pl-9 pr-3 py-2 bg-darkbg border border-bordercol rounded-xl text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-all"
          />
        </div>
      </div>

      <div
        ref={containerRef}
        className="flex-1 bg-[#0d1117] rounded-xl border border-bordercol overflow-y-auto font-mono text-[11px] leading-5 shadow-inner"
      >
        <div className="p-3 space-y-0.5 text-slate-300">
          {logs.length === 0 ? (
            <div className="text-slate-500 italic py-4 text-center">
              No log lines
            </div>
          ) : (
            logs.map((line, idx) => {
              const cls = lineClass(line);
              const m = line.match(
                /^(\[?\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}\]?\s*)(.*)/,
              );
              return m ? (
                <div key={idx} className="hover:bg-slate-800/40 px-1 rounded">
                  <span className="text-slate-500 select-none">{m[1]}</span>
                  <span className={cls}>{m[2]}</span>
                </div>
              ) : (
                <div
                  key={idx}
                  className={`hover:bg-slate-800/40 px-1 rounded ${cls}`}
                >
                  {line}
                </div>
              );
            })
          )}
        </div>
      </div>
    </div>
  );
}
