"""Account history straight from MetaTrader 5 (deals -> full-lifecycle Trade objects).

This replaces the old ``open_trades.csv`` / ``closed_trades.csv`` files: whoever connects an
account gets that account's own history and metrics.

Time handling: MT5 stamps deals in broker *server* time encoded as epoch seconds, so
``utcfromtimestamp`` yields the broker's wall-clock time. All analytics are in broker time
(identical to what the MT5 terminal shows). ``broker_utc_offset_hours`` is only needed to know
what "now" is on the broker's clock.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Iterable, List, Optional, Tuple

from velarbot.analytics.models import TIME_FMT, BalanceOp, History, Trade
from velarbot.broker.deal_reasons import DealReasons
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.clock import utc_now
from velarbot.config.settings import AnalyticsSettings
from velarbot.config.symbols import SymbolCatalog
from velarbot.domain.constants import SOURCE_BOT, SOURCE_MANUAL

log = logging.getLogger(__name__)

_DEAL_BUY, _DEAL_SELL, _ENTRY_IN = 0, 1, 0
_BALANCE_KINDS = {
    2: "Deposit/Withdrawal",
    3: "Credit",
    4: "Charge",
    5: "Correction",
    6: "Bonus",
}
_EARLIEST = datetime(2000, 1, 1)


class HistoryUnavailable(RuntimeError):
    """MT5 is not connected / history could not be read."""


def _from_epoch(ts: int) -> datetime:
    return datetime.fromtimestamp(ts, tz=timezone.utc).replace(tzinfo=None)


def _as_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=timezone.utc)


def _msc(deal) -> int:
    return getattr(deal, "time_msc", 0) or deal.time * 1000


class MT5HistoryProvider:
    def __init__(
        self,
        client: MT5Client,
        catalog: SymbolCatalog,
        settings: AnalyticsSettings,
        bot_magic: int,
    ):
        self._client = client
        self._catalog = catalog
        self._cfg = settings
        self._magic = bot_magic
        self._reasons: Optional[DealReasons] = None

    # ------------------------------------------------------------ clock
    def broker_now(self) -> datetime:
        return utc_now() + timedelta(hours=self._cfg.broker_utc_offset_hours)

    @property
    def reasons(self) -> DealReasons:
        if self._reasons is None:
            self._reasons = DealReasons(self._client.api)
        return self._reasons

    # ------------------------------------------------------------ live account
    def account(self) -> Dict[str, Any]:
        return self._client.account_snapshot()

    def open_positions(self) -> List[Dict[str, Any]]:
        positions = self._client.positions() or ()
        rows = []
        for p in positions:
            is_bot = p.magic == self._magic
            rows.append(
                {
                    "ticket": p.ticket,
                    "symbol": self._catalog.to_internal(p.symbol),
                    "mt5_symbol": p.symbol,
                    "direction": "LONG" if p.type == 0 else "SHORT",
                    "volume": p.volume,
                    "entry_price": p.price_open,
                    "current_price": p.price_current,
                    "sl": p.sl,
                    "tp": p.tp,
                    "profit": round(p.profit, 2),
                    "swap": round(p.swap, 2),
                    "open_time": _from_epoch(p.time).strftime(TIME_FMT),
                    "magic": p.magic,
                    "comment": p.comment,
                    "source": SOURCE_BOT if is_bot else SOURCE_MANUAL,
                    "strategy": (p.comment or SOURCE_BOT).strip()
                    if is_bot
                    else SOURCE_MANUAL,
                }
            )
        return rows

    # ------------------------------------------------------------ history
    def fetch(
        self, date_from: Optional[datetime], date_to: Optional[datetime]
    ) -> History:
        """Closed trades whose close time lies in ``[date_from, date_to]`` (broker time; ``None`` = open ended)."""
        if not self._client.ipc_alive():
            raise HistoryUnavailable("MetaTrader 5 is not connected")

        now = self.broker_now()
        win_from = date_from or _EARLIEST
        win_to = date_to or now
        # Widen the query by a day each side (timezone-proof), then filter precisely below.
        q_from, q_to = (
            _as_utc(win_from - timedelta(days=1)),
            _as_utc(max(win_to, now) + timedelta(days=1)),
        )
        deals = list(self._client.history_deals(q_from, q_to))
        deals = [
            d for d in deals if win_from <= _from_epoch(d.time) <= max(win_to, now)
        ]

        open_ids = {p.ticket for p in (self._client.positions() or ())}
        trades = self._build_trades(deals, open_ids, win_from, win_to, q_from, q_to)
        ops = self._balance_ops(deals)

        acc = self._client.account_info()
        end_balance = float(acc.balance) if acc is not None else 0.0
        # balance at window start = current balance - everything that happened since
        moved = sum(d.profit + d.swap + d.commission + d.fee for d in deals)
        return History(
            trades=trades,
            balance_ops=ops,
            start_balance=round(end_balance - moved, 2),
            end_balance=round(end_balance, 2),
            window_from=date_from,
            window_to=date_to,
        )

    def realized_pnl_since(self, since: datetime) -> float:
        """Net realised P/L of all trade deals since ``since`` (broker time) - used by the daily loss limit."""
        now = self.broker_now()
        deals = self._client.history_deals(
            _as_utc(since - timedelta(days=1)), _as_utc(now + timedelta(days=1))
        )
        return round(
            sum(
                d.profit + d.swap + d.commission + d.fee
                for d in deals
                if d.type in (_DEAL_BUY, _DEAL_SELL) and _from_epoch(d.time) >= since
            ),
            2,
        )

    # ------------------------------------------------------------ builders
    @staticmethod
    def _balance_ops(deals: Iterable) -> List[BalanceOp]:
        return [
            BalanceOp(
                time=_from_epoch(d.time),
                amount=round(d.profit + d.swap + d.commission + d.fee, 2),
                kind=_BALANCE_KINDS.get(d.type, "Other"),
                comment=d.comment or "",
            )
            for d in deals
            if d.type not in (_DEAL_BUY, _DEAL_SELL) and d.type in _BALANCE_KINDS
        ]

    def _build_trades(
        self, deals, open_ids, win_from, win_to, q_from, q_to
    ) -> List[Trade]:
        by_position: Dict[int, list] = defaultdict(list)
        for d in deals:
            if d.type in (_DEAL_BUY, _DEAL_SELL) and d.position_id:
                by_position[d.position_id].append(d)

        orders = self._first_orders(q_from, q_to)
        out_entries = self.reasons.out_entries
        trades: List[Trade] = []
        for pid, ds in by_position.items():
            if pid in open_ids:
                continue  # still open (possibly partially closed): not a finished trade yet
            exits = [d for d in ds if d.entry in out_entries]
            if not exits:
                continue
            if not any(
                d.entry == _ENTRY_IN for d in ds
            ):  # entry happened before the window
                ds = list(self._client.history_deals(position=pid)) or ds
            trade = self._assemble(pid, ds, orders.get(pid), out_entries)
            if trade and win_from <= trade.close_time <= max(win_to, self.broker_now()):
                trades.append(trade)
        trades.sort(key=lambda t: t.close_time)
        return trades

    def _first_orders(self, q_from, q_to) -> Dict[int, Any]:
        """Initial order per position (carries the ORIGINAL stop-loss, needed for R-multiples)."""
        try:
            orders = self._client.history_orders(q_from, q_to)
        except Exception as exc:
            log.debug("history_orders unavailable: %s", exc)
            return {}
        first: Dict[int, Any] = {}
        for o in orders:
            pid = getattr(o, "position_id", 0)
            if pid and (pid not in first or o.time_setup < first[pid].time_setup):
                first[pid] = o
        return first

    def _assemble(
        self, pid: int, ds: list, first_order, out_entries
    ) -> Optional[Trade]:
        entries = [d for d in ds if d.entry == _ENTRY_IN]
        exits = sorted((d for d in ds if d.entry in out_entries), key=_msc)
        if not exits:
            return None
        last = exits[-1]

        if entries:
            is_long = entries[0].type == _DEAL_BUY
            ref = entries[0]
            volume = sum(d.volume for d in entries)
            entry_price = (
                sum(d.price * d.volume for d in entries) / volume if volume else None
            )
            open_time = _from_epoch(min(d.time for d in entries))
        else:  # closing deal type is the opposite of the position direction
            is_long = last.type == _DEAL_SELL
            ref, volume, entry_price, open_time = (
                last,
                sum(d.volume for d in exits),
                None,
                None,
            )

        exit_vol = sum(d.volume for d in exits)
        exit_price = (
            sum(d.price * d.volume for d in exits) / exit_vol
            if exit_vol
            else last.price
        )
        is_bot = ref.magic == self._magic
        comment = (ref.comment or "").strip()
        broker_symbol = ref.symbol

        return Trade(
            position_id=pid,
            symbol=self._catalog.to_internal(broker_symbol),
            broker_symbol=broker_symbol,
            direction="LONG" if is_long else "SHORT",
            volume=round(volume, 4),
            open_time=open_time,
            close_time=_from_epoch(last.time),
            entry_price=entry_price,
            exit_price=exit_price,
            profit=float(sum(d.profit for d in ds)),
            swap=float(sum(d.swap for d in ds)),
            commission=float(sum(d.commission for d in ds)),
            fee=float(sum(d.fee for d in ds)),
            magic=ref.magic,
            source=SOURCE_BOT if is_bot else SOURCE_MANUAL,
            strategy=(comment or SOURCE_BOT) if is_bot else SOURCE_MANUAL,
            comment=comment,
            exit_reason=self.reasons.short(last.reason, last.comment),
            r_multiple=self._r_multiple(first_order, entry_price, exit_price, is_long),
        )

    @staticmethod
    def _r_multiple(
        order, entry: Optional[float], exit_price: Optional[float], is_long: bool
    ) -> Optional[float]:
        if order is None or not entry or exit_price is None:
            return None
        sl = getattr(order, "sl", 0.0)
        risk = abs(entry - sl) if sl else 0.0
        if risk <= 0:
            return None
        return ((exit_price - entry) if is_long else (entry - exit_price)) / risk
