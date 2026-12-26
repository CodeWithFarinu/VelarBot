import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer

c = ServiceContainer()
c.mt5.connect()
api = c.mt5.api
t_info = api.terminal_info()
print("Terminal Connected:", t_info.connected)
print("Trade Allowed (Terminal):", t_info.trade_allowed)
print("Expert Advisors Allowed (Terminal):", getattr(t_info, "trade_expert", None))
print("DLL Allowed:", getattr(t_info, "dlls_allowed", None))
