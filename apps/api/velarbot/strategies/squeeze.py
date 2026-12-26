"""John Carter's TTM Squeeze Momentum Algorithmic Trading Strategy.

Synthesizes quantitative principles of volatility compression and expansion:
1. Bollinger Bands (20, 2.0 SD) vs. Keltner Channels (20, 1.5 ATR).
2. 'Squeeze ON': When Bollinger Bands contract inside Keltner Channels, indicating
   extreme volatility compression (energy accumulation).
3. 'Squeeze FIRES': When Bollinger Bands expand outside Keltner Channels, releasing energy.
4. Directional Momentum Filter: Linear deviation from highest-high/lowest-low midpoint.
   - Momentum > 0 and accelerating -> Bullish breakout.
   - Momentum < 0 and decelerating -> Bearish breakout.
5. Macro Trend Confluence: Evaluates H1 50/200 EMA to filter counter-trend fakeouts.
6. Execution with dynamic structural stops and high-expectancy targets.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.indicators import (
    atr,
    bollinger_bands,
    ema,
    keltner_channels,
    sma,
)


class SqueezeMomentum(BaseStrategy):
    name = "SqueezeMomentum"

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        """Evaluates volatility squeeze breakouts on M5/M15 with H1 macro confluence."""
        df = self.blank_frame(df_m5)
        if len(df_m5) < 40 or len(df_h1) < 25:
            return df

        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        # H1 Macro Trend Alignment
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

        macro_bull = (h1_c >= h1_50) & (h1_50 >= h1_200)
        macro_bear = (h1_c <= h1_50) & (h1_50 <= h1_200)

        # M5 Bollinger Bands & Keltner Channels
        ubb, mbb, lbb = bollinger_bands(df_m5["close"], period=20, std_dev=2.0)
        ukc, mkc, lkc = keltner_channels(df_m5, period=20, atr_mult=1.5)

        ubb_arr = ubb.to_numpy(float)
        lbb_arr = lbb.to_numpy(float)
        ukc_arr = ukc.to_numpy(float)
        lkc_arr = lkc.to_numpy(float)

        # Squeeze Condition: Bollinger inside Keltner
        in_squeeze = (ubb_arr < ukc_arr) & (lbb_arr > lkc_arr)

        # Momentum Histogram: Price deviation relative to average of (Midpoint + SMA)
        high_20 = df_m5["high"].rolling(20).max()
        low_20 = df_m5["low"].rolling(20).min()
        midpoint = (high_20 + low_20) / 2.0
        base = (midpoint + sma(df_m5["close"], 20)) / 2.0
        delta = df_m5["close"] - base

        # Smoothed momentum
        mom = ema(delta, span=9).to_numpy(float)
        a = atr(df_m5, 14).to_numpy(float)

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

            # Squeeze Breakout Trigger: Squeeze was ON in prior bars and FIRES on bar j
            was_in_squeeze = in_squeeze[j - 1] or in_squeeze[j - 2]
            fired_now = not in_squeeze[j]

            if not (was_in_squeeze and fired_now):
                continue

            current_close = m5_close[j]
            mom_j = mom[j]
            mom_prev = mom[j - 1]

            direction = 0

            # Bullish Breakout: Firing squeeze + Positive Momentum + Macro Bull
            if mom_j > 0 and mom_j >= mom_prev and macro_bull[j]:
                direction = 1

            # Bearish Breakout: Firing squeeze + Negative Momentum + Macro Bear
            elif mom_j < 0 and mom_j <= mom_prev and macro_bear[j]:
                direction = -1

            if direction == 1:
                sl = current_close - max(
                    2.0 * atr_j, self.structural_stop_floor(current_close, atr_j)
                )
                risk = current_close - sl
                tp = current_close + (2.4 * risk)
                sig_col[j] = 1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp
            elif direction == -1:
                sl = current_close + max(
                    2.0 * atr_j, self.structural_stop_floor(current_close, atr_j)
                )
                risk = sl - current_close
                tp = current_close - (2.4 * risk)
                sig_col[j] = -1
                entry_col[j] = current_close
                sl_col[j] = sl
                tp_col[j] = tp

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
