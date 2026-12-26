import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.analytics.backtester import calc_pips
from velarbot.container import ServiceContainer


def get_symbol_tick_info(client, catalog, sym):
    broker = catalog.to_broker(sym)
    info = client.symbol_info(broker)
    if info is None:
        return 1.0, 1.0, 0.01, 100.0, 0.01, 2
    tick_size = info.trade_tick_size or info.point or 0.01
    tick_value = (
        getattr(info, "trade_tick_value_loss", 0) or info.trade_tick_value or 1.0
    )
    vol_min = float(info.volume_min) if info.volume_min > 0 else 0.01
    vol_max = float(info.volume_max) if info.volume_max > 0 else 100.0
    vol_step = float(info.volume_step) if info.volume_step > 0 else 0.01
    digits = info.digits
    return tick_size, tick_value, vol_min, vol_max, vol_step, digits


def simulate_single_year(
    c,
    year_label,
    d_from,
    d_to,
    risk_pct=0.015,
    max_simultaneous=3,
    daily_loss_limit=0.03,
):
    strat = c.strategies.get("Swing")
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

    # 1. Precompute signals and cache candle data for all symbols
    all_candles = {}
    symbol_meta = {}

    for sym in symbols:
        spread = c.settings.catalog.spread(sym)
        try:
            h4 = c.feed.candles_range(sym, "H4", d_from, d_to)
            h1 = c.feed.candles_range(sym, "H1", d_from, d_to)
            m15 = c.feed.candles_range(sym, "M15", d_from, d_to)

            sig_df = strat.generate_signals_mtf(h4, h1, m15, all_bars=True)
            m15_copy = m15.copy()
            m15_copy["signal"] = sig_df["signal"].to_numpy(dtype=int)
            m15_copy["entry_price"] = sig_df["entry_price"].to_numpy(dtype=float)
            m15_copy["stop_loss"] = sig_df["stop_loss"].to_numpy(dtype=float)
            m15_copy["take_profit"] = sig_df["take_profit"].to_numpy(dtype=float)

            all_candles[sym] = m15_copy
            symbol_meta[sym] = {
                "spread": spread,
                "tick_info": get_symbol_tick_info(c.mt5, c.settings.catalog, sym),
            }
        except Exception as e:
            pass

    # 2. Extract all timeline bars across all symbols into a single unified chronological timeline
    all_timestamps = sorted(
        list(set.union(*[set(df.index) for df in all_candles.values()]))
    )

    # Simulation State
    initial_balance = 1000.0
    balance = initial_balance
    peak_balance = balance
    min_balance = balance

    open_positions = []  # list of active dicts
    closed_trades = []

    current_day = None
    day_start_balance = balance
    day_pnl = 0.0
    day_locked = False

    monthly_snapshots = {}

    for ts in all_timestamps:
        # Check day rollover for daily loss circuit breaker
        ts_day = ts.strftime("%Y-%m-%d")
        if ts_day != current_day:
            current_day = ts_day
            day_start_balance = balance
            day_pnl = 0.0
            day_locked = False

        month_key = ts.strftime("%Y-%m")
        if month_key not in monthly_snapshots:
            monthly_snapshots[month_key] = {
                "start_balance": balance,
                "end_balance": balance,
                "trades": 0,
                "net": 0.0,
            }

        # Check existing open positions on current bar
        remaining_positions = []
        for pos in open_positions:
            sym = pos["symbol"]
            df_sym = all_candles[sym]
            if ts not in df_sym.index:
                remaining_positions.append(pos)
                continue

            bar = df_sym.loc[ts]
            high = float(bar["high"])
            low = float(bar["low"])
            direction = pos["direction"]
            entry = pos["entry"]
            sl = pos["sl"]
            tp = pos["tp"]
            init_risk = pos["init_risk"]
            lot = pos["lot"]
            tick_size, tick_value, _, _, _, _ = symbol_meta[sym]["tick_info"]

            # Breakeven adjustment at +1R
            if not pos["be_active"]:
                if direction == 1 and (high - entry) >= init_risk:
                    pos["sl"] = entry + (0.05 * init_risk)
                    pos["be_active"] = True
                elif direction == -1 and (entry - low) >= init_risk:
                    pos["sl"] = entry - (0.05 * init_risk)
                    pos["be_active"] = True

            exit_price = None
            exit_reason = None

            if direction == 1:
                if low <= pos["sl"]:
                    exit_price = pos["sl"]
                    exit_reason = (
                        "BREAK_EVEN"
                        if pos["be_active"] and pos["sl"] >= entry
                        else "STOP_LOSS"
                    )
                elif high >= tp:
                    exit_price = tp
                    exit_reason = "TAKE_PROFIT"
            else:
                if high >= pos["sl"]:
                    exit_price = pos["sl"]
                    exit_reason = (
                        "BREAK_EVEN"
                        if pos["be_active"] and pos["sl"] <= entry
                        else "STOP_LOSS"
                    )
                elif low <= tp:
                    exit_price = tp
                    exit_reason = "TAKE_PROFIT"

            if exit_price is not None:
                pnl_points = (
                    (exit_price - entry) if direction == 1 else (entry - exit_price)
                )
                money_per_point = (
                    (1.0 / tick_size) * tick_value if tick_size > 0 else 100000.0
                )
                trade_pnl = round(pnl_points * money_per_point * lot, 2)

                balance += trade_pnl
                day_pnl += trade_pnl
                if balance > peak_balance:
                    peak_balance = balance
                if balance < min_balance:
                    min_balance = balance

                pips = calc_pips(sym, pnl_points)
                trade_record = {
                    "symbol": sym,
                    "direction": "BUY" if direction == 1 else "SELL",
                    "time_in": pos["time_in"],
                    "time_out": ts,
                    "entry": entry,
                    "exit": exit_price,
                    "lot": lot,
                    "pnl": trade_pnl,
                    "pips": pips,
                    "reason": exit_reason,
                    "balance_after": round(balance, 2),
                }
                closed_trades.append(trade_record)
                monthly_snapshots[month_key]["trades"] += 1
                monthly_snapshots[month_key]["net"] += trade_pnl
                monthly_snapshots[month_key]["end_balance"] = round(balance, 2)

                # Check daily loss limit (-3% circuit breaker)
                if day_pnl <= -(day_start_balance * daily_loss_limit):
                    day_locked = True
            else:
                remaining_positions.append(pos)

        open_positions = remaining_positions

        # Check for new signals if not day locked and below max simultaneous positions
        if not day_locked and len(open_positions) < max_simultaneous:
            for sym in symbols:
                if len(open_positions) >= max_simultaneous:
                    break
                # Do not open multiple positions in the same symbol
                if any(p["symbol"] == sym for p in open_positions):
                    continue

                df_sym = all_candles[sym]
                if ts not in df_sym.index:
                    continue

                bar = df_sym.loc[ts]
                sig = int(bar["signal"])
                if sig != 0:
                    spread = symbol_meta[sym]["spread"]
                    sig_entry = float(bar["entry_price"])
                    sig_sl = float(bar["stop_loss"])
                    sig_tp = float(bar["take_profit"])

                    adj_entry = sig_entry + spread if sig == 1 else sig_entry - spread
                    init_risk = abs(adj_entry - sig_sl)

                    tick_size, tick_value, vol_min, vol_max, vol_step, digits = (
                        symbol_meta[sym]["tick_info"]
                    )
                    money_per_point = (
                        (1.0 / tick_size) * tick_value if tick_size > 0 else 100000.0
                    )
                    money_per_lot = init_risk * money_per_point

                    if money_per_lot > 0:
                        risk_dollars = balance * risk_pct
                        raw_lot = risk_dollars / money_per_lot
                        lot = round(math.floor(raw_lot / vol_step) * vol_step, 2)
                        lot = max(vol_min, min(lot, vol_max))

                        open_positions.append(
                            {
                                "symbol": sym,
                                "direction": sig,
                                "entry": adj_entry,
                                "sl": sig_sl,
                                "tp": sig_tp,
                                "init_risk": init_risk,
                                "lot": lot,
                                "time_in": ts,
                                "be_active": False,
                            }
                        )

    # Summary Statistics
    total_trades = len(closed_trades)
    wins = [t for t in closed_trades if t["pnl"] > 0]
    losses = [t for t in closed_trades if t["pnl"] < 0]
    wr = (len(wins) / total_trades * 100) if total_trades else 0.0
    gp = sum(t["pnl"] for t in wins)
    gl = abs(sum(t["pnl"] for t in losses))
    pf = round(gp / gl, 2) if gl > 0 else 99.0
    net_profit = round(balance - initial_balance, 2)
    return_pct = round((net_profit / initial_balance) * 100, 2)
    max_dd_dollars = round(peak_balance - min_balance, 2)
    max_dd_pct = (
        round((max_dd_dollars / peak_balance) * 100, 2) if peak_balance > 0 else 0.0
    )
    total_pips = round(sum(t["pips"] for t in closed_trades), 1)

    return {
        "year": year_label,
        "initial_balance": initial_balance,
        "final_balance": round(balance, 2),
        "peak_balance": round(peak_balance, 2),
        "min_balance": round(min_balance, 2),
        "max_drawdown_dollars": max_dd_dollars,
        "max_drawdown_pct": max_dd_pct,
        "net_profit": net_profit,
        "return_pct": return_pct,
        "total_trades": total_trades,
        "win_rate": round(wr, 1),
        "profit_factor": pf,
        "total_pips": total_pips,
        "monthly": monthly_snapshots,
        "closed_trades": closed_trades,
    }


def run_all_simulations():
    c = ServiceContainer()
    c.mt5.connect()

    years = [
        (
            "2024",
            datetime(2024, 1, 1, tzinfo=timezone.utc),
            datetime(2024, 12, 31, 23, 59, 59, tzinfo=timezone.utc),
        ),
        (
            "2025",
            datetime(2025, 1, 1, tzinfo=timezone.utc),
            datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc),
        ),
        (
            "2026 (YTD)",
            datetime(2026, 1, 1, tzinfo=timezone.utc),
            datetime(2026, 11, 18, 23, 59, 59, tzinfo=timezone.utc),
        ),
    ]

    print("=" * 95)
    print(" LIVE WALLET TRADING SIMULATION: STARTING BALANCE $1,000 PER YEAR")
    print(
        " (Dynamic lot sizing scaled by current balance, max 3 open positions, 3% daily circuit breaker)"
    )
    print("=" * 95)

    results = []
    for label, d_from, d_to in years:
        res = simulate_single_year(
            c,
            label,
            d_from,
            d_to,
            risk_pct=0.015,
            max_simultaneous=3,
            daily_loss_limit=0.03,
        )
        results.append(res)

    print(
        f"\n{'Year':<12} | {'Start Bal':>10} | {'End Bal':>12} | {'Net Profit':>12} | {'Return (%)':>11} | {'Min Bal':>10} | {'Max Bal':>12} | {'Max DD (%)':>10} | {'Total Pips':>11} | {'Account Status'}"
    )
    print("-" * 125)
    for r in results:
        status = (
            "★ PROFITABLE & SAFE"
            if r["final_balance"] > r["initial_balance"]
            else "WIPED OUT"
        )
        print(
            f"{r['year']:<12} | ${r['initial_balance']:>9.2f} | ${r['final_balance']:>11.2f} | ${r['net_profit']:>+11.2f} | {r['return_pct']:>+10.1f}% | ${r['min_balance']:>9.2f} | ${r['peak_balance']:>11.2f} | {r['max_drawdown_pct']:>9.1f}% | {r['total_pips']:>+11.1f} | {status}"
        )
    print("=" * 125)

    # Detailed Monthly Progression per Year
    for r in results:
        print(
            f"\n--- {r['year']} MONTHLY EQUITY PROGRESSION (STARTING FROM $1,000.00) ---"
        )
        print(
            f" {'Month':<8} | {'Monthly Net ($)':>16} | {'Balance at End':>16} | {'Trades':>8}"
        )
        print("-" * 55)
        for m, data in r["monthly"].items():
            print(
                f" {m:<8} | ${data['net']:>+15.2f} | ${data['end_balance']:>15.2f} | {data['trades']:>8}"
            )


if __name__ == "__main__":
    run_all_simulations()
