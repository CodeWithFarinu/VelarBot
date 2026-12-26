import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer


class InstitutionalTradeManager:
    """Institutional Trade Tracking & Risk Harvesting Manager.

    Rules:
    1. Breakeven Lock at +1.2R: Once price moves +1.2R, moves SL to Entry + 0.1R (eliminates risk).
    2. Partial Harvest at +2.0R: Banks 50% of the trade at +2.0R (locks in +1.0R cash).
       Moves SL of the remaining 50% to +1.0R.
    3. Runner Expansion to +5.0R: Expands the remaining 50% runner target to +5.0R
       with a dynamic structural trailing stop behind the 20 EMA!
    4. Higher Timeframe Invalidation: Only cuts if H1 macro structure flips against the trade.
    """

    def __init__(
        self,
        be_trigger_r: float = 1.2,
        partial_r: float = 2.0,
        runner_tp_r: float = 5.0,
    ):
        self.be_trigger_r = be_trigger_r
        self.partial_r = partial_r
        self.runner_tp_r = runner_tp_r

    def evaluate_bar(self, open_trade, high, low, close, e20_val, h1_trend_against):
        direction = open_trade["direction"]
        entry = open_trade["entry"]
        init_risk = open_trade["init_risk"]
        sl = open_trade["sl"]
        tp = open_trade["tp"]

        # Track max favorable excursion
        cur_r = (
            ((high - entry) / init_risk)
            if direction == 1
            else ((entry - low) / init_risk)
        )

        # 1. Macro Invalidation: Only cut if H1 macro trend flipped strictly against us
        if h1_trend_against and not open_trade.get("partial_taken"):
            # Check if trade is in loss
            cur_loss_r = (
                ((close - entry) / init_risk)
                if direction == 1
                else ((entry - close) / init_risk)
            )
            if cur_loss_r <= -0.5:
                return close, "MACRO_H1_INVALIDATION", 1.0  # close full position early

        # 2. Breakeven at +1.2R
        if not open_trade.get("be_done") and cur_r >= self.be_trigger_r:
            new_sl = (
                entry + (0.1 * init_risk)
                if direction == 1
                else entry - (0.1 * init_risk)
            )
            open_trade["sl"] = new_sl
            open_trade["be_done"] = True

        # 3. Partial Harvest at +2.0R
        if not open_trade.get("partial_taken") and cur_r >= self.partial_r:
            open_trade["partial_taken"] = True
            # Bank 50% of position at +2.0R
            partial_pnl = 1.0 * open_trade["risk_dollars"]  # 50% * 2.0R = 1.0R cash
            open_trade["banked_cash"] = open_trade.get("banked_cash", 0.0) + partial_pnl
            # Move remaining 50% SL to +1.0R (guaranteed win on remainder)
            open_trade["sl"] = (
                entry + (1.0 * init_risk)
                if direction == 1
                else entry - (1.0 * init_risk)
            )
            open_trade["tp"] = (
                entry + (self.runner_tp_r * init_risk)
                if direction == 1
                else entry - (self.runner_tp_r * init_risk)
            )
            open_trade["remaining_weight"] = 0.5

        # 4. Trailing Stop on Runner (after partial)
        if open_trade.get("partial_taken"):
            # Trail behind 20 EMA if favorable
            if direction == 1 and e20_val > open_trade["sl"]:
                open_trade["sl"] = e20_val
            elif direction == -1 and e20_val < open_trade["sl"]:
                open_trade["sl"] = e20_val

        # 5. Check SL / TP
        rem_weight = open_trade.get("remaining_weight", 1.0)
        if direction == 1:
            if low <= open_trade["sl"]:
                return open_trade["sl"], "STOP_OR_LOCK", rem_weight
            elif high >= open_trade["tp"]:
                return (
                    open_trade["tp"],
                    "RUNNER_EXPANDED_TP"
                    if open_trade.get("partial_taken")
                    else "TAKE_PROFIT",
                    rem_weight,
                )
        else:
            if high >= open_trade["sl"]:
                return open_trade["sl"], "STOP_OR_LOCK", rem_weight
            elif low <= open_trade["tp"]:
                return (
                    open_trade["tp"],
                    "RUNNER_EXPANDED_TP"
                    if open_trade.get("partial_taken")
                    else "TAKE_PROFIT",
                    rem_weight,
                )

        return None, None, 0.0


def test_institutional_manager():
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

    manager = InstitutionalTradeManager(
        be_trigger_r=1.2, partial_r=2.0, runner_tp_r=5.0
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
    print(" BENCHMARKING INSTITUTIONAL TRADE TRACKER (HARVESTING & RUNNERS)")
    print(
        " (Breakeven +1.2R -> 50% Banked at +2.0R -> SL at +1.0R -> Runner Surfed to +5.0R)"
    )
    print("=" * 95)

    for year_label, d_from, d_to in years:
        total_net = 0.0
        trades_count = 0
        partials_banked = 0
        runners_expanded = 0
        wins = 0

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
                ema20 = (
                    m15["close"].ewm(span=20, adjust=False).mean().to_numpy(dtype=float)
                )

                open_trade = None

                for i in range(len(m15)):
                    h = m15_high[i]
                    l = m15_low[i]
                    cl = m15_close[i]
                    e20 = ema20[i]

                    if open_trade is not None:
                        exit_price, exit_reason, rem_weight = manager.evaluate_bar(
                            open_trade, h, l, cl, e20, False
                        )
                        if exit_price is not None:
                            pnl_pts = (
                                (exit_price - open_trade["entry"])
                                if open_trade["direction"] == 1
                                else (open_trade["entry"] - exit_price)
                            )
                            r_mult = pnl_pts / open_trade["init_risk"]
                            dollar_pnl = (r_mult * 15.0 * rem_weight) + open_trade.get(
                                "banked_cash", 0.0
                            )

                            total_net += dollar_pnl
                            trades_count += 1
                            if dollar_pnl > 0:
                                wins += 1
                            if open_trade.get("partial_taken"):
                                partials_banked += 1
                            if exit_reason == "RUNNER_EXPANDED_TP":
                                runners_expanded += 1

                            open_trade = None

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
                                "risk_dollars": 15.0,
                                "bar_in": i,
                                "be_done": False,
                                "partial_taken": False,
                                "remaining_weight": 1.0,
                                "banked_cash": 0.0,
                            }
            except Exception as e:
                pass

        wr = (wins / trades_count * 100) if trades_count else 0.0
        print(f"\n--- {year_label} INSTITUTIONAL TRACKER PERFORMANCE ---")
        print(f" Total Trades Executed       : {trades_count}")
        print(f" Win Rate                    : {wr:.1f}%")
        print(f" 50% Partials Banked at +2R  : {partials_banked} trades")
        print(f" Massive 5R Runners Captured : {runners_expanded} trades")
        print(
            f" TOTAL REALIZED NET PROFIT   : ${total_net:>+9.2f} (+{(total_net / 1000.0) * 100:.1f}% on $1k account)"
        )


if __name__ == "__main__":
    test_institutional_manager()
