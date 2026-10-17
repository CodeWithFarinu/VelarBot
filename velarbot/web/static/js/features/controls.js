// Start / Stop / Restart / Pause-Resume / Logout buttons (state machine) + status pill.
import { $ } from "../core/dom.js";
import { post } from "../core/api.js";
import { toast, confirmModal } from "../core/ui.js";
import { store } from "../core/store.js";

export const BTN_BASE = "px-3 py-1.5 rounded-md text-xs font-semibold transition-all border flex items-center space-x-1.5 ";
const PP_NORMAL = "bg-slate-800 text-slate-300 hover:bg-slate-700 border-bordercol";
const PP_PAUSED = "bg-amber-600/20 text-amber-400 hover:bg-amber-600 hover:text-white border-amber-500/30";
const BUSY_LABEL = { start: "Starting...", stop: "Stopping...", restart: "Restarting...", pause: "Pausing...", resume: "Resuming..." };

let pending = null;
export const isBusy = () => pending !== null;

/** Run an async job while all buttons are locked. */
export async function withPending(name, job) {
    if (pending) return;
    pending = name;
    paintButtons();
    try { return await job(); } finally { pending = null; paintButtons(); }
}

function paint(btn, ic, lb, disabled, icon, label, spinning) {
    const b = $(btn);
    b.disabled = disabled;
    b.style.opacity = spinning ? "0.85" : disabled ? "0.4" : "1";
    b.style.pointerEvents = disabled ? "none" : "auto";
    $(ic).className = spinning ? "fa-solid fa-spinner animate-spin" : "fa-solid " + icon;
    $(lb).textContent = label;
}

export function paintButtons() {
    const s = store.state;
    const known = !!s, running = known && s.running, paused = known && s.paused;
    const busy = pending !== null || !known;
    const is = n => pending === n;

    paint("#btn-start", "#ic-start", "#lb-start", busy || running, "fa-play", is("start") ? BUSY_LABEL.start : "Start", is("start"));
    paint("#btn-stop", "#ic-stop", "#lb-stop", busy || !running, "fa-stop", is("stop") ? BUSY_LABEL.stop : "Stop", is("stop"));
    paint("#btn-restart", "#ic-restart", "#lb-restart", busy || !running, "fa-rotate-right",
        is("restart") ? BUSY_LABEL.restart : "Restart", is("restart"));

    const ppPending = is("pause") || is("resume");
    paint("#pp", "#pp-icon", "#pp-text", busy || !(running || paused), paused ? "fa-play" : "fa-pause",
        ppPending ? BUSY_LABEL[pending] : (paused ? "Resume" : "Pause"), ppPending);
    $("#pp").className = BTN_BASE + (paused ? PP_PAUSED : PP_NORMAL);

    const lo = $("#lo"), cl = $("#btn-clear");
    lo.disabled = pending !== null;
    lo.style.opacity = pending !== null ? "0.4" : "1";
    if (cl) { cl.disabled = lo.disabled; cl.style.opacity = lo.style.opacity; }
}

async function act(action, lite) {
    if (action === "stop" || action === "restart") {
        const ok = await confirmModal(action === "stop" ? "Stop Bot" : "Restart Bot", `Are you sure you want to ${action} the forex bot?`);
        if (!ok) return;
    }
    await withPending(action, async () => {
        const j = await post(action);
        toast(j.msg || j.error || "Done", !j.error);
        await store.refresh(lite);
    });
}

async function logout() {
    if (!(await confirmModal("Logout", "Are you sure you want to log out of the control panel?"))) return;
    try { await fetch("/logout", { method: "POST", headers: { "X-Requested-With": "dash" } }); } catch (_) { /* reload anyway */ }
    location.reload();
}

export function initControls({ lite = false } = {}) {
    for (const b of ["start", "stop", "restart"]) $("#btn-" + b).addEventListener("click", () => act(b, lite));
    $("#pp").addEventListener("click", () => {
        const s = store.state;
        if (!s) return toast("Still connecting - try again in a moment", false);
        act(s.paused ? "resume" : "pause", lite);
    });
    $("#lo").addEventListener("click", logout);
    paintButtons();
}

// ---- header status pill -------------------------------------------------
const PILL = {
    down: ["bg-rose-500", "bg-rose-950/30 border-rose-500/30"],
    paused: ["bg-amber-500 animate-pulse", "bg-amber-950/30 border-amber-500/30"],
    ok: ["bg-emerald-500 animate-pulse", "bg-emerald-950/30 border-emerald-500/30"],
};

function setPill(kind, text) {
    const [dot, box] = PILL[kind];
    $("#pill").textContent = text;
    $("#pill-dot").className = "w-2.5 h-2.5 rounded-full " + dot;
    $("#pill-container").className = "flex items-center space-x-2 px-3 py-1.5 rounded-lg border shadow-sm " + box;
}

export function renderPill(s) {
    const stale = s.running && s.hb_age > 90;
    const text = (s.running ? (s.paused ? "PAUSED" : "RUNNING") : "STOPPED") +
        (s.hb_age != null ? " \u00b7 heartbeat " + s.hb_age + "s ago" : "");
    setPill(!s.running || stale ? "down" : s.paused ? "paused" : "ok", text);
    $("#lo").style.display = s.auth ? "" : "none";
    paintButtons();
}

export function renderConnectionLost(hadState) {
    if (!hadState) paintButtons();
    $("#pill").textContent = "cannot reach control.py (connection lost)";
    $("#pill-dot").className = "w-2.5 h-2.5 rounded-full bg-rose-500 animate-ping";
    $("#pill-container").className = "flex items-center space-x-2 bg-rose-950/50 px-3 py-1.5 rounded-lg border border-rose-500/40 shadow-sm";
}
