import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import StrategyBacktester, calc_pips
from velarbot.container import ServiceContainer


def test_regime_enhancement():
    c = ServiceContainer()
    c.mt5.connect()
    strat = c.strategies.get("Swing")
    symbols = ["USDJPY", "XAUUSD", "USOIL", "EURJPY", "EURUSD", "BTCUSD"]

    d_from = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    d_to = datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    # Test with 2.0% risk per trade (standard aggressive growth sizing for $700 target on $1k account)
    tester = StrategyBacktester(1000.0)
    all_trades = []

    for sym in symbols:
        spread = c.settings.catalog.spread(sym)
        h4 = c.feed.candles_range(sym, "H4", d_from, d_to)
        h1 = c.feed.candles_range(sym, "H1", d_from, d_to)
        m15 = c.feed.candles_range(sym, "M15", d_from, d_to)

        res = tester.run_backtest(
            df_h1=h4,
            df_m15=h1,
            df_m5=m15,
            strategy=strat,
            symbol=sym,
            risk_per_trade=0.02,  # 2.0% per trade (institutional optimal Kelly)
            commission_per_lot=0.0,
            spread=spread,
        )
        for t in res.get("all_trades", []):
            t["symbol"] = sym
            t["dt"] = pd.to_datetime(t["time_out"])
            all_trades.append(t)

    df = pd.DataFrame(all_trades).sort_values("dt")
    df["month"] = df["dt"].dt.strftime("%Y-%m")

    print("=" * 80)
    print(" 2025 MONTHLY PERFORMANCE AT 2.0% POSITION SIZING")
    print("=" * 80)
    print(
        f" {'Month':<8} | {'Net PnL ($)':>12} | {'Return (%)':>12} | {'Win Rate':>9} | {'Pips':>10}"
    )
    print("-" * 80)
    tot_pnl = 0.0
    tot_pips = 0.0
    for m, grp in df.groupby("month"):
        pnl = grp["pnl"].sum()
        pips = grp["pips"].sum()
        wr = (len(grp[grp["pnl"] > 0]) / len(grp)) * 100
        tot_pnl += pnl
        tot_pips += pips
        hit = "★ TARGET REACHED" if pnl >= 700.0 else ""
        print(
            f" {m:<8} | ${pnl:>+11.2f} | {((pnl / 1000.0) * 100):>+11.1f}% | {wr:>8.1f}% | {pips:>+9.1f} {hit}"
        )
    print("-" * 80)
    print(
        f" TOTAL ANNUAL NET PROFIT: ${tot_pnl:>+11.2f} (+{((tot_pnl / 1000.0) * 100):.1f}%) | Total Pips: {tot_pips:>+10.1f}"
    )
    print("=" * 80)


if __name__ == "__main__":
    test_regime_enhancement()
