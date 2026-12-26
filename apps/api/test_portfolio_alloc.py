import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import StrategyBacktester
from velarbot.container import ServiceContainer


def run_portfolio():
    c = ServiceContainer()
    c.mt5.connect()
    tester = StrategyBacktester(1000.0)

    # Filtered Alpha Allocations (Only positive expectancy pairs & models):
    allocations = [
        ("USDJPY", "Swing"),
        ("XAUUSD", "Swing"),
        ("USOIL", "Swing"),
        ("EURJPY", "Swing"),
        ("EURUSD", "Swing"),
        ("BTCUSD", "Swing"),
    ]

    print("=" * 80)
    print(" VELARBOT OPTIMIZED ASSET-ALLOCATION PORTFOLIO ON REAL LIVE MT5 DATA")
    print("=" * 80)

    total_pnl = 0.0
    total_trades = 0
    total_wins = 0

    for sym, strat_name in allocations:
        spread = c.settings.catalog.spread(sym)
        h1 = c.feed.candles(sym, "H1", 2000)
        m15 = c.feed.candles(sym, "M15", 4000)
        m5 = c.feed.candles(sym, "M5", 6000)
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
        wins = res.get("wins", 0)
        dd = res.get("max_drawdown_pct", 0.0)

        total_pnl += net
        total_trades += trades
        total_wins += wins

        print(
            f" {sym:<7} | {strat_name:<16} | Net: ${net:>+8.2f} | WR: {wr:>5.1f}% | PF: {pf:>4.2f} | DD: {dd:>4.1f}% | Trades: {trades:>3}"
        )

    global_wr = (total_wins / total_trades * 100) if total_trades else 0
    print("-" * 80)
    print(f" TOTAL PORTFOLIO NET PROFIT : ${total_pnl:>+8.2f}")
    print(
        f" COMBINED PORTFOLIO RETURN  : {((total_pnl / 1000.0) * 100):>+8.1f}% on $1,000 Equity"
    )
    print(
        f" GLOBAL WIN RATE            : {global_wr:>8.1f}% ({total_wins} Wins / {total_trades - total_wins} Losses)"
    )
    print("=" * 80)


if __name__ == "__main__":
    run_portfolio()
