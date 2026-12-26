"""Risk manager – P0.1 ported into VelarBot-2.

* Equity-based daily lock (persisted), floating losses count
* Never uses fallback 100 as day-start equity
* Open-risk cap includes proposed trade
* Loss cooldown + consecutive-loss pause (defaults ON via settings)
* Market-closed symbol backoff
* Block new entries on lock (no flatten – owner choice B5b)
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

from velarbot.broker.mt5_client import MT5Client
from velarbot.config.settings import RiskSettings
from velarbot.config.symbols import SymbolCatalog
from velarbot.domain.constants import SOURCE_BOT, SOURCE_MANUAL
from velarbot.domain.models import OpenPosition

log = logging.getLogger(__name__)

_BALANCE_REFRESH_SEC = 2.0
_UNIT_VALUE = {
    "XAUUSD": 100.0,
    "USOIL": 100.0,
    "BTCUSD": 1.0,
    "ETHUSD": 1.0,
    "US30": 1.0,
}


class RiskManager:
    def __init__(
        self,
        client: MT5Client,
        catalog: SymbolCatalog,
        settings: RiskSettings,
        magic: int,
        daily_pnl_provider: Optional[Callable[[], float]] = None,
        state_dir: Optional[Path] = None,
    ):
        self._client = client
        self._catalog = catalog
        self._cfg = settings
        self._magic = magic
        self._daily_pnl_provider = daily_pnl_provider
        self._state_dir = Path(state_dir or "var")
        self._state_dir.mkdir(parents=True, exist_ok=True)
        self._day_file = self._state_dir / "day_risk_state.json"
        self._cd_file = self._state_dir / "loss_cooldown.json"
        self._ticket_file = self._state_dir / "ticket_initial_risk.json"

        self.open_positions: List[OpenPosition] = []
        self.daily_pnl = 0.0
        self.current_day: Optional[str] = None
        self.balance = 0.0
        self.day_start_equity: Optional[float] = None
        self.traded_signals: Set[Tuple] = set()
        self.last_loss_time: Dict[str, datetime] = {}
        self.consecutive_losses = 0
        self.consec_pause_until: Optional[datetime] = None
        self.daily_locked = False
        self.daily_limit_enabled = True
        self.market_closed_until: Dict[str, datetime] = {}
        self._ready = False
        self._balance_checked_at = 0.0
        self._load_cooldown()
        self._restore_persisted_day()

    def _load_json(self, path: Path, default):
        try:
            if path.exists():
                return json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
        return default

    def _save_json(self, path: Path, data) -> None:
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, indent=2, default=str), encoding="utf-8")
        os.replace(tmp, path)

    def _load_cooldown(self) -> None:
        for sym, ts in self._load_json(self._cd_file, {}).items():
            try:
                self.last_loss_time[sym] = datetime.fromisoformat(ts)
            except Exception:
                pass

    def _persist_day(self) -> None:
        if self.day_start_equity is None:
            return
        self.day_peak_pnl = max(
            float(getattr(self, "day_peak_pnl", 0.0)), float(self.daily_pnl)
        )
        eq_now = self._equity() or float(self.day_start_equity)
        self.peak_account_equity = max(
            float(getattr(self, "peak_account_equity", 0.0)),
            float(self.day_start_equity),
            eq_now,
        )
        self._save_json(
            self._day_file,
            {
                "day": self.current_day,
                "day_start_equity": self.day_start_equity,
                "peak_account_equity": round(self.peak_account_equity, 2),
                "realized_pnl": self.daily_pnl,
                "day_peak_pnl": self.day_peak_pnl,
                "locked": self.daily_locked,
                "daily_limit_enabled": getattr(self, "daily_limit_enabled", True),
                "consecutive_losses": self.consecutive_losses,
                "consec_pause_until": self.consec_pause_until.isoformat()
                if self.consec_pause_until
                else None,
            },
        )

    def _persist_cooldown(self) -> None:
        self._save_json(
            self._cd_file, {k: v.isoformat() for k, v in self.last_loss_time.items()}
        )

    def _equity(self) -> Optional[float]:
        try:
            info = self._client.account_info()
            if info is not None and float(info.equity) > 0:
                return float(info.equity)
        except Exception:
            pass
        return None

    def _balance(self) -> Optional[float]:
        try:
            info = self._client.account_info()
            if info is not None and float(info.balance) > 0:
                return float(info.balance)
        except Exception:
            pass
        return None

    def _broker_day(self) -> str:
        try:
            tick = self._client.tick(self._catalog.to_broker("EURUSD"))
            if tick is not None and getattr(tick, "time", None):
                return datetime.utcfromtimestamp(tick.time).strftime("%Y-%m-%d")
        except Exception:
            pass
        return datetime.utcnow().strftime("%Y-%m-%d")

    def _restore_persisted_day(self) -> bool:
        today = self._broker_day()
        day = self._load_json(self._day_file, {})
        if day.get("day") == today and day.get("day_start_equity"):
            self.current_day = today
            self.day_start_equity = float(day["day_start_equity"])
            self.peak_account_equity = max(
                float(day.get("peak_account_equity", self.day_start_equity)),
                self.day_start_equity,
            )
            self.daily_pnl = float(day.get("realized_pnl", 0.0))
            self.day_peak_pnl = max(
                float(day.get("day_peak_pnl", self.daily_pnl)), self.daily_pnl
            )
            self.daily_limit_enabled = bool(day.get("daily_limit_enabled", True))
            dd = self._daily_drawdown_pct()
            loss_limit_hit = (
                self._cfg.enforce_daily_loss_limit and dd >= self._cfg.max_daily_loss
            )
            if loss_limit_hit:
                self.daily_locked = True
            elif self.daily_limit_enabled:
                self.daily_locked = bool(day.get("locked", False))
            else:
                self.daily_locked = False

            self.consecutive_losses = int(day.get("consecutive_losses", 0))
            pu = day.get("consec_pause_until")
            if pu:
                try:
                    self.consec_pause_until = datetime.fromisoformat(pu)
                except Exception:
                    pass
            if not self.balance or self.balance <= 0:
                self.balance = self.day_start_equity + self.daily_pnl
            return True
        return False

    def set_daily_limit_enabled(self, enabled: bool) -> None:
        """Toggles the daily profit target cap on or off.
        When OFF: The daily profit cap is removed (continuous trading), but the 5.0% maximum
        drawdown circuit breaker ALWAYS remains armed and active for account safety.
        When ON: Standard daily profit target lock is enforced once target is achieved.
        """
        self.daily_limit_enabled = bool(enabled)
        dd = self._daily_drawdown_pct()
        loss_limit_hit = (
            self._cfg.enforce_daily_loss_limit and dd >= self._cfg.max_daily_loss
        )

        if not self.daily_limit_enabled:
            if loss_limit_hit:
                self.daily_locked = True
                log.warning(
                    "[RISK] Profit cap disabled, but DRAWDOWN CIRCUIT BREAKER remains LOCKED (dd=%.1f%%)",
                    dd * 100,
                )
            else:
                self.daily_locked = False
                log.info(
                    "[RISK] Daily profit target cap DISABLED (OFF) — continuous trading unlocked with active drawdown protection"
                )
        else:
            log.info(
                "[RISK] Daily profit target cap ENABLED (ON) — standard daily protection active"
            )
            self.check_and_lock_daily()
        self._persist_day()

    def init_after_connect(self) -> bool:
        eq = self._equity()
        bal = self._balance()
        if eq is None or eq <= 0:
            log.error("[RISK] Refuse day init – MT5 equity unknown")
            self._ready = False
            return False
        self.balance = float(bal or eq)
        today = self._broker_day()
        if not self._restore_persisted_day():
            self.current_day = today
            self.day_start_equity = eq
            self.daily_pnl = 0.0
            self.day_peak_pnl = 0.0
            self.daily_locked = False
            self.consecutive_losses = 0
            self.consec_pause_until = None
            self._persist_day()
            log.info("[RISK] New day %s day_start_equity=%.2f (live)", today, eq)
        else:
            log.info(
                "[RISK] Restored day %s start_equity=%.2f locked=%s",
                today,
                self.day_start_equity,
                self.daily_locked,
            )
        self._ready = True
        return True

    def _refresh_balance(self, force: bool = False) -> None:
        if (
            not force
            and time.monotonic() - self._balance_checked_at < _BALANCE_REFRESH_SEC
        ):
            return
        self._balance_checked_at = time.monotonic()
        bal = self._balance()
        if bal:
            self.balance = bal

    def _reset_daily_if_needed(self) -> None:
        if not self._ready:
            return
        today = self._broker_day()
        if self.current_day != today:
            eq = self._equity()
            if eq is None or eq <= 0:
                return
            self.current_day = today
            self.daily_pnl = 0.0
            self.day_peak_pnl = 0.0
            self.daily_locked = False
            self.traded_signals.clear()
            self.consecutive_losses = 0
            self.consec_pause_until = None
            self.day_start_equity = eq
            self._refresh_balance(force=True)
            self._persist_day()
            log.info("[RISK] New broker day %s start_equity=%.2f", today, eq)

    def already_traded(self, symbol: str, strategy: str, bar_time) -> bool:
        return (symbol, strategy, str(bar_time)) in self.traded_signals

    def mark_traded(self, symbol: str, strategy: str, bar_time) -> None:
        self.traded_signals.add((symbol, strategy, str(bar_time)))

    def register_loss(self, symbol: str, profit: float = 0.0) -> None:
        clean = self._catalog.to_internal(symbol)
        self.last_loss_time[clean] = datetime.utcnow()
        self._persist_cooldown()
        self.consecutive_losses += 1
        cfg = self._cfg
        max_c = getattr(cfg, "max_consecutive_losses", 5)
        pause_m = getattr(cfg, "consecutive_loss_pause_minutes", 60)
        if max_c > 0 and self.consecutive_losses >= max_c:
            self.consec_pause_until = datetime.utcnow() + timedelta(minutes=pause_m)
            log.warning(
                "[RISK] Consecutive-loss pause until %s", self.consec_pause_until
            )
        self._persist_day()
        log.info("[COOLDOWN] Loss on %s profit=%.2f", clean, profit)

    def register_win(self, symbol: str, profit: float = 0.0) -> None:
        # Prevent scratch wins (e.g. +$0.40) from blinding the consecutive-loss circuit breaker
        if profit >= 1.50 or self.consecutive_losses <= 1:
            self.consecutive_losses = 0
        else:
            self.consecutive_losses = max(0, self.consecutive_losses - 1)
        self._persist_day()

    def in_cooldown(self, symbol: str) -> Tuple[bool, str]:
        if not self._cfg.enforce_loss_cooldown:
            return False, ""
        clean = self._catalog.to_internal(symbol)
        if clean not in self.last_loss_time:
            return False, ""
        need = timedelta(minutes=self._cfg.loss_cooldown_minutes)
        elapsed = datetime.utcnow() - self.last_loss_time[clean]
        if elapsed < need:
            secs = int((need - elapsed).total_seconds())
            return (
                True,
                f"Cooldown after loss on {clean} ({secs // 60}m {secs % 60}s left)",
            )
        return False, ""

    def mark_market_closed(self, symbol: str, minutes: int | None = None) -> None:
        mins = (
            minutes
            if minutes is not None
            else getattr(self._cfg, "market_closed_cooldown_minutes", 30)
        )
        clean = self._catalog.to_internal(symbol)
        self.market_closed_until[clean] = datetime.utcnow() + timedelta(minutes=mins)
        log.info("[RISK] Market-closed backoff %s %sm", clean, mins)

    def _daily_drawdown_pct(self) -> float:
        if not self._ready or not self.day_start_equity or self.day_start_equity <= 0:
            return 0.0
        eq = self._equity()
        if eq is None:
            return 0.0
        return (self.day_start_equity - eq) / self.day_start_equity

    def check_and_lock_daily(self) -> bool:
        self._reset_daily_if_needed()
        if not self._ready:
            return True

        # 1. Drawdown Circuit Breaker: ALWAYS active regardless of daily profit cap toggle
        if self._cfg.enforce_daily_loss_limit:
            dd = self._daily_drawdown_pct()
            if dd >= self._cfg.max_daily_loss:
                self.daily_locked = True
                self._persist_day()
                log.warning(
                    "[RISK] DAILY DRAWDOWN CIRCUIT BREAKER LOCK drawdown=%.1f%% (block new entries)",
                    dd * 100,
                )
                return True

        # 2. Daily Profit Target & Live-Equity Lock: Active when daily_limit_enabled is True
        if getattr(self, "daily_limit_enabled", True):
            peak = max(float(getattr(self, "day_peak_pnl", 0.0)), float(self.daily_pnl))
            self.day_peak_pnl = peak
            if getattr(self._cfg, "lock_on_daily_target", True) and (
                self.check_daily_target_reached()
                or self.check_live_equity_daily_target_reached()
            ):
                self.daily_locked = True
                self._persist_day()
                log.info(
                    "[RISK] DAILY PROFIT TARGET LOCKED (realized=%.2f, target=%.2f)",
                    self.daily_pnl,
                    self.effective_daily_target_dollars(),
                )
                return True
            cap_usd = float(getattr(self._cfg, "daily_profit_cap_usd", 27.50) or 27.50)
            if cap_usd > 0 and self.daily_pnl >= cap_usd:
                self.daily_locked = True
                self._persist_day()
                log.info(
                    "[RISK] DAILY $%.2f PROFIT CAP BANKED realized=%.2f (locked for the day)",
                    cap_usd,
                    self.daily_pnl,
                )
                return True
            if peak >= 25.0 and self.daily_pnl <= max(20.0, peak * 0.82):
                self.daily_locked = True
                self._persist_day()
                log.info(
                    "[RISK] TRAILING DAILY PROFIT FLOOR triggered realized=%.2f peak=%.2f (gains banked)",
                    self.daily_pnl,
                    peak,
                )
                return True
        else:
            # If profit limit is off and drawdown is healthy, ensure unlocked
            if self.daily_locked:
                self.daily_locked = False
                self._persist_day()

        return self.daily_locked

    def estimate_risk_money(
        self, symbol: str, entry: float, stop_loss: float, volume: float
    ) -> float:
        try:
            broker = self._catalog.to_broker(symbol)
            info = self._client.symbol_info(broker)
            if info is None:
                return 0.0
            spread = self._catalog.spread(symbol)
            stop_distance = abs(entry - stop_loss) + spread
            tick_size = info.trade_tick_size or info.point
            tick_value = (
                getattr(info, "trade_tick_value_loss", 0) or info.trade_tick_value
            )
            if not tick_size or not tick_value:
                return 0.0
            return float(volume) * (stop_distance / tick_size) * float(tick_value)
        except Exception:
            return 0.0

    def open_risk_money(self) -> float:
        total = 0.0
        tickets = self._load_json(self._ticket_file, {})
        for p in self.open_positions:
            td = tickets.get(str(p.ticket), {})
            ir = float(td.get("initial_risk_money", 0) or 0)
            # BE: SL on profitable side → count 0
            if p.direction == 1 and p.stop_loss >= p.entry_price > 0:
                continue
            if p.direction == -1 and p.stop_loss > 0 and p.stop_loss <= p.entry_price:
                continue
            if ir > 0:
                total += ir
        return total

    def can_open_trade(
        self,
        symbol: str,
        direction: int,
        strategy: str,
        entry: Optional[float] = None,
        stop_loss: Optional[float] = None,
    ) -> Tuple[bool, str]:
        if not self._ready:
            return False, "Risk manager not ready (no live equity)"
        self._reset_daily_if_needed()
        self._refresh_balance()
        cfg = self._cfg
        clean = self._catalog.to_internal(symbol)

        if self.check_and_lock_daily():
            dd = self._daily_drawdown_pct()
            if self._cfg.enforce_daily_loss_limit and dd >= self._cfg.max_daily_loss:
                return (
                    False,
                    f"Daily drawdown circuit breaker active ({dd * 100:.1f}% loss)",
                )
            return False, "Daily profit target reached (gains locked for the day)"

        if self.consec_pause_until and datetime.utcnow() < self.consec_pause_until:
            return False, f"Consecutive-loss pause until {self.consec_pause_until}"

        until = self.market_closed_until.get(clean)
        if until and datetime.utcnow() < until:
            return False, f"Market closed cooldown on {clean}"

        _, max_trades_allowed = self._profit_protection_scale()
        if len(self.open_positions) >= max_trades_allowed:
            if max_trades_allowed < cfg.max_simultaneous_trades:
                return (
                    False,
                    f"Profit-protection cap ({len(self.open_positions)}/{max_trades_allowed} open trades)",
                )
            return False, "Max simultaneous trades reached"

        if any(p.symbol == clean for p in self.open_positions):
            return False, f"Already have open position on {clean}"

        cooled, reason = self.in_cooldown(clean)
        if cooled:
            return False, reason

        existing = self.open_risk_money()
        extra = 0.0
        if entry is not None and stop_loss is not None:
            spread = self._catalog.spread(clean)
            if abs(entry - stop_loss) < cfg.min_stop_spread_multiple * spread:
                return False, "Stop too close relative to spread"
            min_dist = (
                self._catalog.min_stop_distance(clean)
                if hasattr(self._catalog, "min_stop_distance")
                else 0.0010
            )
            if abs(entry - stop_loss) < (min_dist * 0.70):
                return (
                    False,
                    f"Stop too tight for {clean} ({abs(entry - stop_loss):.4f} < {min_dist:.4f})",
                )
            vol, vreason = self.calculate_volume(clean, entry, stop_loss)
            if vol is None or vol <= 0:
                return False, vreason or "Invalid volume"
            extra = self.estimate_risk_money(clean, entry, stop_loss, vol)
        eq = self._equity() or max(self.balance, 1.0)
        max_open = getattr(cfg, "max_open_risk", 0.15)
        if (existing + extra) / eq > max_open:
            return False, f"Open risk cap ({max_open * 100:.0f}%) reached"

        for group in self._catalog.correlation_groups:
            if clean in group:
                same = sum(
                    1
                    for p in self.open_positions
                    if p.symbol in group and p.direction == direction
                )
                if same >= cfg.max_correlated_exposure:
                    return False, "Correlation limit"

        usd_dir = self._fx_usd_direction(clean, direction)
        if usd_dir != 0:
            same_usd = sum(
                1
                for p in self.open_positions
                if self._fx_usd_direction(p.symbol, p.direction) == usd_dir
            )
            if same_usd >= 2:
                side_lbl = "USD-long" if usd_dir == 1 else "USD-short"
                return (
                    False,
                    f"USD directional exposure cap ({same_usd}/2 {side_lbl} trades open)",
                )

        return True, "OK"

    @staticmethod
    def _fx_usd_direction(symbol: str, direction: int) -> int:
        """Return +1 for USD-long FX exposure, -1 for USD-short FX exposure, 0 otherwise."""
        if symbol in ("USDJPY", "USDCAD", "USDCHF"):
            return direction
        if symbol in ("EURUSD", "GBPUSD", "AUDUSD", "NZDUSD"):
            return -direction
        return 0

    def _profit_protection_scale(self) -> Tuple[float, int]:
        """Scale down risk and simultaneous trades when giving back today's banked profits or during afternoon chop."""
        peak = max(float(getattr(self, "day_peak_pnl", 0.0)), float(self.daily_pnl))
        self.day_peak_pnl = peak
        max_trades = self._cfg.max_simultaneous_trades
        scale = 1.0
        if peak >= 10.0 and self.daily_pnl < peak:
            giveback_ratio = (peak - self.daily_pnl) / peak
            if giveback_ratio >= 0.70:
                scale, max_trades = 0.25, min(1, max_trades)
            elif giveback_ratio >= 0.45:
                scale, max_trades = 0.50, min(2, max_trades)
            elif giveback_ratio >= 0.25:
                scale, max_trades = 0.75, min(3, max_trades)
        return scale, max_trades

    def _bot_start_info(self) -> Tuple[datetime, float]:
        """Determine bot start date (UTC) and baseline capital from env or equity_curve.jsonl."""
        env_date = os.getenv("BOT_START_DATE", "").strip()
        env_bal = os.getenv("BOT_START_BALANCE", "").strip()
        base_capital = float(env_bal) if env_bal else 1000.0
        if env_date:
            try:
                return datetime.fromisoformat(env_date), base_capital
            except ValueError:
                pass
        eq_file = self._day_file.parent / "equity_curve.jsonl"
        if eq_file.exists():
            try:
                first_line = eq_file.read_text(encoding="utf-8").splitlines()[0]
                rec = json.loads(first_line)
                ts = float(rec.get("t", 0))
                if ts > 0:
                    bal = float(rec.get("balance", base_capital) or base_capital)
                    return datetime.utcfromtimestamp(ts), bal
            except Exception:
                pass
        return datetime.utcnow(), base_capital

    @staticmethod
    def _count_trading_days(start_dt: datetime, end_dt: datetime) -> int:
        """Count 6 trading days per week (Mon-Sat, skipping Sunday) between start_dt and end_dt."""
        cur = start_dt.date()
        end = end_dt.date()
        if cur >= end:
            return 0
        days = 0
        while cur < end:
            if cur.weekday() != 6:  # 6 trading days/week (skip Sunday)
                days += 1
            cur += timedelta(days=1)
        return days

    def _target_breakdown(self) -> Tuple[float, float, int]:
        """Return (total_target_dollars, lag_alloc_amount, recovery_days)."""
        info = self._compounded_target_info()
        return info["total_target"], info["lag_alloc_amount"], info["spread_days"]

    def _compounded_target_info(self) -> Dict[str, Any]:
        """6-trading-day compounding trajectory from bot start date + amortized lag/excess adjustment."""
        if self.day_start_equity is None:
            self._restore_persisted_day()

        start_dt, base_capital = self._bot_start_info()
        target_rate = getattr(self._cfg, "daily_profit_target", 0.025)

        eq = self._equity() or max(self.balance, self.day_start_equity or base_capital)
        bal = self._balance() or self.balance or eq
        start_eq = self.day_start_equity or bal or base_capital
        actual_start = min(start_eq, bal)

        now_dt = datetime.utcnow()
        trading_days = self._count_trading_days(start_dt, now_dt)
        expected_balance = base_capital * ((1.0 + target_rate) ** trading_days)
        expected_today_target = expected_balance * target_rate

        base_today_target = max(actual_start, base_capital) * target_rate
        total_lag = max(0.0, expected_balance - actual_start)
        total_excess = max(0.0, actual_start - expected_balance)

        if total_lag > 0.01:
            spread_days = (
                3
                if total_lag <= 25.0
                else (5 if total_lag <= 100.0 else (10 if total_lag <= 300.0 else 20))
            )
            raw_addon = total_lag / spread_days
            lag_alloc = min(raw_addon, base_today_target)
            lag_alloc_pct = (lag_alloc / total_lag) * 100.0
            excess_reduction = 0.0
            excess_reduction_pct = 0.0
            total_target = base_today_target + lag_alloc
        elif total_excess > 0.01:
            spread_days = (
                3 if total_excess <= 25.0 else (5 if total_excess <= 100.0 else 10)
            )
            raw_red = total_excess / spread_days
            # Reasonable reduction capped at 50% of base_today_target so daily target stays >= 1.25%
            excess_reduction = min(raw_red, base_today_target * 0.50)
            excess_reduction_pct = (excess_reduction / total_excess) * 100.0
            lag_alloc = 0.0
            lag_alloc_pct = 0.0
            total_target = base_today_target - excess_reduction
        else:
            spread_days = 0
            lag_alloc = 0.0
            lag_alloc_pct = 0.0
            excess_reduction = 0.0
            excess_reduction_pct = 0.0
            total_target = base_today_target

        return {
            "base_capital": round(base_capital, 2),
            "trading_days": trading_days,
            "expected_balance": round(expected_balance, 2),
            "expected_today_target": round(expected_today_target, 2),
            "base_today_target": round(base_today_target, 2),
            "total_lag": round(total_lag, 2),
            "lag_alloc_amount": round(lag_alloc, 2),
            "lag_alloc_pct": round(lag_alloc_pct, 1),
            "total_excess": round(total_excess, 2),
            "excess_reduction_amount": round(excess_reduction, 2),
            "excess_reduction_pct": round(excess_reduction_pct, 1),
            "spread_days": spread_days,
            "total_target": round(total_target, 2),
        }

    def effective_daily_target_dollars(self) -> float:
        """Prop-firm daily target: 2.5% of today's starting balance/equity, capped at $27.50 (daily_profit_cap_usd)."""
        start_eq = float(self.day_start_equity or self.balance or 1000.0)
        rate = float(getattr(self._cfg, "daily_profit_target", 0.025) or 0.025)
        pct_target = start_eq * rate
        cap = float(getattr(self._cfg, "daily_profit_cap_usd", 27.50) or 0.0)
        if cap > 0:
            return round(min(pct_target, cap), 2)
        return round(pct_target, 2)

    def calculate_daily_target_dollars(self) -> float:
        """Calculates effective daily target (2.5% of starting balance capped at $27.50)."""
        return self.effective_daily_target_dollars()

    def check_daily_target_reached(self) -> bool:
        target_dollars = self.effective_daily_target_dollars()
        return self.daily_pnl >= target_dollars

    def check_live_equity_daily_target_reached(
        self, floating_pnl: Optional[float] = None
    ) -> bool:
        """True the instant real-time live equity >= day_start_equity + daily_target_dollars."""
        if not self._ready or not self.day_start_equity or self.day_start_equity <= 0:
            return False
        if not getattr(self, "daily_limit_enabled", True):
            return False
        target_dollars = self.effective_daily_target_dollars()
        eq = self._equity()
        if eq is not None and eq >= (self.day_start_equity + target_dollars - 0.01):
            return True
        if floating_pnl is not None and (self.daily_pnl + floating_pnl) >= (
            target_dollars - 0.01
        ):
            return True
        return False

    def lock_for_daily_target(self, note: str = "") -> None:
        self.daily_locked = True
        self._persist_day()
        log.info("[RISK] Daily target locked for the day %s", note)

    def calculate_volume(
        self,
        symbol: str,
        entry: float,
        stop_loss: float,
        target_pips: Optional[float] = None,
        daily_target_pct: Optional[float] = None,
    ):
        self._refresh_balance()
        balance = self.balance
        if balance <= 0:
            bal = self._balance()
            if not bal:
                return None, "No live balance"
            balance = bal
        risk_scale, _ = self._profit_protection_scale()
        # Prop-Firm Trailing Overall Drawdown Governor: scale down smoothly if below equity high-water mark
        eq_now = self._equity() or balance
        peak_eq = max(
            float(getattr(self, "peak_account_equity", balance) or balance), eq_now
        )
        self.peak_account_equity = peak_eq
        if peak_eq > 0:
            overall_dd = (peak_eq - eq_now) / peak_eq
            if overall_dd >= 0.05:
                risk_scale *= 0.45
            elif overall_dd >= 0.03:
                risk_scale *= 0.65
        risk_money = balance * self._cfg.risk_per_trade * risk_scale

        # Target-aware adaptive risk scaling: scale down if close to daily target
        if self.day_start_equity and self.daily_pnl > 0:
            daily_target_dollars = self.calculate_daily_target_dollars()
            rem_to_target = daily_target_dollars - self.daily_pnl
            if 0 < rem_to_target < risk_money:
                risk_money = max(rem_to_target * 1.05, balance * 0.003)

        clean = self._catalog.to_internal(symbol)
        spread = self._catalog.spread(clean)
        stop_distance = abs(entry - stop_loss) + spread
        if stop_distance <= 0:
            return None, "Invalid stop distance"
        try:
            broker = self._catalog.to_broker(clean)
            info = self._client.symbol_info(broker)
            if info is None:
                return None, f"No symbol info for {broker}"
            vol_min = float(info.volume_min) if info.volume_min > 0 else 0.01
            vol_max = float(info.volume_max) if info.volume_max > 0 else 100.0
            vol_step = float(info.volume_step) if info.volume_step > 0 else 0.01
            tick_size = info.trade_tick_size or info.point
            tick_value = (
                getattr(info, "trade_tick_value_loss", 0) or info.trade_tick_value
            )
            if tick_size and tick_value and tick_size > 0 and tick_value > 0:
                money_per_lot = (stop_distance / tick_size) * float(tick_value)
            else:
                unit = _UNIT_VALUE.get(
                    clean, 100000.0 if "JPY" not in clean else 1000.0
                )
                if "JPY" in clean:
                    unit = 1000.0
                money_per_lot = stop_distance * unit
            if money_per_lot <= 0:
                return None, "Invalid money_per_lot"
            volume = round(int((risk_money / money_per_lot) / vol_step) * vol_step, 8)
            tol = getattr(self._cfg, "min_lot_risk_tolerance", 1.15)
            if volume < vol_min:
                risk_at_min = vol_min * money_per_lot
                if risk_at_min > risk_money * tol:
                    return (
                        None,
                        f"Risk too high for min lot (min={vol_min}, risk~${risk_at_min:.2f})",
                    )
                volume = vol_min
            volume = min(volume, vol_max)
            if volume * money_per_lot > risk_money * max(1.25, tol):
                return None, "Risk too high after sizing"
            return float(volume), "OK"
        except Exception as exc:
            return None, f"Volume calc error: {exc}"

    def register_position(self, position: OpenPosition) -> None:
        clean = self._catalog.to_internal(position.symbol)
        position.symbol = clean
        ir = self.estimate_risk_money(
            clean, position.entry_price, position.stop_loss, position.volume
        )
        self.open_positions.append(position)
        data = self._load_json(self._ticket_file, {})
        data[str(position.ticket)] = {
            "symbol": clean,
            "entry": position.entry_price,
            "initial_sl": position.stop_loss,
            "initial_risk": abs(position.entry_price - position.stop_loss),
            "volume": position.volume,
            "direction": position.direction,
            "strategy": position.strategy,
            "initial_risk_money": ir,
        }
        self._save_json(self._ticket_file, data)

    def remove_position(self, ticket: int) -> None:
        self.open_positions = [p for p in self.open_positions if p.ticket != ticket]

    def update_daily_pnl(self, pnl: float) -> None:
        self.daily_pnl += float(pnl)
        self._persist_day()
        self.check_and_lock_daily()

    def get_open_count(self) -> int:
        return len(self.open_positions)

    def sync_with_mt5(self) -> None:
        try:
            positions = self._client.positions()
            if positions is None:
                return
            self.open_positions = [
                OpenPosition(
                    symbol=self._catalog.to_internal(p.symbol),
                    strategy=SOURCE_BOT if p.magic == self._magic else SOURCE_MANUAL,
                    direction=1 if p.type == 0 else -1,
                    volume=p.volume,
                    entry_price=p.price_open,
                    stop_loss=p.sl,
                    take_profit=p.tp,
                    ticket=p.ticket,
                )
                for p in positions
            ]
        except Exception as exc:
            log.error("sync_with_mt5 failed: %s", exc)

    def initial_risk_for_ticket(self, ticket: int) -> Optional[float]:
        td = self._load_json(self._ticket_file, {}).get(str(ticket), {})
        r = td.get("initial_risk")
        return float(r) if r else None

    def get_risk_summary(self) -> Dict[str, Any]:
        # Always refresh persisted state & live realized PnL so web API stays in sync with bot process
        self._restore_persisted_day()
        if getattr(self, "_daily_pnl_provider", None) is not None:
            try:
                live_realized = float(self._daily_pnl_provider())
                if abs(live_realized) > abs(self.daily_pnl) or self.daily_pnl == 0.0:
                    self.daily_pnl = live_realized
                    self.day_peak_pnl = max(
                        float(getattr(self, "day_peak_pnl", 0.0)), self.daily_pnl
                    )
            except Exception:
                pass

        base_capital = 1000.0
        eq = self._equity() or max(self.balance, self.day_start_equity or base_capital)
        bal = self._balance() or self.balance or eq
        start_eq = self.day_start_equity or bal or base_capital
        pnl_pct = (self.daily_pnl / start_eq) if start_eq > 0 else 0.0
        dd_pct = self._daily_drawdown_pct()

        t_info = self._compounded_target_info()
        target_dollars = self.effective_daily_target_dollars()
        recovery_addon = t_info["lag_alloc_amount"]
        recovery_days = t_info["spread_days"]
        target_rate = getattr(self._cfg, "daily_profit_target", 0.025)
        target_pct = (
            (target_dollars / start_eq) * 100.0
            if start_eq > 0
            else round(target_rate * 100.0, 2)
        )
        target_reached = self.daily_pnl >= target_dollars
        progress_pct = (
            min(100.0, max(0.0, (self.daily_pnl / target_dollars) * 100.0))
            if target_dollars > 0
            else (100.0 if self.daily_pnl >= 0 else 0.0)
        )

        open_risk = self.open_risk_money()
        max_open = getattr(self._cfg, "max_open_risk", 0.15)
        deficit = t_info["total_lag"]
        risk_scale, max_trades_allowed = self._profit_protection_scale()

        return {
            "day_start_equity": round(start_eq, 2),
            "current_equity": round(eq, 2),
            "current_balance": round(bal, 2),
            "daily_pnl": round(self.daily_pnl, 2),
            "day_peak_pnl": round(float(getattr(self, "day_peak_pnl", 0.0)), 2),
            "daily_pnl_pct": round(pnl_pct * 100, 2),
            "daily_drawdown_pct": round(dd_pct * 100, 2),
            "daily_base_target_pct": round(target_rate * 100.0, 2),
            "daily_base_target_dollars": t_info["base_today_target"],
            "daily_profit_target_pct": round(target_pct, 2),
            "daily_profit_target_dollars": round(target_dollars, 2),
            "daily_target_progress_pct": round(progress_pct, 1),
            "daily_recovery_needed": round(deficit, 2),
            "daily_recovery_addon": round(recovery_addon, 2),
            "daily_recovery_days": recovery_days,
            "lag_alloc_pct": t_info["lag_alloc_pct"],
            "total_excess": t_info["total_excess"],
            "excess_reduction_amount": t_info["excess_reduction_amount"],
            "excess_reduction_pct": t_info["excess_reduction_pct"],
            "expected_balance_if_on_track": t_info["expected_balance"],
            "expected_today_target_if_on_track": t_info["expected_today_target"],
            "trading_days_elapsed": t_info["trading_days"],
            "profit_protection_scale": risk_scale,
            "max_trades_allowed": max_trades_allowed,
            "daily_target_reached": target_reached,
            "daily_loss_limit_pct": round(self._cfg.max_daily_loss * 100, 2),
            "daily_locked": self.daily_locked,
            "daily_limit_enabled": getattr(self, "daily_limit_enabled", True),
            "open_positions": len(self.open_positions),
            "open_risk_money": round(open_risk, 2),
            "open_risk_pct": round((open_risk / eq) * 100, 2) if eq > 0 else 0.0,
            "max_open_risk_pct": round(max_open * 100, 2),
        }
