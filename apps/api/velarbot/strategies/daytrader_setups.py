"""Day Trader Advanced Setups Strategy (V2 - Authentic Session ORB & Causal Backtest Ready).

Upgraded from Jakeschincariol/day-trader-skill (vendor/day-trader-skill/trader-entry & trader-exit):
1. Authentic DST-aware London Open (07:00-07:29 UTC) & NY Cash Open (09:30-09:44 ET)
   Opening-Range Breakout (ORB) with OR-midpoint structural stop and volume expansion confirmation.
2. Tight Volatility-Compression Consolidation / Flag Breakout (Edwards & Magee).
3. EMA-20 Trend Pullback Reclaim (anti-peak-chase gated).
4. Oversold/Overbought RSI-14 Mean-Reversion Hook with HTF structure protection.
"""

from __future__ import annotations

from typing import ClassVar

import numpy as np
import pandas as pd

from velarbot.filters.sessions import SessionManager
from velarbot.strategies.base import BaseStrategy, StrategyContext
from velarbot.strategies.indicators import atr, ema, rsi
from velarbot.strategies.take_profit import calculate_stepped_tp


class DayTraderSetupsStrategy(BaseStrategy):
    name: ClassVar[str] = "DayTraderSkills"

    def __init__(self, context: StrategyContext | None = None):
        super().__init__(context)

    def generate_signals_mtf(
        self,
        df_h1: pd.DataFrame,
        df_m15: pd.DataFrame,
        df_m5: pd.DataFrame,
        all_bars: bool = False,
    ) -> pd.DataFrame:
        df = self.blank_frame(df_m5)
        n_bars = len(df_m5)
        if n_bars < 35 or len(df_h1) < 25:
            return df

        bias_arr = self.bias.compute_series(df_h1, df_m5.index)
        sess_mask = np.asarray(self.in_session(df_m5), dtype=bool)

        close = df_m5["close"].to_numpy(float)
        open_p = df_m5["open"].to_numpy(float)
        high = df_m5["high"].to_numpy(float)
        low = df_m5["low"].to_numpy(float)
        vol = (
            df_m5["volume"].to_numpy(float)
            if "volume" in df_m5.columns
            else np.ones(n_bars, dtype=float)
        )

        e20 = ema(df_m5["close"], 20).to_numpy(float)
        e50 = ema(df_m5["close"], 50).to_numpy(float)
        e200 = ema(df_m5["close"], 200 if n_bars >= 200 else 50).to_numpy(float)
        atr_m5 = atr(df_m5, 14).to_numpy(float)
        atr_5 = atr(df_m5, 5).to_numpy(float)
        rsi_m5 = rsi(df_m5["close"], 14).to_numpy(float)
        vol20 = (
            pd.Series(vol)
            .shift(1)
            .rolling(20, min_periods=5)
            .mean()
            .replace(0.0, 1.0)
            .fillna(1.0)
            .to_numpy(float)
        )

        # True UTC timestamps for authentic London (07:00-07:30 UTC) & NY (09:30-09:45 ET) ORB ranges
        offset_hr = int(round(self.context.broker_utc_offset_hours))
        utc_idx = df_m5.index - pd.Timedelta(hours=offset_hr)
        utc_hours = utc_idx.hour.to_numpy(int)
        utc_mins = utc_idx.minute.to_numpy(int)
        utc_days = utc_idx.normalize()

        # Precompute daily London ORB high/low (07:00..07:29 UTC) and NY ORB high/low (DST-aware 09:30..09:44 ET)
        sample_ny_open = SessionManager.nyse_open_utc_minutes(
            utc_idx[-1].to_pydatetime()
        )
        ny_h_open, ny_m_open = divmod(sample_ny_open, 60)

        lon_or_mask = (utc_hours == 7) & (utc_mins < 30)
        min_of_day = utc_hours * 60 + utc_mins
        ny_or_mask = (min_of_day >= sample_ny_open) & (min_of_day < sample_ny_open + 15)

        tmp = pd.DataFrame({"day": utc_days, "h": high, "l": low})
        lon_hi = (
            tmp["h"]
            .where(lon_or_mask)
            .groupby(tmp["day"])
            .transform("max")
            .to_numpy(float)
        )
        lon_lo = (
            tmp["l"]
            .where(lon_or_mask)
            .groupby(tmp["day"])
            .transform("min")
            .to_numpy(float)
        )
        ny_hi = (
            tmp["h"]
            .where(ny_or_mask)
            .groupby(tmp["day"])
            .transform("max")
            .to_numpy(float)
        )
        ny_lo = (
            tmp["l"]
            .where(ny_or_mask)
            .groupby(tmp["day"])
            .transform("min")
            .to_numpy(float)
        )

        bars_to_check = range(30, n_bars) if all_bars else self.recent_bars(n_bars, 30)

        for i in bars_to_check:
            if not sess_mask[i]:
                continue
            cur_atr = atr_m5[i]
            if np.isnan(cur_atr) or cur_atr <= 0:
                continue

            cur_c, prev_c = close[i], close[i - 1]
            cur_o, cur_h, cur_l = open_p[i], high[i], low[i]
            cur_rsi, prev_rsi = rsi_m5[i], rsi_m5[i - 1]
            b_i = int(bias_arr[i])
            mod_i = int(min_of_day[i])

            signal = 0
            sl_px = 0.0

            # SETUP 1: Authentic Session Opening-Range Breakout (London 07:30-10:30 UTC or NY +15m..+135m)
            in_lon_orb = 7 * 60 + 30 <= mod_i <= 10 * 60 + 30
            in_ny_orb = (sample_ny_open + 15) <= mod_i <= (sample_ny_open + 135)
            or_h = (
                ny_hi[i]
                if (in_ny_orb and not np.isnan(ny_hi[i]))
                else (lon_hi[i] if in_lon_orb else np.nan)
            )
            or_l = (
                ny_lo[i]
                if (in_ny_orb and not np.isnan(ny_lo[i]))
                else (lon_lo[i] if in_lon_orb else np.nan)
            )

            if not np.isnan(or_h) and not np.isnan(or_l):
                or_rng = or_h - or_l
                if (
                    0.35 * cur_atr <= or_rng <= 2.5 * cur_atr
                    and vol[i] >= 1.05 * vol20[i]
                ):
                    or_mid = 0.5 * (or_h + or_l)
                    if (
                        b_i >= 0
                        and cur_c > or_h
                        and prev_c <= or_h
                        and (cur_c - or_h) <= 0.60 * cur_atr
                        and cur_c > cur_o
                        and cur_rsi <= 68.0
                    ):
                        signal = 1
                        sl_px = or_mid
                    elif (
                        b_i <= 0
                        and cur_c < or_l
                        and prev_c >= or_l
                        and (or_l - cur_c) <= 0.60 * cur_atr
                        and cur_c < cur_o
                        and cur_rsi >= 32.0
                    ):
                        signal = -1
                        sl_px = or_mid

            # SETUP 2: Tight Volatility-Compression Flag Breakout (ATR5 < 0.85 ATR14)
            if (
                signal == 0
                and atr_5[i - 1] < 0.85 * cur_atr
                and vol[i] >= 1.05 * vol20[i]
            ):
                hi12 = float(np.max(high[i - 12 : i]))
                lo12 = float(np.min(low[i - 12 : i]))
                if (
                    b_i == 1
                    and e20[i] > e50[i]
                    and cur_c > hi12
                    and prev_c <= hi12
                    and (cur_c - hi12) <= 0.55 * cur_atr
                    and cur_c > cur_o
                ):
                    signal = 1
                    sl_px = min(cur_l, e20[i]) - 0.5 * cur_atr
                elif (
                    b_i == -1
                    and e20[i] < e50[i]
                    and cur_c < lo12
                    and prev_c >= lo12
                    and (lo12 - cur_c) <= 0.55 * cur_atr
                    and cur_c < cur_o
                ):
                    signal = -1
                    sl_px = max(cur_h, e20[i]) + 0.5 * cur_atr

            # SETUP 3: EMA-20 Value-Zone Pullback Reclaim (Anti-Peak-Chase gated)
            if signal == 0:
                ext = (cur_c - e20[i]) / cur_atr
                if b_i == 1 and e20[i] > e50[i] > e200[i] and ext <= 0.80:
                    if (
                        (cur_l <= e20[i] * 1.0003 or low[i - 1] <= e20[i - 1] * 1.0003)
                        and cur_c > e20[i]
                        and cur_c > cur_o
                        and 42.0 <= cur_rsi <= 64.0
                    ):
                        signal = 1
                        sl_px = min(cur_l, low[i - 1]) - 0.45 * cur_atr
                elif b_i == -1 and e20[i] < e50[i] < e200[i] and ext >= -0.80:
                    if (
                        (cur_h >= e20[i] * 0.9997 or high[i - 1] >= e20[i - 1] * 0.9997)
                        and cur_c < e20[i]
                        and cur_c < cur_o
                        and 36.0 <= cur_rsi <= 58.0
                    ):
                        signal = -1
                        sl_px = max(cur_h, high[i - 1]) + 0.45 * cur_atr

            # SETUP 4: Oversold / Overbought RSI Hook Reversion (with HTF bias safety)
            if signal == 0:
                if (
                    b_i >= 0
                    and prev_rsi < 30.0
                    and cur_rsi > 32.0
                    and cur_c > prev_c
                    and cur_c > cur_o
                ):
                    signal = 1
                    sl_px = min(cur_l, low[i - 1]) - 0.5 * cur_atr
                elif (
                    b_i <= 0
                    and prev_rsi > 70.0
                    and cur_rsi < 68.0
                    and cur_c < prev_c
                    and cur_c < cur_o
                ):
                    signal = -1
                    sl_px = max(cur_h, high[i - 1]) + 0.5 * cur_atr

            if signal != 0 and sl_px > 0:
                risk = abs(cur_c - sl_px)
                min_r = self.structural_stop_floor(cur_c, cur_atr)
                max_r = max(min_r * 1.45, 2.4 * cur_atr)
                if risk < min_r:
                    risk = min_r
                    sl_px = cur_c - risk if signal == 1 else cur_c + risk
                elif risk > max_r:
                    risk = max(min_r, 1.9 * cur_atr)
                    sl_px = cur_c - risk if signal == 1 else cur_c + risk

                structure_level = (
                    cur_c + (1.80 * risk) if signal == 1 else cur_c - (1.80 * risk)
                )
                tp_px = calculate_stepped_tp(
                    entry=cur_c,
                    stop_loss=sl_px,
                    structure_level=structure_level,
                    direction=signal,
                )
                self.write_signal(df, i, signal, cur_c, sl_px, tp_px)

        return df
