// fetch wrappers: CSRF header on POSTs, auto-reload when the session expired.
const POST_HEADERS = { "X-Requested-With": "dash" };

async function parse(res) {
    if (res.status === 401) { location.reload(); return {}; }
    let body = {};
    try { body = await res.json(); } catch (_) { /* empty body */ }
    return { status: res.status, ok: res.ok, body };
}

export function query(params = {}) {
    const q = new URLSearchParams();
    for (const [k, v] of Object.entries(params)) {
        if (Array.isArray(v) ? v.length : (v !== "" && v !== null && v !== undefined)) q.set(k, Array.isArray(v) ? v.join(",") : v);
    }
    const s = q.toString();
    return s ? "?" + s : "";
}

/** GET /api/<path>. Throws Error with the server's message on failure. */
export async function get(path, params) {
    const r = await parse(await fetch("/api/" + path + query(params)));
    if (!r.ok) throw new Error((r.body && r.body.error) || "HTTP " + r.status);
    return r.body;
}

/** POST helpers never throw: they return {error} on failure (UI shows it as a toast). */
export async function post(path, body) {
    try {
        const headers = body === undefined ? POST_HEADERS : { ...POST_HEADERS, "Content-Type": "application/json" };
        const r = await parse(await fetch("/api/" + path, {
            method: "POST", headers, body: body === undefined ? undefined : JSON.stringify(body),
        }));
        return r.body || {};
    } catch (_) {
        return { error: "Cannot reach the server" };
    }
}
