"""/api/v1 - API-key authenticated surface for external consumers.

Header: ``X-API-Key: <your-key>`` (keys are set with API_KEYS in .env).
"""

from __future__ import annotations

from functools import wraps

from flask import Blueprint, jsonify, request

from velarbot.web.routes._common import analytics_error, safe, services, supervisor

bp = Blueprint("api_v1", __name__, url_prefix="/api/v1")


def require_api_key(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        keys = services().settings.api_keys
        if not keys:
            return jsonify(error="API keys not configured on server"), 503
        if request.headers.get("X-API-Key", "").strip() not in keys:
            return jsonify(error="Invalid or missing X-API-Key"), 401
        return fn(*args, **kwargs)

    return wrapper


@bp.get("/health")
def health():
    s = services().settings
    return jsonify(status="ok", app=s.app_name, version=s.app_version)


@bp.get("/signals")
@require_api_key
def signals():
    """Latest pipeline state (what the scanner last produced)."""
    c = services()
    st = c.state.read()
    return jsonify(
        cycle=st.get("cycle"),
        stages=st.get("stages", {}),
        positions=safe(c.analytics.open_positions, []),
        regime=safe(c.fundamentals.regime, {}),
        strategies=c.strategy_config.load(),
    )


@bp.get("/positions")
@require_api_key
def positions():
    return jsonify(positions=safe(services().analytics.open_positions, []))


@bp.get("/performance")
@require_api_key
def performance():
    c = services()
    overview = safe(c.analytics.recent_overview, {"pnl": {}, "history": []})
    return jsonify(
        pnl=overview["pnl"],
        account=safe(c.analytics.account, {}),
        drawdown=safe(c.equity.drawdown, {}),
        history=overview["history"][:50],
    )


@bp.get("/metrics")
@require_api_key
def metrics():
    """Full filterable metrics - same query parameters as /api/analytics/report."""
    try:
        a = services().analytics
        return jsonify(a.report(a.parse_filter(request.args)))
    except Exception as exc:
        return analytics_error(exc)


@bp.get("/trades")
@require_api_key
def trades():
    try:
        a = services().analytics
        return jsonify(
            a.trades_page(
                a.parse_filter(request.args),
                sort=request.args.get("sort", "close_time"),
                order=request.args.get("order", "desc"),
                page=int(request.args.get("page", 1)),
                page_size=int(request.args.get("page_size", 50)),
            )
        )
    except Exception as exc:
        return analytics_error(exc)


@bp.post("/close/<int:ticket>")
@require_api_key
def close(ticket: int):
    c = services()
    ok, msg = c.executor.close_position(ticket)
    c.analytics.invalidate()
    return (jsonify(ok=True, message=msg), 200) if ok else (jsonify(error=msg), 400)


@bp.post("/pause")
@require_api_key
def pause():
    services().pause.pause()
    return jsonify(ok=True, message="Paused - no new entries")


@bp.post("/resume")
@require_api_key
def resume():
    services().pause.resume()
    return jsonify(ok=True, message="Resumed - new entries allowed")


@bp.get("/status")
@require_api_key
def bot_status():
    c, sup = services(), supervisor()
    st = c.state.read()
    return jsonify(
        running=sup.running(),
        paused=c.pause.is_paused(),
        cycle=st.get("cycle"),
        stages=st.get("stages", {}),
        account=safe(c.analytics.account, {}),
        drawdown=safe(c.equity.drawdown, {}),
        regime=safe(c.fundamentals.regime, {}),
        strength=safe(c.fundamentals.currency_strength, {}),
    )
