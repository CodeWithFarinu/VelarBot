import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer


def check_live_management():
    c = ServiceContainer()
    c.mt5.connect()
    api = c.mt5.api

    print("Checking live open positions:")
    positions = api.positions_get()
    if not positions:
        print("No open positions.")
        return

    for p in positions:
        print(
            f" Ticket #{p.ticket} | {p.symbol:<10} | Type: {p.type} | Vol: {p.volume} | Open: {p.price_open} | Current: {p.price_current} | SL: {p.sl} | TP: {p.tp} | PnL: ${p.profit:+.2f}"
        )

    print("\nRunning Smart Trade Manager on open positions...")
    actions = c.trade_manager.manage_open_positions()
    if actions:
        for a in actions:
            print(" [ACTION]", a)
    else:
        print(
            " [INFO] Positions monitored. All positions within healthy parameters (no adjustments required yet)."
        )


if __name__ == "__main__":
    check_live_management()
