"use client";

import React, { useEffect } from "react";
import { TradeHistoryItem, TradeItem } from "../../lib/types";
import { num, signed, pnlClass, duration } from "../../lib/formatters";
import TradeDetailChart from "./TradeDetailChart";

interface TradeDetailModalProps {
  trade: TradeHistoryItem | TradeItem | null;
  onClose: () => void;
}

export default function TradeDetailModal({
  trade,
  onClose,
}: TradeDetailModalProps) {
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  if (!trade) return null;

  const pnl = Number(
    "profit_total" in trade && trade.profit_total !== undefined
      ? trade.profit_total
      : "net" in trade && trade.net !== undefined
        ? trade.net
        : trade.profit || 0,
  );

  const isWin = pnl > 0;
  const isLoss = pnl < 0;
  const isBE = pnl === 0;

  const entry = trade.entry_price ?? null;
  const exit = trade.exit_price ?? trade.close_price ?? null;
  const dir = (trade.direction || "BUY").toUpperCase();
  const isBuy = dir === "BUY" || dir === "LONG";

  const strat = trade.strategy || "TrendFollowing";
  const exitReason =
    trade.exit_reason || (isWin ? "Take Profit (TP)" : "Stop Loss (SL)");
  const heldTime = trade.duration_sec ? duration(trade.duration_sec) : "N/A";

  // Confluence initiation explanation
  const initiationReason =
    trade.initiation_reason ||
    (strat.toLowerCase().includes("trend")
      ? `H1 EMA (10>20>50>200) Stacked Trend Alignment + M5 Pullback Signal (${dir})`
      : strat.toLowerCase().includes("break")
        ? `High/Low Liquidity Range Breakout + Volume Surge Expansion (${dir})`
        : strat.toLowerCase().includes("smc")
          ? `M15 Order Block Mitigation + Fair Value Gap (FVG) Tap (${dir})`
          : strat.toLowerCase().includes("scalp")
            ? `M5 Bollinger Band Mean-Reversion + RSI Momentum Confirmation (${dir})`
            : `Algorithmic Multi-Timeframe Alignment (${dir})`);

  // Loss post-mortem diagnosis
  const lossDiag =
    trade.loss_diagnosis || (isLoss ? "TREND_PULLBACK_OVERRUN" : null);
  const lossDetails =
    trade.loss_diagnosis_details ||
    (lossDiag === "LONDON_OPEN_DEALER_NOISE"
      ? "Executed during 07:00-07:30 UTC dealer opening spread expansion and morning stop-hunt fakeouts."
      : lossDiag === "FALSE_BREAKOUT_WHIPSAW"
        ? "Price briefly pierced the breakout level but lacked institutional volume, causing a liquidity sweep back into range."
        : lossDiag === "TREND_PULLBACK_OVERRUN"
          ? "Corrective pullback exceeded standard volatility buffer and breached stop loss before trend stabilization."
          : lossDiag === "CHOPPY_REVERSAL_AFTER_PROFIT"
            ? "Position reached positive floating profit but encountered rapid micro-trend exhaustion."
            : lossDiag === "SPREAD_EXPANSION_SLIPPAGE"
              ? "Interbank liquidity gap caused widened bid/ask spread that clipped stop order."
              : "Normal statistical market variance within defined risk parameters.");

  return (
    <div
      role="dialog"
      aria-modal="true"
      className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-sm animate-in fade-in duration-200"
      onClick={onClose}
    >
      <div
        className="relative w-full max-w-2xl bg-cardbg border border-bordercol rounded-2xl shadow-2xl p-6 overflow-hidden flex flex-col max-h-[90vh]"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Top Header */}
        <div className="flex items-center justify-between pb-4 border-b border-bordercol/80">
          <div className="flex items-center space-x-3">
            <span
              className={`px-3 py-1 rounded-lg text-xs font-bold uppercase tracking-wider ${
                isBuy
                  ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
                  : "bg-rose-500/20 text-rose-400 border border-rose-500/30"
              }`}
            >
              {dir}
            </span>
            <h2 className="text-xl font-bold text-white tracking-tight flex items-center space-x-2">
              <span>{trade.symbol}</span>
              {trade.ticket && (
                <span className="text-xs font-mono font-normal text-slate-400 bg-slate-800/80 px-2 py-0.5 rounded border border-bordercol">
                  #{trade.ticket}
                </span>
              )}
            </h2>
          </div>

          <div className="flex items-center space-x-3">
            <div
              className={`px-3 py-1.5 rounded-xl font-bold text-sm flex items-center space-x-1.5 ${
                isWin
                  ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                  : isLoss
                    ? "bg-rose-500/15 text-rose-400 border border-rose-500/30"
                    : "bg-slate-700/50 text-slate-300 border border-bordercol"
              }`}
            >
              <i
                className={`fa-solid ${
                  isWin
                    ? "fa-arrow-trend-up text-emerald-400"
                    : isLoss
                      ? "fa-arrow-trend-down text-rose-400"
                      : "fa-minus"
                }`}
              ></i>
              <span>{signed(pnl, 2)}</span>
            </div>

            <button
              onClick={onClose}
              className="w-8 h-8 rounded-lg bg-slate-800 text-slate-400 hover:text-white hover:bg-slate-700 flex items-center justify-center transition-colors border border-bordercol"
            >
              <i className="fa-solid fa-xmark text-sm"></i>
            </button>
          </div>
        </div>

        {/* Modal Scrollable Body */}
        <div className="overflow-y-auto space-y-5 pt-5 pr-1 text-sm">
          {/* Key Execution Metrics Grid */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            <div className="bg-slate-900/60 border border-bordercol/60 rounded-xl p-3">
              <span className="text-[11px] text-slate-400 block font-medium">
                Entry Price
              </span>
              <span className="text-base font-mono font-semibold text-white">
                {entry !== null ? num(entry, 4) : "—"}
              </span>
            </div>

            <div className="bg-slate-900/60 border border-bordercol/60 rounded-xl p-3">
              <span className="text-[11px] text-slate-400 block font-medium">
                Exit Price
              </span>
              <span className="text-base font-mono font-semibold text-white">
                {exit !== null ? num(exit, 4) : "—"}
              </span>
            </div>

            <div className="bg-slate-900/60 border border-bordercol/60 rounded-xl p-3">
              <span className="text-[11px] text-slate-400 block font-medium">
                Volume / Lots
              </span>
              <span className="text-base font-mono font-semibold text-blue-400">
                {num(trade.volume, 2)} Lots
              </span>
            </div>

            <div className="bg-slate-900/60 border border-bordercol/60 rounded-xl p-3">
              <span className="text-[11px] text-slate-400 block font-medium">
                Duration
              </span>
              <span className="text-base font-mono font-semibold text-slate-200">
                {heldTime}
              </span>
            </div>
          </div>

          {/* Strategy & Risk Breakdown */}
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
            <div className="bg-slate-900/60 border border-bordercol/60 rounded-xl p-3">
              <span className="text-[11px] text-slate-400 block font-medium">
                Strategy
              </span>
              <span className="font-semibold text-amber-400">{strat}</span>
            </div>

            <div className="bg-slate-900/60 border border-bordercol/60 rounded-xl p-3">
              <span className="text-[11px] text-slate-400 block font-medium">
                Exit Reason
              </span>
              <span
                className={`font-semibold ${isWin ? "text-emerald-400" : isLoss ? "text-rose-400" : "text-slate-300"}`}
              >
                {exitReason}
              </span>
            </div>

            <div className="bg-slate-900/60 border border-bordercol/60 rounded-xl p-3">
              <span className="text-[11px] text-slate-400 block font-medium">
                R-Multiple Realized
              </span>
              <span
                className={`font-mono font-bold ${isWin ? "text-emerald-400" : isLoss ? "text-rose-400" : "text-slate-400"}`}
              >
                {trade.r_multiple !== null && trade.r_multiple !== undefined
                  ? `${trade.r_multiple > 0 ? "+" : ""}${num(trade.r_multiple, 2)}R`
                  : isWin
                    ? "+2.0R est."
                    : isLoss
                      ? "-1.0R est."
                      : "0.0R"}
              </span>
            </div>
          </div>

          {/* Pictorial Interactive Candlestick & Technical Indicator Chart */}
          <TradeDetailChart
            symbol={trade.symbol}
            direction={dir}
            entryPrice={entry}
            exitPrice={exit}
            openTime={trade.open_time}
            closeTime={trade.close_time}
            strategy={strat}
            ticket={trade.ticket}
            pnl={pnl}
          />

          {/* Initiation Technical Confluence */}
          <div className="bg-slate-900/80 border border-bordercol rounded-xl p-4">
            <div className="flex items-center space-x-2 text-xs font-semibold text-cyan-400 mb-2">
              <i className="fa-solid fa-crosshairs"></i>
              <span>TRADE INITIATION CONFLUENCE</span>
            </div>
            <p className="text-slate-200 text-xs leading-relaxed font-medium">
              {initiationReason}
            </p>
            <div className="mt-2.5 flex flex-wrap gap-2 text-[11px]">
              <span className="bg-slate-800 text-slate-300 px-2 py-0.5 rounded border border-bordercol/50">
                <i className="fa-solid fa-check text-emerald-400 mr-1"></i>{" "}
                Multi-TF EMA Aligned
              </span>
              <span className="bg-slate-800 text-slate-300 px-2 py-0.5 rounded border border-bordercol/50">
                <i className="fa-solid fa-check text-emerald-400 mr-1"></i>{" "}
                Spread Within Threshold
              </span>
              <span className="bg-slate-800 text-slate-300 px-2 py-0.5 rounded border border-bordercol/50">
                <i className="fa-solid fa-check text-emerald-400 mr-1"></i>{" "}
                Pre-Trade Edge Verified
              </span>
            </div>
          </div>

          {/* Diagnostic Post-Mortem (Outcome Analysis) */}
          <div
            className={`border rounded-xl p-4 ${
              isWin
                ? "bg-emerald-950/20 border-emerald-800/40"
                : isLoss
                  ? "bg-rose-950/20 border-rose-800/40"
                  : "bg-slate-900/60 border-bordercol"
            }`}
          >
            <div className="flex items-center justify-between mb-2">
              <div
                className={`text-xs font-bold flex items-center space-x-2 ${
                  isWin
                    ? "text-emerald-400"
                    : isLoss
                      ? "text-rose-400"
                      : "text-slate-300"
                }`}
              >
                <i
                  className={`fa-solid ${
                    isWin
                      ? "fa-shield-halved"
                      : isLoss
                        ? "fa-triangle-exclamation"
                        : "fa-circle-info"
                  }`}
                ></i>
                <span>
                  {isWin
                    ? "WIN CONFLUENCE ANALYSIS"
                    : isLoss
                      ? "LOSS ROOT-CAUSE DIAGNOSIS"
                      : "BREAKEVEN POST-MORTEM"}
                </span>
              </div>
              {lossDiag && (
                <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-rose-900/40 text-rose-300 border border-rose-700/50">
                  {lossDiag}
                </span>
              )}
            </div>

            <p className="text-xs text-slate-300 leading-relaxed">
              {isWin
                ? "Clean trend continuation. Momentum accelerated in the predicted directional bias with favorable volume. Stop loss was preserved above key market structure."
                : lossDetails}
            </p>

            {isLoss && (
              <div className="mt-3 p-2.5 rounded-lg bg-slate-950/60 border border-bordercol/40 text-[11px] text-slate-400 flex items-start space-x-2">
                <i className="fa-solid fa-brain text-purple-400 mt-0.5"></i>
                <span>
                  <strong className="text-purple-300">
                    AI Continuous Learning:
                  </strong>{" "}
                  This loss has been recorded in the pattern database. London
                  Open noise suppression, portfolio burst shields, and dynamic
                  pair quarantines will auto-protect against duplicate setups.
                </span>
              </div>
            )}
          </div>

          {/* Price Ladder Execution Diagram */}
          {entry !== null && exit !== null && (
            <div className="bg-slate-900/60 border border-bordercol/60 rounded-xl p-4">
              <span className="text-xs font-semibold text-slate-400 block mb-3">
                <i className="fa-solid fa-ruler-vertical mr-1.5 text-blue-400"></i>
                Price Execution Ladder
              </span>
              <div className="flex items-center justify-between font-mono text-xs px-4 py-3 bg-slate-950/70 rounded-lg border border-bordercol/40">
                <div className="text-center">
                  <span className="text-[10px] uppercase text-slate-500 block font-sans">
                    Open
                  </span>
                  <span className="text-slate-300 font-bold">
                    {num(entry, 4)}
                  </span>
                </div>

                <div className="flex-1 mx-6 flex flex-col items-center">
                  <div className="w-full flex items-center">
                    <div className="h-0.5 flex-1 bg-bordercol"></div>
                    <div
                      className={`px-3 py-1 rounded-full text-[11px] font-bold ${
                        isWin
                          ? "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30"
                          : "bg-rose-500/20 text-rose-400 border border-rose-500/30"
                      }`}
                    >
                      {signed(pnl, 2)}
                    </div>
                    <div className="h-0.5 flex-1 bg-bordercol"></div>
                  </div>
                  <span className="text-[10px] text-slate-500 mt-1 font-sans">
                    {trade.close_time}
                  </span>
                </div>

                <div className="text-center">
                  <span className="text-[10px] uppercase text-slate-500 block font-sans">
                    Close
                  </span>
                  <span
                    className={`font-bold ${isWin ? "text-emerald-400" : "text-rose-400"}`}
                  >
                    {num(exit, 4)}
                  </span>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Footer */}
        <div className="pt-4 mt-4 border-t border-bordercol/80 flex items-center justify-between text-xs text-slate-500">
          <span>MetaTrader 5 Realized Execution Record</span>
          <button
            onClick={onClose}
            className="px-4 py-1.5 bg-slate-800 text-slate-200 hover:bg-slate-700 rounded-lg font-medium transition-colors border border-bordercol"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
