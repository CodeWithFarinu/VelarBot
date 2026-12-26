"""Standalone VelarBot App for EURUSD.

Usage:
  python apps/pairs/EURUSD/app.py --test --apply-best   # Test all strategies & timeframes on EURUSD
  python apps/pairs/EURUSD/app.py --scan                # Dry-run live MT5 scan for EURUSD
  python apps/pairs/EURUSD/app.py --run                 # Run live bot for ONLY EURUSD
  python apps/pairs/EURUSD/app.py --dashboard           # Launch isolated dashboard on port 8102
"""

from __future__ import annotations

import sys
from pathlib import Path

PAIR_DIR = Path(__file__).resolve().parent
API_DIR = PAIR_DIR.parents[2] / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from velarbot.pair_app import main_pair_cli

SYMBOL = "EURUSD"

if __name__ == "__main__":
    raise SystemExit(main_pair_cli(PAIR_DIR, SYMBOL))
