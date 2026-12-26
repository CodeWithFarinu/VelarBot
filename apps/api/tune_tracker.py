import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer


def run_grid():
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

    d_from = datetime(2024, 1, 1, tzinfo=timezone.utc)
    d_to = datetime(2024, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    # Load 2024 data once
    data = {}
    for sym in symbols:
        spread = c.settings.catalog.spread(sym)
        try:
            h4 = c.feed.candles_range(sym, "H4", d_from, d_to)
            h1 = c.feed.candles_range(sym, "H1", d_from, d_to)
            m15 = c.feed.candles_range(sym, "M15", d_from, d_to)
            sig_df = strat.generate_signals_mtf(h4, h1, m15, all_bars=True)
            data[sym] = {
                "spread": spread,
                "high": m15["high"].to_numpy(dtype=float),
                "low": m15["low"].to_numpy(dtype=float),
                "close": m15["close"].to_numpy(dtype=float),
                "sig": sig_df["signal"].to_numpy(dtype=int),
                "entries": sig_df["entry_price"].to_numpy(dtype=float),
                "sls": sig_df["stop_loss"].to_numpy(dtype=float),
                "tps": sig_df["take_profit"].to_numpy(dtype=float),
                "ema20": m15["close"]
                .ewm(span=20, adjust=False)
                .mean()
                .to_numpy(dtype=float),
            }
        except Exception:
            pass

    print("Data preloaded. Testing trade tracking configurations on 2024:")
    configs = [
        {
            "name": "Baseline (Full 3.5R, BE at 1.0R)",
            "be": 1.0,
            "lock_trigger": 99.0,
            "lock_r": 0.0,
            "tp_expand": False,
        },
        {
            "name": "Smart Profit Lock (BE at 1.0R -> Lock +1.0R at 2.0R -> TP 3.5R)",
            "be": 1.0,
            "lock_trigger": 2.0,
            "lock_r": 1.0,
            "tp_expand": False,
        },
        {
            "name": "Institutional Harvest (BE 1.0R -> Lock +1.5R at 2.5R -> Expand to 4.5R)",
            "be": 1.0,
            "lock_trigger": 2.5,
            "lock_r": 1.5,
            "tp_expand": True,
        },
        {
            "name": "Ultra Runner (BE 1.2R -> Lock +2.0R at 3.0R -> Expand to 5.5R)",
            "be": 1.2,
            "lock_trigger": 3.0,
            "lock_r": 2.0,
            "tp_expand": True,
        },
    ]

    for cfg in configs:
        total_pnl = 0.0
        trades_count = 0
        wins = 0

        for sym, d in data.items():
            spread = d["spread"]
            highs = d["high"]
            lows = d["low"]
            closes = d["close"]
            sigs = d["sig"]
            ents = d["entries"]
            sl_arr = d["sls"]
            tp_arr = d["tps"]

            open_trade = None

            for i in range(len(highs)):
                h = highs[i]
                l = lows[i]
                cl = closes[i]

                if open_trade is not None:
                    direction = open_trade["direction"]
                    entry = open_trade["entry"]
                    init_r = open_trade["init_risk"]
                    sl = open_trade["sl"]
                    tp = open_trade["tp"]

                    cur_fav_r = (
                        ((h - entry) / init_r)
                        if direction == 1
                        else ((entry - l) / init_r)
                    )

                    # BE move
                    if not open_trade["be_done"] and cur_fav_r >= cfg["be"]:
                        open_trade["sl"] = (
                            entry + (0.1 * init_r)
                            if direction == 1
                            else entry - (0.1 * init_r)
                        )
                        open_trade["be_done"] = True

                    # Profit Lock move
                    if not open_trade["locked"] and cur_fav_r >= cfg["lock_trigger"]:
                        open_trade["sl"] = (
                            entry + (cfg["lock_r"] * init_r)
                            if direction == 1
                            else entry - (cfg["lock_r"] * init_r)
                        )
                        open_trade["locked"] = True
                        if cfg["tp_expand"]:
                            open_trade["tp"] = (
                                entry + (4.5 * init_r)
                                if direction == 1
                                else entry - (4.5 * init_r)
                            )

                    exit_p = None
                    if direction == 1:
                        if l <= open_trade["sl"]:
                            exit_p = open_trade["sl"]
                        elif h >= open_trade["tp"]:
                            exit_p = open_trade["tp"]
                    else:
                        if h >= open_trade["sl"]:
                            exit_p = open_trade["sl"]
                        elif l <= open_trade["tp"]:
                            exit_p = open_trade["tp"]

                    if exit_p is not None:
                        pnl_pts = (
                            (exit_p - entry) if direction == 1 else (entry - exit_p)
                        )
                        r_mult = pnl_pts / init_r
                        dollar = r_mult * 15.0
                        total_pnl += dollar
                        trades_count += 1
                        if dollar > 0:
                            wins += 1
                        open_trade = None

                if open_trade is None and sigs[i] != 0:
                    sig_val = sigs[i]
                    entry_p = ents[i] + spread if sig_val == 1 else ents[i] - spread
                    sl_p = sl_arr[i]
                    tp_p = tp_arr[i]
                    init_r = abs(entry_p - sl_p)
                    if init_r > 0:
                        open_trade = {
                            "direction": sig_val,
                            "entry": entry_p,
                            "sl": sl_p,
                            "tp": tp_p,
                            "init_risk": init_r,
                            "be_done": False,
                            "locked": False,
                        }

        wr = (wins / trades_count * 100) if trades_count else 0.0
        print(
            f" {cfg['name']:<70} | Net PnL: ${total_pnl:>+8.2f} | WR: {wr:>5.1f}% | Trades: {trades_count}"
        )


if __name__ == "__main__":
    run_grid()
