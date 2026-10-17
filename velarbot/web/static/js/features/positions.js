import { $, esc, emptyRow } from "../core/dom.js";
import { post } from "../core/api.js";
import { toast, confirmModal } from "../core/ui.js";
import { store } from "../core/store.js";
import { withPending } from "./controls.js";

export function renderPositions(s) {
    $("#pos-count-badge").textContent = s.positions.length + " Open";
    if (!s.positions.length) {
        $("#pos").innerHTML = emptyRow(6, "No active open positions");
        return;
    }
    $("#pos").innerHTML = s.positions.map(p => {
        const pnl = +p.profit || 0;
        const isLong = p.direction === "LONG" || p.direction === "BUY";
        const dirCls = isLong ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20"
                              : "bg-rose-500/10 text-rose-400 border border-rose-500/20";
        return `<tr class="hover:bg-slate-800/30 transition-colors">
            <td class="py-3 px-3 font-semibold text-white">${esc(p.symbol)}</td>
            <td class="py-3 px-3"><span class="px-2 py-0.5 rounded text-[10px] font-bold ${dirCls}">${esc(p.direction)}</span></td>
            <td class="py-3 px-3 font-mono">${esc(p.volume)}</td>
            <td class="py-3 px-3 font-mono text-slate-300">${esc(p.entry_price)}</td>
            <td class="py-3 px-3 text-right font-mono font-semibold ${pnl >= 0 ? "text-emerald-400" : "text-rose-400"}">${pnl >= 0 ? "+" : ""}${pnl.toFixed(2)}</td>
            <td class="py-3 px-3 text-right">
                <button data-close="${esc(p.ticket)}" class="px-2 py-1 rounded text-[10px] font-semibold bg-rose-600/20 text-rose-400 hover:bg-rose-600 hover:text-white border border-rose-500/30">Close</button>
            </td></tr>`;
    }).join("");
}

export function initPositions() {
    $("#pos").addEventListener("click", async e => {
        const btn = e.target.closest("[data-close]");
        if (!btn) return;
        const ticket = btn.dataset.close;
        if (!(await confirmModal("Close Position", `Close ticket ${ticket} at market?`))) return;
        await withPending("close", async () => {
            const j = await post("close/" + ticket);
            toast(j.msg || j.error || "Done", !j.error);
            await store.refresh();
        });
    });
}
