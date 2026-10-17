import { initShell } from "./shell.js";
import { $ } from "../core/dom.js";
import { get } from "../core/api.js";
import { FilterBar } from "../features/analytics/filters.js";
import { renderKpiGroups } from "../features/analytics/kpis.js";
import { drawEquity, drawDaily } from "../features/analytics/charts.js";
import { initBreakdown, renderBreakdown } from "../features/analytics/breakdown.js";
import { TradesTable } from "../features/analytics/tradesTable.js";

initShell({ lite: true });
initBreakdown();
const table = new TradesTable();

let seq = 0;  // ignore out-of-order responses when the user changes filters quickly
async function load(params) {
    const mine = ++seq;
    const err = $("#a-error");
    try {
        const [report] = await Promise.all([get("analytics/report", params), table.setFilters(params)]);
        if (mine !== seq) return;
        err.classList.add("hidden");
        filters.setOptions(report.options);
        renderKpiGroups(report);
        drawEquity(report.equity);
        drawDaily(report.daily);
        renderBreakdown(report.breakdowns);
        $("#broker-time").textContent = "· broker time " + report.broker_time;
    } catch (e) {
        if (mine !== seq) return;
        err.textContent = e.message;
        err.classList.remove("hidden");
    }
}

const filters = new FilterBar(load);
load(filters.params());
setInterval(() => load(filters.params()), 60000);   // light auto-refresh (server caches MT5 history for 10 s)
