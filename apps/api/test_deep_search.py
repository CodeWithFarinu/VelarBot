import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import StrategyBacktester
from velarbot.container import ServiceContainer


def deep_search():
    c = ServiceContainer()
    c.mt5.connect()
    tester = StrategyBacktester(1000.0)

    symbols = [
        "XAUUSD",
        "EURUSD",
        "GBPUSD",
        "USDJPY",
        "GBPJPY",
        "EURJPY",
        "BTCUSD",
        "ETHUSD",
        "US30",
        "USOIL",
    ]
    strategies = ["Swing", "TrendFollowing"]

    print("=" * 85)
    print(" VELARBOT MULTI-ASSET ALPHA MATRIX (REAL LIVE MT5 TICKS)")
    print("=" * 85)
    print(
        f" {'Symbol':<8} | {'Strategy':<16} | {'Net PnL':>9} | {'WR':>6} | {'PF':>5} | {'MaxDD':>6} | {'Trades':>6}"
    )
    print("-" * 85)

    positive_allocations = []

    for sym in symbols:
        try:
            spread = c.settings.catalog.spread(sym)
            h1 = c.feed.candles(sym, "H1", 2000)
            m15 = c.feed.candles(sym, "M15", 4000)
            m5 = c.feed.candles(sym, "M5", 6000)

            for strat_name in strategies:
                strat = c.strategies.get(strat_name)
                res = tester.run_backtest(
                    df_h1=h1,
                    df_m15=m15,
                    df_m5=m5,
                    strategy=strat,
                    symbol=sym,
                    commission_per_lot=0.0,
                    spread=spread,
                )

                net = res.get("net_profit", 0.0)
                wr = res.get("win_rate", 0.0)
                pf = res.get("profit_factor", 0.0)
                trades = res.get("total_trades", 0)
                dd = res.get("max_drawdown_pct", 0.0)

                star = "★" if net > 20.0 and pf >= 1.15 else " "
                print(
                    f"{star}{sym:<8} | {strat_name:<16} | ${net:>+8.2f} | {wr:>5.1f}% | {pf:>5.2f} | {dd:>5.1f}% | {trades:>6}"
                )

                if net > 0 and pf > 1.05 and trades >= 10:
                    positive_allocations.append(
                        (sym, strat_name, net, wr, pf, dd, trades)
                    )
        except Exception as e:
            print(f" {sym:<8} | ERROR: {e}")

    print("=" * 85)
    print(" TOP PERFORMING EDGES (EXPECTANCY > 0):")
    total_opt_pnl = 0.0
    for sym, strat_name, net, wr, pf, dd, trades in positive_allocations:
        total_opt_pnl += net
        print(
            f" -> {sym:<7} + {strat_name:<15}: Net ${net:>+8.2f} | PF: {pf:.2f} | WR: {wr:.1f}%"
        )
    print(
        f" TOTAL COMPOSITE EDGE PROFIT: ${total_opt_pnl:>+8.2f} (+{(total_opt_pnl / 1000.0) * 100:.1f}%)"
    )
    print("=" * 85)


if __name__ == "__main__":
    deep_search()
