import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import StrategyBacktester
from velarbot.container import ServiceContainer


def compound_run():
    c = ServiceContainer()
    c.mt5.connect()

    # 1.5% dynamic risk allocation
    tester = StrategyBacktester(1000.0)
    strat = c.strategies.get("Swing")
    pairs = ["USDJPY", "XAUUSD", "USOIL", "EURJPY", "EURUSD", "BTCUSD"]

    print("=" * 80)
    print(" VELARBOT MULTI-MONTH DEEP COMPOUNDING BENCHMARK (1.5% RISK)")
    print("=" * 80)

    total_net = 0.0
    for sym in pairs:
        spread = c.settings.catalog.spread(sym)
        # Fetch deepest available MT5 bars
        h1 = c.feed.candles(sym, "H1", 3000)
        m15 = c.feed.candles(sym, "M15", 6000)
        m5 = c.feed.candles(sym, "M5", 9000)

        res = tester.run_backtest(
            h1,
            m15,
            m5,
            strat,
            sym,
            risk_per_trade=0.015,
            commission_per_lot=0.0,
            spread=spread,
        )
        net = res.get("net_profit", 0.0)
        wr = res.get("win_rate", 0.0)
        pf = res.get("profit_factor", 0.0)
        dd = res.get("max_drawdown_pct", 0.0)
        trades = res.get("total_trades", 0)
        total_net += net
        print(
            f" {sym:<7} | Net: ${net:>+8.2f} | WR: {wr:>5.1f}% | PF: {pf:>4.2f} | DD: {dd:>4.1f}% | Trades: {trades:>3}"
        )

    print("-" * 80)
    print(f" TOTAL MULTI-MONTH COMPOUNDED PROFIT: ${total_net:>+8.2f}")
    print(
        f" ACCOUNT VALUE                      : ${1000.0 + total_net:>8.2f} (+{(total_net / 1000.0) * 100:.1f}%)"
    )
    print("=" * 80)


if __name__ == "__main__":
    compound_run()
