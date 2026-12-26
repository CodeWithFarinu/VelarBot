"use client";

import React, { useState } from "react";
import { OpenPosition } from "../../lib/types";
import { post } from "../../lib/api";
import { useUI } from "../../context/UIContext";

interface OpenPositionsTableProps {
  positions?: OpenPosition[];
  onRefresh?: () => Promise<any>;
}

export default function OpenPositionsTable({
  positions = [],
  onRefresh,
}: OpenPositionsTableProps) {
  const { toast, confirmModal } = useUI();
  const [closingTicket, setClosingTicket] = useState<number | null>(null);

  const handleClose = async (ticket: number) => {
    const ok = await confirmModal(
      "Close Position",
      `Close ticket ${ticket} at market?`,
    );
    if (!ok) return;

    setClosingTicket(ticket);
    try {
      const res = await post<any>(`close/${ticket}`);
      toast(res.msg || res.error || "Done", !res.error);
      if (onRefresh) await onRefresh();
    } catch (_) {
      toast("Failed to close position", false);
    } finally {
      setClosingTicket(null);
    }
  };

  const th = "py-2.5 px-3 font-medium";

  return (
    <div className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl flex flex-col">
      <div className="flex items-center justify-between pb-3 border-b border-bordercol mb-3">
        <h3 className="font-semibold text-sm text-slate-200 flex items-center space-x-2">
          <i className="fa-solid fa-layer-group text-blue-500"></i>
          <span>Active Open Positions</span>
        </h3>
        <span className="text-xs bg-slate-800 text-slate-300 px-2.5 py-0.5 rounded-full border border-bordercol">
          {positions.length} Open
        </span>
      </div>

      <div className="overflow-x-auto min-h-[160px]">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="text-slate-400 border-b border-bordercol bg-slate-900/40">
              <th className={th}>Symbol</th>
              <th className={th}>Dir</th>
              <th className={th}>Vol</th>
              <th className={th}>Entry</th>
              <th className={th}>Reversal Signal</th>
              <th className={`${th} text-right`}>Floating P/L</th>
              <th className={`${th} text-right`}>Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-bordercol/50">
            {positions.length === 0 ? (
              <tr>
                <td
                  colSpan={7}
                  className="py-6 text-center text-slate-500 italic"
                >
                  No active open positions
                </td>
              </tr>
            ) : (
              positions.map((p) => {
                const pnl = +p.profit! || 0;
                const isLong =
                  p.direction === "LONG" ||
                  p.direction === "BUY" ||
                  p.direction === 1;
                const dirLabel = isLong ? "LONG" : "SHORT";
                const dirCls = isLong
                  ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                  : "bg-rose-500/10 text-rose-400 border border-rose-500/20";

                const rev = p.reversal;
                const revSeverity = rev?.severity || "NONE";
                const revCls =
                  revSeverity === "CRITICAL"
                    ? "bg-rose-500/20 text-rose-300 border border-rose-500/40 animate-pulse"
                    : revSeverity === "WARNING"
                      ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                      : "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20";
                const revLabel =
                  revSeverity === "CRITICAL"
                    ? `REVERSAL ${rev?.score ?? 0}%`
                    : revSeverity === "WARNING"
                      ? `CAUTION ${rev?.score ?? 0}%`
                      : "INTACT";

                return (
                  <tr
                    key={p.ticket}
                    className="hover:bg-slate-800/30 transition-colors"
                  >
                    <td className="py-3 px-3 font-semibold text-white">
                      {p.symbol}
                    </td>
                    <td className="py-3 px-3">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${dirCls}`}
                      >
                        {dirLabel}
                      </span>
                    </td>
                    <td className="py-3 px-3 font-mono">{p.volume}</td>
                    <td className="py-3 px-3 font-mono text-slate-300">
                      {p.entry_price}
                    </td>
                    <td
                      className="py-3 px-3"
                      title={rev?.reason || "Trend intact"}
                    >
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${revCls}`}
                      >
                        {revLabel}
                      </span>
                      {rev?.detected && rev?.reason && (
                        <div className="text-[10px] text-slate-400 mt-0.5 truncate max-w-[160px]">
                          {rev.reason}
                        </div>
                      )}
                    </td>
                    <td
                      className={`py-3 px-3 text-right font-mono font-semibold ${
                        pnl >= 0 ? "text-emerald-400" : "text-rose-400"
                      }`}
                    >
                      {pnl >= 0 ? "+" : ""}
                      {pnl.toFixed(2)}
                    </td>
                    <td className="py-3 px-3 text-right">
                      <button
                        type="button"
                        onClick={() => handleClose(p.ticket)}
                        disabled={closingTicket === p.ticket}
                        className="px-2 py-1 rounded text-[10px] font-semibold bg-rose-600/20 text-rose-400 hover:bg-rose-600 hover:text-white border border-rose-500/30 transition-all disabled:opacity-50"
                      >
                        {closingTicket === p.ticket ? "Closing..." : "Close"}
                      </button>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
