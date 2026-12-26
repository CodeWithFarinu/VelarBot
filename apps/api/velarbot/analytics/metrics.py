"""Performance metrics computed from a list of :class:`Trade` objects.

Pure computation: no MT5, no I/O. Everything is derived from the trade list + the balance at the
start of the window, so the same numbers can be produced for ANY account that can be connected.

Conventions
-----------
* P/L figures are *net* (profit + swap + commission + fee), in account currency.
* A *win* is net > 0, a *loss* is net < 0, anything else is *breakeven*.
* The equity curve is the closed-trade balance curve: start balance + cumulative net P/L
  (deposits/withdrawals are ignored so they cannot masquerade as profit or drawdown).
* Sharpe / Sortino use daily returns (daily P/L / balance at the start of that day) over days
  with at least one closed trade, annualised with sqrt(252).
"""

from __future__ import annotations

import math
from typing import Any, Dict, List, Optional, Sequence

import numpy as np
import pandas as pd

from velarbot.analytics.models import Trade

WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
BREAKDOWN_KEYS = (
    "symbol",
    "strategy",
    "direction",
    "exit_reason",
    "source",
    "weekday",
    "hour",
    "month",
)


def _num(value: Any, digits: int = 2) -> Optional[float]:
    """JSON-safe number: NaN/inf -> None, numpy -> float, rounded."""
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return round(f, digits)


class MetricsCalculator:
    def __init__(self, max_curve_points: int = 1500, periods_per_year: int = 252):
        self._max_points = max_curve_points
        self._periods = periods_per_year

    # ------------------------------------------------------------------ frame
    @staticmethod
    def _frame(trades: Sequence[Trade]) -> pd.DataFrame:
        rows = []
        for t in trades:
            when = t.open_time or t.close_time
            rows.append(
                {
                    "close_time": t.close_time,
                    "open_time": t.open_time,
                    "symbol": t.symbol,
                    "strategy": t.strategy,
                    "direction": t.direction,
                    "exit_reason": t.exit_reason,
                    "source": t.source,
                    "net": t.net,
                    "volume": t.volume,
                    "commission": t.commission,
                    "swap": t.swap,
                    "fee": t.fee,
                    "duration": t.duration_sec,
                    "r": t.r_multiple,
                    "weekday": WEEKDAYS[when.weekday()],
                    "hour": when.hour,
                    "month": t.close_time.strftime("%Y-%m"),
                    "day": t.close_time.strftime("%Y-%m-%d"),
                }
            )
        df = pd.DataFrame(rows)
        if not df.empty:
            df = df.sort_values("close_time", kind="stable").reset_index(drop=True)
            df["r"] = pd.to_numeric(df["r"], errors="coerce")
            df["duration"] = pd.to_numeric(df["duration"], errors="coerce")
        return df

    # ------------------------------------------------------------------ public API
    def report(self, trades: Sequence[Trade], start_balance: float) -> Dict[str, Any]:
        df = self._frame(trades)
        return {
            "summary": self._summary(df, start_balance),
            "breakdowns": {key: self._breakdown(df, key) for key in BREAKDOWN_KEYS},
            "equity": self._equity_curve(df, start_balance),
            "daily": self._daily(df),
        }

    # ------------------------------------------------------------------ summary
    def _summary(self, df: pd.DataFrame, start_balance: float) -> Dict[str, Any]:
        if df.empty:
            return self._empty_summary(start_balance)

        net = df["net"]
        n = len(df)
        wins, losses = net[net > 0], net[net < 0]
        gross_profit, gross_loss = float(wins.sum()), float(abs(losses.sum()))
        total = float(net.sum())

        curve = self._curve_arrays(net, start_balance)
        max_dd, max_dd_pct = curve["max_dd"], curve["max_dd_pct"]

        daily = df.groupby("day")["net"].sum()
        sharpe, sortino = self._risk_ratios(daily, start_balance)
        r = df["r"].dropna()
        streaks = self._streaks(net.tolist())

        return {
            "trades": n,
            "wins": int(len(wins)),
            "losses": int(len(losses)),
            "breakeven": int(n - len(wins) - len(losses)),
            "win_rate": _num(len(wins) / n * 100),
            "loss_rate": _num(len(losses) / n * 100),
            "net_profit": _num(total),
            "gross_profit": _num(gross_profit),
            "gross_loss": _num(-gross_loss),
            "profit_factor": _num(gross_profit / gross_loss)
            if gross_loss > 0
            else None,
            "profit_factor_infinite": bool(gross_loss == 0 and gross_profit > 0),
            "expectancy": _num(net.mean()),
            "avg_win": _num(wins.mean()) if len(wins) else 0.0,
            "avg_loss": _num(losses.mean()) if len(losses) else 0.0,
            "payoff_ratio": _num(wins.mean() / abs(losses.mean()))
            if len(wins) and len(losses)
            else None,
            "largest_win": _num(net.max()) if net.max() > 0 else 0.0,
            "largest_loss": _num(net.min()) if net.min() < 0 else 0.0,
            "max_consecutive_wins": streaks["max_win"],
            "max_consecutive_losses": streaks["max_loss"],
            "current_streak": streaks["current"],
            "avg_duration_sec": _num(df["duration"].mean(), 0),
            "total_volume": _num(df["volume"].sum(), 2),
            "total_commission": _num(df["commission"].sum()),
            "total_swap": _num(df["swap"].sum()),
            "total_fees": _num(df["fee"].sum()),
            "trading_days": int(len(daily)),
            "winning_days": int((daily > 0).sum()),
            "avg_daily_pnl": _num(daily.mean()),
            "best_day": {"date": daily.idxmax(), "net": _num(daily.max())},
            "worst_day": {"date": daily.idxmin(), "net": _num(daily.min())},
            "max_drawdown": _num(max_dd),
            "max_drawdown_pct": _num(max_dd_pct),
            "recovery_factor": _num(total / max_dd) if max_dd > 0 else None,
            "sharpe_ratio": _num(sharpe),
            "sortino_ratio": _num(sortino),
            "start_balance": _num(start_balance),
            "end_balance": _num(start_balance + total),
            "return_pct": _num(total / start_balance * 100)
            if start_balance > 0
            else None,
            "r_trades": int(len(r)),
            "avg_r": _num(r.mean(), 3) if len(r) else None,
            "expectancy_r": _num(r.mean(), 3) if len(r) else None,
            "best_r": _num(r.max()) if len(r) else None,
            "worst_r": _num(r.min()) if len(r) else None,
        }

    @staticmethod
    def _empty_summary(start_balance: float) -> Dict[str, Any]:
        keys = (
            "wins",
            "losses",
            "breakeven",
            "max_consecutive_wins",
            "max_consecutive_losses",
            "trading_days",
            "winning_days",
            "r_trades",
        )
        out: Dict[str, Any] = {"trades": 0, **{k: 0 for k in keys}}
        out.update(
            win_rate=0.0,
            loss_rate=0.0,
            net_profit=0.0,
            gross_profit=0.0,
            gross_loss=0.0,
            profit_factor=None,
            profit_factor_infinite=False,
            expectancy=0.0,
            avg_win=0.0,
            avg_loss=0.0,
            payoff_ratio=None,
            largest_win=0.0,
            largest_loss=0.0,
            current_streak=0,
            avg_duration_sec=None,
            total_volume=0.0,
            total_commission=0.0,
            total_swap=0.0,
            total_fees=0.0,
            avg_daily_pnl=0.0,
            best_day=None,
            worst_day=None,
            max_drawdown=0.0,
            max_drawdown_pct=0.0,
            recovery_factor=None,
            sharpe_ratio=None,
            sortino_ratio=None,
            start_balance=_num(start_balance),
            end_balance=_num(start_balance),
            return_pct=0.0,
            avg_r=None,
            expectancy_r=None,
            best_r=None,
            worst_r=None,
        )
        return out

    @staticmethod
    def _streaks(values: List[float]) -> Dict[str, int]:
        best_win = best_loss = run = 0
        sign = 0
        for v in values:
            s = 1 if v > 0 else -1 if v < 0 else 0
            run = run + 1 if (s == sign and s != 0) else (1 if s != 0 else 0)
            sign = s
            if s == 1:
                best_win = max(best_win, run)
            elif s == -1:
                best_loss = max(best_loss, run)
        return {"max_win": best_win, "max_loss": best_loss, "current": run * sign}

    def _risk_ratios(self, daily: pd.Series, start_balance: float):
        if len(daily) < 2 or start_balance <= 0:
            return None, None
        bal_before = start_balance + daily.cumsum().shift(fill_value=0.0)
        returns = daily / bal_before.where(bal_before > 0)
        returns = returns.dropna()
        if len(returns) < 2:
            return None, None
        mean, std = returns.mean(), returns.std(ddof=1)
        sharpe = mean / std * math.sqrt(self._periods) if std and std > 0 else None
        downside = math.sqrt(float((np.minimum(returns, 0) ** 2).mean()))
        sortino = mean / downside * math.sqrt(self._periods) if downside > 0 else None
        return sharpe, sortino

    # ------------------------------------------------------------------ equity / drawdown
    @staticmethod
    def _curve_arrays(net: pd.Series, start_balance: float) -> Dict[str, Any]:
        balance = start_balance + net.cumsum()
        peak = np.maximum.accumulate(
            np.concatenate([[start_balance], balance.to_numpy()])
        )[1:]
        dd = peak - balance.to_numpy()
        with np.errstate(divide="ignore", invalid="ignore"):
            dd_pct = np.where(peak > 0, dd / peak * 100, 0.0)
        return {
            "balance": balance.to_numpy(),
            "dd": dd,
            "dd_pct": dd_pct,
            "max_dd": float(dd.max()) if len(dd) else 0.0,
            "max_dd_pct": float(dd_pct.max()) if len(dd_pct) else 0.0,
        }

    def _equity_curve(
        self, df: pd.DataFrame, start_balance: float
    ) -> List[Dict[str, Any]]:
        if df.empty:
            return []
        c = self._curve_arrays(df["net"], start_balance)
        points = [
            {
                "t": df["close_time"].iloc[i].strftime("%Y-%m-%d %H:%M:%S"),
                "balance": _num(c["balance"][i]),
                "pnl": _num(c["balance"][i] - start_balance),
                "drawdown": _num(c["dd"][i]),
                "drawdown_pct": _num(c["dd_pct"][i]),
                "trade": _num(df["net"].iloc[i]),
            }
            for i in range(len(df))
        ]
        if (
            len(points) > self._max_points
        ):  # uniform down-sample, always keep first & last
            idx = np.unique(
                np.linspace(0, len(points) - 1, self._max_points).round().astype(int)
            )
            points = [points[i] for i in idx]
        return points

    @staticmethod
    def _daily(df: pd.DataFrame) -> List[Dict[str, Any]]:
        if df.empty:
            return []
        g = df.groupby("day").agg(
            net=("net", "sum"),
            trades=("net", "size"),
            wins=("net", lambda s: int((s > 0).sum())),
        )
        return [
            {
                "date": day,
                "net": _num(row.net),
                "trades": int(row.trades),
                "wins": int(row.wins),
            }
            for day, row in g.iterrows()
        ]

    # ------------------------------------------------------------------ breakdowns
    def _breakdown(self, df: pd.DataFrame, key: str) -> List[Dict[str, Any]]:
        if df.empty:
            return []
        rows = []
        for value, g in df.groupby(key, sort=False):
            net = g["net"]
            wins, losses = net[net > 0], net[net < 0]
            gp, gl = float(wins.sum()), float(abs(losses.sum()))
            r = g["r"].dropna()
            rows.append(
                {
                    "key": value if key == "hour" else str(value),
                    "trades": int(len(g)),
                    "wins": int(len(wins)),
                    "losses": int(len(losses)),
                    "win_rate": _num(len(wins) / len(g) * 100),
                    "net": _num(net.sum()),
                    "gross_profit": _num(gp),
                    "gross_loss": _num(-gl),
                    "profit_factor": _num(gp / gl) if gl > 0 else None,
                    "avg_net": _num(net.mean()),
                    "avg_r": _num(r.mean(), 3) if len(r) else None,
                    "volume": _num(g["volume"].sum()),
                }
            )
        if key == "weekday":
            rows.sort(key=lambda r: WEEKDAYS.index(r["key"]))
        elif key in ("hour", "month"):
            rows.sort(key=lambda r: r["key"])
        else:
            rows.sort(
                key=lambda r: r["net"] if r["net"] is not None else 0, reverse=True
            )
        return rows
