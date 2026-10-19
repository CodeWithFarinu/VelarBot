"""Order execution: market entries, closes, SL/TP modification, partial closes.

Records order latency + slippage (shown on the dashboard 'Execution Speed' panel).
"""

from __future__ import annotations

import logging
import time
from typing import Optional, Tuple

from velarbot.broker.mt5_client import MT5Client
from velarbot.config.settings import Mt5Settings
from velarbot.config.symbols import SymbolCatalog
from velarbot.domain.constants import COMMENT_DASH_CLOSE, COMMENT_PARTIAL
from velarbot.domain.models import OpenPosition, Signal
from velarbot.risk.risk_manager import RiskManager
from velarbot.runtime.telemetry import Telemetry

log = logging.getLogger(__name__)


class OrderExecutor:
    def __init__(self, client: MT5Client, catalog: SymbolCatalog, risk: RiskManager,
                 telemetry: Telemetry, settings: Mt5Settings, magic: int):
        self._client = client
        self._catalog = catalog
        self._risk = risk
        self._telemetry = telemetry
        self._settings = settings
        self._magic = magic

    # ------------------------------------------------------------ helpers
    def _filling_mode(self, symbol_info) -> int:
        api = self._client.api
        if symbol_info.filling_mode & 2:
            return api.ORDER_FILLING_IOC
        if symbol_info.filling_mode & 1:
            return api.ORDER_FILLING_FOK
        return api.ORDER_FILLING_RETURN

    @staticmethod
    def _normalise_volume(volume: float, info) -> float:
        vol_min = float(info.volume_min) if info.volume_min > 0 else 0.01
        vol_max = float(info.volume_max) if info.volume_max > 0 else 100.0
        vol_step = float(info.volume_step) if info.volume_step > 0 else 0.01
        volume = round(round(volume / vol_step) * vol_step, 8)
        return max(vol_min, min(volume, vol_max))

    # ------------------------------------------------------------ entries
    def send_order(self, signal: Signal) -> Optional[Tuple[int, float]]:
        """Open a market position. Returns ``(ticket, volume)`` or ``None``."""
        if not self._client.connected:
            log.warning("Not connected to MT5")
            return None
        api = self._client.api
        broker_symbol = self._catalog.to_broker(signal.symbol)

        if not self._client.symbol_select(broker_symbol, True):
            log.warning("Failed to select %s: %s", broker_symbol, self._client.last_error())
            return None
        info = self._client.symbol_info(broker_symbol)
        if info is None:
            log.warning("Symbol info not found for %s", broker_symbol)
            return None

        volume, reason = self._risk.calculate_volume(signal.symbol, signal.entry_price, signal.stop_loss)
        if volume is None or volume <= 0:
            log.info("Skip %s: %s", signal.symbol, reason)
            return None
        volume = self._normalise_volume(volume, info)

        tick = self._client.tick(broker_symbol)
        if tick is None:
            log.warning("No tick data for %s", broker_symbol)
            return None

        is_long = signal.direction == 1
        price = tick.ask if is_long else tick.bid
        request = {
            "action": api.TRADE_ACTION_DEAL,
            "symbol": broker_symbol,
            "volume": float(volume),
            "type": api.ORDER_TYPE_BUY if is_long else api.ORDER_TYPE_SELL,
            "price": price,
            "sl": round(float(signal.stop_loss), info.digits),
            "tp": round(float(signal.take_profit), info.digits),
            "deviation": self._settings.order_deviation,
            "magic": self._magic,
            "comment": str(signal.strategy)[:31],
            "type_time": api.ORDER_TIME_GTC,
            "type_filling": self._filling_mode(info),
        }

        t0 = time.perf_counter()
        result = self._client.order_send(request)
        ms = (time.perf_counter() - t0) * 1000

        if result is None:
            self._telemetry.record_timing("order_send", ms, symbol=signal.symbol, retcode=-1)
            log.error("Order failed: no result | %s", self._client.last_error())
            return None
        if result.retcode in (10018, 10019):
            self._telemetry.record_timing("order_send", ms, symbol=signal.symbol, retcode=result.retcode)
            log.error("Order rejected %s %s – market closed backoff", result.retcode, getattr(result, "comment", ""))
            try:
                self._risk.mark_market_closed(signal.symbol)
            except Exception:
                pass
            return None
        if result.retcode != api.TRADE_RETCODE_DONE:
            self._telemetry.record_timing("order_send", ms, symbol=signal.symbol, retcode=result.retcode)
            log.error("Order failed: %s", result)
            return None

        filled = getattr(result, "price", 0.0) or price
        slip = (filled - price) * signal.direction  # positive = filled WORSE than requested
        self._telemetry.record_timing(
            "order_send", ms, symbol=signal.symbol, requested=price,
            filled=filled, slippage=round(slip, 6), retcode=result.retcode,
        )

        ticket = result.order if result.order else result.deal
        log.info("Order opened: %s %s lots | Ticket %s | %.0f ms | slip %.6f",
                 broker_symbol, volume, ticket, ms, slip)

        self._risk.register_position(OpenPosition(
            symbol=signal.symbol, strategy=signal.strategy, direction=signal.direction,
            volume=float(volume), entry_price=price, stop_loss=float(signal.stop_loss),
            take_profit=float(signal.take_profit), ticket=int(ticket),
        ))
        return int(ticket), float(volume)

    # ------------------------------------------------------------ exits
    def close_position(self, ticket: int) -> Tuple[bool, str]:
        """Close a whole position at market. Returns ``(success, message)``."""
        if not self._client.connected:
            return False, "Not connected to MT5"
        api = self._client.api

        positions = self._client.positions(ticket=ticket)
        if not positions:
            return False, f"Position {ticket} not found"
        pos = positions[0]
        tick = self._client.tick(pos.symbol)
        if tick is None:
            return False, f"No tick for {pos.symbol}"

        is_long = pos.type == 0
        request = {
            "action": api.TRADE_ACTION_DEAL,
            "position": ticket,
            "symbol": pos.symbol,
            "volume": pos.volume,
            "type": api.ORDER_TYPE_SELL if is_long else api.ORDER_TYPE_BUY,
            "price": tick.bid if is_long else tick.ask,
            "deviation": self._settings.order_deviation,
            "magic": self._magic,
            "comment": COMMENT_DASH_CLOSE,
            "type_time": api.ORDER_TIME_GTC,
            "type_filling": api.ORDER_FILLING_IOC,
        }
        result = self._client.order_send(request)
        if result is None:
            return False, f"order_send None: {self._client.last_error()}"
        if result.retcode != api.TRADE_RETCODE_DONE:
            return False, f"retcode {result.retcode}: {getattr(result, 'comment', '')}"
        self._risk.remove_position(ticket)
        return True, f"Closed ticket {ticket}"

    def modify_sltp(self, ticket: int, broker_symbol: str, sl: float, tp: float):
        """Move the stop-loss (take-profit unchanged). Returns the raw MT5 result."""
        api = self._client.api
        return self._client.order_send({
            "action": api.TRADE_ACTION_SLTP, "position": ticket,
            "symbol": broker_symbol, "sl": sl, "tp": tp,
        })

    def close_partial(self, ticket: int, broker_symbol: str, is_long: bool, volume: float, price: float):
        """Close ``volume`` lots of an open position at ``price``. Returns the raw MT5 result."""
        api = self._client.api
        return self._client.order_send({
            "action": api.TRADE_ACTION_DEAL,
            "position": ticket,
            "symbol": broker_symbol,
            "volume": volume,
            "type": api.ORDER_TYPE_SELL if is_long else api.ORDER_TYPE_BUY,
            "price": price,
            "deviation": self._settings.partial_close_deviation,
            "magic": self._magic,
            "comment": COMMENT_PARTIAL,
            "type_time": api.ORDER_TIME_GTC,
            "type_filling": api.ORDER_FILLING_IOC,
        })
