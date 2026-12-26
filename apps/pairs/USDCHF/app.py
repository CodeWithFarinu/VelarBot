"""Standalone VelarBot App for USDCHF.

Usage:
  python apps/pairs/USDCHF/app.py --test --apply-best   # Test all strategies & timeframes on USDCHF
  python apps/pairs/USDCHF/app.py --scan                # Dry-run live MT5 scan for USDCHF
  python apps/pairs/USDCHF/app.py --run                 # Run live bot for ONLY USDCHF
  python apps/pairs/USDCHF/app.py --dashboard           # Launch isolated dashboard on port 8109
"""

from __future__ import annotations

import sys
from pathlib import Path

PAIR_DIR = Path(__file__).resolve().parent
API_DIR = PAIR_DIR.parents[2] / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from velarbot.pair_app import main_pair_cli

SYMBOL = "USDCHF"

if __name__ == "__main__":
    raise SystemExit(main_pair_cli(PAIR_DIR, SYMBOL))
