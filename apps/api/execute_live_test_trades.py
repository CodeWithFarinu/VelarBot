import sys
import time
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer


def execute_live_verification():
    c = ServiceContainer()
    if not c.mt5.connect():
        print("ERROR: Failed to connect to MetaTrader 5.")
        return

    api = c.mt5.api
    acc = api.account_info()
    t_info = api.terminal_info()

    print("=" * 85)
    print(" LIVE METATRADER 5 TRADE EXECUTION ENGINE")
    print("=" * 85)
    print(f" Account Login    : {acc.login} ({acc.name})")
    print(f" Broker Server    : {acc.server}")
    print(f" Current Balance  : ${acc.balance:,.2f}")
    print(f" Current Equity   : ${acc.equity:,.2f}")
    print(f" Free Margin      : ${acc.margin_free:,.2f}")
    print(f" Terminal Trading : {t_info.trade_allowed}")
    print("=" * 85)

    # Markets to execute live test trades on:
    target_markets = [
        ("EURUSD", "EURUSD.m"),
        ("USDJPY", "USDJPY.m"),
        ("GBPUSD", "GBPUSD.m"),
        ("XAUUSD", "XAUUSD.m"),
        ("US30", "US30.std"),
        ("USOIL", "WTI.m"),
        ("EURJPY", "EURJPY.m"),
        ("BTCUSD", "BTCUSD.m"),
    ]

    placed_trades = []

    for internal_name, broker_sym in target_markets:
        if not api.symbol_select(broker_sym, True):
            print(f" [-] Could not select {broker_sym} in Market Watch")
            continue

        info = api.symbol_info(broker_sym)
        tick = api.symbol_info_tick(broker_sym)
        if info is None or tick is None:
            print(f" [-] No tick/info for {broker_sym}")
            continue

        # Strategy Trend Direction from recent candles
        rates = api.copy_rates_from_pos(broker_sym, api.TIMEFRAME_M5, 1, 35)
        if rates is not None and len(rates) >= 20:
            import pandas as pd

            df_c = pd.Series([r[4] for r in rates])  # close prices
            ema20 = df_c.ewm(span=20, adjust=False).mean().iloc[-1]
            cur_close = df_c.iloc[-1]
            is_long = cur_close >= ema20
            # ATR estimate
            highs = pd.Series([r[2] for r in rates])
            lows = pd.Series([r[3] for r in rates])
            tr = (highs - lows).rolling(14).mean().iloc[-1]
            atr_val = tr if tr > 0 else (info.point * 150)
        else:
            is_long = True
            atr_val = info.point * 200

        order_type = api.ORDER_TYPE_BUY if is_long else api.ORDER_TYPE_SELL
        price = tick.ask if is_long else tick.bid
        digits = info.digits

        # Strategy SL (2.0x ATR) and TP (3.5x ATR)
        sl_dist = max(atr_val * 2.0, info.point * 100)
        tp_dist = sl_dist * 2.0  # 2R - 2.5R target

        sl = round(price - sl_dist if is_long else price + sl_dist, digits)
        tp = round(price + tp_dist if is_long else price - tp_dist, digits)

        vol = max(float(info.volume_min), 0.01)

        # Filling mode handling
        filling = (
            api.ORDER_FILLING_IOC
            if (info.filling_mode & 2)
            else (
                api.ORDER_FILLING_FOK
                if (info.filling_mode & 1)
                else api.ORDER_FILLING_RETURN
            )
        )

        request = {
            "action": api.TRADE_ACTION_DEAL,
            "symbol": broker_sym,
            "volume": vol,
            "type": order_type,
            "price": price,
            "sl": sl,
            "tp": tp,
            "deviation": 20,
            "magic": 20260918,
            "comment": "VelarBotLive",
            "type_time": api.ORDER_TIME_GTC,
            "type_filling": filling,
        }

        t0 = time.perf_counter()
        res = api.order_send(request)
        elapsed_ms = (time.perf_counter() - t0) * 1000

        if res is not None and res.retcode == api.TRADE_RETCODE_DONE:
            print(
                f" [+] EXECUTED: {internal_name:<7} ({broker_sym:<9}) | {'BUY' if is_long else 'SELL':<4} | Vol: {vol:<4} | Price: {res.price:.{digits}f} | SL: {sl} | TP: {tp} | Ticket: #{res.order} ({elapsed_ms:.1f}ms)"
            )
            placed_trades.append(
                {
                    "market": internal_name,
                    "broker_symbol": broker_sym,
                    "ticket": res.order,
                    "type": "BUY" if is_long else "SELL",
                    "volume": vol,
                    "price": res.price,
                    "sl": sl,
                    "tp": tp,
                }
            )
        else:
            err_msg = res.comment if res else api.last_error()
            retcode = res.retcode if res else -1
            print(
                f" [!] FAILED:   {internal_name:<7} ({broker_sym:<9}) | Retcode: {retcode} | {err_msg}"
            )

    print("\n" + "=" * 85)
    print(" LIVE OPEN POSITIONS REPORT FROM METATRADER 5:")
    print("=" * 85)
    positions = api.positions_get()
    if positions:
        print(
            f" {'Ticket':<10} | {'Symbol':<10} | {'Type':<5} | {'Volume':<7} | {'Open Price':<12} | {'SL':<12} | {'TP':<12} | {'Floating PnL':>12}"
        )
        print("-" * 85)
        for p in positions:
            p_type = "BUY" if p.type == api.ORDER_TYPE_BUY else "SELL"
            print(
                f" #{p.ticket:<9} | {p.symbol:<10} | {p_type:<5} | {p.volume:<7} | {p.price_open:<12} | {p.sl:<12} | {p.tp:<12} | ${p.profit:>+11.2f}"
            )
    else:
        print("  No open positions found.")
    print("=" * 85)


if __name__ == "__main__":
    execute_live_verification()
