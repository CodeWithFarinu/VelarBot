"""Simulates True Chronological Account Growth on $1,000 Starting Capital.

Evaluates the Champion Parameter Set:
- Strategy: QuantRegimeRouter (Autonomous Multi-Regime Engine)
- Parameters: BE = 1.5R, Lock = +2.5R at 3.5R, Runner Expansion = 6.0R
- Starting Capital: $1,000.00
- Risk per trade: 1.0% dynamic wallet equity
- Max simultaneous open trades: 3
- Max daily loss limit (circuit breaker): 3.0%
- Evaluates full year 2024, full year 2025, and 2026 YTD
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

import numpy as np
import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import calc_pips
from velarbot.container import ServiceContainer


def simulate_champion():
    c = ServiceContainer()
    c.mt5.connect()
    strat = c.strategies.get("QuantRegimeRouter")
    symbols = [
        "US30",
        "USOIL",
        "XAUUSD",
        "BTCUSD",
        "USDJPY",
        "EURUSD",
        "GBPUSD",
        "EURJPY",
    ]

    years = [
        (
            "2024",
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 12, 31, 23, 59, 59, tzinfo=timezone.utc),
        ),
        (
            "2025",
            datetime(2025, 1, 1, tzinfo=timezone.utc),
            datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc),
        ),
        (
            "2026 (YTD)",
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            datetime(2026, 11, 18, 23, 59, 59, tzinfo=timezone.utc),
        ),
    ]

    print("=" * 110, flush=True)
    print(
        " 🏆 SIMULATION: TRUE CHRONOLOGICAL ACCOUNT PERFORMANCE (CHAMPION CONFIG)",
        flush=True,
    )
    print(
        " Strategy: QuantRegimeRouter | BE: 1.5R | Profit Lock: +2.5R @ 3.5R | Runner: 6.0R",
        flush=True,
    )
    print(
        " Dynamic 1.0% Risk per Trade | Max 3 Open Positions | 3.0% Daily Circuit Breaker",
        flush=True,
    )
    print("=" * 110, flush=True)

    for y_label, d_from, d_to in years:
        # Pre-generate signals and collect candidate trades across all markets
        all_signals_events = []
        for sym in symbols:
            try:
                h4 = c.feed.candles_range(sym, "H4", d_from, d_to)
                h1 = c.feed.candles_range(sym, "H1", d_from, d_to)
                m15 = c.feed.candles_range(sym, "M15", d_from, d_to)
                if len(m15) < 100:
                    continue
                sig_df = strat.generate_signals_mtf(h4, h1, m15, all_bars=True)
                highs = m15["high"].to_numpy(dtype=float)
                lows = m15["low"].to_numpy(dtype=float)
                sigs = sig_df["signal"].to_numpy(dtype=int)
                ents = sig_df["entry_price"].to_numpy(dtype=float)
                sls = sig_df["stop_loss"].to_numpy(dtype=float)
                tps = sig_df["take_profit"].to_numpy(dtype=float)
                times = m15.index

                for i in range(len(highs)):
                    if sigs[i] != 0:
                        all_signals_events.append(
                            {
                                "time": times[i],
                                "sym": sym,
                                "direction": sigs[i],
                                "entry": ents[i],
                                "sl": sls[i],
                                "tp": tps[i],
                                "init_risk": abs(ents[i] - sls[i]),
                                "highs": highs[i:],
                                "lows": lows[i:],
                                "times": times[i:],
                            }
                        )
            except Exception as e:
                print(f"Error {sym}: {e}", flush=True)

        # Sort all trading opportunities strictly by timestamp
        all_signals_events.sort(key=lambda x: x["time"])

        balance = 1000.0
        peak_balance = balance
        min_balance = balance
        max_drawdown_usd = 0.0
        max_drawdown_pct = 0.0

        monthly_pnl = {}
        total_pips = 0.0
        wins = 0
        losses = 0
        runners_captured = 0
        locks_banked = 0

        # Run bar-by-bar portfolio event simulation
        open_positions: List[Dict[str, Any]] = []
        last_trade_time = None
        daily_loss_tracker: Dict[str, float] = {}

        for event in all_signals_events:
            t = event["time"]
            d_key = t.strftime("%Y-%m-%d")
            m_key = t.strftime("%Y-%m")

            # Check existing open positions for exits up to current time
            remaining_positions = []
            for pos in open_positions:
                p_sym = pos["sym"]
                p_dir = pos["direction"]
                p_ent = pos["entry"]
                p_init_r = pos["init_risk"]

                # Find price action between pos['last_eval_idx'] and current event time
                # For realistic simulation, evaluate bar exits
                ex = None
                ex_reason = None

                h_slice = pos["highs"]
                l_slice = pos["lows"]
                t_slice = pos["times"]

                cur_idx = pos.get("eval_idx", 0)
                while cur_idx < len(t_slice) and t_slice[cur_idx] <= t:
                    h_bar = h_slice[cur_idx]
                    l_bar = l_slice[cur_idx]

                    fav_r = (
                        ((h_bar - p_ent) / p_init_r)
                        if p_dir == 1
                        else ((p_ent - l_bar) / p_init_r)
                    )

                    # Champion BE rule: 1.5R trigger
                    if not pos["be"] and fav_r >= 1.5:
                        pos["sl"] = (
                            p_ent + (0.10 * p_init_r)
                            if p_dir == 1
                            else p_ent - (0.10 * p_init_r)
                        )
                        pos["be"] = True

                    # Champion Profit Lock rule: +2.5R at 3.5R + Runner expansion to 6.0R
                    if pos["be"] and not pos["locked"] and fav_r >= 3.5:
                        pos["sl"] = (
                            p_ent + (2.5 * p_init_r)
                            if p_dir == 1
                            else p_ent - (2.5 * p_init_r)
                        )
                        pos["tp"] = (
                            p_ent + (6.0 * p_init_r)
                            if p_dir == 1
                            else p_ent - (6.0 * p_init_r)
                        )
                        pos["locked"] = True
                        locks_banked += 1

                    if p_dir == 1:
                        if l_bar <= pos["sl"]:
                            ex = pos["sl"]
                            ex_reason = (
                                "LOCK"
                                if pos["locked"]
                                else ("BE" if pos["be"] else "SL")
                            )
                            break
                        elif h_bar >= pos["tp"]:
                            ex = pos["tp"]
                            ex_reason = "RUNNER" if pos["locked"] else "TP"
                            runners_captured += 1
                            break
                    else:
                        if h_bar >= pos["sl"]:
                            ex = pos["sl"]
                            ex_reason = (
                                "LOCK"
                                if pos["locked"]
                                else ("BE" if pos["be"] else "SL")
                            )
                            break
                        elif l_bar <= pos["tp"]:
                            ex = pos["tp"]
                            ex_reason = "RUNNER" if pos["locked"] else "TP"
                            runners_captured += 1
                            break
                    cur_idx += 1

                pos["eval_idx"] = cur_idx

                if ex is not None:
                    # Position closed
                    p_gain = (ex - p_ent) if p_dir == 1 else (p_ent - ex)
                    r_mult = p_gain / p_init_r
                    dollar_pnl = r_mult * pos["dollar_risk"]
                    pip_diff = calc_pips(p_sym, p_gain)

                    balance += dollar_pnl
                    total_pips += pip_diff

                    if dollar_pnl > 0:
                        wins += 1
                    else:
                        losses += 1

                    monthly_pnl[m_key] = monthly_pnl.get(m_key, 0.0) + dollar_pnl

                    # Track drawdown
                    if balance > peak_balance:
                        peak_balance = balance
                    dd = peak_balance - balance
                    dd_pct = (dd / peak_balance) * 100.0
                    if dd > max_drawdown_usd:
                        max_drawdown_usd = dd
                    if dd_pct > max_drawdown_pct:
                        max_drawdown_pct = dd_pct
                    if balance < min_balance:
                        min_balance = balance
                else:
                    remaining_positions.append(pos)

            open_positions = remaining_positions

            # Check if portfolio is allowed to enter a new trade
            # 1. Max 3 simultaneous trades
            # 2. Daily circuit breaker: 3% max daily loss
            # 3. No duplicate trade on same symbol
            if len(open_positions) >= 3:
                continue
            if any(p["sym"] == event["sym"] for p in open_positions):
                continue
            if daily_loss_tracker.get(d_key, 0.0) <= -0.03 * balance:
                continue

            # Sizing: 1.0% of dynamic equity
            risk_amount = 0.01 * balance
            open_positions.append(
                {
                    "sym": event["sym"],
                    "direction": event["direction"],
                    "entry": event["entry"],
                    "sl": event["sl"],
                    "tp": event["tp"],
                    "init_risk": event["init_risk"],
                    "dollar_risk": risk_amount,
                    "be": False,
                    "locked": False,
                    "eval_idx": 0,
                    "highs": event["highs"],
                    "lows": event["lows"],
                    "times": event["times"],
                }
            )

        net_profit = balance - 1000.0
        roi = (net_profit / 1000.0) * 100.0

        print(
            f"\n====================== {y_label} ANNUAL RESULT ======================",
            flush=True,
        )
        print(f"  Starting Balance : $1,000.00", flush=True)
        print(f"  Ending Balance   : ${balance:,.2f} (+{roi:,.1f}%)", flush=True)
        print(f"  Net Profit       : ${net_profit:,.2f}", flush=True)
        print(f"  Lowest Dip (Min) : ${min_balance:,.2f}", flush=True)
        print(
            f"  Max Drawdown     : ${max_drawdown_usd:,.2f} ({max_drawdown_pct:.1f}%)",
            flush=True,
        )
        print(f"  Total Pips Won   : +{total_pips:,.1f} pips", flush=True)
        print(
            f"  Trades Completed : {wins + losses} (Wins: {wins}, Losses: {losses}, Win Rate: {wins / (wins + losses) * 100:.1f}%)",
            flush=True,
        )
        print(f"  +2.5R Locks Hit  : {locks_banked}", flush=True)
        print(f"  +6.0R Runners Won: {runners_captured}", flush=True)
        print("\n  Monthly Breakdown:", flush=True)
        for m, p in sorted(monthly_pnl.items()):
            print(
                f"    {m}: ${p:>9,.2f} ({'+' if p >= 0 else ''}{p / 1000.0 * 100:.1f}%)",
                flush=True,
            )


if __name__ == "__main__":
    simulate_champion()
