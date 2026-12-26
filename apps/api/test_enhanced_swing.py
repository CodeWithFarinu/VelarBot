import sys
from pathlib import Path

_DIR = Path(__file__).resolve().parent
if str(_DIR) not in sys.path:
    sys.path.insert(0, str(_DIR))

import numpy as np
import pandas as pd
from velarbot.analytics.backtester import StrategyBacktester
from velarbot.container import ServiceContainer
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import adx, atr, ema, rsi
from velarbot.strategies.swing import Swing


class EnhancedSwing(Swing):
    name = "EnhancedSwing"

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        if len(df_m5) < 35 or len(df_h1) < 25 or len(df_m15) < 20:
            return df

        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        # H1 Macro Trend
        h1_e50 = ema(df_h1["close"], 50 if len(df_h1) >= 50 else 20)
        h1_e200 = ema(df_h1["close"], 200 if len(df_h1) >= 200 else len(df_h1) - 1)
        h1_df = pd.DataFrame(
            {"h1_c": df_h1["close"], "h1_50": h1_e50, "h1_200": h1_e200},
            index=df_h1.index,
        )
        aligned_h1 = h1_df.reindex(df_m5.index, method="ffill")
        macro_bull = (aligned_h1["h1_c"] >= aligned_h1["h1_50"]) & (
            aligned_h1["h1_50"] >= aligned_h1["h1_200"]
        )
        macro_bear = (aligned_h1["h1_c"] <= aligned_h1["h1_50"]) & (
            aligned_h1["h1_50"] <= aligned_h1["h1_200"]
        )

        # M15 Intermediate Trend Confirmation
        m15_e20 = ema(df_m15["close"], 20)
        m15_df = pd.DataFrame(
            {"m15_c": df_m15["close"], "m15_20": m15_e20}, index=df_m15.index
        )
        aligned_m15 = m15_df.reindex(df_m5.index, method="ffill")
        m15_bull = aligned_m15["m15_c"] >= aligned_m15["m15_20"]
        m15_bear = aligned_m15["m15_c"] <= aligned_m15["m15_20"]

        e20 = ema(df_m5["close"], 20).to_numpy(float)
        e50 = ema(df_m5["close"], 50).to_numpy(float)
        a = atr(df_m5, 14).to_numpy(float)
        r = rsi(df_m5["close"], 14).to_numpy(float)
        adx_val = adx(df_m5, 14)["adx"].to_numpy(float)
        candle_df = detect_candle_signals(df_m5)
        bullish_candle = candle_df["bullish_candle"].to_numpy(int)
        bearish_candle = candle_df["bearish_candle"].to_numpy(int)

        sess_mask = (
            self.in_session(df)
            if hasattr(self, "in_session")
            else np.ones(len(df_m5), dtype=bool)
        )
        if hasattr(sess_mask, "to_numpy"):
            sess_mask = sess_mask.to_numpy()

        n_bars = len(df_m5)
        sig_col = np.zeros(n_bars, dtype=int)
        entry_col = np.full(n_bars, np.nan)
        sl_col = np.full(n_bars, np.nan)
        tp_col = np.full(n_bars, np.nan)

        indices = range(30, n_bars) if all_bars else [n_bars - 1]
        for j in indices:
            if not sess_mask[j]:
                continue
            atr_j = a[j]
            if (
                np.isnan(atr_j)
                or atr_j <= 0
                or (not np.isnan(adx_val[j]) and adx_val[j] < 18.0)
            ):
                continue
            cur_close = m5_close[j]
            cur_open = m5_open[j]
            direction = 0

            if macro_bull.iloc[j] and m15_bull.iloc[j] and (cur_close >= e50[j]):
                pullback_test = m5_low[j] <= e20[j] or m5_low[j - 1] <= e20[j - 1]
                rsi_in_zone = 35.0 <= r[j] <= 70.0
                reversal = (bullish_candle[j] == 1) or (
                    cur_close > cur_open and cur_close >= e20[j]
                )
                if pullback_test and rsi_in_zone and reversal:
                    direction = 1
            elif macro_bear.iloc[j] and m15_bear.iloc[j] and (cur_close <= e50[j]):
                pullback_test = m5_high[j] >= e20[j] or m5_high[j - 1] >= e20[j - 1]
                rsi_in_zone = 30.0 <= r[j] <= 65.0
                reversal = (bearish_candle[j] == 1) or (
                    cur_close < cur_open and cur_close <= e20[j]
                )
                if pullback_test and rsi_in_zone and reversal:
                    direction = -1

            if direction == 1:
                sl = cur_close - max(2.0 * atr_j, 0.0004)
                tp = cur_close + (3.5 * (cur_close - sl))
                sig_col[j] = 1
                entry_col[j] = cur_close
                sl_col[j] = sl
                tp_col[j] = tp
            elif direction == -1:
                sl = cur_close + max(2.0 * atr_j, 0.0004)
                tp = cur_close - (3.5 * (sl - cur_close))
                sig_col[j] = -1
                entry_col[j] = cur_close
                sl_col[j] = sl
                tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df


def test_enhanced():
    c = ServiceContainer()
    c.mt5.connect()
    tester = StrategyBacktester(1000.0)
    strat = EnhancedSwing()
    pairs = ["USDJPY", "XAUUSD", "USOIL", "BTCUSD", "EURJPY", "EURUSD"]
    total_net = 0.0
    print("=" * 75)
    print(" ENHANCED TRIPLE-TIMEFRAME (H1 + M15 + M5) SWING BACKTEST")
    print("=" * 75)
    for sym in pairs:
        spread = c.settings.catalog.spread(sym)
        h1 = c.feed.candles(sym, "H1", 2000)
        m15 = c.feed.candles(sym, "M15", 4000)
        m5 = c.feed.candles(sym, "M5", 6000)
        res = tester.run_backtest(
            h1, m15, m5, strat, sym, commission_per_lot=0.0, spread=spread
        )
        net = res.get("net_profit", 0.0)
        wr = res.get("win_rate", 0.0)
        pf = res.get("profit_factor", 0.0)
        dd = res.get("max_drawdown_pct", 0.0)
        trades = res.get("total_trades", 0)
        total_net += net
        print(
            f" {sym:<8} | Net: ${net:>+8.2f} | WR: {wr:>5.1f}% | PF: {pf:>4.2f} | DD: {dd:>4.1f}% | Trades: {trades:>3}"
        )
    print("-" * 75)
    print(
        f" TOTAL PORTFOLIO NET PROFIT: ${total_net:>+8.2f} (+{(total_net / 1000.0) * 100:.1f}%)"
    )
    print("=" * 75)


if __name__ == "__main__":
    test_enhanced()
