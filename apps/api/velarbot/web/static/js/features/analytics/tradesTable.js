import { $, esc, num, signed, pnlClass, duration, emptyRow } from "../../core/dom.js";
import { get } from "../../core/api.js";

const COLUMNS = [
    ["close_time", "Closed", true], ["symbol", "Symbol", true], ["direction", "Dir", true], ["strategy", "Strategy", true],
    ["volume", "Lots", true], ["entry_price", "Entry", false], ["exit_price", "Exit", false],
    ["net", "Net P/L", true], ["r_multiple", "R", true], ["duration_sec", "Held", true], ["exit_reason", "Exit", true],
];

export class TradesTable {
    constructor() {
        this.sort = "close_time"; this.order = "desc"; this.page = 1; this.params = {};
        $("#t-size").addEventListener("change", () => this.load(1));
        $("#t-prev").addEventListener("click", () => this.load(this.page - 1));
        $("#t-next").addEventListener("click", () => this.load(this.page + 1));
        $("#t-head").addEventListener("click", e => {
            const th = e.target.closest("[data-sort]");
            if (!th) return;
            this.order = (this.sort === th.dataset.sort && this.order === "desc") ? "asc" : "desc";
            this.sort = th.dataset.sort;
            this.load(1);
        });
        this.renderHead();
    }

    renderHead() {
        $("#t-head").innerHTML = `<tr class="text-slate-400 border-b border-bordercol bg-slate-900/40">${COLUMNS.map(([k, label, sortable]) =>
            `<th class="py-2.5 px-3 font-medium ${sortable ? "sortable" : ""}" ${sortable ? `data-sort="${k}"` : ""}>${label}${
                this.sort === k ? (this.order === "desc" ? " ▼" : " ▲") : ""}</th>`).join("")}</tr>`;
    }

    setFilters(params) { this.params = params; return this.load(1); }

    async load(page) {
        this.page = Math.max(1, page);
        this.renderHead();
        try {
            const d = await get("analytics/trades", { ...this.params, sort: this.sort, order: this.order, page: this.page, page_size: $("#t-size").value });
            this.page = d.page;
            $("#t-total").textContent = d.total;
            $("#t-page").textContent = `${d.page} / ${d.pages}`;
            $("#t-prev").disabled = d.page <= 1;
            $("#t-next").disabled = d.page >= d.pages;
            $("#t-body").innerHTML = d.items.length ? d.items.map(t => `
                <tr class="hover:bg-slate-800/30">
                    <td class="py-2.5 px-3 font-mono text-slate-300 whitespace-nowrap">${esc(t.close_time)}</td>
                    <td class="py-2.5 px-3 font-semibold">${esc(t.symbol)}</td>
                    <td class="py-2.5 px-3"><span class="px-2 py-0.5 rounded text-[10px] font-bold ${t.direction === "LONG"
                        ? "bg-emerald-500/10 text-emerald-400 border border-emerald-500/20" : "bg-rose-500/10 text-rose-400 border border-rose-500/20"}">${esc(t.direction)}</span></td>
                    <td class="py-2.5 px-3 text-slate-300">${esc(t.strategy)}</td>
                    <td class="py-2.5 px-3 font-mono">${esc(t.volume)}</td>
                    <td class="py-2.5 px-3 font-mono text-slate-400">${t.entry_price == null ? "–" : num(t.entry_price, 5)}</td>
                    <td class="py-2.5 px-3 font-mono text-slate-400">${t.exit_price == null ? "–" : num(t.exit_price, 5)}</td>
                    <td class="py-2.5 px-3 font-mono font-semibold ${pnlClass(t.net)}">${signed(t.net)}</td>
                    <td class="py-2.5 px-3 font-mono ${pnlClass(t.r_multiple)}">${t.r_multiple == null ? "–" : signed(t.r_multiple, 2)}</td>
                    <td class="py-2.5 px-3 font-mono text-slate-400">${duration(t.duration_sec)}</td>
                    <td class="py-2.5 px-3 text-slate-400">${esc(t.exit_reason)}</td></tr>`).join("") : emptyRow(COLUMNS.length, "No trades match the filters");
        } catch (e) {
            $("#t-body").innerHTML = emptyRow(COLUMNS.length, e.message);
        }
    }
}
