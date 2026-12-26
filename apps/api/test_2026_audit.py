import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import StrategyBacktester, calc_pips
from velarbot.container import ServiceContainer


def run_2026_audit():
    c = ServiceContainer()
    if not c.mt5.connect():
        print("Failed to connect to MT5.")
        return

    tester = StrategyBacktester(1000.0)
    strat = c.strategies.get("Swing")

    d_from = datetime(2026, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    d_to = datetime(2026, 11, 18, 23, 59, 59, tzinfo=timezone.utc)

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
    print(" 2026 YEAR-TO-DATE AUDIT (JAN 1, 2026 - NOV 18, 2026) ACROSS ALL 8 MARKETS")
    print("=" * 85)

    all_trades = []

    for sym in symbols:
        spread = c.settings.catalog.spread(sym)
        broker_sym = c.settings.catalog.to_broker(sym)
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
                f" [+] {sym:<7} ({broker_sym:<10}): Trades={len(sym_trades):>3} | Net PnL: ${res.get('net_profit', 0.0):>+8.2f} | WR: {res.get('win_rate', 0.0):>5.1f}% | PF: {res.get('profit_factor', 0.0):>4.2f} | Pips: {res.get('total_pips', 0.0):>+8.1f}"
            )
        except Exception as e:
            print(f" [-] {sym:<7} ({broker_sym:<10}): {e}")

    if not all_trades:
        print("No trades recorded for 2026.")
        return

    df = pd.DataFrame(all_trades).sort_values("dt")
    print(f"\nTotal trades executed across 2026 portfolio: {len(df)}")

    df["month"] = df["dt"].dt.strftime("%Y-%m")
    df["week"] = df["dt"].apply(
        lambda x: f"{x.isocalendar()[0]}-W{x.isocalendar()[1]:02d}"
    )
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
    weekly_df = df.groupby("week").apply(summarize, include_groups=False).reset_index()
    symbol_df = (
        df.groupby("symbol").apply(summarize, include_groups=False).reset_index()
    )

    # PRINT BI-ANNUAL
    print("\n" + "=" * 95)
    print(" 2026 BI-ANNUAL PERFORMANCE AUDIT (PORTFOLIO COMPOSITE)")
    print("=" * 95)
    print(
        f" {'Period':<12} | {'Net PnL ($)':>12} | {'Return on $1k':>15} | {'WR (%)':>8} | {'PF':>6} | {'Total Pips':>12} | {'Trades':>8}"
    )
    print("-" * 95)
    for _, row in biannual_df.iterrows():
        p_ret = (row["net_profit"] / 1000.0) * 100
        print(
            f" {row['biannual']:<12} | ${row['net_profit']:>+11.2f} | {p_ret:>+14.1f}% | {row['win_rate']:>7.1f}% | {row['profit_factor']:>6.2f} | {row['total_pips']:>+12.1f} | {int(row['trades']):>8}"
        )

    # PRINT QUARTERLY
    print("\n" + "=" * 95)
    print(" 2026 QUARTERLY PERFORMANCE AUDIT (PORTFOLIO COMPOSITE)")
    print("=" * 95)
    print(
        f" {'Quarter':<12} | {'Net PnL ($)':>12} | {'Return on $1k':>15} | {'WR (%)':>8} | {'PF':>6} | {'Total Pips':>12} | {'Trades':>8}"
    )
    print("-" * 95)
    for _, row in quarterly_df.iterrows():
        p_ret = (row["net_profit"] / 1000.0) * 100
        print(
            f" {row['quarter']:<12} | ${row['net_profit']:>+11.2f} | {p_ret:>+14.1f}% | {row['win_rate']:>7.1f}% | {row['profit_factor']:>6.2f} | {row['total_pips']:>+12.1f} | {int(row['trades']):>8}"
        )

    # PRINT MONTH-BY-MONTH
    print("\n" + "=" * 95)
    print(" 2026 MONTH-BY-MONTH PERFORMANCE AUDIT (JANUARY - NOVEMBER 18, 2026)")
    print("=" * 95)
    print(
        f" {'Month':<10} | {'Net PnL ($)':>12} | {'Return on $1k':>15} | {'WR (%)':>8} | {'PF':>6} | {'Total Pips':>12} | {'Trades':>8} | {'Target Status'}"
    )
    print("-" * 95)
    for _, row in monthly_df.iterrows():
        p_ret = (row["net_profit"] / 1000.0) * 100
        status = (
            "HIT (>=50-70%)"
            if p_ret >= 50.0
            else (
                "STRONG (>=30%)"
                if p_ret >= 30.0
                else (
                    "MODERATE"
                    if p_ret >= 10.0
                    else ("CONSOLIDATION" if p_ret >= 0 else "DEFENSE D/D")
                )
            )
        )
        print(
            f" {row['month']:<10} | ${row['net_profit']:>+11.2f} | {p_ret:>+14.1f}% | {row['win_rate']:>7.1f}% | {row['profit_factor']:>6.2f} | {row['total_pips']:>+12.1f} | {int(row['trades']):>8} | {status}"
        )

    # PRINT ASSET BREAKDOWN
    print("\n" + "=" * 95)
    print(" 2026 ASSET-BY-ASSET BREAKDOWN WITH TOTAL PIPS GAINED")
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
        f" {'TOTAL':<10} | {'-':<14} | ${tot_pnl:>+11.2f} | {((tot_pnl / 1000.0) * 100):>+14.1f}% |        - | {tot_pips:>+12.1f} | {len(df):>8}"
    )
    print("=" * 95)

    # PRINT WEEKLY STATS
    print("\n" + "=" * 95)
    print(" 2026 WEEKLY PERFORMANCE SUMMARY (JAN 1 - NOV 18, 2026)")
    print("=" * 95)
    win_w = len(weekly_df[weekly_df["net_profit"] > 0])
    loss_w = len(weekly_df[weekly_df["net_profit"] < 0])
    print(f" Total Active Weeks: {len(weekly_df)}")
    print(f" Winning Weeks     : {win_w} ({win_w / len(weekly_df) * 100:.1f}%)")
    print(f" Losing Weeks      : {loss_w} ({loss_w / len(weekly_df) * 100:.1f}%)")
    print(f" Average Weekly PnL: ${weekly_df['net_profit'].mean():.2f}")
    best_w = weekly_df.loc[weekly_df["net_profit"].idxmax()]
    print(
        f" Strongest Week    : {best_w['week']} -> ${best_w['net_profit']:.2f} ({best_w['win_rate']:.1f}% WR, {best_w['total_pips']:+.1f} pips)"
    )
    print("=" * 95)


if __name__ == "__main__":
    run_2026_audit()
