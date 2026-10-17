import { $, esc, dur, pnlClass } from "../core/dom.js";

export function renderKpis(s) {
    const acc = s.account || {};
    const floating = (s.positions || []).reduce((sum, p) => sum + (+p.profit || 0), 0);
    const rows = [
        ["Balance", (acc.balance ?? 0).toFixed(2), "text-white"],
        ["Equity", (acc.equity ?? 0).toFixed(2), (acc.equity ?? 0) >= (acc.balance ?? 0) ? "text-emerald-400" : "text-rose-400"],
        ["Open Positions", s.positions.length, "text-white"],
        ["Floating P/L", floating.toFixed(2), pnlClass(floating)],
        ["Closed Trades", s.pnl.trades, "text-white"],
        ["Win Rate", s.pnl.win_rate + "%", "text-white"],
        ["Net Profit", s.pnl.net, pnlClass(s.pnl.net)],
        ["Today's P/L", s.pnl.today, pnlClass(s.pnl.today)],
        ["Uptime", s.running ? dur(s.uptime) : "-", "text-white"],
    ];
    $("#kpis").innerHTML = rows.map(([label, val, cls]) => `
        <div class="bg-cardbg border border-bordercol rounded-2xl p-4 shadow-xl flex flex-col justify-between hover:border-blue-500/30 transition-all">
            <span class="text-xs text-slate-400 font-medium mb-1">${label}</span>
            <span class="text-lg font-bold tracking-tight font-mono ${cls}">${esc(val)}</span>
        </div>`).join("");
}
