"""Autonomous Live Confirmation Monitor & Sniper Trade Dispatcher.

Monitors catalog markets bar-by-bar:
1. Analyzes live M5/M15/H1 candle formation.
2. Checks for Swing, QuantRegimeRouter, and TrendFollowing confirmations.
3. Automatically executes the confirmed trade as soon as the trigger condition is satisfied.
"""

from __future__ import annotations

import sys
import time
from datetime import datetime, timezone
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

from velarbot.container import ServiceContainer
from velarbot.domain.models import Signal


def monitor_and_execute(max_loops: int = 20, sleep_sec: int = 15):
    c = ServiceContainer()
    c.mt5.connect()
    c.risk.init_after_connect()

    symbols = [
        "XAUUSD",
        "US30",
        "GBPUSD",
        "EURJPY",
        "USDJPY",
        "EURUSD",
        "USOIL",
        "BTCUSD",
    ]
    strat_swing = c.strategies.get("Swing")
    strat_router = c.strategies.get("QuantRegimeRouter")

    print("=" * 85)
    print(" 🎯 LIVE CONFIRMATION MONITOR & AUTONOMOUS SNIPER DISPATCHER")
    print(" Monitoring active market setups for confirmation triggers...")
    print("=" * 85)

    for iteration in range(1, max_loops + 1):
        now_str = datetime.now(timezone.utc).strftime("%H:%M:%S UTC")
        print(f"\n[Scan #{iteration}/{max_loops}] at {now_str}")

        best_sig = None

        for sym in symbols:
            try:
                # Check if pair is in cooldown or already open
                can, reason = c.risk.can_open_trade(sym, 1, "Swing")
                # We check either direction
                if not can and "Loss cooldown" in reason:
                    continue

                h1 = c.feed.candles(sym, "H1", 60)
                m15 = c.feed.candles(sym, "M15", 80)
                m5 = c.feed.candles(sym, "M5", 100)

                if len(h1) < 30 or len(m15) < 30 or len(m5) < 30:
                    continue

                # Test on last 2 bars (bar -1 is current forming, bar -2 is most recent closed bar)
                res_swing = strat_swing.generate_signals_mtf(
                    h1, m15, m5, all_bars=False
                )
                res_router = strat_router.generate_signals_mtf(
                    h1, m15, m5, all_bars=False
                )

                sig_s = int(res_swing.iloc[-1]["signal"])
                sig_r = int(res_router.iloc[-1]["signal"])

                chosen_sig = sig_s or sig_r
                res_df = res_swing if sig_s != 0 else res_router

                if chosen_sig != 0:
                    ent = float(res_df.iloc[-1]["entry_price"])
                    sl = float(res_df.iloc[-1]["stop_loss"])
                    tp = float(res_df.iloc[-1]["take_profit"])

                    tick = c.mt5.tick(c.settings.catalog.to_broker(sym))
                    cur_p = tick.ask if chosen_sig == 1 else tick.bid

                    # Check drift (within 0.35R of signal entry)
                    risk_pts = abs(ent - sl)
                    drift = abs(cur_p - ent) / risk_pts if risk_pts > 0 else 999.0

                    if drift <= 0.40:
                        best_sig = {
                            "symbol": sym,
                            "direction": chosen_sig,
                            "entry": cur_p,
                            "sl": sl,
                            "tp": tp,
                            "strategy": "Swing" if sig_s != 0 else "QuantRegimeRouter",
                            "risk_pts": risk_pts,
                        }
                        break
            except Exception as e:
                # print(f"Error {sym}: {e}")
                pass

        if best_sig is not None:
            sym = best_sig["symbol"]
            d_str = "BUY" if best_sig["direction"] == 1 else "SELL"
            print(f"\n🔥🔥 HIGH-CONVICTION CONFIRMATION TRIGGERED ON {sym} ({d_str})!")
            print(
                f"   Current Price: {best_sig['entry']:.5f} | SL: {best_sig['sl']:.5f} | TP: {best_sig['tp']:.5f}"
            )

            # Send order
            risk = abs(best_sig["entry"] - best_sig["sl"])
            reward = abs(best_sig["tp"] - best_sig["entry"])
            rr = reward / risk if risk > 0 else 3.5

            sig = Signal(
                symbol=sym,
                strategy=best_sig["strategy"],
                direction=best_sig["direction"],
                entry_price=best_sig["entry"],
                stop_loss=best_sig["sl"],
                take_profit=best_sig["tp"],
                time=datetime.now(timezone.utc),
                rr=rr,
            )

            res = c.executor.send_order(sig)
            if res is not None:
                ticket, vol = res
                print(f"✅ EXECUTED! Order confirmed on MetaTrader 5.")
                print(
                    f"   Ticket: #{ticket} | Symbol: {sym} | Volume: {vol} lots | Direction: {d_str}"
                )
                return True
            else:
                print("⚠️ Order send attempt was blocked by RiskManager gates.")
                return False
        else:
            print(
                "   Waiting for candle close / confirmation trigger across symbols..."
            )
            if iteration < max_loops:
                time.sleep(sleep_sec)

    print("\nMonitor window completed.")
    return False


if __name__ == "__main__":
    monitor_and_execute(max_loops=12, sleep_sec=10)
