import sys
from datetime import datetime, timezone
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer


def test_m5_download():
    c = ServiceContainer()
    c.mt5.connect()

    # Try requesting January 2025 M5 specifically
    d_from = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    d_to = datetime(2025, 2, 1, 0, 0, 0, tzinfo=timezone.utc)

    print("Testing M5 download for Jan 2025...")
    for sym in ["EURUSD", "USDJPY", "XAUUSD"]:
        try:
            df = c.feed.candles_range(sym, "M5", d_from, d_to)
            print(
                f" {sym} M5 Jan 2025: {len(df)} bars ({df.index[0]} to {df.index[-1]})"
            )
        except Exception as e:
            print(f" {sym} M5 Jan 2025: {e}")


if __name__ == "__main__":
    test_m5_download()
