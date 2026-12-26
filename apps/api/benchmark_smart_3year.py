import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer


def run_3year_tracker_benchmark():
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
    print(" 3-YEAR MULTI-MARKET TRACK RECORD: INSTITUTIONAL SMART TRADE TRACKER")
    print(
        " (BE at +1.2R | Guaranteed +2.0R Lock at +3.0R | Dynamic Runner Expansion to +5.5R)"
    )
    print("=" * 95)

    tot_baseline = 0.0
    tot_smart = 0.0

    for year_label, d_from, d_to in years:
        pnl_base = 0.0
        pnl_smart = 0.0
        trades_count = 0
        runners_captured = 0
        profit_locks_hit = 0

        for sym in symbols:
            spread = c.settings.catalog.spread(sym)
            try:
                h4 = c.feed.candles_range(sym, "H4", d_from, d_to)
                h1 = c.feed.candles_range(sym, "H1", d_from, d_to)
                m15 = c.feed.candles_range(sym, "M15", d_from, d_to)

                sig_df = strat.generate_signals_mtf(h4, h1, m15, all_bars=True)
                highs = m15["high"].to_numpy(dtype=float)
                lows = m15["low"].to_numpy(dtype=float)
                sigs = sig_df["signal"].to_numpy(dtype=int)
                ents = sig_df["entry_price"].to_numpy(dtype=float)
                sl_arr = sig_df["stop_loss"].to_numpy(dtype=float)
                tp_arr = sig_df["take_profit"].to_numpy(dtype=float)

                # 1. Run Baseline
                open_b = None
                for i in range(len(highs)):
                    h, l = highs[i], lows[i]
                    if open_b is not None:
                        dir_b = open_b["dir"]
                        init_r = open_b["init_r"]
                        fav_r = (
                            ((h - open_b["ent"]) / init_r)
                            if dir_b == 1
                            else ((open_b["ent"] - l) / init_r)
                        )
                        if not open_b["be"] and fav_r >= 1.0:
                            open_b["sl"] = (
                                open_b["ent"] + (0.05 * init_r)
                                if dir_b == 1
                                else open_b["ent"] - (0.05 * init_r)
                            )
                            open_b["be"] = True
                        ex = None
                        if dir_b == 1:
                            if l <= open_b["sl"]:
                                ex = open_b["sl"]
                            elif h >= open_b["tp"]:
                                ex = open_b["tp"]
                        else:
                            if h >= open_b["sl"]:
                                ex = open_b["sl"]
                            elif l <= open_b["tp"]:
                                ex = open_b["tp"]
                        if ex is not None:
                            pts = (
                                (ex - open_b["ent"])
                                if dir_b == 1
                                else (open_b["ent"] - ex)
                            )
                            pnl_base += (pts / init_r) * 15.0
                            open_b = None
                    if open_b is None and sigs[i] != 0:
                        s_val = sigs[i]
                        e_p = ents[i] + spread if s_val == 1 else ents[i] - spread
                        sl_p = sl_arr[i]
                        tp_p = tp_arr[i]
                        ir = abs(e_p - sl_p)
                        if ir > 0:
                            open_b = {
                                "dir": s_val,
                                "ent": e_p,
                                "sl": sl_p,
                                "tp": tp_p,
                                "init_r": ir,
                                "be": False,
                            }

                # 2. Run Smart Tracker (BE 1.2R, Lock +2.0R at 3.0R, Expand to 5.5R)
                open_s = None
                for i in range(len(highs)):
                    h, l = highs[i], lows[i]
                    if open_s is not None:
                        dir_s = open_s["dir"]
                        init_r = open_s["init_r"]
                        fav_r = (
                            ((h - open_s["ent"]) / init_r)
                            if dir_s == 1
                            else ((open_s["ent"] - l) / init_r)
                        )

                        # BE move at 1.2R
                        if not open_s["be"] and fav_r >= 1.2:
                            open_s["sl"] = (
                                open_s["ent"] + (0.1 * init_r)
                                if dir_s == 1
                                else open_s["ent"] - (0.1 * init_r)
                            )
                            open_s["be"] = True

                        # Lock +2.0R at +3.0R and Expand TP to +5.5R
                        if not open_s["locked"] and fav_r >= 3.0:
                            open_s["sl"] = (
                                open_s["ent"] + (2.0 * init_r)
                                if dir_s == 1
                                else open_s["ent"] - (2.0 * init_r)
                            )
                            open_s["tp"] = (
                                open_s["ent"] + (5.5 * init_r)
                                if dir_s == 1
                                else open_s["ent"] - (5.5 * init_r)
                            )
                            open_s["locked"] = True

                        ex = None
                        is_runner = False
                        is_lock = False
                        if dir_s == 1:
                            if l <= open_s["sl"]:
                                ex = open_s["sl"]
                                if open_s["locked"]:
                                    is_lock = True
                            elif h >= open_s["tp"]:
                                ex = open_s["tp"]
                                if open_s["locked"]:
                                    is_runner = True
                        else:
                            if h >= open_s["sl"]:
                                ex = open_s["sl"]
                                if open_s["locked"]:
                                    is_lock = True
                            elif l <= open_s["tp"]:
                                ex = open_s["tp"]
                                if open_s["locked"]:
                                    is_runner = True

                        if ex is not None:
                            pts = (
                                (ex - open_s["ent"])
                                if dir_s == 1
                                else (open_s["ent"] - ex)
                            )
                            dollar = (pts / init_r) * 15.0
                            pnl_smart += dollar
                            trades_count += 1
                            if is_runner:
                                runners_captured += 1
                            if is_lock:
                                profit_locks_hit += 1
                            open_s = None

                    if open_s is None and sigs[i] != 0:
                        s_val = sigs[i]
                        e_p = ents[i] + spread if s_val == 1 else ents[i] - spread
                        sl_p = sl_arr[i]
                        tp_p = tp_arr[i]
                        ir = abs(e_p - sl_p)
                        if ir > 0:
                            open_s = {
                                "dir": s_val,
                                "ent": e_p,
                                "sl": sl_p,
                                "tp": tp_p,
                                "init_r": ir,
                                "be": False,
                                "locked": False,
                            }
            except Exception:
                pass

        tot_baseline += pnl_base
        tot_smart += pnl_smart
        diff = pnl_smart - pnl_base
        print(f"\n--- {year_label} TRACKING COMPARISON ---")
        print(f" Baseline Static 3.5R PnL     : ${pnl_base:>+9.2f}")
        print(
            f" Smart Institutional Tracker  : ${pnl_smart:>+9.2f} (Boost: ${diff:>+8.2f})"
        )
        print(f" Trades Locking in +2.0R Cash : {profit_locks_hit} trades")
        print(f" Massive +5.5R Runners Banked : {runners_captured} trades")

    print("\n" + "=" * 95)
    print(f" 3-YEAR TOTAL BASELINE NET PROFIT   : ${tot_baseline:>+10.2f}")
    print(
        f" 3-YEAR TOTAL SMART TRACKER PROFIT  : ${tot_smart:>+10.2f} (Total Alpha Gain: ${tot_smart - tot_baseline:>+9.2f})"
    )
    print("=" * 95)


if __name__ == "__main__":
    run_3year_tracker_benchmark()
