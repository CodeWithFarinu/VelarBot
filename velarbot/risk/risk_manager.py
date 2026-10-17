"""Risk manager.

* risk = ``risk_per_trade`` (5 %) of the CURRENT MT5 balance
* volume comes from a formula (spread included) - no hard-coded lot sizes
* skip a trade if the broker's minimum lot would risk noticeably more than the target
* max simultaneous trades, one position per symbol, correlation limit
* optional (off by default, see ``RiskSettings``): daily loss limit and post-loss cooldown
"""

from __future__ import annotations

import logging
import time
from datetime import date, datetime, timedelta
from typing import Callable, Dict, List, Optional, Set, Tuple

from velarbot.broker.mt5_client import MT5Client
from velarbot.config.settings import RiskSettings
from velarbot.config.symbols import SymbolCatalog
from velarbot.domain.constants import SOURCE_BOT, SOURCE_MANUAL
from velarbot.domain.models import OpenPosition

log = logging.getLogger(__name__)

_BALANCE_REFRESH_SEC = 2.0
# Fallback contract sizes if the broker reports no tick value.
_UNIT_VALUE = {"XAUUSD": 100.0, "USOIL": 100.0, "BTCUSD": 1.0, "ETHUSD": 1.0, "US30": 1.0}


class RiskManager:
    def __init__(self, client: MT5Client, catalog: SymbolCatalog, settings: RiskSettings, magic: int,
                 daily_pnl_provider: Optional[Callable[[], float]] = None):
        self._client = client
        self._catalog = catalog
        self._cfg = settings
        self._magic = magic
        self._daily_pnl_provider = daily_pnl_provider

        self.open_positions: List[OpenPosition] = []
        self.daily_pnl = 0.0
        self.current_day: Optional[date] = None
        self.balance = float(settings.fallback_balance)
        self.day_start_balance = self.balance
        self.traded_signals: Set[Tuple] = set()
        self.last_loss_time: Dict[str, datetime] = {}
        self._balance_checked_at = 0.0
        self._refresh_balance(force=True)

    # ------------------------------------------------------------ balance / day handling
    def _refresh_balance(self, force: bool = False) -> None:
        if not force and time.monotonic() - self._balance_checked_at < _BALANCE_REFRESH_SEC:
            return
        self._balance_checked_at = time.monotonic()
        try:
            info = self._client.account_info()
            if info is not None and info.balance > 0:
                self.balance = float(info.balance)
        except Exception:
            pass

    def _reset_daily_if_needed(self) -> None:
        today = datetime.now().date()
        if self.current_day != today:
            self.current_day = today
            self.daily_pnl = 0.0
            self.traded_signals.clear()
            self._refresh_balance(force=True)
            self.day_start_balance = self.balance

    # ------------------------------------------------------------ duplicate-signal guard
    def already_traded(self, symbol: str, strategy: str, bar_time) -> bool:
        return (symbol, strategy, str(bar_time)) in self.traded_signals

    def mark_traded(self, symbol: str, strategy: str, bar_time) -> None:
        self.traded_signals.add((symbol, strategy, str(bar_time)))

    # ------------------------------------------------------------ loss cooldown
    def register_loss(self, symbol: str) -> None:
        """Call when a position on ``symbol`` closes at a loss."""
        self.last_loss_time[self._catalog.to_internal(symbol)] = datetime.now()

    def in_cooldown(self, symbol: str) -> Tuple[bool, str]:
        if not self._cfg.enforce_loss_cooldown or symbol not in self.last_loss_time:
            return False, ""
        need = timedelta(minutes=self._cfg.loss_cooldown_minutes)
        elapsed = datetime.now() - self.last_loss_time[symbol]
        if elapsed < need:
            secs = int((need - elapsed).total_seconds())
            return True, f"Cooldown after loss on {symbol} ({secs // 60}m {secs % 60}s left)"
        return False, ""

    # ------------------------------------------------------------ gatekeeper
    def can_open_trade(self, symbol: str, direction: int, strategy: str,
                       entry: Optional[float] = None, stop_loss: Optional[float] = None) -> Tuple[bool, str]:
        self._reset_daily_if_needed()
        self._refresh_balance()
        cfg = self._cfg

        if len(self.open_positions) >= cfg.max_simultaneous_trades:
            return False, "Max simultaneous trades reached"

        limit = abs(cfg.max_daily_loss) * max(self.day_start_balance, 1.0)
        if self.daily_pnl <= -limit:
            return False, "Daily loss limit reached"

        if any(p.symbol == symbol for p in self.open_positions):
            return False, f"Already have open position on {symbol}"

        cooled, reason = self.in_cooldown(symbol)
        if cooled:
            return False, reason

        if entry is not None and stop_loss is not None:
            spread = self._catalog.spread(symbol)
            if abs(entry - stop_loss) < cfg.min_stop_spread_multiple * spread:
                return False, "Stop too close relative to spread"
            vol, vreason = self.calculate_volume(symbol, entry, stop_loss)
            if vol is None or vol <= 0:
                return False, vreason or "Invalid volume / risk too high for min lot"

        for group in self._catalog.correlated_groups(symbol):
            same_dir = sum(1 for p in self.open_positions if p.symbol in group and p.direction == direction)
            if same_dir >= cfg.max_correlated_exposure:
                return False, "Correlation limit"
        return True, "OK"

    # ------------------------------------------------------------ position sizing
    def calculate_volume(self, symbol: str, entry: float, stop_loss: float) -> Tuple[Optional[float], str]:
        """Return ``(volume, reason)``. ``volume`` is ``None`` when the trade must be skipped.

        Risk target = balance x risk_per_trade. The stop distance includes the configured spread.
        Uses the broker's tick value when available; only broker min/max/step bound the lot size.
        """
        self._refresh_balance()
        risk_money = max(self.balance, 10.0) * self._cfg.risk_per_trade

        stop_distance = abs(entry - stop_loss) + self._catalog.spread(symbol)
        if stop_distance <= 0:
            return None, "Invalid stop distance"

        try:
            broker_symbol = self._catalog.to_broker(symbol)
            info = self._client.symbol_info(broker_symbol)
            if info is None:
                return None, f"No symbol info for {broker_symbol}"

            vol_min = float(info.volume_min) if info.volume_min > 0 else 0.01
            vol_max = float(info.volume_max) if info.volume_max > 0 else 100.0
            vol_step = float(info.volume_step) if info.volume_step > 0 else 0.01

            if info.trade_tick_value > 0 and info.trade_tick_size > 0:
                money_per_lot = (stop_distance / info.trade_tick_size) * info.trade_tick_value
            else:
                unit = _UNIT_VALUE.get(symbol, 1000.0 if "JPY" in symbol else 100000.0)
                money_per_lot = stop_distance * unit
            if money_per_lot <= 0:
                return None, "Invalid money_per_lot"

            volume = round(int((risk_money / money_per_lot) / vol_step) * vol_step, 8)

            if volume < vol_min:  # below min lot -> accept only if the risk stays close to target
                risk_at_min = vol_min * money_per_lot
                if risk_at_min > risk_money * 1.15:
                    return None, (f"Risk too high for min lot "
                                  f"(min={vol_min}, risk~${risk_at_min:.2f} > 5%~${risk_money:.2f})")
                volume = vol_min
            if volume > vol_max:
                volume = vol_max

            final_risk = volume * money_per_lot
            if final_risk > risk_money * 1.25:
                return None, f"Risk too high after sizing (risk~${final_risk:.2f} > target ${risk_money:.2f})"
            return float(volume), "OK"
        except Exception as exc:
            return None, f"Volume calc error: {exc}"

    # ------------------------------------------------------------ position bookkeeping
    def register_position(self, position: OpenPosition) -> None:
        self.open_positions.append(position)

    def remove_position(self, ticket: int) -> None:
        self.open_positions = [p for p in self.open_positions if p.ticket != ticket]

    def update_daily_pnl(self, pnl: float) -> None:
        self.daily_pnl += pnl

    def get_open_count(self) -> int:
        return len(self.open_positions)

    def sync_with_mt5(self) -> None:
        """Rebuild the open-position list from the terminal (source of truth)."""
        try:
            positions = self._client.positions()
            if positions is None:
                return
            self.open_positions = [
                OpenPosition(
                    symbol=self._catalog.to_internal(p.symbol),
                    strategy=SOURCE_BOT if p.magic == self._magic else SOURCE_MANUAL,
                    direction=1 if p.type == 0 else -1,
                    volume=p.volume, entry_price=p.price_open, stop_loss=p.sl,
                    take_profit=p.tp, ticket=p.ticket,
                )
                for p in positions
            ]
            if self._cfg.enforce_daily_loss_limit and self._daily_pnl_provider:
                self.daily_pnl = float(self._daily_pnl_provider())
        except Exception as exc:
            log.error("sync_with_mt5 failed: %s", exc)
