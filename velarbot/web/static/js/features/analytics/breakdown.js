import { $, esc, num, signed, pnlClass, emptyRow } from "../../core/dom.js";
import { drawBreakdown } from "./charts.js";

const TABS = [["symbol", "Symbol"], ["strategy", "Strategy"], ["direction", "Direction"], ["exit_reason", "Exit reason"],
              ["source", "Source"], ["weekday", "Weekday"], ["hour", "Hour"], ["month", "Month"]];
const TH = "py-2.5 px-3 font-medium";

let current = "symbol", data = {};

function render() {
    $$tabs();
    const rows = data[current] || [];
    $("#bd-head").innerHTML = `<tr class="text-slate-400 border-b border-bordercol bg-slate-900/40">
        <th class="${TH}">${TABS.find(t => t[0] === current)[1]}</th><th class="${TH}">Trades</th><th class="${TH}">Win rate</th>
        <th class="${TH} text-right">Net</th><th class="${TH} text-right">PF</th><th class="${TH} text-right">Avg / trade</th>
        <th class="${TH} text-right">Avg R</th><th class="${TH} text-right">Lots</th></tr>`;
    $("#bd-body").innerHTML = rows.length ? rows.map(r => `
        <tr class="hover:bg-slate-800/30">
            <td class="py-2.5 px-3 font-semibold text-slate-200">${current === "hour" ? String(r.key).padStart(2, "0") + ":00" : esc(r.key)}</td>
            <td class="py-2.5 px-3 font-mono">${r.trades} <span class="text-slate-500">(${r.wins}W/${r.losses}L)</span></td>
            <td class="py-2.5 px-3 font-mono">${num(r.win_rate, 1)}%</td>
            <td class="py-2.5 px-3 font-mono text-right ${pnlClass(r.net)}">${signed(r.net)}</td>
            <td class="py-2.5 px-3 font-mono text-right">${r.profit_factor === null ? "–" : num(r.profit_factor, 2)}</td>
            <td class="py-2.5 px-3 font-mono text-right ${pnlClass(r.avg_net)}">${signed(r.avg_net)}</td>
            <td class="py-2.5 px-3 font-mono text-right">${r.avg_r === null ? "–" : signed(r.avg_r, 2)}</td>
            <td class="py-2.5 px-3 font-mono text-right">${num(r.volume, 2)}</td></tr>`).join("") : emptyRow(8, "No trades match the filters");
    drawBreakdown(rows.map(r => ({ ...r, key: current === "hour" ? String(r.key).padStart(2, "0") + ":00" : r.key })));
}

function $$tabs() {
    $("#bd-tabs").innerHTML = TABS.map(([k, label]) => `<button class="chip ${k === current ? "on" : ""}" data-tab="${k}">${label}</button>`).join("");
}

export function initBreakdown() {
    $("#bd-tabs").addEventListener("click", e => {
        const b = e.target.closest("[data-tab]");
        if (b) { current = b.dataset.tab; render(); }
    });
    $$tabs();
}

export function renderBreakdown(breakdowns) {
    data = breakdowns || {};
    render();
}
