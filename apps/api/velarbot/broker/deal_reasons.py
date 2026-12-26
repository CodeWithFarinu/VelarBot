"""Human-readable close reasons for MT5 deals (shared by TradeMonitor and analytics)."""

from __future__ import annotations

from types import ModuleType
from typing import Dict

from velarbot.domain.constants import COMMENT_DASH_CLOSE

# Plain MT5 numeric values, used when a constant is missing from an older terminal build.
_DEFAULTS = {
    "DEAL_REASON_CLIENT": 0,
    "DEAL_REASON_MOBILE": 1,
    "DEAL_REASON_WEB": 2,
    "DEAL_REASON_EXPERT": 3,
    "DEAL_REASON_SL": 4,
    "DEAL_REASON_TP": 5,
    "DEAL_REASON_SO": 6,
}


class DealReasons:
    """Built from the live MT5 module so constants always match the installed terminal."""

    def __init__(self, mt5: ModuleType):
        g = lambda name: getattr(mt5, name, _DEFAULTS[name])  # noqa: E731
        self.expert = g("DEAL_REASON_EXPERT")
        self._labels: Dict[int, str] = {
            g("DEAL_REASON_SL"): "Stop loss hit",
            g("DEAL_REASON_TP"): "Take profit hit",
            g("DEAL_REASON_SO"): "Stop out (margin call)",
            g("DEAL_REASON_CLIENT"): "Closed manually (terminal)",
            g("DEAL_REASON_MOBILE"): "Closed manually (mobile)",
            g("DEAL_REASON_WEB"): "Closed manually (web)",
        }
        self._short: Dict[int, str] = {
            g("DEAL_REASON_SL"): "SL",
            g("DEAL_REASON_TP"): "TP",
            g("DEAL_REASON_SO"): "Stop-out",
            g("DEAL_REASON_CLIENT"): "Manual",
            g("DEAL_REASON_MOBILE"): "Manual",
            g("DEAL_REASON_WEB"): "Manual",
        }
        self.out_entries = {
            getattr(mt5, "DEAL_ENTRY_OUT", 1),
            getattr(mt5, "DEAL_ENTRY_INOUT", 2),
            getattr(mt5, "DEAL_ENTRY_OUT_BY", 3),
        }

    def describe(self, reason: int, comment: str = "") -> str:
        """Long text for notifications."""
        if reason == self.expert:
            return (
                "Closed from dashboard"
                if COMMENT_DASH_CLOSE in (comment or "")
                else "Closed by bot"
            )
        return self._labels.get(reason, "Closed")

    def short(self, reason: int, comment: str = "") -> str:
        """Compact category used for analytics grouping: SL / TP / Manual / Bot / Dashboard / Stop-out."""
        if reason == self.expert:
            return "Dashboard" if COMMENT_DASH_CLOSE in (comment or "") else "Bot"
        return self._short.get(reason, "Other")
