"""VelarBot 2027 ($1,000 -> $100,000) Per-Pair Sniper Build & Certification Tracker.

Tracks every pair individually through 5 strict institutional engineering gates:
  0. UNTESTED            - Pair app scaffolded, not yet audited on full-year causal engine
  1. REWORK_STRATEGY     - Tested across 12 months; needs custom entry/session tuning
  2. NEEDS_TUNING        - Positive net profit, needs toxic-hour filter or OOS stabilization
  3. WALK_FORWARD_PASSED - Profitable in BOTH 8m In-Sample AND 4m Unseen Out-of-Sample
  4. DEMO_FORWARD        - Running standalone live on MT5 demo (target >= 20 live trades)
  5. CERTIFIED_2027      - Graduated into the 2027 live compounding portfolio ($1k -> $100k)

Usage:
  python apps/pairs/tracker.py status
  python apps/pairs/tracker.py audit --all
  python apps/pairs/tracker.py audit XAUUSD
  python apps/pairs/tracker.py inspect XAUUSD
  python apps/pairs/tracker.py promote XAUUSD --stage DEMO_FORWARD --note "Started standalone demo"
  python apps/pairs/tracker.py note XAUUSD "Blocked 12:00 UTC chop; PF jumped to 1.42"
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

PAIRS_ROOT = Path(__file__).resolve().parent
ROOT = PAIRS_ROOT.parents[1]
API_DIR = ROOT / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from velarbot.config.symbols import DEFAULT_SYMBOLS
from velarbot.pair_app import run_pair_backtest

REGISTRY_FILE = PAIRS_ROOT / "build_registry.json"

VALID_STAGES = (
    "UNTESTED",
    "REWORK_STRATEGY",
    "NEEDS_TUNING",
    "WALK_FORWARD_PASSED",
    "DEMO_FORWARD",
    "CERTIFIED_2027",
)


def load_registry() -> Dict[str, Any]:
    if REGISTRY_FILE.exists():
        try:
            return json.loads(REGISTRY_FILE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "project": "VelarBot 2027 Sniper Compounding Engine ($1,000 -> $100,000)",
        "start_capital_usd": 1000.0,
        "target_capital_usd": 100000.0,
        "updated_at_utc": datetime.now(timezone.utc).isoformat(),
        "pairs": {},
    }


def save_registry(reg: Dict[str, Any]) -> None:
    reg["updated_at_utc"] = datetime.now(timezone.utc).isoformat()
    REGISTRY_FILE.write_text(json.dumps(reg, indent=2), encoding="utf-8")


def sync_pair_from_report(
    reg: Dict[str, Any], symbol: str, rep: Dict[str, Any]
) -> None:
    best = rep.get("best_fit") or {}
    pairs = reg.setdefault("pairs", {})
    entry = pairs.setdefault(symbol, {"symbol": symbol, "iterations": 0, "notes": []})
    entry["iterations"] = int(entry.get("iterations", 0)) + 1

    # Preserve manual promotions (DEMO_FORWARD / CERTIFIED_2027) unless forced
    cur_stage = entry.get("stage", "UNTESTED")
    rec_stage = best.get("stage_recommendation", "REWORK_STRATEGY")
    if cur_stage not in ("DEMO_FORWARD", "CERTIFIED_2027"):
        entry["stage"] = rec_stage

    entry.update(
        {
            "grade": best.get("grade", "F"),
            "best_strategy": best.get("strategy", "NONE"),
            "timeframe": best.get("timeframe", "-"),
            "window": rep.get("window", {}),
            "trades_1y": int(best.get("total_trades", 0)),
            "win_rate": float(best.get("win_rate", 0.0)),
            "profit_factor": float(best.get("profit_factor", 0.0)),
            "net_1y_usd": float(best.get("net_profit", 0.0)),
            "in_sample_net_usd": float(best.get("in_sample_net", 0.0)),
            "out_of_sample_net_usd": float(best.get("out_of_sample_net", 0.0)),
            "out_of_sample_pf": float(best.get("out_of_sample_pf", 0.0)),
            "max_dd_pct": float(best.get("max_drawdown_pct", 0.0)),
            "expectancy_usd": float(best.get("expectancy", 0.0)),
            "expectancy_r": float(best.get("expectancy_r", 0.0)),
            "profitable_months": int(best.get("profitable_months", 0)),
            "active_months": int(best.get("active_months", 0)),
            "best_session": best.get("best_session", "N/A"),
            "toxic_hours_utc": best.get("toxic_hours_utc", []),
            "diagnosis": best.get("diagnosis", ""),
            "last_audited_utc": datetime.now(timezone.utc).isoformat(),
        }
    )


def cmd_audit(symbols: List[str], quiet_each: bool = False) -> None:
    reg = load_registry()
    for sym in symbols:
        sym = sym.upper()
        pdir = PAIRS_ROOT / sym
        if not pdir.exists():
            print(f"Pair folder not found: {pdir}")
            continue
        rep = run_pair_backtest(
            pdir,
            sym,
            timeframes=("M5", "M15", "H1"),
            apply_best=True,
            quiet=quiet_each,
            full_year=True,
        )
        sync_pair_from_report(reg, sym, rep)
        save_registry(reg)
    cmd_status()


def cmd_status() -> None:
    reg = load_registry()
    pairs_map: Dict[str, Any] = reg.get("pairs", {})

    rows = []
    for sym in DEFAULT_SYMBOLS:
        d = pairs_map.get(
            sym,
            {
                "symbol": sym,
                "stage": "UNTESTED",
                "grade": "-",
                "best_strategy": "-",
                "timeframe": "-",
            },
        )
        rows.append(d)

    grade_order = {"A+": 0, "A": 1, "B+": 2, "B": 3, "B-": 4, "C": 5, "F": 6, "-": 7}
    rows.sort(
        key=lambda r: (
            grade_order.get(r.get("grade", "-"), 9),
            -float(r.get("net_1y_usd", 0.0)),
        )
    )

    print("\n" + "=" * 116)
    print(
        "VELARBOT 2027 ($1,000 -> $100,000) PER-PAIR SNIPER BUILD & CERTIFICATION TRACKER"
    )
    print("=" * 116)
    print(
        f"{'Pair':<8} {'Grd':<3} {'Stage':<20} {'Strategy':<18} {'TF':<4} {'1Y Trd':>6} {'Win%':>6} {'1Y PF':>6} {'1Y Net$':>9} {'IS$':>8} {'OOS$':>8} {'DD%':>6} {'WinMo':>6}"
    )
    print("-" * 116)

    passing_pairs = []
    tuning_pairs = []
    rework_pairs = []

    for r in rows:
        wm = (
            f"{r.get('profitable_months', 0)}/{r.get('active_months', 0)}"
            if r.get("active_months")
            else "-"
        )
        stg = r.get("stage", "UNTESTED")
        print(
            f"{r['symbol']:<8} {r.get('grade', '-'):<3} {stg:<20} {r.get('best_strategy', '-'):<18} {r.get('timeframe', '-'):<4} "
            f"{int(r.get('trades_1y', 0)):>6d} {float(r.get('win_rate', 0.0)):>5.1f}% {float(r.get('profit_factor', 0.0)):>6.2f} "
            f"{float(r.get('net_1y_usd', 0.0)):>+9.2f} {float(r.get('in_sample_net_usd', 0.0)):>+8.2f} "
            f"{float(r.get('out_of_sample_net_usd', 0.0)):>+8.2f} {float(r.get('max_dd_pct', 0.0)):>5.2f}% {wm:>6}"
        )
        if stg in ("WALK_FORWARD_PASSED", "DEMO_FORWARD", "CERTIFIED_2027"):
            passing_pairs.append(r)
        elif stg == "NEEDS_TUNING":
            tuning_pairs.append(r)
        else:
            rework_pairs.append(r)

    # Portfolio Compounding Projection from ONLY Walk-Forward Passing / Certified Pairs!
    print("-" * 116)
    total_wf_trades_1y = sum(int(p.get("trades_1y", 0)) for p in passing_pairs)
    weighted_exp_r = sum(
        float(p.get("expectancy_r", 0.0)) * int(p.get("trades_1y", 0))
        for p in passing_pairs
    ) / max(1, total_wf_trades_1y)
    print(
        f"Walk-Forward Passed / Certified Pairs : {len(passing_pairs)} / {len(DEFAULT_SYMBOLS)} -> {[p['symbol'] for p in passing_pairs]}"
    )
    print(
        f"Needs Minor Filter/Session Tuning     : {len(tuning_pairs)} -> {[p['symbol'] for p in tuning_pairs]}"
    )
    print(
        f"Needs Strategy Rework                 : {len(rework_pairs)} -> {[p['symbol'] for p in rework_pairs]}"
    )

    if passing_pairs and total_wf_trades_1y > 0 and weighted_exp_r > 0:
        print(
            f"\n--- 2027 FULL-YEAR PORTFOLIO COMPOUNDING PROJECTION (USING ONLY {len(passing_pairs)} WALK-FORWARD PASSED PAIRS) ---"
        )
        print(
            f"Combined Annual Verified Trades: ~{total_wf_trades_1y} trades/year (~{total_wf_trades_1y / 252:.2f} sniper trades/day) | Avg Edge: +{weighted_exp_r:.2f}R / trade"
        )
        for risk_pct in (0.0075, 0.0125, 0.0175, 0.0225):
            # Geometric compounding approximation: E_final = 1000 * (1 + risk_pct * weighted_exp_r) ^ N
            per_trade_growth = max(-0.05, risk_pct * weighted_exp_r)
            proj_eq = 1000.0 * math.pow(1.0 + per_trade_growth, total_wf_trades_1y)
            daily_eq_rate = (math.pow(proj_eq / 1000.0, 1.0 / 252.0) - 1.0) * 100.0
            print(
                f"  Risk {risk_pct * 100:4.2f}%/trade -> Projected 12-Month Equity: ${proj_eq:>10,.2f} (~{daily_eq_rate:.2f}%/trading day compounded)"
            )

    if tuning_pairs:
        nxt = tuning_pairs[0]
        print(
            f"\nNEXT RECOMMENDED PAIR TO TUNE: {nxt['symbol']} ({nxt.get('best_strategy')} {nxt.get('timeframe')}) -> {nxt.get('diagnosis')}"
        )
    elif rework_pairs:
        nxt = rework_pairs[0]
        print(
            f"\nNEXT RECOMMENDED PAIR TO REBUILD: {nxt['symbol']} -> {nxt.get('diagnosis')}"
        )


def cmd_inspect(symbol: str) -> None:
    symbol = symbol.upper()
    reg = load_registry()
    entry = reg.get("pairs", {}).get(symbol)
    prof_path = PAIRS_ROOT / symbol / "pair_profile.json"
    if not entry and not prof_path.exists():
        print(
            f"No audit data for {symbol}. Run: python apps/pairs/tracker.py audit {symbol}"
        )
        return
    prof = (
        json.loads(prof_path.read_text(encoding="utf-8")) if prof_path.exists() else {}
    )
    print(f"\n=== {symbol} DEEP BUILD DOSSIER ===")
    if entry:
        print(
            f"Stage      : {entry.get('stage')} (Grade {entry.get('grade')}, Iterations={entry.get('iterations', 1)})"
        )
        print(
            f"Champion   : {entry.get('best_strategy')} on {entry.get('timeframe')} ({entry.get('window', {}).get('start')} -> {entry.get('window', {}).get('end')})"
        )
        print(
            f"1Y Metrics : Trades={entry.get('trades_1y')} | WR={entry.get('win_rate')}% | PF={entry.get('profit_factor')} | Net=${entry.get('net_1y_usd'):+.2f} | MaxDD={entry.get('max_dd_pct')}%"
        )
        print(
            f"Walk-Fwd   : In-Sample(8m)=${entry.get('in_sample_net_usd'):+.2f} | Out-of-Sample(4m)=${entry.get('out_of_sample_net_usd'):+.2f} (OOS PF={entry.get('out_of_sample_pf')})"
        )
        print(
            f"Best Sess  : {entry.get('best_session')} | Toxic UTC Hours: {entry.get('toxic_hours_utc')}"
        )
        print(f"Diagnosis  : {entry.get('diagnosis')}")
    monthly = prof.get("monthly_performance", {})
    if monthly:
        print("\nMonth-by-Month 12M Calendar:")
        for ym, m in sorted(monthly.items()):
            tag = "WIN " if m["profit"] > 0 else "LOSS"
            print(
                f"  {ym} [{tag}] : {m['trades']:>3d} trades | WR={m['win_rate']:>5.1f}% | Net=${m['profit']:>+8.2f}"
            )
    notes = (entry or {}).get("notes", [])
    if notes:
        print("\nEngineering Build Log:")
        for n in notes[-10:]:
            print(f"  [{n['ts'][:16]}] ({n['stage']}) {n['note']}")


def cmd_promote_or_note(symbol: str, stage: str | None, note: str | None) -> None:
    symbol = symbol.upper()
    reg = load_registry()
    entry = reg.setdefault("pairs", {}).setdefault(
        symbol, {"symbol": symbol, "stage": "UNTESTED", "iterations": 0, "notes": []}
    )
    if stage:
        stage = stage.upper()
        if stage not in VALID_STAGES:
            raise SystemExit(f"Invalid stage '{stage}'. Choose from: {VALID_STAGES}")
        entry["stage"] = stage
    if note:
        entry.setdefault("notes", []).append(
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "stage": entry.get("stage", "UNTESTED"),
                "note": note,
            }
        )
    save_registry(reg)
    print(
        f"Updated {symbol}: stage={entry.get('stage')} (notes={len(entry.get('notes', []))})"
    )


def main() -> int:
    ap = argparse.ArgumentParser(
        description="VelarBot Per-Pair Sniper Build & Certification Tracker"
    )
    sub = ap.add_subparsers(dest="cmd")

    sub.add_parser(
        "status",
        help="Show the 15-pair certification scoreboard & 2027 compounding projection",
    )

    p_aud = sub.add_parser(
        "audit", help="Run full-year causal walk-forward audit on 1 pair or --all"
    )
    p_aud.add_argument("symbol", nargs="?", help="Symbol name e.g. XAUUSD")
    p_aud.add_argument(
        "--all", action="store_true", help="Audit all 15 pairs one-by-one"
    )

    p_ins = sub.add_parser(
        "inspect", help="Show 12-month calendar, leaking hours & build log for one pair"
    )
    p_ins.add_argument("symbol", help="Symbol name e.g. XAUUSD")

    p_pro = sub.add_parser(
        "promote", help="Promote a pair to DEMO_FORWARD or CERTIFIED_2027"
    )
    p_pro.add_argument("symbol", help="Symbol name e.g. XAUUSD")
    p_pro.add_argument("--stage", required=True, choices=VALID_STAGES)
    p_pro.add_argument("--note", default="", help="Reason/milestone note")

    p_not = sub.add_parser(
        "note", help="Record an engineering build log note for a pair"
    )
    p_not.add_argument("symbol", help="Symbol name e.g. XAUUSD")
    p_not.add_argument("text", help="Build note text")

    args = ap.parse_args()
    if args.cmd == "audit":
        syms = (
            list(DEFAULT_SYMBOLS)
            if args.all or not args.symbol
            else [args.symbol.upper()]
        )
        cmd_audit(syms)
        return 0
    if args.cmd == "inspect":
        cmd_inspect(args.symbol)
        return 0
    if args.cmd == "promote":
        cmd_promote_or_note(
            args.symbol, args.stage, args.note or f"Promoted to {args.stage}"
        )
        return 0
    if args.cmd == "note":
        cmd_promote_or_note(args.symbol, None, args.text)
        return 0

    cmd_status()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
