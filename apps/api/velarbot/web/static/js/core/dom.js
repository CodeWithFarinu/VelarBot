// Tiny DOM + formatting helpers shared by every module.
export const $ = (sel, root = document) => root.querySelector(sel);
export const $$ = (sel, root = document) => [...root.querySelectorAll(sel)];

export const esc = t => String(t ?? "").replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

export const dur = t => t >= 3600
    ? Math.floor(t / 3600) + "h " + Math.floor(t % 3600 / 60) + "m"
    : Math.floor(t / 60) + "m " + (t % 60) + "s";

export const num = (v, digits = 2) => (v === null || v === undefined || Number.isNaN(+v)) ? "–" : (+v).toFixed(digits);
export const signed = (v, digits = 2) => (v === null || v === undefined) ? "–" : ((+v >= 0 ? "+" : "") + (+v).toFixed(digits));
export const pnlClass = v => (+v || 0) >= 0 ? "text-emerald-400" : "text-rose-400";

export function duration(sec) {
    if (sec === null || sec === undefined) return "–";
    sec = Math.round(sec);
    if (sec >= 86400) return Math.floor(sec / 86400) + "d " + Math.floor(sec % 86400 / 3600) + "h";
    if (sec >= 3600) return Math.floor(sec / 3600) + "h " + Math.floor(sec % 3600 / 60) + "m";
    if (sec >= 60) return Math.floor(sec / 60) + "m";
    return sec + "s";
}

export const emptyRow = (cols, text, pad = "py-6") =>
    `<tr><td colspan="${cols}" class="${pad} text-center text-slate-500 italic">${esc(text)}</td></tr>`;
