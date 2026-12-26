"""Runs each standalone pair app's --test --apply-best one by one and prints a master scorecard."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from velarbot.config.symbols import DEFAULT_SYMBOLS
from velarbot.pair_app import run_pair_backtest


def main() -> None:
    pairs_root = ROOT / "apps" / "pairs"
    summary = []
    for sym in DEFAULT_SYMBOLS:
        pdir = pairs_root / sym
        rep = run_pair_backtest(
            pdir, sym, timeframes=("M5", "M15", "H1"), apply_best=True, quiet=False
        )
        best = rep.get("best_fit") or {}
        summary.append(
            {
                "symbol": sym,
                "profitable_edge": rep.get("profitable_count", 0) > 0,
                "best_strategy": best.get("strategy", "NONE"),
                "best_tf": best.get("timeframe", "-"),
                "trades": best.get("total_trades", 0),
                "win_rate": best.get("win_rate", 0.0),
                "profit_factor": best.get("profit_factor", 0.0),
                "net_profit": best.get("net_profit", 0.0),
                "max_dd_pct": best.get("max_drawdown_pct", 0.0),
            }
        )

    print("\n" + "=" * 88)
    print(
        "MASTER PER-PAIR BEST-FIT SUMMARY (8 STRATEGIES x 3 TIMEFRAMES TESTED INDIVIDUALLY)"
    )
    print("=" * 88)
    print(
        f"{'Pair':<8} {'Edge?':<6} {'Best Strategy':<20} {'TF':<4} {'Trades':>6} {'Win%':>7} {'PF':>6} {'Net($)':>9} {'MaxDD%':>7}"
    )
    print("-" * 88)
    summary.sort(key=lambda x: x["net_profit"], reverse=True)
    for r in summary:
        edge = "YES" if r["profitable_edge"] else "NO"
        print(
            f"{r['symbol']:<8} {edge:<6} {r['best_strategy']:<20} {r['best_tf']:<4} "
            f"{r['trades']:>6d} {r['win_rate']:>6.1f}% {r['profit_factor']:>6.2f} "
            f"{r['net_profit']:>+9.2f} {r['max_dd_pct']:>6.2f}%"
        )

    (pairs_root / "master_pair_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
