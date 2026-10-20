/**
 * Pattern Research page.
 * Lightweight Charts = free Apache-2.0 (not paid TradingView Charting Library).
 */
const $ = (sel) => document.querySelector(sel);

const FIB_LEVELS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
const CHART_DEFAULT_HEIGHT = 560;

const FIB_FILL = [
    "rgba(41, 98, 255, 0.08)",
    "rgba(41, 98, 255, 0.12)",
    "rgba(41, 98, 255, 0.16)",
    "rgba(41, 98, 255, 0.12)",
    "rgba(41, 98, 255, 0.10)",
    "rgba(41, 98, 255, 0.08)",
];

const state = {
    symbol: "",
    timeframe: "M15",
    candles: [],
    fullCandles: [],
    occurrences: [],
    selectedId: null,
    chart: null,
    candleSeries: null,
    lineSeries: [],
    tool: "crosshair",
    drawPts: [],
    drawings: [],
    loadingHistory: false,
    historyExhausted: false,
    canvas: null,
    ctx: null,
    symbolsLoaded: false,
    resizeTimer: null,
};

function showError(msg) {
    const el = $("#pat-error");
    if (!el) return;
    if (!msg) {
        el.hidden = true;
        el.textContent = "";
        return;
    }
    el.hidden = false;
    el.textContent = msg;
}

async function loadSymbols({ force = false } = {}) {
    const sel = $("#pat-symbol");
    if (!sel) return;
    if (state.symbolsLoaded && !force && sel.options.length > 1) return;

    const keep = sel.value || state.symbol;
    sel.innerHTML = `<option value="">Loading…</option>`;
    try {
        const r = await fetch("/api/patterns/symbols?visible=1");
        const data = await r.json();
        if (!r.ok) throw new Error(data.error || "Failed to load symbols");
        const list = data.symbols || [];
        sel.innerHTML = "";
        if (!list.length) {
            sel.innerHTML = `<option value="">No visible MT5 symbols</option>`;
            if (data.error) showError(data.error);
            state.symbolsLoaded = false;
            return;
        }
        for (const s of list) {
            const opt = document.createElement("option");
            opt.value = s.name;
            opt.textContent = s.description ? `${s.name} — ${s.description}` : s.name;
            sel.appendChild(opt);
        }
        const prefer =
            list.find((s) => s.name === keep) ||
            list.find((s) => /XAU|GOLD/i.test(s.name)) ||
            list[0];
        sel.value = prefer.name;
        state.symbol = prefer.name;
        state.symbolsLoaded = true;
    } catch (e) {
        // Do not wipe a good previous selection on transient errors (e.g. after fullscreen)
        if (!keep) {
            sel.innerHTML = `<option value="">Error loading symbols</option>`;
        } else {
            sel.innerHTML = "";
            const opt = document.createElement("option");
            opt.value = keep;
            opt.textContent = keep;
            sel.appendChild(opt);
            sel.value = keep;
            state.symbol = keep;
        }
        showError(String(e.message || e));
    }
}

function defaultDates() {
    const to = new Date();
    const from = new Date(to.getTime() - 30 * 86400000);
    const fmt = (d) => d.toISOString().slice(0, 10);
    if ($("#pat-to")) $("#pat-to").value = fmt(to);
    if ($("#pat-from")) $("#pat-from").value = fmt(from);
}

function currentSymbolTf() {
    const s = $("#pat-symbol")?.value;
    const tf = $("#pat-tf")?.value;
    if (s) state.symbol = s;
    if (tf) state.timeframe = tf;
}

function isChartFullscreen() {
    const wrap = $("#pat-chart-wrap");
    if (!wrap) return false;
    return document.fullscreenElement === wrap || document.webkitFullscreenElement === wrap;
}

function destroyChart() {
    try {
        if (state.chart) state.chart.remove();
    } catch (_) { }
    state.chart = null;
    state.candleSeries = null;
    state.lineSeries = [];
    state.canvas = null;
    state.ctx = null;
    const host = $("#pat-chart");
    if (host) {
        host.innerHTML = "";
        host.removeAttribute("data-lwc-ready");
        host.style.height = CHART_DEFAULT_HEIGHT + "px";
    }
}

function ensureChart() {
    const host = $("#pat-chart");
    if (!host) return;
    // Already built — never create a second Lightweight Charts instance in the same host
    if (state.chart && host.getAttribute("data-lwc-ready") === "1") return;
    if (host.getAttribute("data-lwc-ready") === "1" && !state.chart) {
        // DOM still has an old instance (e.g. HMR) — wipe and rebuild once
        host.innerHTML = "";
        host.removeAttribute("data-lwc-ready");
    }

    host.style.height = CHART_DEFAULT_HEIGHT + "px";
    host.innerHTML = "";

    state.chart = LightweightCharts.createChart(host, {
        width: Math.max(100, host.clientWidth || 800),
        height: CHART_DEFAULT_HEIGHT,
        layout: { background: { color: "#0b0e14" }, textColor: "#94a3b8" },
        grid: { vertLines: { color: "#1e293b" }, horzLines: { color: "#1e293b" } },
        crosshair: { mode: LightweightCharts.CrosshairMode.Normal },
        rightPriceScale: { borderColor: "#334155" },
        timeScale: {
            borderColor: "#334155",
            timeVisible: true,
            secondsVisible: false,
            rightOffset: 8,
        },
        handleScroll: { mouseWheel: true, pressedMouseMove: true, horzTouchDrag: true },
        handleScale: { axisPressedMouseMove: true, mouseWheel: true, pinch: true },
    });
    state.candleSeries = state.chart.addCandlestickSeries({
        upColor: "#22c55e",
        downColor: "#ef4444",
        borderVisible: false,
        wickUpColor: "#22c55e",
        wickDownColor: "#ef4444",
    });

    // Single draw layer only
    host.querySelectorAll("canvas.draw-layer").forEach((c) => c.remove());
    const canvas = document.createElement("canvas");
    canvas.className = "draw-layer";
    host.appendChild(canvas);
    state.canvas = canvas;
    state.ctx = canvas.getContext("2d");
    host.setAttribute("data-lwc-ready", "1");

    if (!state._ro) {
        state._ro = new ResizeObserver(() => {
            clearTimeout(state.resizeTimer);
            state.resizeTimer = setTimeout(layoutChart, 50);
        });
        state._ro.observe(host);
        const wrap = $("#pat-chart-wrap");
        if (wrap) state._ro.observe(wrap);
    }
    layoutChart();

    canvas.addEventListener("mousedown", onDrawDown);
    canvas.addEventListener("mousemove", onDrawMove);
    canvas.addEventListener("mouseup", onDrawUp);

    state.chart.timeScale().subscribeVisibleLogicalRangeChange(onVisibleRange);
    state.chart.subscribeCrosshairMove(() => redrawDrawings());
}

function layoutChart() {
    const host = $("#pat-chart");
    const wrap = $("#pat-chart-wrap");
    if (!host || !state.chart || !state.canvas) return;

    const fs = isChartFullscreen();
    let w = Math.max(100, Math.floor((wrap || host).clientWidth));
    let h;

    if (fs) {
        const toolbar = wrap.querySelector(".chart-toolbar");
        const th = toolbar ? toolbar.offsetHeight : 0;
        h = Math.max(200, Math.floor(wrap.clientHeight - th - 8));
        host.style.height = h + "px";
    } else {
        // Always restore the fixed default height after leaving fullscreen
        h = CHART_DEFAULT_HEIGHT;
        host.style.height = h + "px";
        host.style.minHeight = h + "px";
        host.style.maxHeight = h + "px";
        // Width must follow the panel, never leftover fullscreen pixels
        host.style.width = "100%";
        w = Math.max(100, Math.floor(host.clientWidth || (wrap && wrap.clientWidth) || w));
    }

    state.canvas.width = w;
    state.canvas.height = h;
    state.canvas.style.width = w + "px";
    state.canvas.style.height = h + "px";
    try {
        state.chart.applyOptions({ width: w, height: h });
    } catch (_) { }
    redrawDrawings();
}

function mergeCandles(existing, incoming) {
    const map = new Map();
    for (const c of existing || []) map.set(c.time, c);
    for (const c of incoming || []) map.set(c.time, c);
    return Array.from(map.values()).sort((a, b) => a.time - b.time);
}

function setCandles(candles, { fit = true } = {}) {
    ensureChart();
    state.candles = candles || [];
    state.fullCandles = state.candles;
    state.candleSeries.setData(
        state.candles.map((c) => ({
            time: c.time,
            open: c.open,
            high: c.high,
            low: c.low,
            close: c.close,
        }))
    );
    clearPatternLines();
    if (fit) state.chart.timeScale().fitContent();
    redrawDrawings();
}

function prependCandles(older) {
    if (!older || !older.length) return;
    const beforeLen = state.candles.length;
    const merged = mergeCandles(state.candles, older);
    if (merged.length === beforeLen) {
        state.historyExhausted = true;
        return;
    }
    const logical = state.chart.timeScale().getVisibleLogicalRange();
    state.candles = merged;
    state.fullCandles = merged;
    state.candleSeries.setData(
        merged.map((c) => ({
            time: c.time,
            open: c.open,
            high: c.high,
            low: c.low,
            close: c.close,
        }))
    );
    if (logical) {
        const added = merged.length - beforeLen;
        state.chart.timeScale().setVisibleLogicalRange({
            from: logical.from + added,
            to: logical.to + added,
        });
    }
    redrawDrawings();
}

async function loadOlderHistory() {
    if (state.loadingHistory || state.historyExhausted) return;
    currentSymbolTf();
    if (!state.symbol || !state.candles.length) return;

    const oldest = state.candles[0].time;
    state.loadingHistory = true;
    const status = $("#pat-load-status");
    if (status) status.textContent = "Loading older candles…";
    try {
        const params = new URLSearchParams({
            symbol: state.symbol,
            timeframe: state.timeframe,
            before: String(oldest),
            bars: "500",
        });
        const r = await fetch(`/api/patterns/history?${params}`);
        const data = await r.json();
        if (!r.ok) throw new Error(data.error || "History load failed");
        const older = data.candles || [];
        if (!older.length) {
            state.historyExhausted = true;
            if (status) status.textContent = "No more history on MT5 for this symbol.";
            return;
        }
        prependCandles(older);
        if (status) status.textContent = `${state.candles.length} candles loaded`;
    } catch (e) {
        if (status) status.textContent = String(e.message || e);
    } finally {
        state.loadingHistory = false;
    }
}

function onVisibleRange(range) {
    if (!range || !state.candles.length) return;
    if (range.from < 15) loadOlderHistory();
    redrawDrawings();
}

function clearPatternLines() {
    for (const s of state.lineSeries) {
        try {
            state.chart.removeSeries(s);
        } catch (_) { }
    }
    state.lineSeries = [];
    try {
        if (state.candleSeries) state.candleSeries.setMarkers([]);
    } catch (_) { }
}

function priceToY(price) {
    return state.candleSeries?.priceToCoordinate(price);
}
function timeToX(time) {
    return state.chart?.timeScale().timeToCoordinate(time);
}
function xyToTimePrice(x, y) {
    const time = state.chart.timeScale().coordinateToTime(x);
    const price = state.candleSeries.coordinateToPrice(y);
    return { time, price };
}

function redrawDrawings() {
    const ctx = state.ctx;
    const canvas = state.canvas;
    if (!ctx || !canvas) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    for (const d of state.drawings) {
        if (d.type === "trend" || d.type === "measure") drawSegment(ctx, d.points, d.type === "measure");
        if (d.type === "hline" && d.points[0]) drawHLine(ctx, d.points[0].price);
        if (d.type === "fib") drawFib(ctx, d.points);
    }
    if (state.drawPts.length === 1) {
        const p = state.drawPts[0];
        const x = timeToX(p.time);
        const y = priceToY(p.price);
        if (x != null && y != null) {
            ctx.fillStyle = "#3b82f6";
            ctx.beginPath();
            ctx.arc(x, y, 4, 0, Math.PI * 2);
            ctx.fill();
        }
    }
}

function drawSegment(ctx, pts, measure) {
    if (pts.length < 2) return;
    const a = pts[0],
        b = pts[1];
    const x1 = timeToX(a.time),
        y1 = priceToY(a.price);
    const x2 = timeToX(b.time),
        y2 = priceToY(b.price);
    if ([x1, y1, x2, y2].some((v) => v == null)) return;
    ctx.strokeStyle = measure ? "#eab308" : "#60a5fa";
    ctx.lineWidth = 1.5;
    ctx.beginPath();
    ctx.moveTo(x1, y1);
    ctx.lineTo(x2, y2);
    ctx.stroke();
    if (measure) {
        const pct = a.price ? ((b.price - a.price) / Math.abs(a.price)) * 100 : 0;
        ctx.fillStyle = "#eab308";
        ctx.font = "12px sans-serif";
        ctx.fillText(
            `${(b.price - a.price).toFixed(2)} (${pct.toFixed(2)}%)`,
            (x1 + x2) / 2,
            (y1 + y2) / 2 - 6
        );
    }
}

function drawHLine(ctx, price) {
    const y = priceToY(price);
    if (y == null) return;
    ctx.strokeStyle = "#a78bfa";
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(state.canvas.width, y);
    ctx.stroke();
    ctx.setLineDash([]);
}

/**
 * Fibonacci retracement like TradingView:
 * - First click = 0%
 * - Second click = 100%
 * - Levels interpolate between those two prices (direction follows the drag)
 * - Soft translucent fills between consecutive levels
 */
function drawFib(ctx, pts) {
    if (pts.length < 2) return;
    const p0 = pts[0].price;
    const p1 = pts[1].price;
    const t0 = pts[0].time;
    const t1 = pts[1].time;
    const xL = Math.min(timeToX(t0) ?? 0, timeToX(t1) ?? state.canvas.width);
    const xR = Math.max(timeToX(t0) ?? 0, timeToX(t1) ?? state.canvas.width);
    const left = Math.max(0, xL - 40);
    const right = Math.min(state.canvas.width, xR + 40);
    const width = right - left;

    const ys = FIB_LEVELS.map((lv) => {
        const price = p0 + (p1 - p0) * lv;
        return { lv, price, y: priceToY(price) };
    }).filter((r) => r.y != null);

    // Filled bands between levels
    for (let i = 0; i < ys.length - 1; i++) {
        const yA = ys[i].y;
        const yB = ys[i + 1].y;
        const top = Math.min(yA, yB);
        const h = Math.abs(yB - yA);
        if (h < 0.5) continue;
        ctx.fillStyle = FIB_FILL[i % FIB_FILL.length];
        ctx.fillRect(left, top, width, h);
    }

    // Level lines + labels (0% at first click, 100% at second)
    for (const { lv, price, y } of ys) {
        ctx.strokeStyle = "rgba(41, 98, 255, 0.85)";
        ctx.lineWidth = lv === 0 || lv === 1 ? 1.5 : 1;
        ctx.setLineDash(lv === 0 || lv === 1 ? [] : [4, 3]);
        ctx.beginPath();
        ctx.moveTo(left, y);
        ctx.lineTo(right, y);
        ctx.stroke();
        ctx.setLineDash([]);
        ctx.fillStyle = "#93c5fd";
        ctx.font = "11px sans-serif";
        ctx.fillText(`${(lv * 100).toFixed(1)}%  ${price.toFixed(2)}`, left + 4, y - 3);
    }

    // Trend connector from 0 to 100
    drawSegment(ctx, pts, false);
}

function onDrawDown(ev) {
    if (state.tool === "crosshair") return;
    const rect = state.canvas.getBoundingClientRect();
    const { time, price } = xyToTimePrice(ev.clientX - rect.left, ev.clientY - rect.top);
    if (time == null || price == null) return;
    if (state.tool === "hline") {
        state.drawings.push({ type: "hline", points: [{ time, price }] });
        redrawDrawings();
        return;
    }
    state.drawPts = [{ time, price }];
}

function onDrawMove(ev) {
    if (state.tool === "crosshair" || state.drawPts.length !== 1) return;
    redrawDrawings();
    const rect = state.canvas.getBoundingClientRect();
    const { time, price } = xyToTimePrice(ev.clientX - rect.left, ev.clientY - rect.top);
    if (time == null || price == null) return;
    const a = state.drawPts[0];
    if (state.tool === "fib") drawFib(state.ctx, [a, { time, price }]);
    else drawSegment(state.ctx, [a, { time, price }], state.tool === "measure");
}

function onDrawUp(ev) {
    if (state.tool === "crosshair" || state.drawPts.length !== 1) return;
    const rect = state.canvas.getBoundingClientRect();
    const { time, price } = xyToTimePrice(ev.clientX - rect.left, ev.clientY - rect.top);
    if (time == null || price == null) {
        state.drawPts = [];
        return;
    }
    state.drawings.push({ type: state.tool, points: [state.drawPts[0], { time, price }] });
    state.drawPts = [];
    redrawDrawings();
}

function renderOccurrenceLines(occ) {
    clearPatternLines();
    const lines = occ.lines || [];
    for (const ln of lines) {
        const pts = (ln.points || [])
            .map((p) => ({ time: p.time, value: p.price }))
            .filter((p) => p.time != null && p.value != null);
        if (pts.length < 2) continue;
        const series = state.chart.addLineSeries({
            color: ln.color || "#ef4444",
            lineWidth: ln.width || 2,
            lineStyle: ln.style === "dashed" ? LightweightCharts.LineStyle.Dashed : LightweightCharts.LineStyle.Solid,
            lastValueVisible: false,
            priceLineVisible: false,
        });
        series.setData(pts);
        state.lineSeries.push(series);
    }

    const roleStyle = {
        LEFT_PEAK: { color: "#22d3ee", shape: "circle" },
        RIGHT_PEAK: { color: "#22d3ee", shape: "circle" },
        NECKLINE: { color: "#f97316", shape: "circle" },
        BREAKOUT: { color: "#a78bfa", shape: "circle" },
    };
    const markers = [];
    for (const pt of occ.points || []) {
        if (pt.time == null || pt.price == null) continue;
        const st = roleStyle[pt.role] || { color: "#e2e8f0", shape: "circle" };
        markers.push({
            time: pt.time,
            position: pt.role === "NECKLINE" || pt.role === "BREAKOUT" ? "belowBar" : "aboveBar",
            color: st.color,
            shape: st.shape,
            text: (pt.role || "").replace("_", " "),
        });
    }
    try {
        state.candleSeries.setMarkers(markers);
    } catch (_) { }

    const times = [];
    for (const ln of lines) for (const p of ln.points || []) if (p.time) times.push(p.time);
    for (const pt of occ.points || []) if (pt.time) times.push(pt.time);
    if (occ.confirmation_time) times.push(occ.confirmation_time);
    if (times.length) {
        const pad = 3600 * 24;
        const lo = Math.min(...times) - pad;
        const hi = Math.max(...times) + pad;
        try {
            state.chart.timeScale().setVisibleRange({ from: lo, to: hi });
        } catch (_) {
            state.chart.timeScale().fitContent();
        }
    }
}

function renderOccList(occurrences) {
    const body = $("#pat-occ-body");
    state.occurrences = occurrences || [];
    if (!state.occurrences.length) {
        body.innerHTML = `<tr><td colspan="6" class="muted">No confirmed patterns in this window.</td></tr>`;
        return;
    }
    body.innerHTML = state.occurrences
        .map((o, i) => {
            const t = o.confirmation_time
                ? new Date(o.confirmation_time * 1000).toISOString().replace("T", " ").slice(0, 16)
                : "—";
            const r = o.r_multiple == null ? "—" : o.r_multiple.toFixed(2);
            return `<tr data-id="${o.id}">
        <td>${i + 1}</td>
        <td>${o.pattern}</td>
        <td>${t}</td>
        <td>${o.confidence ?? "—"}</td>
        <td>${o.outcome ?? "—"}</td>
        <td>${r}</td>
      </tr>`;
        })
        .join("");
    body.querySelectorAll("tr[data-id]").forEach((tr) => {
        tr.addEventListener("click", () => selectOccurrence(tr.getAttribute("data-id")));
    });
}

function selectOccurrence(id) {
    state.selectedId = id;
    $("#pat-occ-body")?.querySelectorAll("tr").forEach((tr) => {
        tr.classList.toggle("active", tr.getAttribute("data-id") === id);
    });
    const occ = state.occurrences.find((o) => o.id === id);
    if (!occ) return;
    if (state.fullCandles?.length) setCandles(state.fullCandles, { fit: false });
    renderOccurrenceLines(occ);
    $("#pat-chart-title").textContent = `${occ.symbol || state.symbol} · ${occ.timeframe || state.timeframe} · ${occ.pattern}`;
    const det = $("#pat-detail");
    if (det) {
        det.innerHTML = `
    <strong>${occ.pattern}</strong> ${occ.direction || ""} · confidence ${occ.confidence ?? "—"}
    · status ${occ.status || "—"}
    ${occ.outcome ? ` · outcome <strong>${occ.outcome}</strong>` : ""}
    ${occ.r_multiple != null ? ` · R ${occ.r_multiple}` : ""}
    ${occ.target != null ? ` · target ${Number(occ.target).toFixed(4)}` : ""}
    ${occ.invalidation != null ? ` · invalidation ${Number(occ.invalidation).toFixed(4)}` : ""}
  `;
    }
}

async function runBacktest() {
    showError("");
    currentSymbolTf();
    state.historyExhausted = false;
    if (!state.symbol) return showError("Select an MT5 symbol");
    const params = new URLSearchParams({
        symbol: state.symbol,
        timeframe: state.timeframe,
        pattern: $("#pat-pattern")?.value || "ALL",
        from: $("#pat-from")?.value || "",
        to: $("#pat-to")?.value || "",
        max_hold: "100",
    });
    const btn = $("#pat-run");
    if (btn) btn.disabled = true;
    try {
        const r = await fetch(`/api/patterns/backtest?${params}`);
        const data = await r.json();
        if (!r.ok) throw new Error(data.error || "Backtest failed");
        setCandles(data.candles || []);
        renderOccList(data.occurrences || []);
        const s = data.summary || {};
        const sum = $("#pat-summary");
        if (sum) sum.textContent = `${s.trades ?? 0} patterns · win ${s.win_rate_pct ?? 0}% · net R ${s.net_r ?? 0}`;
        const status = $("#pat-load-status");
        if (status) status.textContent = `${state.candles.length} candles · pan left to load more`;
        if ((data.occurrences || []).length) selectOccurrence(data.occurrences[0].id);
    } catch (e) {
        showError(String(e.message || e));
    } finally {
        if (btn) btn.disabled = false;
    }
}

async function runLive() {
    showError("");
    currentSymbolTf();
    state.historyExhausted = false;
    if (!state.symbol) return showError("Select an MT5 symbol");
    const params = new URLSearchParams({
        symbol: state.symbol,
        timeframe: state.timeframe,
        pattern: $("#pat-pattern")?.value || "ALL",
        bars: "400",
    });
    try {
        const r = await fetch(`/api/patterns/data?${params}`);
        const data = await r.json();
        if (!r.ok) throw new Error(data.error || "Live scan failed");
        setCandles(data.candles || []);
        const occs = (data.patterns || [])
            .filter((p) => p.status === "CONFIRMED")
            .map((p, i) => ({
                ...p,
                id: `${p.pattern}-live-${p.confirmation_index}-${i}`,
                symbol: state.symbol,
                timeframe: state.timeframe,
                confirmation_time: p.detected_at || (p.points && p.points[p.points.length - 1]?.time),
            }));
        renderOccList(occs);
        const sum = $("#pat-summary");
        if (sum) sum.textContent = `${occs.length} confirmed on last ${data.bars} bars`;
        const status = $("#pat-load-status");
        if (status) status.textContent = `${state.candles.length} candles · pan left to load more`;
        if (occs.length) selectOccurrence(occs[0].id);
    } catch (e) {
        showError(String(e.message || e));
    }
}

function toggleFullscreen() {
    const host = $("#pat-chart-wrap");
    if (!host) return;
    if (!document.fullscreenElement && !document.webkitFullscreenElement) {
        (host.requestFullscreen || host.webkitRequestFullscreen)?.call(host);
    } else {
        (document.exitFullscreen || document.webkitExitFullscreen)?.call(document);
    }
}

function onFullscreenChange() {
    const host = $("#pat-chart");
    if (!isChartFullscreen() && host) {
        host.style.height = CHART_DEFAULT_HEIGHT + "px";
        host.style.minHeight = CHART_DEFAULT_HEIGHT + "px";
        host.style.maxHeight = CHART_DEFAULT_HEIGHT + "px";
        host.style.width = "100%";
    }
    setTimeout(() => {
        layoutChart();
        setTimeout(layoutChart, 150);
    }, 40);
}

function wireTools() {
    $("#pat-tools")?.querySelectorAll("[data-tool]").forEach((btn) => {
        btn.addEventListener("click", () => {
            state.tool = btn.getAttribute("data-tool");
            $("#pat-tools").querySelectorAll("[data-tool]").forEach((b) => b.classList.remove("active"));
            btn.classList.add("active");
            if (state.canvas) {
                state.canvas.style.pointerEvents = state.tool === "crosshair" ? "none" : "auto";
            }
        });
    });
    $("#pat-clear-draw")?.addEventListener("click", () => {
        state.drawings = [];
        state.drawPts = [];
        redrawDrawings();
    });
    $("#pat-fit")?.addEventListener("click", () => state.chart && state.chart.timeScale().fitContent());
    $("#pat-fullscreen")?.addEventListener("click", toggleFullscreen);
    document.addEventListener("fullscreenchange", onFullscreenChange);
    document.addEventListener("webkitfullscreenchange", onFullscreenChange);
}

document.addEventListener("DOMContentLoaded", async () => {
    defaultDates();
    ensureChart();
    wireTools();
    if (state.canvas) state.canvas.style.pointerEvents = "none";
    await loadSymbols();
    $("#pat-run")?.addEventListener("click", runBacktest);
    $("#pat-live")?.addEventListener("click", runLive);
    window.addEventListener("resize", () => {
        clearTimeout(state.resizeTimer);
        state.resizeTimer = setTimeout(layoutChart, 80);
    });
});