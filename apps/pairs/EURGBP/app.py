"""Standalone VelarBot App for EURGBP.

Usage:
  python apps/pairs/EURGBP/app.py --test --apply-best   # Test all strategies & timeframes on EURGBP
  python apps/pairs/EURGBP/app.py --scan                # Dry-run live MT5 scan for EURGBP
  python apps/pairs/EURGBP/app.py --run                 # Run live bot for ONLY EURGBP
  python apps/pairs/EURGBP/app.py --dashboard           # Launch isolated dashboard on port 8111
"""

from __future__ import annotations

import sys
from pathlib import Path

PAIR_DIR = Path(__file__).resolve().parent
API_DIR = PAIR_DIR.parents[2] / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from velarbot.pair_app import main_pair_cli

SYMBOL = "EURGBP"

if __name__ == "__main__":
    raise SystemExit(main_pair_cli(PAIR_DIR, SYMBOL))
