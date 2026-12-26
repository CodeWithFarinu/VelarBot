import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import StrategyBacktester
from velarbot.container import ServiceContainer


def run_compounded_monthly():
    c = ServiceContainer()
    c.mt5.connect()
    strat = c.strategies.get("Swing")

    symbols = ["USDJPY", "XAUUSD", "USOIL", "EURJPY", "EURUSD", "BTCUSD"]

    months_2025 = [
        (
            datetime(2025, 1, 1, tzinfo=timezone.utc),
            datetime(2025, 1, 31, 23, 59, 59, tzinfo=timezone.utc),
            "2025-01",
        ),
        (
            datetime(2025, 2, 1, tzinfo=timezone.utc),
            datetime(2025, 2, 28, 23, 59, 59, tzinfo=timezone.utc),
            "2025-02",
        ),
        (
            datetime(2025, 3, 1, tzinfo=timezone.utc),
            datetime(2025, 3, 31, 23, 59, 59, tzinfo=timezone.utc),
            "2025-03",
        ),
        (
            datetime(2025, 4, 1, tzinfo=timezone.utc),
            datetime(2025, 4, 30, 23, 59, 59, tzinfo=timezone.utc),
            "2025-04",
        ),
        (
            datetime(2025, 5, 1, tzinfo=timezone.utc),
            datetime(2025, 5, 31, 23, 59, 59, tzinfo=timezone.utc),
            "2025-05",
        ),
        (
            datetime(2025, 6, 1, tzinfo=timezone.utc),
            datetime(2025, 6, 30, 23, 59, 59, tzinfo=timezone.utc),
            "2025-06",
        ),
        (
            datetime(2025, 7, 1, tzinfo=timezone.utc),
            datetime(2025, 7, 31, 23, 59, 59, tzinfo=timezone.utc),
            "2025-07",
        ),
        (
            datetime(2025, 8, 1, tzinfo=timezone.utc),
            datetime(2025, 8, 31, 23, 59, 59, tzinfo=timezone.utc),
            "2025-08",
        ),
        (
            datetime(2025, 9, 1, tzinfo=timezone.utc),
            datetime(2025, 9, 30, 23, 59, 59, tzinfo=timezone.utc),
            "2025-09",
        ),
        (
            datetime(2025, 10, 1, tzinfo=timezone.utc),
            datetime(2025, 10, 31, 23, 59, 59, tzinfo=timezone.utc),
            "2025-10",
        ),
        (
            datetime(2025, 11, 1, tzinfo=timezone.utc),
            datetime(2025, 11, 30, 23, 59, 59, tzinfo=timezone.utc),
            "2025-11",
        ),
        (
            datetime(2025, 12, 1, tzinfo=timezone.utc),
            datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc),
            "2025-12",
        ),
    ]

    current_balance = 1000.0

    print("=" * 95)
    print(
        " 2025 MONTHLY COMPOUNDING AUDIT (STARTING BALANCE $1,000, 1.5% DYNAMIC SIZING)"
    )
    print("=" * 95)
    print(
        f" {'Month':<8} | {'Start Balance':>14} | {'Monthly Net ($)':>16} | {'Return (%)':>12} | {'End Balance':>14} | {'$700 Target'}"
    )
    print("-" * 95)

    total_withdrawn_or_grown = 0.0

    for d_from, d_to, label in months_2025:
        # Evaluate month across all symbols with current balance
        month_pnl = 0.0
        start_bal = current_balance

        for sym in symbols:
            spread = c.settings.catalog.spread(sym)
            try:
                h4 = c.feed.candles_range(sym, "H4", d_from, d_to)
                h1 = c.feed.candles_range(sym, "H1", d_from, d_to)
                m15 = c.feed.candles_range(sym, "M15", d_from, d_to)

                # Divide allocation across basket
                tester = StrategyBacktester(start_bal / len(symbols))
                res = tester.run_backtest(
                    df_h1=h4,
                    df_m15=h1,
                    df_m5=m15,
                    strategy=strat,
                    symbol=sym,
                    risk_per_trade=0.015,
                    commission_per_lot=0.0,
                    spread=spread,
                )
                month_pnl += res.get("net_profit", 0.0)
            except Exception as e:
                pass

        end_bal = start_bal + month_pnl
        ret_pct = (month_pnl / start_bal) * 100 if start_bal > 0 else 0
        hit = (
            "ACHIEVED ($700+)"
            if month_pnl >= 700.0
            else (f"${month_pnl:.2f} ({ret_pct:.1f}%)")
        )
        print(
            f" {label:<8} | ${start_bal:>13.2f} | ${month_pnl:>+15.2f} | {ret_pct:>+11.1f}% | ${end_bal:>13.2f} | {hit}"
        )
        current_balance = max(end_bal, 100.0)

    print("-" * 95)
    print(f" FINAL COMPOUNDED CAPITAL AT END OF 2025: ${current_balance:>12.2f}")
    print(
        f" TOTAL COMPOUNDED GROWTH                 : {((current_balance - 1000.0) / 1000.0) * 100:>11.1f}%"
    )
    print("=" * 95)


if __name__ == "__main__":
    run_compounded_monthly()
