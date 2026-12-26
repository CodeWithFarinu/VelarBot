"use client";

import React from "react";
import { SpeedData } from "../../lib/types";

interface SpeedLatencyTableProps {
  speed?: SpeedData;
}

export default function SpeedLatencyTable({
  speed = {},
}: SpeedLatencyTableProps) {
  const stats = Object.entries(speed.stats || {});
  const orders = speed.orders || [];

  return (
    <div className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl space-y-4">
      <div className="flex items-center justify-between pb-3 border-b border-bordercol">
        <h3 className="font-semibold text-sm text-slate-200 flex items-center space-x-2">
          <i className="fa-solid fa-gauge-high text-blue-500"></i>
          <span>Execution Speed &amp; Latency Analysis</span>
        </h3>
      </div>

      <div>
        <h4 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
          Step Statistics
        </h4>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="text-slate-400 border-b border-bordercol bg-slate-900/40">
                <th className="py-2 px-3 font-medium">Step</th>
                <th className="py-2 px-3 font-medium">Samples (n)</th>
                <th className="py-2 px-3 font-medium">Avg (ms)</th>
                <th className="py-2 px-3 font-medium">P95 (ms)</th>
                <th className="py-2 px-3 font-medium text-right">Max (ms)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bordercol/50">
              {stats.length === 0 ? (
                <tr>
                  <td
                    colSpan={5}
                    className="py-4 text-center text-slate-500 italic"
                  >
                    No speed stats recorded
                  </td>
                </tr>
              ) : (
                stats.map(([k, v]) => (
                  <tr
                    key={k}
                    className="hover:bg-slate-800/30 transition-colors"
                  >
                    <td className="py-2.5 px-3 font-semibold text-slate-200">
                      {k}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-slate-300">
                      {v.n}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-slate-300">
                      {v.avg}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-slate-300">
                      {v.p95}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-right text-slate-200">
                      {v.max}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="pt-2">
        <h4 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">
          Recent Order Slippage &amp; Latency
        </h4>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs border-collapse">
            <thead>
              <tr className="text-slate-400 border-b border-bordercol bg-slate-900/40">
                <th className="py-2 px-3 font-medium">Symbol</th>
                <th className="py-2 px-3 font-medium">Order (ms)</th>
                <th className="py-2 px-3 font-medium">Requested</th>
                <th className="py-2 px-3 font-medium">Filled</th>
                <th className="py-2 px-3 font-medium text-right">
                  Adverse Slip
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-bordercol/50">
              {orders.length === 0 ? (
                <tr>
                  <td
                    colSpan={5}
                    className="py-4 text-center text-slate-500 italic"
                  >
                    No recent order executions
                  </td>
                </tr>
              ) : (
                orders.map((o, idx) => (
                  <tr
                    key={idx}
                    className="hover:bg-slate-800/30 transition-colors"
                  >
                    <td className="py-2.5 px-3 font-semibold text-slate-200">
                      {o.symbol}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-blue-400">
                      {o.ms} ms
                    </td>
                    <td className="py-2.5 px-3 font-mono text-slate-300">
                      {o.requested}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-slate-300">
                      {o.filled}
                    </td>
                    <td className="py-2.5 px-3 font-mono text-right text-amber-400">
                      {o.slippage}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
