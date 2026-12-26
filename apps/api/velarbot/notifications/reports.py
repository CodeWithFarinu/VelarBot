"""Plain-text performance reports built from MT5 history (replaces the old CSV attachments)."""

from __future__ import annotations

from datetime import date, datetime

from velarbot.analytics.service import AnalyticsService


class ReportBuilder:
    def __init__(self, analytics: AnalyticsService):
        self._analytics = analytics

    def snapshot(self) -> str:
        positions = self._analytics.open_positions()
        flt = self._analytics.parse_filter({})
        s = self._analytics.report(flt)["summary"]
        lines = [
            "<b>PERFORMANCE SNAPSHOT</b>",
            f"Time: {datetime.now():%Y-%m-%d %H:%M}",
            "",
            f"Open positions: <b>{len(positions)}</b>",
        ]
        if positions:
            lines.append(f"Floating P/L: ${sum(p['profit'] for p in positions):.2f}")
        lines += [f"Closed trades: {s['trades']}"]
        if s["trades"]:
            lines += [
                f"Win rate: {s['win_rate']:.1f}%",
                f"Net profit: <b>${s['net_profit']:.2f}</b>",
            ]
        return "\n".join(lines)

    def daily_summary(self) -> str:
        today = self._analytics.report(
            self._analytics.parse_filter({"preset": "today"})
        )["summary"]
        overall = self._analytics.report(self._analytics.parse_filter({}))["summary"]
        pf = "inf" if overall["profit_factor_infinite"] else overall["profit_factor"]
        return "\n".join(
            [
                "<b>DAILY SUMMARY</b>",
                f"Date: {date.today()}  Time: {datetime.now():%H:%M}",
                "",
                f"Today: {today['trades']} trades | {today['wins']} wins | net ${today['net_profit']:.2f}",
                f"Last 90d: {overall['trades']} trades | win rate {overall['win_rate']:.1f}% | "
                f"net ${overall['net_profit']:.2f} | PF {pf} | max DD {overall['max_drawdown_pct']:.1f}%",
            ]
        )
