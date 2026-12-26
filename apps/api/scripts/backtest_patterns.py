"""Backtest the pattern engine against an OHLC CSV.

CSV columns required: time, open, high, low, close. Optional: volume.
Example:
    python scripts/backtest_patterns.py --csv data/EURUSD_M15.csv --pattern ALL
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd
from velarbot.patterns.backtest import PatternBacktester
from velarbot.patterns.base import PatternContext
from velarbot.patterns.registry import PatternRegistry
from velarbot.patterns.service import PatternService


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--pattern", default="ALL")
    ap.add_argument("--max-hold", type=int, default=100)
    args = ap.parse_args()

    df = pd.read_csv(args.csv)
    if "time" not in df.columns:
        raise SystemExit("CSV must contain a 'time' column")
    df["time"] = pd.to_datetime(df["time"], utc=True)
    df = df.set_index("time").sort_index()

    registry = PatternRegistry(PatternContext(weight=0.0))
    # Backtester only needs the registry; the feed/catalog are unused.
    service = PatternService.__new__(PatternService)
    service.registry = registry
    result = PatternBacktester(service).run(
        df, None if args.pattern == "ALL" else args.pattern, args.max_hold
    )
    print(json.dumps(result, indent=2, default=str))


if __name__ == "__main__":
    main()
