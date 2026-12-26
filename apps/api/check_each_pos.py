import MetaTrader5 as mt5

mt5.initialize()
pos_ids = [
    2659208838,
    2659208872,
    2659208875,
    2659208879,
    2659208882,
    2659208885,
    2659208891,
    2659208895,
]
for pid in pos_ids:
    deals = mt5.history_deals_get(position=pid)
    print(f"Position #{pid}: {len(deals) if deals else 0} deal(s)")
    if deals:
        for d in deals:
            print(
                f"   Deal #{d.ticket}, entry={d.entry}, type={d.type}, sym={d.symbol}, profit={d.profit}, comm={d.commission}, comment={d.comment}"
            )
