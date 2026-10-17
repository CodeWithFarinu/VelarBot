// Filter bar: presets, date range, multi-select chips. State is mirrored into the URL (shareable links).
import { $, $$, esc } from "../../core/dom.js";

const MULTI = ["symbol", "strategy", "direction", "outcome", "source", "exit_reason"];
const FIXED = {
    direction: ["LONG", "SHORT"],
    outcome: ["win", "loss", "breakeven"],
    source: ["bot", "manual"],
};
const DEFAULT = () => ({ preset: "90d", from: "", to: "", symbol: [], strategy: [], direction: [], outcome: [], source: [], exit_reason: [] });

export class FilterBar {
    constructor(onChange) {
        this.onChange = onChange;
        this.value = this.fromUrl();
        this.options = { symbol: [], strategy: [], exit_reason: [] };
        this._timer = null;
        this.bind();
        this.render();
    }

    // ---- state <-> URL
    fromUrl() {
        const q = new URLSearchParams(location.search), v = DEFAULT();
        if (q.get("from") || q.get("to")) { v.preset = ""; v.from = q.get("from") || ""; v.to = q.get("to") || ""; }
        else if (q.get("preset")) v.preset = q.get("preset");
        for (const k of MULTI) if (q.get(k)) v[k] = q.get(k).split(",").filter(Boolean);
        return v;
    }

    params() {
        const v = this.value, p = {};
        if (v.from || v.to) { p.from = v.from; p.to = v.to; } else p.preset = v.preset;
        for (const k of MULTI) if (v[k].length) p[k] = v[k];
        return p;
    }

    pushUrl() {
        const q = new URLSearchParams();
        for (const [k, val] of Object.entries(this.params())) q.set(k, Array.isArray(val) ? val.join(",") : val);
        history.replaceState(null, "", location.pathname + (q.toString() ? "?" + q : ""));
    }

    // ---- events
    bind() {
        $("#f-presets").addEventListener("click", e => {
            const b = e.target.closest("[data-preset]");
            if (!b) return;
            Object.assign(this.value, { preset: b.dataset.preset, from: "", to: "" });
            this.changed();
        });
        for (const id of ["#f-from", "#f-to"]) {
            $(id).addEventListener("change", () => {
                this.value.from = $("#f-from").value;
                this.value.to = $("#f-to").value;
                this.value.preset = (this.value.from || this.value.to) ? "" : "90d";
                this.changed();
            });
        }
        for (const k of MULTI) {
            $("#f-" + k).addEventListener("click", e => {
                const c = e.target.closest("[data-val]");
                if (!c) return;
                const list = this.value[k], i = list.indexOf(c.dataset.val);
                i >= 0 ? list.splice(i, 1) : list.push(c.dataset.val);
                this.changed();
            });
        }
        $("#f-apply").addEventListener("click", () => this.onChange(this.params()));
        $("#f-reset").addEventListener("click", () => { this.value = DEFAULT(); this.changed(); });
    }

    changed() {
        this.render();
        this.pushUrl();
        clearTimeout(this._timer);
        this._timer = setTimeout(() => this.onChange(this.params()), 250);
    }

    // ---- rendering
    setOptions(options) {
        this.options = { ...this.options, ...options };
        this.render();
    }

    render() {
        const v = this.value;
        $$("#f-presets [data-preset]").forEach(b => b.classList.toggle("on", b.dataset.preset === v.preset));
        $("#f-from").value = v.from;
        $("#f-to").value = v.to;
        for (const k of MULTI) {
            const all = [...new Set([...(FIXED[k] || this.options[k] || []), ...v[k]])];
            $("#f-" + k).innerHTML = all.length
                ? all.map(o => `<span class="chip ${v[k].includes(o) ? "on" : ""}" data-val="${esc(o)}">${esc(o)}</span>`).join("")
                : '<span class="text-slate-600 italic">none yet</span>';
        }
    }
}
