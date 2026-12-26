import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer


def inspect():
    c = ServiceContainer()
    c.mt5.connect()

    acc = c.mt5.account_info()
    print("=" * 80)
    print(" MT5 LIVE ACCOUNT STATUS")
    print("=" * 80)
    print(f"Login       : {acc.login}")
    print(f"Server      : {acc.server}")
    print(f"Currency    : {acc.currency}")
    print(f"Leverage    : 1:{acc.leverage}")
    print(f"Balance     : ${acc.balance:,.2f}")
    print(f"Equity      : ${acc.equity:,.2f}")
    print(f"Profit/Loss : ${acc.profit:,.2f}")
    print(f"Margin      : ${acc.margin:,.2f}")
    print(f"Free Margin : ${acc.margin_free:,.2f}")

    print("\n" + "=" * 80)
    print(" CURRENT OPEN POSITIONS")
    print("=" * 80)
    positions = c.mt5.positions()
    if positions:
        for p in positions:
            p_type = "BUY" if p.type == 0 else "SELL"
            p_time = datetime.fromtimestamp(p.time, tz=timezone.utc).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            print(
                f" Ticket #{p.ticket:<10} | {p_time} | {p.symbol:<10} | {p_type:<4} | Vol: {p.volume:<4.2f} | Open: {p.price_open:<10.5f} | Current: {p.price_current:<10.5f} | SL: {p.sl:<10.5f} | TP: {p.tp:<10.5f} | PnL: ${p.profit:>7.2f}"
            )
    else:
        print(" No currently open positions.")

    print("\n" + "=" * 80)
    print(" ALL DEALS HISTORY (LAST 7 DAYS)")
    print("=" * 80)
    now = datetime.now(timezone.utc)
    from_date = now - timedelta(days=7)
    deals = c.mt5.history_deals(from_date, now)
    if deals:
        for d in deals:
            d_time = datetime.fromtimestamp(d.time, tz=timezone.utc).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
            d_type = "BUY" if d.type == 0 else ("SELL" if d.type == 1 else str(d.type))
            entry_type = "IN" if d.entry == 0 else ("OUT" if d.entry == 1 else "IN/OUT")
            print(
                f" Deal #{d.ticket:<10} | {d_time} | Order #{d.order:<10} | {d.symbol:<10} | {entry_type:<4} | {d_type:<4} | Vol: {d.volume:<4.2f} | Price: {d.price:<10.5f} | Profit: ${d.profit:>7.2f} | Comment: {d.comment}"
            )


if __name__ == "__main__":
    inspect()
