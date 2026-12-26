import sys
from datetime import datetime, timezone
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer


def inspect_limits():
    c = ServiceContainer()
    c.mt5.connect()

    symbols = ["EURUSD", "USDJPY", "XAUUSD", "USOIL", "EURJPY", "BTCUSD"]
    timeframes = ["M5", "M15", "H1", "D1"]

    print("=" * 80)
    print(" MT5 HISTORICAL DATA DEPTH & 2025 AUDIT")
    print("=" * 80)

    # 1. Test 2025 data range
    d_from = datetime(2025, 1, 1, 0, 0, 0, tzinfo=timezone.utc)
    d_to = datetime(2025, 12, 31, 23, 59, 59, tzinfo=timezone.utc)

    for sym in symbols:
        print(f"\n--- Symbol: {sym} ({c.settings.catalog.to_broker(sym)}) ---")
        for tf in timeframes:
            try:
                df = c.feed.candles_range(sym, tf, d_from, d_to)
                if not df.empty:
                    print(
                        f"  [2025] {tf:<4}: {len(df):>6} bars | From: {df.index[0]} To: {df.index[-1]}"
                    )
                else:
                    print(f"  [2025] {tf:<4}: 0 bars")
            except Exception as e:
                print(f"  [2025] {tf:<4}: Error {e}")

        # Also check maximum depth backwards
        for test_bars in [20000, 10000, 5000]:
            try:
                rates = c.feed.candles(sym, "H1", bars=test_bars)
                print(
                    f"  [MAX H1 depth test {test_bars} bars]: SUCCESS -> Earliest: {rates.index[0]}"
                )
                break
            except Exception as e:
                pass


if __name__ == "__main__":
    inspect_limits()
