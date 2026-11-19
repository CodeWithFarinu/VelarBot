import { $, $$, esc } from "../core/dom.js";
import { get, post } from "../core/api.js";
import { toast } from "../core/ui.js";

export async function loadStrategies() {
    try {
        const d = await get("strategies");
        $("#fund-weight").value = d.config.fundamental_weight || 0.35;
        $("#fw-val").textContent = $("#fund-weight").value;
        $("#min-score").value = d.config.min_regime_score || 0.15;
        $("#ms-val").textContent = $("#min-score").value;
        $("#reg-score").textContent = (d.regime?.score ?? 0).toFixed(2);
        $("#reg-risk").textContent = ((d.regime?.risk_on ?? 0.5) * 100).toFixed(0) + "%";
        $("#strat-panel").innerHTML = (d.available || []).map(n => {
            const on = d.config.global_enabled?.[n] !== false;
            return `<label class="flex items-center space-x-2 bg-slate-900/40 p-3 rounded-xl border border-bordercol cursor-pointer">
                <input type="checkbox" data-strat="${esc(n)}" ${on ? "checked" : ""} class="accent-blue-500">
                <span class="font-semibold text-slate-200">${esc(n)}</span></label>`;
        }).join("");
    } catch (_) { /* transient */ }
}

async function saveStrategies() {
    const global = {};
    $$("#strat-panel input[data-strat]").forEach(el => { global[el.dataset.strat] = el.checked; });
    const j = await post("strategies", {
        global_enabled: global,
        fundamental_weight: parseFloat($("#fund-weight").value),
        min_regime_score: parseFloat($("#min-score").value),
    });
    toast(j.ok ? "Strategy config saved" : (j.error || "Failed"), !!j.ok);
}

export function initStrategies() {
    $("#fund-weight").addEventListener("input", e => { $("#fw-val").textContent = e.target.value; });
    $("#min-score").addEventListener("input", e => { $("#ms-val").textContent = e.target.value; });
    $("#btn-save-strategies").addEventListener("click", saveStrategies);
}
