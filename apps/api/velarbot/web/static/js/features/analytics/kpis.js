import { $, esc, num, signed, pnlClass, duration } from "../../core/dom.js";

const money = v => v === null || v === undefined ? "–" : (+v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const pct = v => v === null || v === undefined ? "–" : num(v, 1) + "%";

function profitFactor(s) {
    if (s.profit_factor_infinite) return "∞";
    return s.profit_factor === null ? "–" : num(s.profit_factor, 2);
}

function groups(s, account) {
    const cur = account.currency ? " " + account.currency : "";
    const day = d => d ? `${money(d.net)} <span class="text-slate-500 text-[10px]">${esc(d.date)}</span>` : "–";
    return [
        ["Performance", [
            ["Net profit", signed(s.net_profit) + cur, pnlClass(s.net_profit)],
            ["Return", s.return_pct === null ? "–" : signed(s.return_pct, 1) + "%", pnlClass(s.return_pct)],
            ["Trades", `${s.trades} <span class="text-slate-500 text-[10px]">${s.wins}W / ${s.losses}L / ${s.breakeven}BE</span>`],
            ["Win rate", pct(s.win_rate)],
            ["Profit factor", profitFactor(s)],
            ["Expectancy / trade", signed(s.expectancy), pnlClass(s.expectancy)],
            ["Payoff ratio", s.payoff_ratio === null ? "–" : num(s.payoff_ratio, 2)],
            ["Avg R-multiple", s.avg_r === null ? "–" : signed(s.avg_r, 2) + "R", pnlClass(s.avg_r), s.r_trades ? `${s.r_trades} trades with SL` : "needs original SL"],
        ]],
        ["Risk", [
            ["Max drawdown", `${money(s.max_drawdown)} <span class="text-slate-500 text-[10px]">${num(s.max_drawdown_pct, 1)}%</span>`, "text-rose-400"],
            ["Recovery factor", s.recovery_factor === null ? "–" : num(s.recovery_factor, 2)],
            ["Sharpe (daily)", s.sharpe_ratio === null ? "–" : num(s.sharpe_ratio, 2)],
            ["Sortino (daily)", s.sortino_ratio === null ? "–" : num(s.sortino_ratio, 2)],
            ["Largest loss", money(s.largest_loss), "text-rose-400"],
            ["Avg loss", money(s.avg_loss), "text-rose-400"],
            ["Max losing streak", s.max_consecutive_losses],
            ["Worst day", day(s.worst_day), "text-rose-400"],
        ]],
        ["Activity & costs", [
            ["Avg win", money(s.avg_win), "text-emerald-400"],
            ["Largest win", money(s.largest_win), "text-emerald-400"],
            ["Max winning streak", s.max_consecutive_wins],
            ["Best day", day(s.best_day), "text-emerald-400"],
            ["Avg trade duration", duration(s.avg_duration_sec)],
            ["Volume (lots)", num(s.total_volume, 2)],
            ["Commission + fees", money((s.total_commission || 0) + (s.total_fees || 0))],
            ["Swap", money(s.total_swap)],
            ["Trading days", `${s.trading_days} <span class="text-slate-500 text-[10px]">${s.winning_days} green</span>`],
            ["Avg daily P/L", signed(s.avg_daily_pnl), pnlClass(s.avg_daily_pnl)],
            ["Start balance", money(s.start_balance)],
            ["End balance", money(s.end_balance)],
        ]],
    ];
}

export function renderKpiGroups(report) {
    const html = groups(report.summary, report.account || {}).map(([title, cards]) => `
        <div>
            <h3 class="text-[11px] uppercase font-bold tracking-wider text-slate-500 mb-2">${title}</h3>
            <div class="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-6 xl:grid-cols-8 gap-3">
                ${cards.map(([label, value, cls = "text-white", hint]) => `
                    <div class="bg-cardbg border border-bordercol rounded-2xl p-3.5 shadow-xl hover:border-blue-500/30 transition-all" ${hint ? `title="${esc(hint)}"` : ""}>
                        <div class="text-[11px] text-slate-400 font-medium mb-1">${label}</div>
                        <div class="text-base font-bold tracking-tight font-mono ${cls}">${value}</div>
                    </div>`).join("")}
            </div>
        </div>`).join("");
    $("#a-kpis").innerHTML = html;
}
