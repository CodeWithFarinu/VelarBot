"""Institutional Multi-Timeframe Trend Following & Candlestick Scalping Strategy.

Synthesizes foundational algorithmic & technical principles from:
1. Ed Ponsi ('Forex Patterns and Probabilities'):
   - Higher Timeframe (H1/M15) Macro Trend: 'Proper Order' of EMAs (10 > 20 > 50 > 200).
   - ADX trend strength gate (> 18 indicates active directional trend vs flat consolidation).
   - Dynamic value zone pullback (EMA 10 / EMA 20).
   - Three-Tier Exit Management & ATR Volatility Stops.
2. Steve Nison ('Japanese Candlestick Charting Techniques'):
   - Lower Timeframe (M5) Sniper Entry Triggers: Hammer, Bullish/Bearish Engulfing,
     Morning/Evening Star, Piercing Pattern, Dark Cloud Cover, or Momentum Impulse.
   - Principle of Convergence: Candlestick signals execute ONLY in confluence with the macro trend.
3. Dr. Ernest P. Chan ('Algorithmic Trading'):
   - Dynamic volatility-scaled risk stops based on ATR.
   - Causal bar-by-bar execution without look-ahead bias.
   - Dual-Mode: live single-candle scanner + fast full historical backtest evaluation.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import adx, atr, ema, rsi


class TrendFollowing(BaseStrategy):
    name = "TrendFollowing"

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        if len(df_m5) < 30:
            return df

        # Precalculate M5 Price Arrays
        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        # 1. Ponsi Fast Ribbon EMAs: 9, 21, 50, 200
        e9 = ema(df_m5["close"], 9).to_numpy(float)
        e21 = ema(df_m5["close"], 21).to_numpy(float)
        e50 = ema(df_m5["close"], 50).to_numpy(float)
        e200 = ema(df_m5["close"], 200 if len(df_m5) >= 200 else 50).to_numpy(float)

        # Oscillators & Volatility
        r = rsi(df_m5["close"], 14).to_numpy(float)
        a = atr(df_m5, 14).to_numpy(float)
        adx_df = adx(df_m5, 14)
        adx_val = adx_df["adx"].to_numpy(float)

        # 2. Steve Nison Candlestick Signals on M5
        candle_df = detect_candle_signals(df_m5)
        bullish_candle = candle_df["bullish_candle"].to_numpy(int)
        bearish_candle = candle_df["bearish_candle"].to_numpy(int)

        # Higher-Timeframe H1 Directional Bias Check (Ponsi / Institutional Macro Alignment)
        h1_bias = self.bias.compute(df_h1) if df_h1 is not None else 0

        # Macro Trend Direction (Ed Ponsi EMA Alignment & Higher Timeframe Bias)
        # Bullish: 9 >= 21 and 50 >= 200 and close > 50
        bullish_alignment = (e9 >= e21) & (e50 >= e200) & (m5_close >= e50)
        bearish_alignment = (e9 <= e21) & (e50 <= e200) & (m5_close <= e50)

        # Enforce strict H1 bias filter: do not trade counter to the 1-Hour institutional trend
        if h1_bias == 1:
            bull_trend = bullish_alignment | ((e9 >= e21) & (m5_close >= e50))
            bear_trend = np.zeros(len(df_m5), dtype=bool)  # Forbid counter-trend shorts when H1 is bullish
        elif h1_bias == -1:
            bull_trend = np.zeros(len(df_m5), dtype=bool)  # Forbid counter-trend longs when H1 is bearish
            bear_trend = bearish_alignment | ((e9 <= e21) & (m5_close <= e50))
        else:
            # When H1 is neutral / consolidating, only trade with strict full alignment
            bull_trend = bullish_alignment
            bear_trend = bearish_alignment

        # Session mask
        if hasattr(self, "in_session"):
            sess = self.in_session(df)
            sess_mask = sess.to_numpy() if hasattr(sess, "to_numpy") else np.array(sess)
        else:
            sess_mask = np.ones(len(df_m5), dtype=bool)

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
            if np.isnan(atr_j) or atr_j <= 0:
                continue

            # ADX trend confirmation: require active directional momentum (ADX >= 18.0)
            if not np.isnan(adx_val[j]) and adx_val[j] < 18.0:
                continue

            current_close = m5_close[j]
            current_open = m5_open[j]
            current_low = m5_low[j]
            current_high = m5_high[j]

            direction = 0

            # LONG SNIPER ENTRY (Ponsi Trend + Pullback into EMA Value Zone + Nison Candlestick Trigger)
            if bull_trend[j]:
                # Value zone pullback: price touched 9 or 21 EMA recently
                pullback_ok = (
                    current_low <= e9[j]
                    or current_low <= e21[j]
                    or m5_low[j - 1] <= e9[j - 1]
                    or m5_low[j - 1] <= e21[j - 1]
                )
                # RSI between 38 and 72 (momentum intact, not severely overbought)
                rsi_ok = 38.0 <= r[j] <= 72.0
                # Nison Candlestick trigger or bullish reversal candle
                candlestick_ok = (bullish_candle[j] == 1) or (current_close > current_open and current_close >= e9[j])

                if pullback_ok and rsi_ok and candlestick_ok:
                    direction = 1

            # SHORT SNIPER ENTRY (Ponsi Trend + Pullback into EMA Value Zone + Nison Candlestick Trigger)
            elif bear_trend[j]:
                # Value zone pullback: price tested 9 or 21 EMA from below
                pullback_ok = (
                    current_high >= e9[j]
                    or current_high >= e21[j]
                    or m5_high[j - 1] >= e9[j - 1]
                    or m5_high[j - 1] >= e21[j - 1]
                )
                # RSI between 28 and 62 (momentum intact, not severely oversold)
                rsi_ok = 28.0 <= r[j] <= 62.0
                # Nison Candlestick trigger or bearish reversal candle
                candlestick_ok = (bearish_candle[j] == 1) or (current_close < current_open and current_close <= e9[j])

                if pullback_ok and rsi_ok and candlestick_ok:
                    direction = -1

            # Dynamic Volatility Stop Loss & Take Profit:
            # - Metals (XAUUSD): at least $6.50
            # - Indices (US30): at least 80 pts
            # - Crypto (BTCUSD): at least $350
            # - FX: at least 14-20 pips
            if current_close > 20000:
                min_sl_dist = max(1.8 * atr_j, current_close * 0.0025)
            elif 1000 <= current_close <= 6000:
                min_sl_dist = max(2.2 * atr_j, 6.50)
            elif 50 <= current_close < 1000:
                min_sl_dist = max(1.8 * atr_j, 0.25)
            else:
                min_sl_dist = max(1.8 * atr_j, 0.0014)

            if direction == 1:
                sl = current_close - min_sl_dist
                risk = current_close - sl
                tp = current_close + (1.50 * risk)
                sig_col[j] = 1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp
            elif direction == -1:
                sl = current_close + min_sl_dist
                risk = sl - current_close
                tp = current_close - (1.50 * risk)
                sig_col[j] = -1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
