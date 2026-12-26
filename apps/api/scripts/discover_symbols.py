"""Diagnostic: list the broker's symbols that match common index / oil names.

    python scripts/discover_symbols.py
Useful when setting BROKER_SYMBOL_SUFFIX or checking that US30 / USOIL exist on your broker.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from velarbot.container import ServiceContainer  # noqa: E402

KEYWORDS = [
    "US30",
    "USTEC",
    "DJ30",
    "US500",
    "SPX",
    "OIL",
    "XTI",
    "WTI",
    "BRENT",
    "USOIL",
]


def main() -> None:
    client = ServiceContainer().mt5
    if not client.connect():
        return
    print("Connected. Looking for US30 / Oil related symbols...\n")
    found = sorted(
        (s.name, s.visible, s.trade_mode)
        for s in client.list_symbols()
        if any(k in s.name.upper() for k in KEYWORDS)
    )
    if not found:
        print("No matching symbols found.")
    else:
        print(f"{'Symbol':<18} {'Visible':<8} TradeMode\n" + "-" * 40)
        for name, visible, mode in found:
            print(f"{name:<18} {str(visible):<8} {mode}")
    client.shutdown()


if __name__ == "__main__":
    main()
