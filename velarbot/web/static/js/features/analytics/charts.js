// Chart.js wrappers (Chart is loaded from a CDN <script> in analytics.html).
const GRID = "rgba(148,163,184,0.12)", TICK = "#94a3b8";
const charts = {};

function make(id, config) {
    if (!window.Chart) return null;
    charts[id]?.destroy();
    const ctx = document.getElementById(id);
    charts[id] = new window.Chart(ctx, config);
    return charts[id];
}

const base = extra => ({
    responsive: true, maintainAspectRatio: false, animation: false,
    interaction: { mode: "index", intersect: false },
    plugins: { legend: { labels: { color: TICK, boxWidth: 10, font: { size: 11 } } } },
    ...extra,
});
const axis = (extra = {}) => ({ ticks: { color: TICK, maxTicksLimit: 8, font: { size: 10 } }, grid: { color: GRID }, ...extra });

export function drawEquity(points) {
    make("ch-equity", {
        type: "line",
        data: {
            labels: points.map(p => p.t),
            datasets: [
                { label: "Balance", data: points.map(p => p.balance), borderColor: "#3b82f6", backgroundColor: "rgba(59,130,246,.12)",
                  fill: true, pointRadius: 0, borderWidth: 2, tension: 0.15, yAxisID: "y" },
                { label: "Drawdown %", data: points.map(p => -p.drawdown_pct), borderColor: "#ef4444", backgroundColor: "rgba(239,68,68,.18)",
                  fill: true, pointRadius: 0, borderWidth: 1.5, yAxisID: "y1" },
            ],
        },
        options: base({ scales: { x: axis(), y: axis({ position: "left" }), y1: axis({ position: "right", max: 0, grid: { drawOnChartArea: false } }) } }),
    });
}

export function drawDaily(days) {
    make("ch-daily", {
        type: "bar",
        data: { labels: days.map(d => d.date), datasets: [{ label: "Daily P/L", data: days.map(d => d.net),
            backgroundColor: days.map(d => d.net >= 0 ? "rgba(16,185,129,.7)" : "rgba(239,68,68,.7)"), borderRadius: 3 }] },
        options: base({ plugins: { legend: { display: false } }, scales: { x: axis(), y: axis() } }),
    });
}

export function drawBreakdown(rows) {
    make("ch-breakdown", {
        type: "bar",
        data: { labels: rows.map(r => r.key), datasets: [{ label: "Net P/L", data: rows.map(r => r.net),
            backgroundColor: rows.map(r => r.net >= 0 ? "rgba(16,185,129,.7)" : "rgba(239,68,68,.7)"), borderRadius: 3 }] },
        options: base({ indexAxis: "y", plugins: { legend: { display: false } }, scales: { x: axis(), y: axis() } }),
    });
}
