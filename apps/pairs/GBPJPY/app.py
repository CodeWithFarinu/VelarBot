"""Standalone VelarBot App for GBPJPY.

Usage:
  python apps/pairs/GBPJPY/app.py --test --apply-best   # Test all strategies & timeframes on GBPJPY
  python apps/pairs/GBPJPY/app.py --scan                # Dry-run live MT5 scan for GBPJPY
  python apps/pairs/GBPJPY/app.py --run                 # Run live bot for ONLY GBPJPY
  python apps/pairs/GBPJPY/app.py --dashboard           # Launch isolated dashboard on port 8105
"""

from __future__ import annotations

import sys
from pathlib import Path

PAIR_DIR = Path(__file__).resolve().parent
API_DIR = PAIR_DIR.parents[2] / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from velarbot.pair_app import main_pair_cli

SYMBOL = "GBPJPY"

if __name__ == "__main__":
    raise SystemExit(main_pair_cli(PAIR_DIR, SYMBOL))
