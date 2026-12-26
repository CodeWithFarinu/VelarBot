"""Standalone Single-Pair App Runner, Full-Year Walk-Forward Certifier & Strategy Benchmarker.

Powers each isolated pair app under ``apps/pairs/<SYMBOL>/app.py`` so every
instrument can be tested, walk-forward certified, tuned, scanned, and run independently:
  - ``--test``       : Backtest all 8 strategies x 3 timeframes (M5, M15, H1) on this pair alone
  - ``--full-year``  : Run full 12-month Walk-Forward Certification (8m In-Sample + 4m Out-of-Sample)
  - ``--apply-best`` : Persist the top walk-forward validated strategy & timeframe into pair config
  - ``--scan``       : Dry-run live MT5 scan for ONLY this pair
  - ``--run``        : Live trading bot loop for ONLY this pair (isolated var/ state)
  - ``--dashboard``  : Full web dashboard + supervisor for ONLY this pair on its own port
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd


def _ensure_api_on_path() -> Path:
    api_dir = Path(__file__).resolve().parents[1]
    if str(api_dir) not in sys.path:
        sys.path.insert(0, str(api_dir))
    return api_dir


def _bootstrap_pair_env(pair_dir: Path, symbol: str) -> Path:
    api_dir = _ensure_api_on_path()
    from velarbot.config.env import load_dotenv

    # Clear prior symbol overrides when running multiple pairs sequentially in one process
    for k in (
        "ONLY_SYMBOLS",
        "VELARBOT_DATA_DIR",
        "APP_NAME",
        "TIMEFRAME_ENTRY",
        "BOT_MAGIC",
        "DASH_PORT",
    ):
        os.environ.pop(k, None)

    load_dotenv(pair_dir / ".env")
    load_dotenv(api_dir / ".env")

    os.environ["ONLY_SYMBOLS"] = symbol.upper()
    os.environ["VELARBOT_DATA_DIR"] = str(pair_dir / "var")
    os.environ["APP_NAME"] = f"VelarBot-{symbol.upper()}"
    return api_dir


def _load_vault_frames(
    api_dir: Path,
    symbol: str,
    entry_tf: str,
    full_year: bool = False,
) -> Tuple[Optional[pd.DataFrame], Optional[pd.DataFrame], Optional[pd.DataFrame]]:
    from velarbot.broker.history_vault import HistoryVault

    vault = HistoryVault(api_dir / "var" / "history_vault")
    df_h1 = vault.load_df(symbol, "H1")
    df_m15 = vault.load_df(symbol, "M15")
    df_entry = vault.load_df(symbol, entry_tf)
    if df_h1 is None or df_m15 is None or df_entry is None or len(df_entry) == 0:
        return None, None, None

    if full_year:
        end_ts = df_entry.index[-1]
        cutoff = end_ts - pd.Timedelta(days=365)
        df_entry = df_entry.loc[df_entry.index >= cutoff].copy()
    else:
        tail_map = {"M5": 18000, "M15": 8000, "H1": 3500}
        n_entry = tail_map.get(entry_tf.upper(), 8000)
        df_entry = df_entry.tail(n_entry).copy()

    if len(df_entry) == 0:
        return None, None, None

    start_ts = df_entry.index[0]
    df_m15 = df_m15.loc[df_m15.index >= (start_ts - pd.Timedelta(days=14))].copy()
    df_h1 = df_h1.loc[df_h1.index >= (start_ts - pd.Timedelta(days=35))].copy()
    return df_h1, df_m15, df_entry


def _score_result(
    res: Dict[str, Any], oos_res: Optional[Dict[str, Any]] = None
) -> float:
    trades = int(res.get("total_trades", 0) or 0)
    if trades < 8:
        return -9999.0 + trades
    pf = min(float(res.get("profit_factor", 0.0) or 0.0), 6.0)
    net = float(res.get("net_profit", 0.0) or 0.0)
    wr = float(res.get("win_rate", 0.0) or 0.0)
    dd = float(res.get("max_drawdown_pct", 0.0) or 0.0)
    exp = float(res.get("expectancy", 0.0) or 0.0)
    sample_bonus = min(trades, 120) * 0.20
    base = (
        net * 0.65
        + (pf - 1.0) * 35.0
        + (wr - 50.0) * 0.5
        + exp * 3.0
        - dd * 3.0
        + sample_bonus
    )

    if oos_res is not None:
        oos_trades = int(oos_res.get("total_trades", 0) or 0)
        oos_net = float(oos_res.get("net_profit", 0.0) or 0.0)
        oos_pf = min(float(oos_res.get("profit_factor", 0.0) or 0.0), 5.0)
        if oos_trades >= 4 and oos_net > 0 and oos_pf >= 1.08:
            base += 45.0 + oos_net * 0.5
        elif oos_net < 0:
            base -= 40.0 + abs(oos_net) * 0.5
    return round(base, 3)


def _grade_candidate(row: Dict[str, Any]) -> Tuple[str, str, str]:
    """Returns (grade, stage_recommendation, diagnosis_action)."""
    trades = row["total_trades"]
    pf = row["profit_factor"]
    net = row["net_profit"]
    dd = row["max_drawdown_pct"]
    is_net = row.get("in_sample_net", 0.0)
    oos_net = row.get("out_of_sample_net", 0.0)
    oos_pf = row.get("out_of_sample_pf", 0.0)
    oos_trades = row.get("out_of_sample_trades", 0)
    win_m = row.get("profitable_months", 0)
    tot_m = max(1, row.get("active_months", 1))
    m_ratio = win_m / tot_m

    worst_hrs = row.get("toxic_hours_utc", [])
    hr_hint = f" Block toxic UTC hrs {worst_hrs[:3]}." if worst_hrs else ""

    if (
        trades >= 20
        and net > 0
        and pf >= 1.25
        and is_net > 0
        and oos_net > 0
        and oos_pf >= 1.12
        and dd <= 10.0
        and m_ratio >= 0.60
    ):
        grade = "A+" if (pf >= 1.45 and dd <= 6.5 and m_ratio >= 0.70) else "A"
        return (
            grade,
            "WALK_FORWARD_PASSED",
            f"Ready for Stage 3 Demo Forward-Test (20 live trades).{hr_hint}",
        )
    if trades >= 12 and net > 0 and pf >= 1.10 and oos_net >= 0 and dd <= 12.0:
        return (
            "B+",
            "WALK_FORWARD_PASSED",
            f"Edge positive in & out of sample; forward-test with strict session filter.{hr_hint}",
        )
    if net > 0 and pf >= 1.05:
        if oos_net < 0:
            return (
                "B-",
                "NEEDS_TUNING",
                f"Profitable full-year, but dipped out-of-sample (${oos_net:+.2f} over {oos_trades} trades).{hr_hint}",
            )
        return (
            "B",
            "NEEDS_TUNING",
            f"Positive net but low sample/consistency ({win_m}/{tot_m} win months).{hr_hint}",
        )
    return (
        "C",
        "REWORK_STRATEGY",
        f"No out-of-the-box edge yet (best Net=${net:+.2f}, PF={pf:.2f}). Needs custom pair entry/filter.{hr_hint}",
    )


def run_pair_backtest(
    pair_dir: Path,
    symbol: str,
    timeframes: Tuple[str, ...] = ("M5", "M15", "H1"),
    apply_best: bool = False,
    quiet: bool = False,
    full_year: bool = True,
) -> Dict[str, Any]:
    api_dir = _bootstrap_pair_env(pair_dir, symbol)
    from velarbot.analytics.backtester import StrategyBacktester
    from velarbot.config.settings import load_settings
    from velarbot.config.symbols import DEFAULT_SPREADS
    from velarbot.strategies.base import StrategyContext
    from velarbot.strategies.registry import StrategyRegistry

    settings = load_settings(api_dir)
    ctx = StrategyContext(
        min_h1_ema_sep_atr=settings.market.min_h1_ema_sep_atr,
        allowed_hours_utc=settings.market.allowed_hours_utc,
        broker_utc_offset_hours=settings.analytics.broker_utc_offset_hours,
    )
    registry = StrategyRegistry(ctx)
    spread = DEFAULT_SPREADS.get(symbol, settings.catalog.spread(symbol))
    bt = StrategyBacktester(initial_balance=1000.0)

    test_strats = [name for name in registry.names() if name != "MultiAgentQuant"]

    results: List[Dict[str, Any]] = []
    date_window = {"start": None, "end": None}

    for tf in timeframes:
        df_h1, df_m15, df_entry = _load_vault_frames(
            api_dir, symbol, tf, full_year=full_year
        )
        if df_entry is None or len(df_entry) < 150:
            continue
        date_window["start"] = str(df_entry.index[0])[:10]
        date_window["end"] = str(df_entry.index[-1])[:10]

        # 67% In-Sample (Train) / 33% Out-of-Sample (Unseen Walk-Forward Test)
        split_idx = int(len(df_entry) * 0.67)
        split_ts = df_entry.index[split_idx]
        df_entry_is = df_entry.iloc[:split_idx]
        df_entry_oos = df_entry.iloc[split_idx:]

        for s_name in test_strats:
            strat = registry.get(s_name)
            try:
                sigs_full = strat.generate_signals_mtf(
                    df_h1, df_m15, df_entry, all_bars=True
                )
            except TypeError:
                sigs_full = strat.generate_signals_mtf(df_h1, df_m15, df_entry)

            # Full-year uncapped compounding evaluation (daily max-loss circuit breaker 3.8% active, no artificial daily profit ceiling)
            res_full = bt.run_backtest(
                df_h1=df_h1,
                df_m15=df_m15,
                df_m5=df_entry,
                strategy=strat,
                symbol=symbol,
                risk_per_trade=settings.risk.risk_per_trade,
                spread=spread,
                commission_per_lot=0.0,
                target_period="daily",
                target_limit_type="percent",
                target_limit_value=None,
                max_loss_limit_type="percent",
                max_loss_limit_value=3.8,
                signals_df=sigs_full,
            )
            if "error" in res_full:
                continue

            res_is = bt.run_backtest(
                df_h1=df_h1.loc[df_h1.index <= split_ts],
                df_m15=df_m15.loc[df_m15.index <= split_ts],
                df_m5=df_entry_is,
                strategy=strat,
                symbol=symbol,
                risk_per_trade=settings.risk.risk_per_trade,
                spread=spread,
                target_limit_value=None,
                max_loss_limit_value=3.8,
                signals_df=sigs_full.iloc[:split_idx],
            )
            res_oos = bt.run_backtest(
                df_h1=df_h1,
                df_m15=df_m15,
                df_m5=df_entry_oos,
                strategy=strat,
                symbol=symbol,
                risk_per_trade=settings.risk.risk_per_trade,
                spread=spread,
                target_limit_value=None,
                max_loss_limit_value=3.8,
                signals_df=sigs_full.iloc[split_idx:],
            )

            monthly = res_full.get("monthly_performance", {}) or {}
            prof_months = sum(1 for m in monthly.values() if m.get("profit", 0.0) > 0)
            act_months = len(monthly)

            hr_perf = res_full.get("hour_utc_performance", {}) or {}
            toxic_hrs = [
                h.split(":")[0]
                for h, d in sorted(
                    hr_perf.items(), key=lambda kv: kv[1].get("profit", 0.0)
                )
                if d.get("trades", 0) >= 3
                and d.get("profit", 0.0) <= -8.0
                and d.get("win_rate", 100.0) < 42.0
            ]
            sess_perf = res_full.get("session_performance", {}) or {}
            best_sess = (
                max(sess_perf.items(), key=lambda kv: kv[1].get("profit", -9999.0))[0]
                if sess_perf
                else "N/A"
            )

            row: Dict[str, Any] = {
                "symbol": symbol,
                "strategy": s_name,
                "timeframe": tf,
                "bars": len(df_entry),
                "total_trades": int(res_full.get("total_trades", 0)),
                "win_rate": float(res_full.get("win_rate", 0.0)),
                "profit_factor": float(res_full.get("profit_factor", 0.0)),
                "net_profit": float(res_full.get("net_profit", 0.0)),
                "return_pct": float(res_full.get("return_pct", 0.0)),
                "max_drawdown_pct": float(res_full.get("max_drawdown_pct", 0.0)),
                "expectancy": float(res_full.get("expectancy", 0.0)),
                "expectancy_r": float(res_full.get("expectancy_r", 0.0)),
                "sharpe": float(res_full.get("sharpe_ratio", 0.0)),
                "in_sample_trades": int(res_is.get("total_trades", 0)),
                "in_sample_pf": float(res_is.get("profit_factor", 0.0)),
                "in_sample_net": float(res_is.get("net_profit", 0.0)),
                "out_of_sample_trades": int(res_oos.get("total_trades", 0)),
                "out_of_sample_pf": float(res_oos.get("profit_factor", 0.0)),
                "out_of_sample_net": float(res_oos.get("net_profit", 0.0)),
                "profitable_months": prof_months,
                "active_months": act_months,
                "best_session": best_sess,
                "toxic_hours_utc": toxic_hrs,
                "monthly_performance": monthly,
                "session_performance": sess_perf,
                "fitness_score": _score_result(res_full, res_oos),
            }
            grade, stage_rec, action_note = _grade_candidate(row)
            row["grade"] = grade
            row["stage_recommendation"] = stage_rec
            row["diagnosis"] = action_note
            results.append(row)

    results.sort(key=lambda r: r["fitness_score"], reverse=True)
    strict_wf = [
        r
        for r in results
        if r["total_trades"] >= 12
        and r["net_profit"] > 0
        and r["profit_factor"] >= 1.12
        and r["in_sample_net"] > 0
        and r["out_of_sample_net"] > 0
        and r["max_drawdown_pct"] <= 12.0
    ]
    wf_passed = [
        r
        for r in results
        if r["total_trades"] >= 12
        and r["net_profit"] > 0
        and r["profit_factor"] >= 1.10
        and r["out_of_sample_net"] >= 0
    ]
    profitable = [
        r
        for r in results
        if r["total_trades"] >= 8 and r["net_profit"] > 0 and r["profit_factor"] >= 1.05
    ]
    best = (
        strict_wf[0]
        if strict_wf
        else (
            wf_passed[0]
            if wf_passed
            else (profitable[0] if profitable else (results[0] if results else None))
        )
    )

    if not quiet:
        horizon_lbl = (
            f"FULL-YEAR WALK-FORWARD ({date_window['start']} -> {date_window['end']})"
            if full_year
            else "RECENT REGIME"
        )
        print(f"\n=== {symbol} {horizon_lbl} | CAUSAL BACKTEST (spread={spread}) ===")
        print(
            f"{'Rk':<3} {'Grd':<3} {'Strategy':<18} {'TF':<4} {'Trd':>4} {'Win%':>6} {'PF':>5} {'1Y Net$':>9} {'IS$':>8} {'OOS$':>8} {'DD%':>6} {'Exp$':>6} {'WinMo':>6}"
        )
        print("-" * 102)
        for idx, r in enumerate(results[:12], 1):
            wm = f"{r['profitable_months']}/{r['active_months']}"
            print(
                f"{idx:<3} {r['grade']:<3} {r['strategy']:<18} {r['timeframe']:<4} {r['total_trades']:>4d} "
                f"{r['win_rate']:>5.1f}% {r['profit_factor']:>5.2f} {r['net_profit']:>+9.2f} "
                f"{r['in_sample_net']:>+8.2f} {r['out_of_sample_net']:>+8.2f} "
                f"{r['max_drawdown_pct']:>5.2f}% {r['expectancy']:>+6.2f} {wm:>6}"
            )
        if best:
            print(
                f"\n-> {symbol} CHAMPION [{best['grade']} | {best['stage_recommendation']}]: "
                f"{best['strategy']} on {best['timeframe']} | 1Y=${best['net_profit']:+.2f} (PF={best['profit_factor']:.2f}, "
                f"IS=${best['in_sample_net']:+.2f}, OOS=${best['out_of_sample_net']:+.2f}, DD={best['max_drawdown_pct']:.2f}%)"
            )
            print(f"   Diagnosis: {best['diagnosis']}")

    var_dir = pair_dir / "var"
    var_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "symbol": symbol,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "full_year_mode": full_year,
        "window": date_window,
        "spread": spread,
        "walk_forward_passed_count": len(wf_passed),
        "profitable_count": len(profitable),
        "best_fit": best,
        "walk_forward_passed": wf_passed,
        "all_results": results,
    }
    (var_dir / "backtest_report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )

    if apply_best and best is not None:
        best_tf = best["timeframe"]
        # Sniper focus: enable ONLY top walk-forward validated strategies on the winning timeframe (max 2)
        chosen = [r["strategy"] for r in wf_passed if r["timeframe"] == best_tf][:2]
        if not chosen:
            chosen = [best["strategy"]]

        global_enabled = {name: (name in chosen) for name in registry.names()}
        strat_cfg = {
            "global_enabled": global_enabled,
            "per_symbol": {symbol: dict(global_enabled)},
            "fundamental_weight": 0.35,
            "min_regime_score": 0.15,
        }
        (var_dir / "strategy_config.json").write_text(
            json.dumps(strat_cfg, indent=2), encoding="utf-8"
        )

        profile = {
            "symbol": symbol,
            "grade": best["grade"],
            "stage_recommendation": best["stage_recommendation"],
            "recommended_timeframe": best_tf,
            "enabled_strategies": chosen,
            "walk_forward_passed": len(wf_passed) > 0,
            "profitable_edge_found": len(profitable) > 0,
            "diagnosis": best["diagnosis"],
            "best_fit_metrics": {
                k: v for k, v in best.items() if k not in ("monthly_performance",)
            },
            "monthly_performance": best.get("monthly_performance", {}),
            "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        }
        (pair_dir / "pair_profile.json").write_text(
            json.dumps(profile, indent=2), encoding="utf-8"
        )

        env_path = pair_dir / ".env"
        if env_path.exists():
            txt = env_path.read_text(encoding="utf-8")
            if re.search(r"^TIMEFRAME_ENTRY=.*$", txt, flags=re.M):
                txt = re.sub(
                    r"^TIMEFRAME_ENTRY=.*$",
                    f"TIMEFRAME_ENTRY={best_tf}",
                    txt,
                    flags=re.M,
                )
            else:
                txt = txt.rstrip() + f"\nTIMEFRAME_ENTRY={best_tf}\n"
            env_path.write_text(txt, encoding="utf-8")

    return report


def run_pair_scan(pair_dir: Path, symbol: str) -> None:
    api_dir = _bootstrap_pair_env(pair_dir, symbol)
    from velarbot.config.settings import load_settings
    from velarbot.container import ServiceContainer

    settings = load_settings(api_dir)
    c = ServiceContainer(settings)
    if not c.mt5.connect():
        print(f"[{symbol}] MT5 connect failed: {c.mt5.last_error()}")
        return
    try:
        off = c.mt5.detect_broker_utc_offset(
            default=settings.analytics.broker_utc_offset_hours
        )
        c.scanner._broker_utc_offset_hours = off
        c.risk.init_after_connect()
        sigs = c.scanner.scan(use_latest_only=True, live=True)
        print(
            f"[{symbol}] Live scan complete (TF={settings.market.timeframe_entry}, offset=UTC+{off}). Signals found: {len(sigs)}"
        )
        for sig in sigs:
            print(
                f"  -> {sig.symbol} {'BUY' if sig.direction == 1 else 'SELL'} | {sig.strategy} | Entry={sig.entry_price} SL={sig.stop_loss} TP={sig.take_profit} RR={sig.rr:.2f}"
            )
    finally:
        c.mt5.shutdown()


def run_pair_live(pair_dir: Path, symbol: str) -> None:
    api_dir = _bootstrap_pair_env(pair_dir, symbol)
    from velarbot.config.settings import load_settings
    from velarbot.container import ServiceContainer
    from velarbot.runtime.logging_setup import configure_logging

    configure_logging()
    settings = load_settings(api_dir)
    print(
        f"Starting isolated single-pair live bot: {settings.app_name} (symbol={symbol}, tf={settings.market.timeframe_entry}, var={settings.paths.var_dir})"
    )
    ServiceContainer(settings).bot.run()


def run_pair_dashboard(pair_dir: Path, symbol: str, autostart: bool = True) -> None:
    api_dir = _bootstrap_pair_env(pair_dir, symbol)
    from velarbot.config.settings import load_settings
    from velarbot.container import ServiceContainer
    from velarbot.control_center import ControlCenter
    from velarbot.runtime.logging_setup import configure_logging

    configure_logging()
    settings = load_settings(api_dir)
    ControlCenter(ServiceContainer(settings), autostart=autostart).run()


def main_pair_cli(pair_dir: Path, symbol: str, argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description=f"VelarBot Standalone App for {symbol}"
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--test",
        action="store_true",
        help=f"Full-year walk-forward backtest on {symbol}",
    )
    mode.add_argument(
        "--scan", action="store_true", help=f"Dry-run live MT5 scan for {symbol}"
    )
    mode.add_argument(
        "--run", action="store_true", help=f"Run live trading loop for {symbol} only"
    )
    mode.add_argument(
        "--dashboard",
        action="store_true",
        help=f"Run isolated dashboard + supervisor for {symbol}",
    )
    parser.add_argument(
        "--apply-best",
        action="store_true",
        help="Save best walk-forward strategy & timeframe to pair config",
    )
    parser.add_argument(
        "--quick",
        action="store_true",
        help="Test recent multi-month slice instead of full 365-day year",
    )
    parser.add_argument(
        "--no-autostart",
        action="store_true",
        help="Do not autostart bot when launching --dashboard",
    )
    parser.add_argument(
        "--timeframes",
        default="M5,M15,H1",
        help="Comma-separated timeframes for --test",
    )
    args = parser.parse_args(argv)

    if args.scan:
        run_pair_scan(pair_dir, symbol)
        return 0
    if args.run:
        run_pair_live(pair_dir, symbol)
        return 0
    if args.dashboard:
        run_pair_dashboard(pair_dir, symbol, autostart=not args.no_autostart)
        return 0

    tfs = tuple(tf.strip().upper() for tf in args.timeframes.split(",") if tf.strip())
    run_pair_backtest(
        pair_dir,
        symbol,
        timeframes=tfs,
        apply_best=args.apply_best,
        full_year=not args.quick,
    )
    return 0
