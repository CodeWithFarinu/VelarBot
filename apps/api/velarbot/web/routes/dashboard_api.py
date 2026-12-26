"""JSON API used by the dashboard (session-authenticated)."""

from __future__ import annotations

import time

from flask import Blueprint, jsonify, request

from velarbot.runtime.supervisor import ACTIONS
from velarbot.web.routes._common import safe, services, supervisor

bp = Blueprint("dashboard_api", __name__, url_prefix="/api")

_NEUTRAL_REGIME = {"risk_on": 0.5, "volatility": 0.5, "score": 0.0}


@bp.get("/state")
def state():
    """Everything the overview page needs in one call. ``?lite=1`` skips the heavy parts."""
    c, sup = services(), supervisor()
    st = c.state.read()
    hb = st.get("heartbeat", 0)
    running = sup.running()
    lite = request.args.get("lite") == "1"

    reversals = st.get("reversal_alerts", {})
    positions = safe(c.analytics.open_positions, [])
    for p in positions:
        t_key = str(p.get("ticket", ""))
        if t_key in reversals:
            p["reversal"] = reversals[t_key]

    payload = dict(
        app=c.settings.app_name,
        version=c.settings.app_version,
        auth=bool(c.settings.web.password),
        running=running,
        paused=c.pause.is_paused(),
        uptime=int(time.time() - sup.started_at) if running and sup.started_at else 0,
        restarts=sup.restarts,
        hb_age=round(time.time() - hb) if hb else None,
        stages=st.get("stages", {}),
        cycle=st.get("cycle"),
        positions=positions,
        account=safe(
            c.analytics.account,
            {"balance": 0.0, "equity": 0.0, "margin": 0.0, "free_margin": 0.0},
        ),
    )
    overview = safe(
        c.analytics.recent_overview,
        {"pnl": {"trades": 0, "win_rate": 0, "net": 0, "today": 0}, "history": []},
    )
    payload.update(pnl=overview["pnl"])
    if not lite:
        payload.update(
            history=overview["history"],
            speed=c.timings.summary(),
            strategies=c.strategy_config.load(),
            available_strategies=c.strategies.names(),
            regime=safe(c.fundamentals.regime, _NEUTRAL_REGIME),
        )
    return jsonify(payload)


@bp.get("/logs")
def logs():
    n = min(int(request.args.get("n", 200)), 1000)
    return jsonify(services().bot_log.tail(n, request.args.get("q", "")))


@bp.post("/clear-logs")
def clear_logs():
    services().bot_log.clear()
    return jsonify(ok=True)


@bp.post("/close/<int:ticket>")
def close_ticket(ticket: int):
    c = services()
    ok, msg = c.executor.close_position(ticket)
    c.analytics.invalidate()
    return (jsonify(ok=True, msg=msg), 200) if ok else (jsonify(error=msg), 400)


@bp.get("/strategies")
def get_strategies():
    c = services()
    return jsonify(
        {
            "available": c.strategies.names(),
            "config": c.strategy_config.load(),
            "regime": safe(c.fundamentals.regime, _NEUTRAL_REGIME),
            "strength": safe(c.fundamentals.currency_strength, {}),
        }
    )


@bp.post("/strategies")
def set_strategies():
    cfg = services().strategy_config.update(request.get_json(silent=True) or {})
    return jsonify(ok=True, config=cfg)


@bp.post("/<action>")
def act(action: str):
    msg = supervisor().do(action) if action in ACTIONS else None
    if msg is None:
        return jsonify(error="unknown action"), 404
    return jsonify(ok=True, msg=msg)


@bp.get("/patterns")
def patterns_state():
    return jsonify(services().state.read().get("patterns", {}))
