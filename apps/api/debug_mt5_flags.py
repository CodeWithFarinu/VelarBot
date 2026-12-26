import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer

c = ServiceContainer()
c.mt5.connect()
api = c.mt5.api

print("=== TERMINAL INFO ===")
t = api.terminal_info()
for attr in dir(t):
    if not attr.startswith("_"):
        print(f"  {attr}: {getattr(t, attr)}")

print("\n=== ACCOUNT INFO ===")
a = api.account_info()
for attr in dir(a):
    if not attr.startswith("_"):
        print(f"  {attr}: {getattr(a, attr)}")
