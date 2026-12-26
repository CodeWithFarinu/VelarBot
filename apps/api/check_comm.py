import MetaTrader5 as mt5

mt5.initialize()
deals = mt5.history_deals_get()
for d in deals or []:
    print(
        f"Deal {d.ticket}: Symbol={d.symbol}, Profit={d.profit}, Comm={d.commission}, Fee={d.fee}, Swap={d.swap}"
    )
