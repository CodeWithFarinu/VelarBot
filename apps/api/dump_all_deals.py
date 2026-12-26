from datetime import datetime, timezone

import MetaTrader5 as mt5

if not mt5.initialize():
    print("Failed to initialize MT5")
    exit(1)

deals = mt5.history_deals_get(datetime(2020, 1, 1), datetime.now())
print(f"Total deals in history: {len(deals) if deals else 0}")
for d in deals or []:
    time_str = datetime.fromtimestamp(d.time, tz=timezone.utc).strftime(
        "%Y-%m-%d %H:%M:%S"
    )
    print(
        f"Deal #{d.ticket} | Time: {time_str} | Order #{d.order} | PosID #{d.position_id} | Symbol: {d.symbol} | Entry: {d.entry} | Profit: {d.profit} | Comment: {d.comment}"
    )
