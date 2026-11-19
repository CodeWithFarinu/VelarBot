import { $, esc } from "../core/dom.js";

const ORDER = ["connection", "sync", "manage", "scan", "execute", "logs"];
const STYLE = {
    ok: ["border-emerald-500/60 bg-emerald-950/10 text-emerald-400", "fa-circle-check text-emerald-400"],
    bad: ["border-rose-500/60 bg-rose-950/10 text-rose-400", "fa-circle-exclamation text-rose-400"],
    paused: ["border-amber-500/60 bg-amber-950/10 text-amber-400", "fa-circle-pause text-amber-400"],
    idle: ["border-bordercol bg-slate-900/30 text-slate-400", "fa-clock text-slate-500"],
};
const kind = st => st === "ok" ? "ok" : (st === "error" || st === "down") ? "bad" : st === "paused" ? "paused" : "idle";

export function renderPipeline(s) {
    $("#flow").innerHTML = ORDER.map(k => {
        const g = (s.stages || {})[k] || {};
        const [box, icon] = STYLE[kind(g.status)];
        return `<div class="border rounded-xl p-3 flex flex-col justify-between space-y-2 ${box} backdrop-blur-sm transition-all hover:border-blue-500/40">
            <div class="flex items-center justify-between">
                <span class="font-bold text-xs uppercase tracking-wider text-slate-200">${k}</span>
                <i class="fa-solid ${icon}"></i>
            </div>
            <span class="text-xs text-slate-300 truncate font-mono" title="${esc(g.detail || "-")}">${esc(g.detail || "-")}</span>
            <div class="flex items-center justify-between text-[10px] text-slate-400 pt-1 border-t border-bordercol/40">
                <span>${esc(g.at || "")}</span><span class="font-mono">${g.ms != null ? g.ms + " ms" : ""}</span>
            </div>
        </div>`;
    }).join("");
}
