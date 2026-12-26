import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import StrategyBacktester
from velarbot.container import ServiceContainer


def test_full_year_2025():
    c = ServiceContainer()
    c.mt5.connect()
    tester = StrategyBacktester(1000.0)
    strat = c.strategies.get("Swing")

    d_from = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    d_to = datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    symbols = ["USDJPY", "XAUUSD", "USOIL", "EURJPY", "EURUSD", "BTCUSD"]

    print("=" * 80)
    print(" TESTING FULL YEAR 2025 (JAN 1 - DEC 31, 2025) ON M15 EXECUTION")
    print("=" * 80)

    for sym in symbols:
        try:
            spread = c.settings.catalog.spread(sym)
            h1 = c.feed.candles_range(sym, "H1", d_from, d_to)
            m15 = c.feed.candles_range(sym, "M15", d_from, d_to)

            # Using M15 as entry timeframe (full 12 months available)
            res = tester.run_backtest(
                df_h1=h1,
                df_m15=m15,
                df_m5=m15,
                strategy=strat,
                symbol=sym,
                risk_per_trade=0.015,
                commission_per_lot=0.0,
                spread=spread,
            )
            net = res.get("net_profit", 0.0)
            wr = res.get("win_rate", 0.0)
            pf = res.get("profit_factor", 0.0)
            dd = res.get("max_drawdown_pct", 0.0)
            trades = res.get("total_trades", 0)
            print(
                f" {sym:<7} | Net: ${net:>+8.2f} | WR: {wr:>5.1f}% | PF: {pf:>4.2f} | DD: {dd:>4.1f}% | Trades: {trades:>3}"
            )
        except Exception as e:
            print(f" {sym:<7} | Error: {e}")


if __name__ == "__main__":
    test_full_year_2025()
