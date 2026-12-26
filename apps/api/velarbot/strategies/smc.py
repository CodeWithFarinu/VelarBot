"""Institutional Smart Money Concepts (SMC) - FVG Mitigation & Liquidity Sweep Sniper V2.

Upgrades from Forensic Audit & Multi-Year Backtest:
1. Causal shifted Higher-Timeframe bias alignment (zero lookahead bias).
2. Eliminated peak-buying FVG-creation trigger: now waits for price to RETRACE
   into a recently formed Fair Value Gap (FVG mitigation) before entering!
3. Trend-Aligned Liquidity Sweep: 12-20 bar stop-run purge closing back inside structure
   with strong Steve Nison / Pin-bar rejection shadow (>= 42% wick).
4. Climax Exhaustion Counter-Trade Sweep: When price is stretched >= 2.0 ATR with
   extreme RSI (>= 73 or <= 27) and sweeps a 20-bar high/low with >= 50% rejection wick,
   captures the high-probability mean-reverting retracement back toward equilibrium.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from velarbot.strategies.base import BaseStrategy
from velarbot.strategies.candlestick import detect_candle_signals
from velarbot.strategies.indicators import adx, atr, ema, rsi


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
        n_bars = len(df_m5)
        if n_bars < 35:
            return df

        m5_close = df_m5["close"].to_numpy(float)
        m5_open = df_m5["open"].to_numpy(float)
        m5_high = df_m5["high"].to_numpy(float)
        m5_low = df_m5["low"].to_numpy(float)

        e20 = ema(df_m5["close"], 20).to_numpy(float)
        e50 = ema(df_m5["close"], 50).to_numpy(float)
        a = atr(df_m5, 14).to_numpy(float)
        r = rsi(df_m5["close"], 14).to_numpy(float)
        adx_val = adx(df_m5, 14)["adx"].to_numpy(float)

        candle_df = detect_candle_signals(df_m5)
        bullish_candle = candle_df["bullish_candle"].to_numpy(int)
        bearish_candle = candle_df["bearish_candle"].to_numpy(int)

        bias_arr = (
            self.bias.compute_series(df_h1, df_m5.index)
            if df_h1 is not None
            else np.zeros(n_bars, dtype=np.int8)
        )
        sess_mask = (
            np.asarray(self.in_session(df), dtype=bool)
            if hasattr(self, "in_session")
            else np.ones(n_bars, dtype=bool)
        )

        sig_col = np.zeros(n_bars, dtype=int)
        entry_col = np.full(n_bars, np.nan)
        sl_col = np.full(n_bars, np.nan)
        tp_col = np.full(n_bars, np.nan)

        indices = range(25, n_bars) if all_bars else [n_bars - 1]
        last_sig_bar = -15

        for j in indices:
            if not sess_mask[j]:
                continue
            if all_bars and (j - last_sig_bar) < 6:
                continue
            atr_j = a[j]
            if np.isnan(atr_j) or atr_j <= 0:
                continue

            c_j, o_j, h_j, l_j = m5_close[j], m5_open[j], m5_high[j], m5_low[j]
            span = max(h_j - l_j, 1e-9)
            uw = h_j - max(o_j, c_j)
            lw = min(o_j, c_j) - l_j

            hi15 = float(np.max(m5_high[j - 15 : j]))
            lo15 = float(np.min(m5_low[j - 15 : j]))
            hi20 = float(np.max(m5_high[j - 20 : j]))
            lo20 = float(np.min(m5_low[j - 20 : j]))

            b_j = int(bias_arr[j])
            bull_struct = (
                (b_j >= 0) and (e20[j] >= e50[j]) and (c_j >= e50[j] - 0.25 * atr_j)
            )
            bear_struct = (
                (b_j <= 0) and (e20[j] <= e50[j]) and (c_j <= e50[j] + 0.25 * atr_j)
            )

            # Check for FIRST mitigation pullback into an unmitigated FVG created 2..5 bars ago
            fvg_mit_bull = False
            fvg_mit_bear = False
            for k in (2, 3, 4, 5):
                idx_fvg = j - k
                if idx_fvg < 2:
                    continue
                # Bullish FVG zone: [high[idx_fvg - 2], low[idx_fvg]]
                z_lo, z_hi = m5_high[idx_fvg - 2], m5_low[idx_fvg]
                if (z_hi - z_lo) >= 0.15 * atr_j:
                    # Ensure intermediate bars did not already break below z_lo
                    inter_lows = m5_low[idx_fvg + 1 : j]
                    if (
                        (len(inter_lows) == 0 or np.min(inter_lows) > z_lo)
                        and l_j <= z_hi
                        and l_j >= z_lo - 0.20 * atr_j
                        and c_j > z_hi
                        and c_j > o_j
                    ):
                        fvg_mit_bull = True
                        break
                # Bearish FVG zone: [high[idx_fvg], low[idx_fvg - 2]]
                bz_lo, bz_hi = m5_high[idx_fvg], m5_low[idx_fvg - 2]
                if (bz_hi - bz_lo) >= 0.15 * atr_j:
                    inter_highs = m5_high[idx_fvg + 1 : j]
                    if (
                        (len(inter_highs) == 0 or np.max(inter_highs) < bz_hi)
                        and h_j >= bz_lo
                        and h_j <= bz_hi + 0.20 * atr_j
                        and c_j < bz_lo
                        and c_j < o_j
                    ):
                        fvg_mit_bear = True
                        break

            direction = 0

            # 1. With-Trend Liquidity Sweep OR FVG Mitigation Pullback (never chasing impulse peak!)
            ext_prev = (m5_close[j - 1] - e20[j - 1]) / max(a[j - 1], 1e-9)
            if bull_struct:
                swept_low = (
                    (l_j < lo15)
                    and (c_j > lo15)
                    and (c_j > o_j)
                    and ((bullish_candle[j] == 1) or (lw >= 0.42 * span))
                )
                if (
                    swept_low
                    or (
                        fvg_mit_bull
                        and ((bullish_candle[j] == 1) or (lw >= 0.30 * span))
                    )
                ) and 32.0 <= r[j] <= 63.0:
                    direction = 1
            elif bear_struct:
                swept_high = (
                    (h_j > hi15)
                    and (c_j < hi15)
                    and (c_j < o_j)
                    and ((bearish_candle[j] == 1) or (uw >= 0.42 * span))
                )
                if (
                    swept_high
                    or (
                        fvg_mit_bear
                        and ((bearish_candle[j] == 1) or (uw >= 0.30 * span))
                    )
                ) and 37.0 <= r[j] <= 68.0:
                    direction = -1

            # 2. Climax Exhaustion Counter-Trade Sweep (picks up retracement gains from extreme peak/trough sweeps)
            if direction == 0 and adx_val[j] <= 33.0:
                if (
                    (h_j > hi20)
                    and (c_j < hi20)
                    and (c_j < o_j)
                    and (uw >= 0.48 * span)
                    and (ext_prev >= 1.95 or r[j - 1] >= 73.0)
                ):
                    direction = -1
                elif (
                    (l_j < lo20)
                    and (c_j > lo20)
                    and (c_j > o_j)
                    and (lw >= 0.48 * span)
                    and (ext_prev <= -1.95 or r[j - 1] <= 27.0)
                ):
                    direction = 1

            if direction == 0:
                continue

            min_sl_dist = self.structural_stop_floor(c_j, atr_j)

            if direction == 1:
                wick_dist = (c_j - l_j) + 0.35 * atr_j
                sl_dist = float(
                    np.clip(
                        wick_dist, min_sl_dist, max(min_sl_dist * 1.50, 2.3 * atr_j)
                    )
                )
                sl = c_j - sl_dist
                tp = c_j + (1.75 * sl_dist)
            else:
                wick_dist = (h_j - c_j) + 0.35 * atr_j
                sl_dist = float(
                    np.clip(
                        wick_dist, min_sl_dist, max(min_sl_dist * 1.50, 2.3 * atr_j)
                    )
                )
                sl = c_j + sl_dist
                tp = c_j - (1.75 * sl_dist)

            sig_col[j] = direction
            entry_col[j] = c_j
            sl_col[j] = sl
            tp_col[j] = tp
            last_sig_bar = j

        df["signal"] = sig_col
        df["entry_price"] = entry_col
        df["stop_loss"] = sl_col
        df["take_profit"] = tp_col
        return df
