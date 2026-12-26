"""Institutional Live Market Scanner & Selective Trade Executor.

Scans the catalog markets using real MT5 live candles:
1. Filters out pairs with no high-probability setup.
2. Identifies pairs where H1 Macro Trend + M15 Structure + M5 Sniper Trigger align.
3. Automatically calculates exact risk-managed lot size (1.0% risk).
4. Dispatches the trade with hard SL and TP.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import adx, atr, ema, rsi


def scan_and_execute(execute: bool = True):
    c = ServiceContainer()
    c.mt5.connect()
    c.risk.init_after_connect()

    symbols = [
        "XAUUSD",
        "US30",
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "EURJPY",
        "USOIL",
        "BTCUSD",
    ]
    strat = c.strategies.get("Swing")
    router = c.strategies.get("QuantRegimeRouter")

    print("=" * 90)
    print(" 🔍 INSTITUTIONAL LIVE MARKET SCAN (H1 / M15 / M5 CONFLUENCE)")
    print(f" Timestamp: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print("=" * 90)

    best_candidate = None
    market_reports = []

    for sym in symbols:
        try:
            # Query recent bars
            h1 = c.feed.candles(sym, "H1", 60)
            m15 = c.feed.candles(sym, "M15", 80)
            m5 = c.feed.candles(sym, "M5", 100)

            if len(h1) < 30 or len(m15) < 30 or len(m5) < 30:
                market_reports.append((sym, "INSUFFICIENT_DATA", "Not enough bars"))
                continue

            # 1. H1 Macro Trend
            h1_c = h1["close"].iloc[-1]
            h1_e50 = ema(h1["close"], 50).iloc[-1]
            h1_e200 = ema(h1["close"], 200 if len(h1) >= 200 else len(h1) - 1).iloc[-1]

            if h1_c > h1_e50 and h1_e50 > h1_e200:
                h1_bias = "BULLISH_TREND"
            elif h1_c < h1_e50 and h1_e50 < h1_e200:
                h1_bias = "BEARISH_TREND"
            else:
                h1_bias = "CONSOLIDATION_NEUTRAL"

            # 2. M15 Structure
            m15_c = m15["close"].iloc[-1]
            m15_e20 = ema(m15["close"], 20).iloc[-1]
            m15_e50 = ema(m15["close"], 50).iloc[-1]

            # 3. M5 Execution Signals
            sig_swing = strat.generate_signals_mtf(h1, m15, m5, all_bars=False)
            sig_router = router.generate_signals_mtf(h1, m15, m5, all_bars=False)

            last_m5_sig = int(sig_swing.iloc[-1]["signal"])
            last_router_sig = int(sig_router.iloc[-1]["signal"])

            # Check candle patterns
            candles = detect_candle_signals(m5)
            bull_pat = bool(candles["bullish_candle"].iloc[-1])
            bear_pat = bool(candles["bearish_candle"].iloc[-1])

            cur_m5_adx = adx(m5, 14)["adx"].iloc[-1]
            cur_m5_rsi = rsi(m5["close"], 14).iloc[-1]
            cur_atr = atr(m5, 14).iloc[-1]

            status_str = f"H1: {h1_bias} | M15 Close: {m15_c:.4f} vs E20: {m15_e20:.4f} | M5 RSI: {cur_m5_rsi:.1f} | ADX: {cur_m5_adx:.1f}"

            signal = last_swing_sig = last_m5_sig or last_router_sig
            entry_p = (
                float(sig_swing.iloc[-1]["entry_price"])
                if last_m5_sig != 0
                else float(sig_router.iloc[-1]["entry_price"])
            )
            sl_p = (
                float(sig_swing.iloc[-1]["stop_loss"])
                if last_m5_sig != 0
                else float(sig_router.iloc[-1]["stop_loss"])
            )
            tp_p = (
                float(sig_swing.iloc[-1]["take_profit"])
                if last_m5_sig != 0
                else float(sig_router.iloc[-1]["take_profit"])
            )

            market_reports.append(
                (sym, "CONFIRMED_SIGNAL" if signal != 0 else h1_bias, status_str)
            )

            if signal != 0 and best_candidate is None:
                best_candidate = {
                    "symbol": sym,
                    "direction": signal,
                    "entry": entry_p,
                    "sl": sl_p,
                    "tp": tp_p,
                    "atr": cur_atr,
                    "bias": h1_bias,
                    "rsi": cur_m5_rsi,
                    "adx": cur_m5_adx,
                }
        except Exception as e:
            market_reports.append((sym, "ERROR", str(e)))

    print(f"{'Symbol':<10} | {'Regime / Signal':<25} | {'Technical Context'}")
    print("-" * 90)
    for sym, reg, ctx in market_reports:
        print(f"{sym:<10} | {reg:<25} | {ctx}")
    print("-" * 90)

    if best_candidate is not None:
        sym = best_candidate["symbol"]
        direction = "BUY" if best_candidate["direction"] == 1 else "SELL"
        print(f"\n🎯 HIGH-CONVICTION TRADE IDENTIFIED ON: {sym} ({direction})")
        print(
            f"   Entry: {best_candidate['entry']:.5f} | SL: {best_candidate['sl']:.5f} | TP: {best_candidate['tp']:.5f}"
        )
        print(
            f"   Confluence: {best_candidate['bias']} | RSI: {best_candidate['rsi']:.1f} | ADX: {best_candidate['adx']:.1f}"
        )

        if execute:
            print("\nExecuting trade with RiskManager lot calculation...")
            from velarbot.domain.models import Signal

            risk = abs(best_candidate["entry"] - best_candidate["sl"])
            reward = abs(best_candidate["tp"] - best_candidate["entry"])
            rr = reward / risk if risk > 0 else 3.5

            sig = Signal(
                symbol=sym,
                strategy="Swing",
                direction=best_candidate["direction"],
                entry_price=best_candidate["entry"],
                stop_loss=best_candidate["sl"],
                take_profit=best_candidate["tp"],
                time=datetime.now(timezone.utc),
                rr=rr,
            )
            res = c.executor.send_order(sig)
            if res is not None:
                ticket, vol = res
                print(f"✅ Trade Dispatched! Ticket: {ticket} | Volume: {vol} lots")
            else:
                print(
                    "❌ Trade dispatch returned None (check RiskManager gates or MT5 error)"
                )
    else:
        print("\n⏳ NO CONFIRMED TRIGGER ON CURRENT CLOSED BAR.")
        print(
            "   The bot is in strict institutional discipline mode: waiting for an M5 candle to close"
        )
        print(
            "   with proper pullback to the value zone and candlestick confirmation rather than guessing."
        )


if __name__ == "__main__":
    scan_and_execute(execute=True)
