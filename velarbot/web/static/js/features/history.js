import { $, esc, emptyRow } from "../core/dom.js";

export function renderHistory(s) {
    const hist = s.history || [];
    $("#hist-count-badge").textContent = hist.length;
    if (!hist.length) {
        $("#hist").innerHTML = emptyRow(6, "No closed trades yet");
        return;
    }
    $("#hist").innerHTML = hist.map(t => {
        const pnl = +t.profit_total || 0;
        return `<tr class="hover:bg-slate-800/30">
            <td class="py-2.5 px-3 font-mono text-slate-300">${esc(t.close_time)}</td>
            <td class="py-2.5 px-3 font-semibold">${esc(t.symbol)}</td>
            <td class="py-2.5 px-3">${esc(t.direction)}</td>
            <td class="py-2.5 px-3 font-mono">${esc(t.volume)}</td>
            <td class="py-2.5 px-3 text-right font-mono ${pnl >= 0 ? "text-emerald-400" : "text-rose-400"}">${pnl >= 0 ? "+" : ""}${pnl.toFixed(2)}</td>
            <td class="py-2.5 px-3 text-slate-400">${esc(t.comment || "")}</td></tr>`;
    }).join("");
}
