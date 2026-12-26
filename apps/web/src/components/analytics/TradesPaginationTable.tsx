"use client";

import React, { useState, useEffect, useCallback } from "react";
import { get } from "../../lib/api";
import { PaginatedTrades, TradeItem } from "../../lib/types";
import { num, signed, pnlClass, duration } from "../../lib/formatters";
import TradeDetailModal from "../overview/TradeDetailModal";

interface TradesPaginationTableProps {
  filters: Record<string, any>;
}

const COLUMNS: [string, string, boolean][] = [
  ["close_time", "Closed", true],
  ["symbol", "Symbol", true],
  ["direction", "Dir", true],
  ["strategy", "Strategy", true],
  ["volume", "Lots", true],
  ["entry_price", "Entry", false],
  ["exit_price", "Exit", false],
  ["net", "Net P/L", true],
  ["r_multiple", "R", true],
  ["duration_sec", "Held", true],
  ["exit_reason", "Exit", true],
];

export default function TradesPaginationTable({
  filters,
}: TradesPaginationTableProps) {
  const [selectedTrade, setSelectedTrade] = useState<TradeItem | null>(null);
  const [tradesData, setTradesData] = useState<PaginatedTrades>({
    items: [],
    total: 0,
    page: 1,
    pages: 1,
    page_size: 50,
  });
  const [pageSize, setPageSize] = useState<number>(50);
  const [currentPage, setCurrentPage] = useState<number>(1);
  const [sortField, setSortField] = useState<string>("close_time");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const fetchTrades = useCallback(
    async (page: number, size: number, sort: string, order: "asc" | "desc") => {
      setLoading(true);
      setError(null);
      try {
        const data = await get<PaginatedTrades>("analytics/trades", {
          ...filters,
          sort,
          order,
          page,
          page_size: size,
        });
        setTradesData(data);
        setCurrentPage(data.page);
      } catch (e: any) {
        setError(e.message || "Failed to load trades");
      } finally {
        setLoading(false);
      }
    },
    [filters],
  );

  useEffect(() => {
    fetchTrades(1, pageSize, sortField, sortOrder);
  }, [filters, pageSize, sortField, sortOrder, fetchTrades]);

  const handleSort = (field: string) => {
    if (sortField === field) {
      setSortOrder(sortOrder === "desc" ? "asc" : "desc");
    } else {
      setSortField(field);
      setSortOrder("desc");
    }
  };

  const handlePageChange = (newPage: number) => {
    if (newPage >= 1 && newPage <= tradesData.pages) {
      setCurrentPage(newPage);
      fetchTrades(newPage, pageSize, sortField, sortOrder);
    }
  };

  return (
    <section className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl">
      <div className="flex flex-wrap items-center justify-between gap-3 mb-3">
        <h3 className="font-semibold text-sm text-slate-200 flex items-center space-x-2">
          <i className="fa-solid fa-list text-blue-500"></i>
          <span>Trades</span>
          <span className="text-xs bg-slate-800 text-slate-300 px-2.5 py-0.5 rounded-full border border-bordercol">
            {tradesData.total}
          </span>
        </h3>

        <div className="flex items-center gap-2 text-xs">
          <select
            value={pageSize}
            onChange={(e) => setPageSize(Number(e.target.value))}
            className="fld"
          >
            <option value={25}>25</option>
            <option value={50}>50</option>
            <option value={100}>100</option>
            <option value={250}>250</option>
          </select>

          <button
            type="button"
            onClick={() => handlePageChange(currentPage - 1)}
            disabled={currentPage <= 1 || loading}
            className="px-2.5 py-1 rounded-md bg-slate-800 border border-bordercol text-slate-300 hover:bg-slate-700 disabled:opacity-40 transition-all"
          >
            &larr;
          </button>

          <span className="text-slate-400 font-mono">
            {tradesData.page} / {Math.max(1, tradesData.pages)}
          </span>

          <button
            type="button"
            onClick={() => handlePageChange(currentPage + 1)}
            disabled={currentPage >= tradesData.pages || loading}
            className="px-2.5 py-1 rounded-md bg-slate-800 border border-bordercol text-slate-300 hover:bg-slate-700 disabled:opacity-40 transition-all"
          >
            &rarr;
          </button>
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-xs border-collapse">
          <thead>
            <tr className="text-slate-400 border-b border-bordercol bg-slate-900/40">
              {COLUMNS.map(([key, label, sortable]) => (
                <th
                  key={key}
                  onClick={() => sortable && handleSort(key)}
                  className={`py-2.5 px-3 font-medium ${sortable ? "sortable cursor-pointer" : ""}`}
                >
                  {label}
                  {sortField === key && (sortOrder === "desc" ? " ▼" : " ▲")}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-bordercol/50">
            {error ? (
              <tr>
                <td
                  colSpan={COLUMNS.length}
                  className="py-6 text-center text-rose-400 italic"
                >
                  {error}
                </td>
              </tr>
            ) : tradesData.items.length === 0 ? (
              <tr>
                <td
                  colSpan={COLUMNS.length}
                  className="py-6 text-center text-slate-500 italic"
                >
                  {loading
                    ? "Loading trades..."
                    : "No trades match the filters"}
                </td>
              </tr>
            ) : (
              tradesData.items.map((t: TradeItem, idx) => {
                const isLong = t.direction === "LONG";
                return (
                  <tr
                    key={idx}
                    onClick={() => setSelectedTrade(t)}
                    className="hover:bg-slate-800/60 cursor-pointer transition-colors group"
                    title="Click to view full execution breakdown & AI post-mortem"
                  >
                    <td className="py-2.5 px-3 font-mono text-slate-300 whitespace-nowrap">
                      {t.close_time}
                    </td>
                    <td className="py-2.5 px-3 font-semibold text-white group-hover:text-blue-400 transition-colors">
                      {t.symbol}
                    </td>
                    <td className="py-2.5 px-3">
                      <span
                        className={`px-2 py-0.5 rounded text-[10px] font-bold ${
                          isLong
                            ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                            : "bg-rose-500/10 text-rose-400 border border-rose-500/20"
                        }`}
                      >
                        {t.direction}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 text-slate-300">{t.strategy}</td>
                    <td className="py-2.5 px-3 font-mono">{t.volume}</td>
                    <td className="py-2.5 px-3 font-mono text-slate-400">
                      {t.entry_price == null ? "–" : num(t.entry_price, 5)}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-slate-400">
                      {t.exit_price == null ? "–" : num(t.exit_price, 5)}
                    </td>
                    <td
                      className={`py-2.5 px-3 font-mono font-semibold ${pnlClass(t.net)}`}
                    >
                      {signed(t.net)}
                    </td>
                    <td
                      className={`py-2.5 px-3 font-mono ${pnlClass(t.r_multiple)}`}
                    >
                      {t.r_multiple == null ? "–" : signed(t.r_multiple, 2)}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-slate-400">
                      {duration(t.duration_sec)}
                    </td>
                    <td className="py-2.5 px-3 text-slate-400">
                      {t.exit_reason}
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {selectedTrade && (
        <TradeDetailModal
          trade={selectedTrade}
          onClose={() => setSelectedTrade(null)}
        />
      )}
    </section>
  );
}
