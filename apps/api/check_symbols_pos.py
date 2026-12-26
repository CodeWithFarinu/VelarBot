import MetaTrader5 as mt5

if not mt5.initialize():
    print("Failed to initialize MT5")
    exit(1)

all_pos = mt5.positions_get()
print(f"Total positions: {len(all_pos) if all_pos else 0}")
if all_pos:
    for p in all_pos:
        print(
            f"Ticket: {p.ticket}, Symbol: {p.symbol}, Type: {p.type}, Open: {p.price_open}, Profit: {p.profit}"
        )

symbols = [
    "EURUSD.m",
    "USDJPY.m",
    "XAUUSD.m",
    "US30.std",
    "WTI.m",
    "EURJPY.m",
    "BTCUSD.m",
]
for s in symbols:
    p = mt5.positions_get(symbol=s)
    count = len(p) if p else 0
    print(f"  {s}: {count} position(s)")
