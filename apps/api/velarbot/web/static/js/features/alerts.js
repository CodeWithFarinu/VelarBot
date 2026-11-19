// PWA: service worker registration, install prompt, web-push subscription.
import { $ } from "../core/dom.js";
import { get, post } from "../core/api.js";
import { toast } from "../core/ui.js";
import { BTN_BASE } from "./controls.js";

const APP = () => window.VELAR.appName;
const urlB64ToUint8 = s => {
    const pad = "=".repeat((4 - s.length % 4) % 4);
    const raw = atob((s + pad).replace(/-/g, "+").replace(/_/g, "/"));
    return Uint8Array.from([...raw].map(c => c.charCodeAt(0)));
};
const pushSupported = () => window.isSecureContext && "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;

async function swReg() {
    if (!("serviceWorker" in navigator)) return null;
    try { return await navigator.serviceWorker.ready; } catch (_) { return null; }
}

async function updateAlertUI() {
    const b = $("#btn-alerts"), t = $("#alerts-text"), ic = $("#alerts-icon");
    let cls = BTN_BASE + "bg-slate-800 text-slate-300 hover:bg-slate-700 border-bordercol";
    b.disabled = false;
    b.style.opacity = "1";

    if (!pushSupported()) {
        t.textContent = "Alerts n/a";
        b.disabled = true;
        b.style.opacity = "0.4";
        b.title = "Push needs HTTPS (or localhost) and a browser with push support";
        b.className = cls;
        return;
    }
    if (Notification.permission === "denied") {
        t.textContent = "Blocked";
        ic.className = "fa-solid fa-bell-slash";
        b.title = "Notifications are blocked for this site - allow them in the browser's site settings";
        b.className = BTN_BASE + "bg-rose-600/20 text-rose-400 border-rose-500/30";
        return;
    }
    let sub = null;
    try { const reg = await swReg(); sub = reg ? await reg.pushManager.getSubscription() : null; } catch (_) {}
    if (sub) {
        t.textContent = "Alerts on";
        ic.className = "fa-solid fa-bell";
        cls = BTN_BASE + "bg-emerald-600/20 text-emerald-400 hover:bg-emerald-600 hover:text-white border-emerald-500/30";
    } else {
        t.textContent = "Enable alerts";
        ic.className = "fa-regular fa-bell";
    }
    b.className = cls;
}

async function toggleAlerts() {
    if (!pushSupported()) return toast("Push is not supported here (use HTTPS or localhost in Chrome)", false);
    const reg = await swReg();
    if (!reg) return toast("Service worker not ready yet - try again", false);

    const existing = await reg.pushManager.getSubscription();
    if (existing) {
        await post("push/unsubscribe", { endpoint: existing.endpoint });
        await existing.unsubscribe();
        toast("Alerts disabled");
        return updateAlertUI();
    }
    if ((await Notification.requestPermission()) !== "granted") {
        toast("Notification permission was not granted", false);
        return updateAlertUI();
    }
    let k;
    try { k = await get("push/key"); } catch (_) { return toast("Cannot reach the server", false); }
    if (!k.enabled) return toast(k.error || "Push is not configured on the server", false);

    try {
        const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: urlB64ToUint8(k.key) });
        const j = await post("push/subscribe", sub.toJSON());
        toast(j.ok ? "Alerts enabled" : (j.error || "Subscribe failed"), !!j.ok);
    } catch (e) {
        toast("Subscribe failed: " + e.message, false);
    }
    updateAlertUI();
}

async function testAlert() {
    if (!pushSupported()) return toast("Push is not supported here", false);
    if (Notification.permission !== "granted") return toast("Click 'Enable alerts' first", false);
    const reg = await swReg();
    const sub = reg ? await reg.pushManager.getSubscription() : null;
    if (sub) {
        const j = await post("push/test");
        toast(j.error || (j.sent ? `Push sent to ${j.sent} device(s)` : "No push was delivered - check the server console"), !j.error && j.sent > 0);
    } else if (reg) {
        reg.showNotification(APP(), { body: "Local test notification (not subscribed to server push yet).", icon: "/static/icons/icon-192.png", tag: "local-test" });
        toast("Local test shown - click 'Enable alerts' for real push");
    }
}

let deferredInstall = null;
export function initAlerts() {
    $("#btn-alerts").addEventListener("click", toggleAlerts);
    $("#btn-test").addEventListener("click", testAlert);
    $("#btn-install").addEventListener("click", async () => {
        if (!deferredInstall) return;
        deferredInstall.prompt();
        try { await deferredInstall.userChoice; } catch (_) {}
        deferredInstall = null;
        $("#btn-install").style.display = "none";
    });
    window.addEventListener("beforeinstallprompt", e => { e.preventDefault(); deferredInstall = e; $("#btn-install").style.display = ""; });
    window.addEventListener("appinstalled", () => { deferredInstall = null; $("#btn-install").style.display = "none"; toast(APP() + " installed"); });

    if ("serviceWorker" in navigator) {
        navigator.serviceWorker.register("/sw.js", { scope: "/" })
            .then(() => updateAlertUI()).catch(err => { console.warn("SW registration failed", err); updateAlertUI(); });
    } else {
        updateAlertUI();
    }
}
