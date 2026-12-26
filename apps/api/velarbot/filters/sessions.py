"""Forex trading sessions, timezone awareness, and session-pair liquidity matching."""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from datetime import time as dt_time
from typing import Any, Dict, Tuple


def _nth_sunday(year: int, month: int, n: int) -> date:
    d = date(year, month, 1)
    d += timedelta(days=(6 - d.weekday()) % 7)
    return d + timedelta(weeks=n - 1)


class SessionManager:
    """Institutional Forex Session Management.

    Forex trading volume and spread vary heavily by session:
    - Tokyo/Asian: 00:00 - 09:00 UTC (Key for JPY, AUD, NZD)
    - London: 07:00 - 16:00 UTC (Key for EUR, GBP, CHF)
    - New York: 12:00 - 21:00 UTC (Key for USD, CAD, Metals)
    - London/NY Overlap: 12:00 - 16:00 UTC (Peak daily liquidity & tightest spreads)
    - Rollover Blackout: 21:30 - 23:15 UTC (Spreads widen drastically; scalping prohibited)
    """

    # UTC hours
    SESSION_SYDNEY = (21, 6)  # 21:00 - 06:00 UTC (crosses midnight)
    SESSION_TOKYO = (0, 9)
    SESSION_LONDON = (7, 16)
    SESSION_NEW_YORK = (12, 21)
    SESSION_OVERLAP = (12, 16)

    # Rollover window in UTC minutes (21:30 = 21*60+30 = 1290, 23:15 = 23*60+15 = 1395)
    ROLLOVER_START_MIN = 21 * 60 + 30
    ROLLOVER_END_MIN = 23 * 60 + 15

    @classmethod
    def current_utc(cls, dt: datetime | None = None) -> datetime:
        if dt is None:
            return datetime.now(timezone.utc)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)

    @classmethod
    def eastern_offset_hours(cls, dt: datetime | None = None) -> int:
        """US Eastern offset from UTC: -4 during EDT (2nd Sun Mar .. 1st Sun Nov), -5 during EST."""
        now = cls.current_utc(dt).replace(tzinfo=None)
        y = now.year
        dst_start = datetime.combine(_nth_sunday(y, 3, 2), dt_time(7, 0))
        dst_end = datetime.combine(_nth_sunday(y, 11, 1), dt_time(6, 0))
        return -4 if dst_start <= now < dst_end else -5

    @classmethod
    def nyse_open_utc_minutes(cls, dt: datetime | None = None) -> int:
        """Return NYSE 09:30 AM ET cash open in UTC minutes-of-day (810 = 13:30 UTC EDT; 870 = 14:30 UTC EST)."""
        off = cls.eastern_offset_hours(dt)
        return (9 - off) * 60 + 30

    @classmethod
    def is_nyse_open_whipsaw(
        cls, dt: datetime | None = None, pre_min: int = 10, post_min: int = 15
    ) -> bool:
        """True during the 09:20-09:45 AM ET US equity cash open stop-hunt window (DST-aware)."""
        now = cls.current_utc(dt)
        if now.weekday() >= 5:
            return False
        cur_min = now.hour * 60 + now.minute
        open_min = cls.nyse_open_utc_minutes(now)
        return (open_min - pre_min) <= cur_min <= (open_min + post_min)

    @classmethod
    def is_forex_market_open(cls, dt: datetime | None = None) -> bool:
        """Global Forex market operates Sunday 22:00 UTC through Friday 22:00 UTC."""
        now = cls.current_utc(dt)
        weekday = now.weekday()  # Monday is 0, Sunday is 6
        hour = now.hour

        # Friday after 22:00 UTC
        if weekday == 4 and hour >= 22:
            return False
        # Saturday all day
        if weekday == 5:
            return False
        # Sunday before 22:00 UTC
        if weekday == 6 and hour < 22:
            return False
        return True

    @classmethod
    def is_market_open(
        cls, symbol: str, dt: datetime | None = None
    ) -> Tuple[bool, str]:
        """Validates if the underlying physical market is currently open for trading.

        - Crypto (BTC, ETH) trades 24/7/365.
        - Forex/Metals/Indices close over the weekend (Fri 22:00 UTC - Sun 22:00 UTC).
        - Metals & Indices observe a brief daily rollover/maintenance break.
        """
        now = cls.current_utc(dt)
        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()

        # Crypto is 24/7
        if any(c in clean for c in ("BTC", "ETH", "SOL", "XRP")):
            return True, "Crypto 24/7 Active"

        # Weekend closure
        if not cls.is_forex_market_open(now):
            return False, "Weekend Closed (Opens Sun 22:00 UTC)"

        # Metals daily maintenance break (21:45 - 22:15 UTC)
        minute_of_day = now.hour * 60 + now.minute
        if any(x in clean for x in ("XAU", "GOLD", "USOIL", "US30", "SPX")):
            if 21 * 60 + 45 <= minute_of_day <= 22 * 60 + 15:
                return False, "Daily Rollover Break (Reopens in ~30m)"

        return True, "Market Open & Trading"

    @classmethod
    def get_sessions_status(cls, dt: datetime | None = None) -> Dict[str, Any]:
        now = cls.current_utc(dt)
        hour = now.hour
        minute = now.minute
        minute_of_day = hour * 60 + minute

        forex_open = cls.is_forex_market_open(now)

        # Session intervals
        sydney = hour >= cls.SESSION_SYDNEY[0] or hour < cls.SESSION_SYDNEY[1]
        tokyo = cls.SESSION_TOKYO[0] <= hour < cls.SESSION_TOKYO[1]
        london = cls.SESSION_LONDON[0] <= hour < cls.SESSION_LONDON[1]
        new_york = cls.SESSION_NEW_YORK[0] <= hour < cls.SESSION_NEW_YORK[1]
        overlap = cls.SESSION_OVERLAP[0] <= hour < cls.SESSION_OVERLAP[1]
        rollover = cls.ROLLOVER_START_MIN <= minute_of_day <= cls.ROLLOVER_END_MIN

        # Active session names
        active_names = []
        if not forex_open:
            active_names.append("Weekend Standby")
        else:
            if overlap:
                active_names.append("London/NY Overlap")
            elif london:
                active_names.append("London")
            elif new_york:
                active_names.append("New York")
            if tokyo:
                active_names.append("Tokyo")
            if sydney and not tokyo and not london and not new_york:
                active_names.append("Sydney / Asian")
            if rollover:
                active_names.append("Rollover Blackout")

        return {
            "utc_time": now.strftime("%Y-%m-%d %H:%M:%S UTC"),
            "hour": hour,
            "minute": minute,
            "is_forex_open": forex_open,
            "forex_status_text": "Global FX Open"
            if forex_open
            else "Weekend Closed (Opens Sun 22:00 UTC)",
            "sydney": sydney if forex_open else False,
            "tokyo": tokyo if forex_open else False,
            "london": london if forex_open else False,
            "new_york": new_york if forex_open else False,
            "overlap": overlap if forex_open else False,
            "rollover": rollover,
            "active_sessions": active_names or ["Off-Hours"],
            "is_prime_scalping": forex_open
            and (overlap or (london and hour >= 8) or (new_york and hour <= 18)),
        }

    @classmethod
    def is_pair_session_optimal(
        cls, symbol: str, dt: datetime | None = None
    ) -> Tuple[bool, str]:
        """Validates if a currency pair or asset has sufficient liquidity right now."""
        status = cls.get_sessions_status(dt)
        clean = symbol.split(".")[0].rstrip("m").rstrip("_").upper()

        if status["rollover"]:
            return False, "Daily rollover window (spread blowout risk)"

        # Crypto trades 24/7
        if "BTC" in clean or "ETH" in clean:
            return True, "Crypto 24/7 liquidity"

        # JPY pairs: Tokyo, London, or NY
        if "JPY" in clean:
            if status["tokyo"] or status["london"] or status["new_york"]:
                return True, "Optimal JPY trading session"
            return False, "Off-session for JPY (low volatility)"

        # EUR, GBP pairs: London or NY preferred
        if any(cur in clean for cur in ("EUR", "GBP", "CHF")):
            if status["london"] or status["new_york"]:
                return True, "London / New York core European liquidity"
            return False, "Asian session for EUR/GBP (consolidation / chop risk)"

        # Metals & US Indices: London & NY
        if any(asset in clean for asset in ("XAU", "US30", "USOIL", "SPX")):
            if status["london"] or status["new_york"]:
                return True, "Active US/London metals & equity session"
            return False, "Low liquidity session for metals/indices"

        return True, "Standard session"
