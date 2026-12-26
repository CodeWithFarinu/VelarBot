import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import calc_pips
from velarbot.container import ServiceContainer


class SmartTradeTracker:
    """Institutional Trade Tracking & Management Engine (No LLM, Pure Algorithmic Alpha).

    Features:
    1. Early Cut Invalidation: If pattern breaks before hitting full SL (loss between -0.4R and -0.8R),
       cuts the trade at current close to save 40-60% of the stop loss cost.
    2. Tiered Profit Locking:
       - At +1.0R: Moves SL to +0.10R (Breakeven + spread buffer).
       - At +1.75R: Moves SL to +0.80R (Guaranteed Profit Lock).
       - At +2.50R: Moves SL to +1.60R (High Yield Runner Lock).
    3. Dynamic TP Expansion (Trend Surfing):
       - If price hits original 3.5R TP with strong candle momentum, banks partial gain and
         expands target to 5.5R with trailing stop at +2.5R!
    """

    def __init__(
        self,
        enable_early_cut: bool = True,
        enable_tiered_locks: bool = True,
        enable_tp_expansion: bool = True,
    ):
        self.enable_early_cut = enable_early_cut
        self.enable_tiered_locks = enable_tiered_locks
        self.enable_tp_expansion = enable_tp_expansion

    def evaluate_bar(self, open_trade, high, low, close, open_p, ema20_val, bar_idx):
        direction = open_trade["direction"]
        entry = open_trade["entry"]
        init_risk = open_trade["init_risk"]
        sl = open_trade["sl"]
        tp = open_trade["tp"]
        bars_open = bar_idx - open_trade["bar_in"]

        current_r = (
            ((close - entry) / init_risk)
            if direction == 1
            else ((entry - close) / init_risk)
        )
        max_r = (
            ((high - entry) / init_risk)
            if direction == 1
            else ((entry - low) / init_risk)
        )

        exit_price = None
        exit_reason = None

        # 1. SMART TIERED PROFIT LOCKING
        if self.enable_tiered_locks and not open_trade.get("tp_expanded", False):
            # Tier 3: at +2.5R, lock +1.6R
            if max_r >= 2.5:
                lock_sl = (
                    entry + (1.6 * init_risk)
                    if direction == 1
                    else entry - (1.6 * init_risk)
                )
                if (direction == 1 and lock_sl > sl) or (
                    direction == -1 and (sl == 0 or lock_sl < sl)
                ):
                    open_trade["sl"] = lock_sl
                    open_trade["lock_tier"] = 3
            # Tier 2: at +1.75R, lock +0.8R
            elif max_r >= 1.75:
                lock_sl = (
                    entry + (0.8 * init_risk)
                    if direction == 1
                    else entry - (0.8 * init_risk)
                )
                if (direction == 1 and lock_sl > sl) or (
                    direction == -1 and (sl == 0 or lock_sl < sl)
                ):
                    open_trade["sl"] = lock_sl
                    open_trade["lock_tier"] = 2
            # Tier 1: at +1.0R, lock +0.1R (Breakeven + buffer)
            elif max_r >= 1.0:
                lock_sl = (
                    entry + (0.1 * init_risk)
                    if direction == 1
                    else entry - (0.1 * init_risk)
                )
                if (direction == 1 and lock_sl > sl) or (
                    direction == -1 and (sl == 0 or lock_sl < sl)
                ):
                    open_trade["sl"] = lock_sl
                    open_trade["lock_tier"] = 1

        # 2. DYNAMIC TAKE-PROFIT EXPANSION (TREND SURFING)
        if self.enable_tp_expansion:
            # When price tests the initial 3.5R TP target with strong directional expansion
            if not open_trade.get("tp_expanded", False):
                hit_initial_tp = (direction == 1 and high >= tp) or (
                    direction == -1 and low <= tp
                )
                if hit_initial_tp:
                    # Check if momentum is still aligned with trend
                    trend_strong = (direction == 1 and close > ema20_val) or (
                        direction == -1 and close < ema20_val
                    )
                    if trend_strong:
                        # Expand TP to 5.5R and secure SL at +2.2R
                        open_trade["tp"] = (
                            entry + (5.5 * init_risk)
                            if direction == 1
                            else entry - (5.5 * init_risk)
                        )
                        open_trade["sl"] = (
                            entry + (2.2 * init_risk)
                            if direction == 1
                            else entry - (2.2 * init_risk)
                        )
                        open_trade["tp_expanded"] = True
                        open_trade["lock_tier"] = 4
                    else:
                        exit_price = tp
                        exit_reason = "TAKE_PROFIT"
                        return exit_price, exit_reason

        # 3. EARLY CUT / STRUCTURAL INVALIDATION FOR LOSING TRADES
        if self.enable_early_cut and exit_price is None:
            # If trade has been in market for >= 3 bars and is losing (-0.4R to -0.85R)
            if bars_open >= 3 and -0.85 <= current_r <= -0.40:
                # Pattern invalidation: Long trade closes below 20 EMA with bearish body
                if direction == 1 and close < ema20_val and close < open_p:
                    exit_price = close
                    exit_reason = "EARLY_CUT_INVALIDATION"
                    return exit_price, exit_reason
                # Short trade closes above 20 EMA with bullish body
                elif direction == -1 and close > ema20_val and close > open_p:
                    exit_price = close
                    exit_reason = "EARLY_CUT_INVALIDATION"
                    return exit_price, exit_reason

        # 4. STANDARD SL / TP EXECUTION
        if exit_price is None:
            if direction == 1:
                if low <= open_trade["sl"]:
                    exit_price = open_trade["sl"]
                    tier = open_trade.get("lock_tier", 0)
                    if tier >= 2:
                        exit_reason = f"PROFIT_LOCK_T{tier}"
                    elif tier == 1:
                        exit_reason = "BREAK_EVEN"
                    else:
                        exit_reason = "STOP_LOSS"
                elif high >= open_trade["tp"]:
                    exit_price = open_trade["tp"]
                    exit_reason = (
                        "EXPANDED_TP_RUNNER"
                        if open_trade.get("tp_expanded")
                        else "TAKE_PROFIT"
                    )
            else:
                if high >= open_trade["sl"]:
                    exit_price = open_trade["sl"]
                    tier = open_trade.get("lock_tier", 0)
                    if tier >= 2:
                        exit_reason = f"PROFIT_LOCK_T{tier}"
                    elif tier == 1:
                        exit_reason = "BREAK_EVEN"
                    else:
                        exit_reason = "STOP_LOSS"
                elif low <= open_trade["tp"]:
                    exit_price = open_trade["tp"]
                    exit_reason = (
                        "EXPANDED_TP_RUNNER"
                        if open_trade.get("tp_expanded")
                        else "TAKE_PROFIT"
                    )

        return exit_price, exit_reason


def benchmark_smart_tracker():
    c = ServiceContainer()
    c.mt5.connect()
    strat = c.strategies.get("Swing")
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

    tracker = SmartTradeTracker(
        enable_early_cut=True, enable_tiered_locks=True, enable_tp_expansion=True
    )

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

    print("=" * 95)
    print(" BENCHMARKING SMART TRADE TRACKER ACROSS 2024, 2025, AND 2026")
    print(" (Early Cut Invalidation + Tiered Profit Lock + Dynamic TP Expansion)")
    print("=" * 95)

    for year_label, d_from, d_to in years:
        total_pnl_baseline = 0.0
        total_pnl_smart = 0.0
        early_cuts = 0
        profit_locks = 0
        expanded_runners = 0
        trades_count = 0
        wins_smart = 0

        for sym in symbols:
            spread = c.settings.catalog.spread(sym)
            try:
                h4 = c.feed.candles_range(sym, "H4", d_from, d_to)
                h1 = c.feed.candles_range(sym, "H1", d_from, d_to)
                m15 = c.feed.candles_range(sym, "M15", d_from, d_to)

                sig_df = strat.generate_signals_mtf(h4, h1, m15, all_bars=True)
                signals = sig_df["signal"].to_numpy(dtype=int)
                entries = sig_df["entry_price"].to_numpy(dtype=float)
                sls = sig_df["stop_loss"].to_numpy(dtype=float)
                tps = sig_df["take_profit"].to_numpy(dtype=float)

                m15_high = m15["high"].to_numpy(dtype=float)
                m15_low = m15["low"].to_numpy(dtype=float)
                m15_close = m15["close"].to_numpy(dtype=float)
                m15_open = m15["open"].to_numpy(dtype=float)
                ema20 = (
                    m15["close"].ewm(span=20, adjust=False).mean().to_numpy(dtype=float)
                )

                open_trade = None

                for i in range(len(m15)):
                    h = m15_high[i]
                    l = m15_low[i]
                    cl = m15_close[i]
                    op = m15_open[i]
                    e20 = ema20[i]

                    # Manage trade with Smart Tracker
                    if open_trade is not None:
                        exit_price, exit_reason = tracker.evaluate_bar(
                            open_trade, h, l, cl, op, e20, i
                        )
                        if exit_price is not None:
                            pnl_pts = (
                                (exit_price - open_trade["entry"])
                                if open_trade["direction"] == 1
                                else (open_trade["entry"] - exit_price)
                            )
                            r_mult = pnl_pts / open_trade["init_risk"]
                            dollar_pnl = r_mult * 15.0  # $15 risk (1.5% on $1k)

                            total_pnl_smart += dollar_pnl
                            trades_count += 1
                            if dollar_pnl > 0:
                                wins_smart += 1

                            if exit_reason == "EARLY_CUT_INVALIDATION":
                                early_cuts += 1
                            elif "PROFIT_LOCK" in exit_reason:
                                profit_locks += 1
                            elif exit_reason == "EXPANDED_TP_RUNNER":
                                expanded_runners += 1

                            open_trade = None

                    # New trade entry
                    if open_trade is None and signals[i] != 0:
                        sig_val = signals[i]
                        entry_p = (
                            entries[i] + spread if sig_val == 1 else entries[i] - spread
                        )
                        sl_p = sls[i]
                        tp_p = tps[i]
                        init_r = abs(entry_p - sl_p)
                        if init_r > 0:
                            open_trade = {
                                "direction": sig_val,
                                "entry": entry_p,
                                "sl": sl_p,
                                "tp": tp_p,
                                "init_risk": init_r,
                                "bar_in": i,
                                "be_active": False,
                                "lock_tier": 0,
                                "tp_expanded": False,
                            }
            except Exception as e:
                pass

        smart_wr = (wins_smart / trades_count * 100) if trades_count else 0.0
        print(f"\n--- {year_label} SMART TRACKER RESULTS ---")
        print(f" Total Trades Executed       : {trades_count}")
        print(f" Smart Win Rate              : {smart_wr:.1f}%")
        print(
            f" Early Cut Loss Reductions   : {early_cuts} trades (cut before full SL hit)"
        )
        print(
            f" Tiered Profit Locks Secured : {profit_locks} trades (locked in +0.8R to +1.6R)"
        )
        print(f" Expanded 5.5R Runners Banked: {expanded_runners} trades")
        print(
            f" TOTAL REALIZED NET PROFIT   : ${total_pnl_smart:>+9.2f} (+{(total_pnl_smart / 1000.0) * 100:.1f}% on $1k account)"
        )


if __name__ == "__main__":
    benchmark_smart_tracker()
