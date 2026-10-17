import { $, esc } from "../core/dom.js";
import { get, post } from "../core/api.js";
import { toast, confirmModal } from "../core/ui.js";
import { withPending } from "./controls.js";

function lineClass(line) {
    const l = line.toLowerCase();
    if (/error|failed|exception/.test(l)) return "text-rose-400";
    if (/warning|blocked|skip/.test(l)) return "text-amber-400";
    if (/success|opened|filled|restored/.test(l)) return "text-emerald-400";
    if (/order|ticket|signal/.test(l)) return "text-blue-400";
    return "text-slate-300";
}

export async function refreshLogs() {
    try {
        const lines = await get("logs", { n: 100, q: $("#q").value });
        const el = $("#log"), wrap = $("#log-container");
        const stick = wrap.scrollTop + wrap.clientHeight >= wrap.scrollHeight - 40;
        if (!lines.length) {
            el.innerHTML = '<div class="text-slate-500 italic py-4 text-center">No log lines</div>';
            return;
        }
        el.innerHTML = lines.map(line => {
            const cls = lineClass(line);
            const m = line.match(/^(\[?\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}\]?\s*)(.*)/);
            return m
                ? `<div class="hover:bg-slate-800/40 px-1 rounded"><span class="text-slate-500 select-none">${esc(m[1])}</span><span class="${cls}">${esc(m[2])}</span></div>`
                : `<div class="hover:bg-slate-800/40 px-1 rounded ${cls}">${esc(line)}</div>`;
        }).join("");
        if (stick) wrap.scrollTop = wrap.scrollHeight;
    } catch (_) { /* transient */ }
}

export function initLogs() {
    $("#q").addEventListener("input", refreshLogs);
    $("#btn-clear").addEventListener("click", async () => {
        if (!(await confirmModal("Clear Logs", "Are you sure you want to clear the terminal logs?"))) return;
        await withPending("clear", async () => {
            const j = await post("clear-logs");
            toast(j.error || "Logs cleared", !j.error);
            await refreshLogs();
        });
    });
}
