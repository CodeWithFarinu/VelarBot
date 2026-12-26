"""Institutional Multi-Pair & Multi-Strategy Benchmark CLI.

Evaluates:
- Strategies: TrendFollowing, Breakout, SMC, Swing
- Instruments: XAUUSD, EURUSD, GBPUSD, USDJPY, GBPJPY, BTCUSD, US30
- Initial Capital: $1,000.00
- Risk per Trade: 1.0% ($10 risk / trade)
- Broker Model: JustMarkets Standard (Commission = $0.00 / lot, raw spread)
- Daily Circuit Breaker & Profit Cap: $12.50 daily target lock, 3% max loss
"""

import sys
from pathlib import Path

# Ensure package is on sys.path
_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import StrategyBacktester
from velarbot.container import ServiceContainer
from velarbot.web.routes.backtest_api import _prepare_backtest_candles


def run_benchmark():
    c = ServiceContainer()
    tester = StrategyBacktester(initial_balance=1000.0)

    symbols = ["XAUUSD", "EURUSD", "GBPUSD", "USDJPY", "GBPJPY", "BTCUSD", "US30"]
    strategies = ["TrendFollowing", "Swing", "SMC", "Breakout"]

    print("=" * 96)
    print(
        " VELARBOT MULTI-STRATEGY & MULTI-PAIR QUANTITATIVE BENCHMARK (JUSTMARKETS STANDARD)"
    )
    print(
        " Nominal Capital: $1,000.00 | Risk: 1.0% | Daily Target Lock: $12.50 | Comm: $0.00"
    )
    print("=" * 96)
    print(
        f"{'PAIR':<9} | {'STRATEGY':<15} | {'WIN RATE':<10} | {'TRADES':<8} | {'PROFIT FACTOR':<14} | {'NET PNL':<12} | {'MAX DD':<12}"
    )
    print("-" * 96)

    top_performer = None
    max_net = -999999

    for sym in symbols:
        spread = c.settings.catalog.spread(sym)
        # Fetch 30 days of data (or high-fidelity synthetic if offline)
        df_m5, df_m15, df_h1 = _prepare_backtest_candles(c, sym, 30, None, None)

        for strat_name in strategies:
            strat = c.strategies.get(strat_name)
            if strat is None:
                continue

            res = tester.run_backtest(
                df_h1=df_h1,
                df_m15=df_m15,
                df_m5=df_m5,
                strategy=strat,
                symbol=sym,
                risk_per_trade=0.01,
                spread=spread,
                commission_per_lot=0.0,
                target_period="daily",
                target_limit_type="dollars",
                target_limit_value=12.5,
                max_loss_limit_type="percent",
                max_loss_limit_value=3.0,
            )

            wr = f"{res.get('win_rate', 0.0):.1f}%"
            trades = str(res.get("total_trades", 0))
            pf = f"{res.get('profit_factor', 0.0):.2f}"
            net = res.get("net_profit", 0.0)
            net_str = f"${net:+.2f}"
            dd = f"{res.get('max_drawdown_pct', 0.0):.1f}%"

            if net > max_net:
                max_net = net
                top_performer = (
                    sym,
                    strat_name,
                    net,
                    res.get("win_rate", 0.0),
                    res.get("profit_factor", 0.0),
                )

            print(
                f"{sym:<9} | {strat_name:<15} | {wr:<10} | {trades:<8} | {pf:<14} | {net_str:<12} | {dd:<12}"
            )

    print("=" * 96)
    if top_performer:
        print(f" TOP ALPHA PERFORMER: {top_performer[0]} - {top_performer[1]}")
        print(
            f" Net Profit: ${top_performer[2]:+.2f} | Win Rate: {top_performer[3]:.1f}% | Profit Factor: {top_performer[4]:.2f}"
        )
    print("=" * 96)


if __name__ == "__main__":
    run_benchmark()
