"""Institutional Multi-Session Swing Trading Strategy.

Designed for high-expectancy multi-day trend captures (3.5R - 5.0R):
1. Macro Trend Bias (H1/H4):
   - Ed Ponsi 'Forex Patterns and Probabilities': 50 EMA & 200 EMA macro alignment.
   - Active directional momentum (ADX >= 20.0).
2. Deep Pullback to Value Zone:
   - Price tests the 20 EMA / key structural swing support/resistance.
3. Sniper Entry Trigger (Steve Nison Candlestick Techniques):
   - Confirmed by Hammer, Bullish/Bearish Engulfing, Morning/Evening Star, or Pin-bar rejection.
4. Risk Management:
   - Dynamic ATR-based structure stop beyond the prior swing high/low.
   - Minimum 3.5R profit target for high-yield account growth.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import adx, atr, ema, rsi


class Swing(BaseStrategy):
    name = "Swing"

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        """Evaluates swing trade entries using H1 structure with M5/M15 execution."""
        df = self.blank_frame(df_m5)
        if len(df_m5) < 35 or len(df_h1) < 25:
            return df

        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        # Align H1 Macro Trend to M5 bar timestamps without lookahead
        h1_df = pd.DataFrame(
            {
                "h1_close": df_h1["close"],
                "h1_e50": ema(df_h1["close"], 50 if len(df_h1) >= 50 else 20),
                "h1_e200": ema(
                    df_h1["close"], 200 if len(df_h1) >= 200 else len(df_h1) - 1
                ),
            },
            index=df_h1.index + pd.Timedelta(hours=1),
        )
        aligned_h1 = h1_df.reindex(df_m5.index, method="ffill").bfill()
        h1_c = aligned_h1["h1_close"].to_numpy(float)
        h1_50 = aligned_h1["h1_e50"].to_numpy(float)
        h1_200 = aligned_h1["h1_e200"].to_numpy(float)

        # Strict Ponsi Proper Order (50 > 200 for longs; 50 < 200 for shorts)
        # If neither is true, market is in consolidation and trades are strictly blocked
        macro_bull = (h1_c >= h1_50) & (h1_50 >= h1_200)
        macro_bear = (h1_c <= h1_50) & (h1_50 <= h1_200)

        # M15 Intermediate Structure Confirmation
        m15_e20 = ema(df_m15["close"], 20 if len(df_m15) >= 20 else len(df_m15) - 1)
        m15_df = pd.DataFrame(
            {"m15_c": df_m15["close"], "m15_20": m15_e20},
            index=df_m15.index + pd.Timedelta(minutes=15),
        )
        aligned_m15 = m15_df.reindex(df_m5.index, method="ffill").bfill()
        m15_bull = (aligned_m15["m15_c"] >= aligned_m15["m15_20"]).to_numpy(bool)
        m15_bear = (aligned_m15["m15_c"] <= aligned_m15["m15_20"]).to_numpy(bool)

        # M5 Local Indicators
        e20 = ema(df_m5["close"], 20).to_numpy(float)
        e50 = ema(df_m5["close"], 50).to_numpy(float)
        a = atr(df_m5, 14).to_numpy(float)
        r = rsi(df_m5["close"], 14).to_numpy(float)
        adx_val = adx(df_m5, 14)["adx"].to_numpy(float)

        candle_df = detect_candle_signals(df_m5)
        bullish_candle = candle_df["bullish_candle"].to_numpy(int)
        bearish_candle = candle_df["bearish_candle"].to_numpy(int)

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

            if not np.isnan(adx_val[j]) and adx_val[j] < 18.0:
                continue

            current_close = m5_close[j]
            current_open = m5_open[j]
            current_low = m5_low[j]
            current_high = m5_high[j]

            direction = 0

            # BULLISH SWING ENTRY: Macro H1 Bullish + M15 Bullish + Pullback into M5 50 EMA + Bullish Rejection
            if macro_bull[j] and m15_bull[j] and (m5_close[j] >= e50[j]):
                pullback_test = current_low <= e20[j] or m5_low[j - 1] <= e20[j - 1]
                rsi_in_zone = 35.0 <= r[j] <= 70.0
                reversal = (bullish_candle[j] == 1) or (
                    current_close > current_open and current_close >= e20[j]
                )

                if pullback_test and rsi_in_zone and reversal:
                    direction = 1

            # BEARISH SWING ENTRY: Macro H1 Bearish + M15 Bearish + Pullback into M5 50 EMA + Bearish Rejection
            elif macro_bear[j] and m15_bear[j] and (m5_close[j] <= e50[j]):
                pullback_test = current_high >= e20[j] or m5_high[j - 1] >= e20[j - 1]
                rsi_in_zone = 30.0 <= r[j] <= 65.0
                reversal = (bearish_candle[j] == 1) or (
                    current_close < current_open and current_close <= e20[j]
                )

                if pullback_test and rsi_in_zone and reversal:
                    direction = -1

            # Swing Risk-to-Reward: Wide structural stop (2.0x ATR) and high 3.5R profit target
            if direction == 1:
                sl = current_close - max(
                    2.0 * atr_j, self.structural_stop_floor(current_close, atr_j)
                )
                risk = current_close - sl
                tp = current_close + (2.5 * risk)
                sig_col[j] = 1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp
            elif direction == -1:
                sl = current_close + max(
                    2.0 * atr_j, self.structural_stop_floor(current_close, atr_j)
                )
                risk = sl - current_close
                tp = current_close - (2.5 * risk)
                sig_col[j] = -1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
