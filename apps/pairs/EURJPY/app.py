"""Standalone VelarBot App for EURJPY.

Usage:
  python apps/pairs/EURJPY/app.py --test --apply-best   # Test all strategies & timeframes on EURJPY
  python apps/pairs/EURJPY/app.py --scan                # Dry-run live MT5 scan for EURJPY
  python apps/pairs/EURJPY/app.py --run                 # Run live bot for ONLY EURJPY
  python apps/pairs/EURJPY/app.py --dashboard           # Launch isolated dashboard on port 8106
"""

from __future__ import annotations

import sys
from pathlib import Path

PAIR_DIR = Path(__file__).resolve().parent
API_DIR = PAIR_DIR.parents[2] / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from velarbot.pair_app import main_pair_cli

SYMBOL = "EURJPY"

if __name__ == "__main__":
    raise SystemExit(main_pair_cli(PAIR_DIR, SYMBOL))
