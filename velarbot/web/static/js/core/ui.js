// Toast + confirmation modal (markup lives in templates/partials/modal_toast.html).
import { $ } from "./dom.js";

let toastTimer = null;
export function toast(msg, ok = true) {
    const t = $("#toast");
    t.textContent = msg;
    t.className = "fixed bottom-5 right-5 z-[60] max-w-sm px-4 py-3 rounded-xl text-xs font-semibold shadow-2xl border " +
        (ok ? "bg-emerald-950 text-emerald-300 border-emerald-500/40" : "bg-rose-950 text-rose-300 border-rose-500/40");
    t.style.display = "block";
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { t.style.display = "none"; }, 4000);
}

let resolver = null;
function close(result) {
    $("#custom-modal").style.display = "none";
    if (resolver) { resolver(result); resolver = null; }
}

export function confirmModal(title, message) {
    return new Promise(resolve => {
        $("#modal-title").textContent = title;
        $("#modal-message").textContent = message;
        $("#custom-modal").style.display = "flex";
        resolver = resolve;
    });
}

export function initModal() {
    $("#modal-cancel").addEventListener("click", () => close(false));
    $("#modal-confirm").addEventListener("click", () => close(true));
    document.addEventListener("keydown", e => { if (e.key === "Escape") close(false); });
}
