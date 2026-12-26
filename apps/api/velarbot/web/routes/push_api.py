"""Web-push subscription endpoints."""

from flask import Blueprint, jsonify, request

from velarbot.web.routes._common import services

bp = Blueprint("push_api", __name__, url_prefix="/api/push")


@bp.get("/key")
def key():
    push = services().push
    try:
        return jsonify(enabled=True, key=push.public_key(), subscribers=push.count())
    except ImportError:
        return jsonify(enabled=False, error="Server needs: pip install pywebpush")
    except Exception as exc:
        return jsonify(enabled=False, error=f"Push setup failed: {exc}")


@bp.post("/subscribe")
def subscribe():
    push = services().push
    sub = request.get_json(silent=True) or {}
    if not sub.get("endpoint") or not (sub.get("keys") or {}).get("p256dh"):
        return jsonify(error="Invalid subscription"), 400
    push.add_subscription(sub)
    return jsonify(ok=True, subscribers=push.count())


@bp.post("/unsubscribe")
def unsubscribe():
    push = services().push
    data = request.get_json(silent=True) or {}
    if data.get("endpoint"):
        push.remove_subscription(data["endpoint"])
    return jsonify(ok=True, subscribers=push.count())


@bp.post("/test")
def test():
    c = services()
    if c.push.count() == 0:
        return jsonify(error="No subscribed devices - click 'Enable alerts' first"), 400
    sent = c.push.send(
        f"{c.settings.app_name} test",
        f"Push notifications are working. v{c.settings.app_version}",
        tag="test",
    )
    return jsonify(ok=True, sent=sent)
