import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import StrategyBacktester, calc_pips
from velarbot.container import ServiceContainer


def run_2024_audit_with_us30():
    c = ServiceContainer()
    c.mt5.connect()
    tester = StrategyBacktester(1000.0)
    strat = c.strategies.get("Swing")

    d_from = datetime(2024, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    d_to = datetime(2024, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    # Markets including US30 and USOIL (WTI.m)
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

    print("=" * 85)
    print(" 2024 FULL YEAR PERFORMANCE AUDIT (INCLUDING US30 & USOIL/WTI)")
    print("=" * 85)

    all_trades = []

    for sym in symbols:
        spread = c.settings.catalog.spread(sym)
        try:
            h4 = c.feed.candles_range(sym, "H4", d_from, d_to)
            h1 = c.feed.candles_range(sym, "H1", d_from, d_to)
            m15 = c.feed.candles_range(sym, "M15", d_from, d_to)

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

            sym_trades = res.get("all_trades", res.get("trades", []))
            for t in sym_trades:
                t["symbol"] = sym
                t["dt"] = pd.to_datetime(t["time_out"])
                all_trades.append(t)
            print(
                f" [+] {sym:<7}: Trades={len(sym_trades):>3} | Net PnL: ${res.get('net_profit', 0.0):>+8.2f} | WR: {res.get('win_rate', 0.0):>5.1f}% | Pips: {res.get('total_pips', 0.0):>+8.1f}"
            )
        except Exception as e:
            print(f" [-] {sym:<7}: {e}")

    df = pd.DataFrame(all_trades).sort_values("dt")
    df["month"] = df["dt"].dt.strftime("%Y-%m")
    df["quarter"] = df["dt"].apply(lambda x: f"{x.year}-Q{(x.month - 1) // 3 + 1}")
    df["biannual"] = df["dt"].apply(lambda x: f"{x.year}-H{(x.month - 1) // 6 + 1}")

    def summarize(grp):
        tot = len(grp)
        if tot == 0:
            return pd.Series(
                {
                    "net_profit": 0.0,
                    "trades": 0,
                    "win_rate": 0.0,
                    "profit_factor": 0.0,
                    "total_pips": 0.0,
                }
            )
        wins = grp[grp["pnl"] > 0]
        losses = grp[grp["pnl"] < 0]
        gp = wins["pnl"].sum()
        gl = abs(losses["pnl"].sum())
        pf = round(gp / gl, 2) if gl > 0 else (99.0 if gp > 0 else 0.0)
        wr = round((len(wins) / tot) * 100, 1)
        net = round(grp["pnl"].sum(), 2)
        pips = round(grp["pips"].sum(), 1)
        return pd.Series(
            {
                "net_profit": net,
                "trades": tot,
                "win_rate": wr,
                "profit_factor": pf,
                "total_pips": pips,
            }
        )

    biannual_df = (
        df.groupby("biannual").apply(summarize, include_groups=False).reset_index()
    )
    quarterly_df = (
        df.groupby("quarter").apply(summarize, include_groups=False).reset_index()
    )
    monthly_df = (
        df.groupby("month").apply(summarize, include_groups=False).reset_index()
    )
    symbol_df = (
        df.groupby("symbol").apply(summarize, include_groups=False).reset_index()
    )

    print("\n" + "=" * 95)
    print(" 2024 ASSET-BY-ASSET BREAKDOWN (INCLUDING US30 & USOIL)")
    print("=" * 95)
    print(
        f" {'Symbol':<10} | {'Broker Symbol':<14} | {'Net PnL ($)':>12} | {'WR (%)':>8} | {'PF':>6} | {'Total Pips':>12} | {'Trades':>8}"
    )
    print("-" * 95)
    tot_pnl = 0.0
    tot_pips = 0.0
    for _, row in symbol_df.iterrows():
        b_sym = c.settings.catalog.to_broker(row["symbol"])
        tot_pnl += row["net_profit"]
        tot_pips += row["total_pips"]
        print(
            f" {row['symbol']:<10} | {b_sym:<14} | ${row['net_profit']:>+11.2f} | {row['win_rate']:>7.1f}% | {row['profit_factor']:>6.2f} | {row['total_pips']:>+12.1f} | {int(row['trades']):>8}"
        )
    print("-" * 95)
    print(
        f" {'TOTAL':<10} | {'-':<14} | ${tot_pnl:>+11.2f} |        - |      - | {tot_pips:>+12.1f} | {len(df):>8}"
    )
    print("=" * 95)

    print("\n" + "=" * 95)
    print(" 2024 MONTH-BY-MONTH BREAKDOWN (PORTFOLIO COMPOSITE)")
    print("=" * 95)
    print(
        f" {'Month':<10} | {'Net PnL ($)':>12} | {'Return on $1k':>15} | {'WR (%)':>8} | {'PF':>6} | {'Total Pips':>12} | {'Trades':>8}"
    )
    print("-" * 95)
    for _, row in monthly_df.iterrows():
        p_ret = (row["net_profit"] / 1000.0) * 100
        print(
            f" {row['month']:<10} | ${row['net_profit']:>+11.2f} | {p_ret:>+14.1f}% | {row['win_rate']:>7.1f}% | {row['profit_factor']:>6.2f} | {row['total_pips']:>+12.1f} | {int(row['trades']):>8}"
        )
    print("=" * 95)


if __name__ == "__main__":
    run_2024_audit_with_us30()
