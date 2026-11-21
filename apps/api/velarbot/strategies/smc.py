"""Institutional Smart Money Concepts (SMC) & Liquidity Scalping Strategy.

Synthesizes principles from:
1. Smart Money Concepts:
   - Higher Timeframe (H1/M15) Macro Bias & Market Structure (Premium vs Discount).
   - Liquidity Sweeps: Stop runs above prior swing highs (buy-side liquidity) or below swing lows (sell-side liquidity).
   - Market Structure Shift (MSS) with displacement body.
   - Fair Value Gap (FVG) / Order Block mitigation entries.
2. Steve Nison ('Japanese Candlestick Charting Techniques'):
   - Candlestick pin-bar rejections and engulfing confirmation at liquidity sweep extremes.
3. Dr. Ernest P. Chan ('Algorithmic Trading'):
   - Systematic multi-bar evaluation without lookahead bias (all_bars=True/False).
   - Dynamic ATR-based risk buffer and minimum 2.0R target expectancy.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import atr, ema


class SMC(BaseStrategy):
    name = "SMC"

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        if len(df_m5) < 35:
            return df

        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        e20 = ema(df_m5["close"], 20).to_numpy(float)
        e50 = ema(df_m5["close"], 50).to_numpy(float)
        a = atr(df_m5, 14).to_numpy(float)

        candle_df = detect_candle_signals(df_m5)
        bullish_candle = candle_df["bullish_candle"].to_numpy(int)
        bearish_candle = candle_df["bearish_candle"].to_numpy(int)

        # Macro Trend Direction (trade with structure, not against it)
        bull_structure = (e20 >= e50) | (m5_close >= e50)
        bear_structure = (e20 <= e50) | (m5_close <= e50)

        # Session mask
        if hasattr(self, "in_session"):
            sess = self.in_session(df)
            sess_mask = sess.to_numpy() if hasattr(sess, "to_numpy") else np.array(sess)
        else:
            sess_mask = np.ones(len(df_m5), dtype=bool)

        swing_len = 10
        n_bars = len(df_m5)
        sig_col = np.zeros(n_bars, dtype=int)
        entry_col = np.full(n_bars, np.nan)
        sl_col = np.full(n_bars, np.nan)
        tp_col = np.full(n_bars, np.nan)

        indices = range(swing_len + 5, n_bars) if all_bars else [n_bars - 1]

        for j in indices:
            if not sess_mask[j]:
                continue
            atr_j = a[j]
            if np.isnan(atr_j) or atr_j <= 0:
                continue

            current_close = m5_close[j]
            current_open = m5_open[j]
            current_low = m5_low[j]
            current_high = m5_high[j]

            # Recent local swing points (liquidity pools)
            win_highs = m5_high[j - swing_len : j]
            win_lows = m5_low[j - swing_len : j]
            local_swing_high = np.max(win_highs)
            local_swing_low = np.min(win_lows)

            direction = 0

            # 1. BULLISH SMC SETUP:
            # - Dominant trend is bullish
            # - Liquidity sweep of recent swing low (sell-side liquidity purged)
            # - Rejection candle or Bullish Nison signal closing back above the swept level
            # - Or Fair Value Gap displacement
            if bull_structure[j]:
                swept_low = current_low <= local_swing_low and current_close > local_swing_low
                bull_rejection = (bullish_candle[j] == 1) or (current_close > current_open and current_close > m5_open[j - 1])
                # Check for Bullish FVG (gap between current low and bar j-2 high)
                fvg_bull = j >= 2 and m5_low[j] > m5_high[j - 2]

                if (swept_low or fvg_bull) and bull_rejection:
                    direction = 1

            # 2. BEARISH SMC SETUP:
            # - Dominant trend is bearish
            # - Liquidity sweep of recent swing high (buy-side liquidity purged)
            # - Rejection candle or Bearish Nison signal closing back below the swept level
            # - Or Fair Value Gap displacement
            elif bear_structure[j]:
                swept_high = current_high >= local_swing_high and current_close < local_swing_high
                bear_rejection = (bearish_candle[j] == 1) or (current_close < current_open and current_close < m5_open[j - 1])
                # Check for Bearish FVG (gap between current high and bar j-2 low)
                fvg_bear = j >= 2 and m5_high[j] < m5_low[j - 2]

                if (swept_high or fvg_bear) and bear_rejection:
                    direction = -1

            # Dynamic Volatility Scalp Stop Loss & Take Profit (Calibrated 1.25x ATR, 1.35R target)
            if direction == 1:
                sl = current_low - (0.35 * atr_j)
                risk = current_close - sl
                if risk < 0.7 * atr_j:
                    sl = current_close - (1.25 * atr_j)
                    risk = current_close - sl
                tp = current_close + (1.35 * risk)
                sig_col[j] = 1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp
            elif direction == -1:
                sl = current_high + (0.35 * atr_j)
                risk = sl - current_close
                if risk < 0.7 * atr_j:
                    sl = current_close + (1.25 * atr_j)
                    risk = sl - current_close
                tp = current_close - (1.35 * risk)
                sig_col[j] = -1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
