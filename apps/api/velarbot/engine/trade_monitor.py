"""Detects closed positions (SL, TP, manual, dashboard, bot, stop-out) and yields CloseEvents.

Positions are remembered in known_positions.json so closes that happen while the bot is stopped
are still reported on the next start.
"""

from __future__ import annotations

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Tuple

from velarbot.broker.deal_reasons import DealReasons
from velarbot.broker.mt5_client import MT5Client
from velarbot.config.symbols import SymbolCatalog
from velarbot.domain.models import CloseEvent


class TradeMonitor:
    def __init__(self, client: MT5Client, catalog: SymbolCatalog, state_file: Path):
        self._client = client
        self._catalog = catalog
        self._file = state_file
        self._reasons = DealReasons(client.api)
        self.seeded = state_file.exists()
        self.known: Dict[str, dict] = self._load()

    def _load(self) -> Dict[str, dict]:
        try:
            data = json.loads(self._file.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _save(self) -> None:
        tmp = self._file.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(self.known), encoding="utf-8")
            os.replace(tmp, self._file)
        except OSError:
            pass

    def _fetch_deals(self, ticket: int) -> Tuple[list, list]:
        """History can lag a moment behind the close, so retry briefly."""
        for _ in range(4):
            deals = self._client.history_deals(position=ticket)
            if deals:
                outs = [d for d in deals if d.entry in self._reasons.out_entries]
                if outs:
                    return list(deals), outs
            time.sleep(0.5)
        return [], []

    def _load_ticket_meta(self, ticket: int) -> dict:
        try:
            meta_file = self._file.parent / "ticket_meta.json"
            if meta_file.exists():
                data = json.loads(meta_file.read_text(encoding="utf-8"))
                return data.get(str(ticket), {})
        except Exception:
            pass
        return {}

    def _describe_close(self, ticket: int, info: dict) -> CloseEvent:
        deals, outs = self._fetch_deals(ticket)
        meta = self._load_ticket_meta(ticket)
        base = dict(
            ticket=ticket,
            symbol=info.get("symbol", "?"),
            direction=info.get("direction", "?"),
            volume=info.get("volume", 0.0),
            entry=info.get("entry"),
            strategy=info.get("strategy", "") or meta.get("strategy", ""),
            exec_latency_ms=meta.get("exec_latency_ms"),
            exec_latency_us=meta.get("exec_latency_us"),
            spread=meta.get("spread"),
        )
        if not outs:
            return CloseEvent(
                **base,
                exit_price=None,
                profit=None,
                reason="Closed (details unavailable)",
            )
        outs.sort(key=lambda d: getattr(d, "time_msc", d.time))
        last = outs[-1]
        return CloseEvent(
            **base,
            exit_price=last.price,
            profit=round(
                sum(
                    d.profit + d.swap + d.commission + getattr(d, "fee", 0)
                    for d in deals
                ),
                2,
            ),
            reason=self._reasons.describe(last.reason, last.comment),
        )

    def check(self) -> List[CloseEvent]:
        """Close events since the last check."""
        if not self._client.broker_connected():
            return []
        positions = self._client.positions()
        if positions is None:
            return []

        current = {
            str(p.ticket): {
                "symbol": self._catalog.to_internal(p.symbol),
                "direction": "LONG" if p.type == 0 else "SHORT",
                "volume": p.volume,
                "entry": p.price_open,
                "strategy": getattr(p, "comment", "") or "",
                "opened": datetime.fromtimestamp(p.time).strftime("%Y-%m-%d %H:%M:%S"),
            }
            for p in positions
        }
        events: List[CloseEvent] = []
        if self.seeded:
            events = [
                self._describe_close(int(t), info)
                for t, info in self.known.items()
                if t not in current
            ]
        self.seeded = True
        self.known = current
        self._save()
        return events
