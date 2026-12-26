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


def run_comprehensive_audit():
    c = ServiceContainer()
    c.mt5.connect()
    tester = StrategyBacktester(1000.0)
    strat = c.strategies.get("Swing")

    d_from = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    d_to = datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    # Proven winning basket
    symbols = ["USDJPY", "XAUUSD", "USOIL", "EURJPY", "EURUSD", "BTCUSD"]

    print("Loading 2025 data across all symbols...")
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
            risk_per_trade=0.015,
            commission_per_lot=0.0,
            spread=spread,
        )

        sym_trades = res.get("all_trades", res.get("trades", []))
        for t in sym_trades:
            t["symbol"] = sym
            t["dt"] = pd.to_datetime(t["time_out"])
            all_trades.append(t)

    df_trades = pd.DataFrame(all_trades)
    df_trades = df_trades.sort_values("dt")

    print(f"\nTotal trades executed across 2025 portfolio: {len(df_trades)}")

    # Add periods
    df_trades["month"] = df_trades["dt"].dt.strftime("%Y-%m")
    df_trades["week"] = df_trades["dt"].apply(
        lambda x: f"{x.isocalendar()[0]}-W{x.isocalendar()[1]:02d}"
    )
    df_trades["quarter"] = df_trades["dt"].apply(
        lambda x: f"{x.year}-Q{(x.month - 1) // 3 + 1}"
    )
    df_trades["biannual"] = df_trades["dt"].apply(
        lambda x: f"{x.year}-H{(x.month - 1) // 6 + 1}"
    )

    def summarize_group(grp):
        total_t = len(grp)
        if total_t == 0:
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
        wr = round((len(wins) / total_t) * 100, 1)
        net = round(grp["pnl"].sum(), 2)
        pips = round(grp["pips"].sum(), 1)
        return pd.Series(
            {
                "net_profit": net,
                "trades": total_t,
                "win_rate": wr,
                "profit_factor": pf,
                "total_pips": pips,
            }
        )

    # 1. BI-ANNUAL SUMMARY
    biannual_df = (
        df_trades.groupby("biannual")
        .apply(summarize_group, include_groups=False)
        .reset_index()
    )

    # 2. QUARTERLY SUMMARY
    quarterly_df = (
        df_trades.groupby("quarter")
        .apply(summarize_group, include_groups=False)
        .reset_index()
    )

    # 3. MONTHLY SUMMARY
    monthly_df = (
        df_trades.groupby("month")
        .apply(summarize_group, include_groups=False)
        .reset_index()
    )

    # 4. WEEKLY SUMMARY
    weekly_df = (
        df_trades.groupby("week")
        .apply(summarize_group, include_groups=False)
        .reset_index()
    )

    # 5. SYMBOL BREAKDOWN
    symbol_df = (
        df_trades.groupby("symbol")
        .apply(summarize_group, include_groups=False)
        .reset_index()
    )

    # PRINT REPORTS
    print("\n" + "=" * 95)
    print(" 2025 BI-ANNUAL PERFORMANCE AUDIT (PORTFOLIO COMPOSITE)")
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

    print("\n" + "=" * 95)
    print(" 2025 QUARTERLY PERFORMANCE AUDIT (PORTFOLIO COMPOSITE)")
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

    print("\n" + "=" * 95)
    print(" 2025 MONTH-BY-MONTH PERFORMANCE AUDIT (ALL 12 MONTHS)")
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
                "MODERATE"
                if p_ret >= 20.0
                else ("CONSOLIDATION" if p_ret >= 0 else "DEFENSE D/D")
            )
        )
        print(
            f" {row['month']:<10} | ${row['net_profit']:>+11.2f} | {p_ret:>+14.1f}% | {row['win_rate']:>7.1f}% | {row['profit_factor']:>6.2f} | {row['total_pips']:>+12.1f} | {int(row['trades']):>8} | {status}"
        )

    print("\n" + "=" * 95)
    print(" 2025 ASSET-BY-ASSET BREAKDOWN WITH TOTAL PIPS GAINED")
    print("=" * 95)
    print(
        f" {'Symbol':<10} | {'Net PnL ($)':>12} | {'Return on $1k':>15} | {'WR (%)':>8} | {'PF':>6} | {'Total Pips':>12} | {'Trades':>8}"
    )
    print("-" * 95)
    tot_pnl = 0.0
    tot_pips = 0.0
    for _, row in symbol_df.iterrows():
        tot_pnl += row["net_profit"]
        tot_pips += row["total_pips"]
        p_ret = (row["net_profit"] / 1000.0) * 100
        print(
            f" {row['symbol']:<10} | ${row['net_profit']:>+11.2f} | {p_ret:>+14.1f}% | {row['win_rate']:>7.1f}% | {row['profit_factor']:>6.2f} | {row['total_pips']:>+12.1f} | {int(row['trades']):>8}"
        )
    print("-" * 95)
    print(
        f" {'TOTAL':<10} | ${tot_pnl:>+11.2f} | {((tot_pnl / 1000.0) * 100):>+14.1f}% |        - |      - | {tot_pips:>+12.1f} | {len(df_trades):>8}"
    )
    print("=" * 95)

    # Save to JSON / CSV for verification
    weekly_df.to_csv("weekly_2025_summary.csv", index=False)
    monthly_df.to_csv("monthly_2025_summary.csv", index=False)
    print("\nWeekly and Monthly 2025 summaries exported successfully.")


if __name__ == "__main__":
    run_comprehensive_audit()
