import { $, esc, emptyRow } from "../core/dom.js";

export function renderSpeed(s) {
    const speed = s.speed || {};
    const stats = Object.entries(speed.stats || {});
    $("#spd").innerHTML = !stats.length ? emptyRow(5, "No speed stats recorded", "py-4") : stats.map(([k, v]) => `
        <tr class="hover:bg-slate-800/30 transition-colors">
            <td class="py-2.5 px-3 font-semibold text-slate-200">${esc(k)}</td>
            <td class="py-2.5 px-3 font-mono text-slate-300">${esc(v.n)}</td>
            <td class="py-2.5 px-3 font-mono text-slate-300">${esc(v.avg)}</td>
            <td class="py-2.5 px-3 font-mono text-slate-300">${esc(v.p95)}</td>
            <td class="py-2.5 px-3 font-mono text-right text-slate-200">${esc(v.max)}</td></tr>`).join("");

    const orders = speed.orders || [];
    $("#ord").innerHTML = !orders.length ? emptyRow(5, "No recent order executions", "py-4") : orders.map(o => `
        <tr class="hover:bg-slate-800/30 transition-colors">
            <td class="py-2.5 px-3 font-semibold text-slate-200">${esc(o.symbol)}</td>
            <td class="py-2.5 px-3 font-mono text-blue-400">${esc(o.ms)} ms</td>
            <td class="py-2.5 px-3 font-mono text-slate-300">${esc(o.requested)}</td>
            <td class="py-2.5 px-3 font-mono text-slate-300">${esc(o.filled)}</td>
            <td class="py-2.5 px-3 font-mono text-right text-amber-400">${esc(o.slippage)}</td></tr>`).join("");
}
