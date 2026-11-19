"""Analytics endpoints (dashboard). All filtering is done server-side on MT5 history.

Query parameters (all optional, comma-separated lists allowed):
  preset   today | yesterday | 7d | 30d | 90d | mtd | ytd | 1y | all       (default 90d)
  from, to YYYY-MM-DD (or YYYY-MM-DD HH:MM) - overrides preset
  symbol, strategy, direction (LONG|SHORT), outcome (win|loss|breakeven),
  source (bot|manual), exit_reason (SL|TP|Manual|Bot|Dashboard|Stop-out)
Trades also accept: sort, order (asc|desc), page, page_size.
"""

from flask import Blueprint, jsonify, request

from velarbot.web.routes._common import analytics_error, services

bp = Blueprint("analytics_api", __name__, url_prefix="/api/analytics")


@bp.get("/report")
def report():
    try:
        a = services().analytics
        return jsonify(a.report(a.parse_filter(request.args)))
    except Exception as exc:
        return analytics_error(exc)


@bp.get("/trades")
def trades():
    try:
        a = services().analytics
        return jsonify(a.trades_page(
            a.parse_filter(request.args), sort=request.args.get("sort", "close_time"),
            order=request.args.get("order", "desc"), page=int(request.args.get("page", 1)),
            page_size=int(request.args.get("page_size", 50))))
    except Exception as exc:
        return analytics_error(exc)
