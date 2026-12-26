"""Generates all 15 standalone single-pair apps under apps/pairs/<SYMBOL>/."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
API_DIR = ROOT / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from velarbot.config.symbols import DEFAULT_SYMBOLS

APP_TEMPLATE = '''"""Standalone VelarBot App for {symbol}.

Usage:
  python apps/pairs/{symbol}/app.py --test --apply-best   # Test all strategies & timeframes on {symbol}
  python apps/pairs/{symbol}/app.py --scan                # Dry-run live MT5 scan for {symbol}
  python apps/pairs/{symbol}/app.py --run                 # Run live bot for ONLY {symbol}
  python apps/pairs/{symbol}/app.py --dashboard           # Launch isolated dashboard on port {port}
"""

from __future__ import annotations

import sys
from pathlib import Path

PAIR_DIR = Path(__file__).resolve().parent
API_DIR = PAIR_DIR.parents[2] / "apps" / "api"
if str(API_DIR) not in sys.path:
    sys.path.insert(0, str(API_DIR))

from velarbot.pair_app import main_pair_cli

SYMBOL = "{symbol}"

if __name__ == "__main__":
    raise SystemExit(main_pair_cli(PAIR_DIR, SYMBOL))
'''

ENV_TEMPLATE = """# Isolated configuration for {symbol} standalone app
APP_NAME=VelarBot-{symbol}
ONLY_SYMBOLS={symbol}
BOT_MAGIC={magic}
DASH_HOST=127.0.0.1
DASH_PORT={port}
TIMEFRAME_ENTRY=M5
TIMEFRAME_STRUCTURE=M15
TIMEFRAME_BIAS=H1

# Inherits MT5 credentials, BROKER_SYMBOL_SUFFIX, and prop-firm defaults from apps/api/.env
# Override any pair-specific risk or scalp settings below:
RISK_PER_TRADE=0.0075
MAX_SIMULTANEOUS_TRADES=1
DAILY_PROFIT_TARGET=0.025
DAILY_PROFIT_CAP_USD=27.50
MAX_DAILY_LOSS=0.038
SCALP_PROFIT_TARGET_USD=2.50
SCALP_PULLBACK_ARM_USD=3.00
SCALP_NEUTRAL_BANK_USD=4.20
SCALP_PROFIT_MAX_USD=8.00
"""


def main() -> None:
    pairs_root = ROOT / "apps" / "pairs"
    for idx, sym in enumerate(DEFAULT_SYMBOLS, start=1):
        pdir = pairs_root / sym
        (pdir / "var").mkdir(parents=True, exist_ok=True)
        port = 8100 + idx
        magic = 20261000 + idx

        (pdir / "app.py").write_text(
            APP_TEMPLATE.format(symbol=sym, port=port), encoding="utf-8"
        )
        env_path = pdir / ".env"
        if not env_path.exists():
            env_path.write_text(
                ENV_TEMPLATE.format(symbol=sym, port=port, magic=magic),
                encoding="utf-8",
            )
        print(
            f"Created standalone app: apps/pairs/{sym}/app.py (port={port}, magic={magic})"
        )


if __name__ == "__main__":
    main()
