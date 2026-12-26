import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer

c = ServiceContainer()
c.mt5.connect()
api = c.mt5.api

# Check symbols matching US30, WTI, OIL in MT5
all_symbols = api.symbols_get()
names = [s.name for s in all_symbols]

print("Matching US30:")
for n in names:
    if "30" in n or "DOW" in n or "DJ" in n:
        print(" ", n)

print("\nMatching OIL / WTI / CRUDE:")
for n in names:
    if "OIL" in n or "WTI" in n or "BRENT" in n:
        print(" ", n)
