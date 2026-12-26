"use client";

import React, { useEffect, useRef, useState, useCallback } from "react";
import {
  createChart,
  IChartApi,
  ISeriesApi,
  CrosshairMode,
  LineStyle,
} from "lightweight-charts";
import { Candle, PatternOccurrence } from "../../lib/types";

const FIB_LEVELS = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1];
const FIB_FILL = [
  "rgba(41, 98, 255, 0.08)",
  "rgba(41, 98, 255, 0.12)",
  "rgba(41, 98, 255, 0.16)",
  "rgba(41, 98, 255, 0.12)",
  "rgba(41, 98, 255, 0.10)",
  "rgba(41, 98, 255, 0.08)",
];
const CHART_DEFAULT_HEIGHT = 560;

interface Point {
  time: any;
  price: number;
}

interface Drawing {
  type: string;
  points: Point[];
}

interface PatternChartProps {
  candles: Candle[];
  symbol: string;
  timeframe: string;
  selectedOccurrence: PatternOccurrence | null;
  onLoadOlder?: (oldestTime: number) => Promise<Candle[]>;
}

export default function PatternChart({
  candles,
  symbol,
  timeframe,
  selectedOccurrence,
  onLoadOlder,
}: PatternChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const wrapRef = useRef<HTMLDivElement | null>(null);
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  const chartRef = useRef<IChartApi | null>(null);
  const candleSeriesRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const lineSeriesRef = useRef<ISeriesApi<"Line">[]>([]);

  const [activeTool, setActiveTool] = useState<string>("crosshair");
  const [loadStatus, setLoadStatus] = useState<string>(
    "Pan left on the chart to load older MT5 candles continuously. Fib: first click = 0%, second = 100%.",
  );

  const drawingsRef = useRef<Drawing[]>([]);
  const drawPtsRef = useRef<Point[]>([]);
  const loadingHistoryRef = useRef<boolean>(false);
  const historyExhaustedRef = useRef<boolean>(false);
  const activeToolRef = useRef<string>(activeTool);
  activeToolRef.current = activeTool;

  const redrawDrawings = useCallback(() => {
    const canvas = canvasRef.current;
    if (!canvas || !chartRef.current || !candleSeriesRef.current) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const priceToY = (price: number) =>
      candleSeriesRef.current?.priceToCoordinate(price);
    const timeToX = (time: any) =>
      chartRef.current?.timeScale().timeToCoordinate(time);

    // Render saved drawings
    for (const d of drawingsRef.current) {
      if (d.type === "trend" || d.type === "measure") {
        if (d.points.length >= 2) {
          const a = d.points[0],
            b = d.points[1];
          const x1 = timeToX(a.time),
            y1 = priceToY(a.price);
          const x2 = timeToX(b.time),
            y2 = priceToY(b.price);
          if (x1 != null && y1 != null && x2 != null && y2 != null) {
            ctx.strokeStyle = d.type === "measure" ? "#eab308" : "#60a5fa";
            ctx.lineWidth = 1.5;
            ctx.beginPath();
            ctx.moveTo(x1, y1);
            ctx.lineTo(x2, y2);
            ctx.stroke();

            if (d.type === "measure") {
              const pctDiff = a.price
                ? ((b.price - a.price) / Math.abs(a.price)) * 100
                : 0;
              ctx.fillStyle = "#eab308";
              ctx.font = "12px sans-serif";
              ctx.fillText(
                `${(b.price - a.price).toFixed(2)} (${pctDiff.toFixed(2)}%)`,
                (x1 + x2) / 2,
                (y1 + y2) / 2 - 6,
              );
            }
          }
        }
      } else if (d.type === "hline" && d.points[0]) {
        const y = priceToY(d.points[0].price);
        if (y != null) {
          ctx.strokeStyle = "#a78bfa";
          ctx.setLineDash([6, 4]);
          ctx.beginPath();
          ctx.moveTo(0, y);
          ctx.lineTo(canvas.width, y);
          ctx.stroke();
          ctx.setLineDash([]);
        }
      } else if (d.type === "fib" && d.points.length >= 2) {
        const p0 = d.points[0].price,
          p1 = d.points[1].price;
        const t0 = d.points[0].time,
          t1 = d.points[1].time;
        const xL = Math.min(timeToX(t0) ?? 0, timeToX(t1) ?? canvas.width);
        const xR = Math.max(timeToX(t0) ?? 0, timeToX(t1) ?? canvas.width);
        const left = Math.max(0, xL - 40);
        const right = Math.min(canvas.width, xR + 40);
        const width = right - left;

        const ys = FIB_LEVELS.map((lv) => {
          const price = p0 + (p1 - p0) * lv;
          return { lv, price, y: priceToY(price) };
        }).filter((r) => r.y != null);

        for (let i = 0; i < ys.length - 1; i++) {
          const yA = ys[i].y!;
          const yB = ys[i + 1].y!;
          const top = Math.min(yA, yB);
          const h = Math.abs(yB - yA);
          if (h >= 0.5) {
            ctx.fillStyle = FIB_FILL[i % FIB_FILL.length];
            ctx.fillRect(left, top, width, h);
          }
        }

        for (const { lv, price, y } of ys) {
          ctx.strokeStyle = "rgba(41, 98, 255, 0.85)";
          ctx.lineWidth = lv === 0 || lv === 1 ? 1.5 : 1;
          ctx.setLineDash(lv === 0 || lv === 1 ? [] : [4, 3]);
          ctx.beginPath();
          ctx.moveTo(left, y!);
          ctx.lineTo(right, y!);
          ctx.stroke();
          ctx.setLineDash([]);
          ctx.fillStyle = "#93c5fd";
          ctx.font = "11px sans-serif";
          ctx.fillText(
            `${(lv * 100).toFixed(1)}%  ${price.toFixed(2)}`,
            left + 4,
            y! - 3,
          );
        }

        // Segment line
        const x1 = timeToX(t0),
          y1 = priceToY(p0);
        const x2 = timeToX(t1),
          y2 = priceToY(p1);
        if (x1 != null && y1 != null && x2 != null && y2 != null) {
          ctx.strokeStyle = "#60a5fa";
          ctx.lineWidth = 1;
          ctx.beginPath();
          ctx.moveTo(x1, y1);
          ctx.lineTo(x2, y2);
          ctx.stroke();
        }
      }
    }

    // Single active point
    if (drawPtsRef.current.length === 1) {
      const p = drawPtsRef.current[0];
      const x = timeToX(p.time);
      const y = priceToY(p.price);
      if (x != null && y != null) {
        ctx.fillStyle = "#3b82f6";
        ctx.beginPath();
        ctx.arc(x, y, 4, 0, Math.PI * 2);
        ctx.fill();
      }
    }
  }, []);

  const layoutChart = useCallback(() => {
    const host = containerRef.current;
    const wrap = wrapRef.current;
    const canvas = canvasRef.current;
    if (!host || !chartRef.current || !canvas) return;

    const fs =
      typeof document !== "undefined" &&
      (document.fullscreenElement === wrap ||
        (document as any).webkitFullscreenElement === wrap);

    let w = Math.max(100, Math.floor((wrap || host).clientWidth));
    let h: number;

    if (fs && wrap) {
      const toolbar = wrap.querySelector(
        ".chart-toolbar",
      ) as HTMLElement | null;
      const th = toolbar ? toolbar.offsetHeight : 0;
      h = Math.max(200, Math.floor(wrap.clientHeight - th - 8));
      host.style.height = `${h}px`;
    } else {
      h = CHART_DEFAULT_HEIGHT;
      host.style.height = `${h}px`;
      host.style.minHeight = `${h}px`;
      host.style.maxHeight = `${h}px`;
      host.style.width = "100%";
      w = Math.max(100, Math.floor(host.clientWidth || w));
    }

    canvas.width = w;
    canvas.height = h;
    canvas.style.width = `${w}px`;
    canvas.style.height = `${h}px`;

    try {
      chartRef.current.applyOptions({ width: w, height: h });
    } catch (_) {}
    redrawDrawings();
  }, [redrawDrawings]);

  // Initialize chart
  useEffect(() => {
    const host = containerRef.current;
    if (!host) return;

    host.innerHTML = "";
    const chart = createChart(host, {
      width: Math.max(100, host.clientWidth || 800),
      height: CHART_DEFAULT_HEIGHT,
      layout: { background: { color: "#0b0e14" as any }, textColor: "#94a3b8" },
      grid: {
        vertLines: { color: "#1e293b" },
        horzLines: { color: "#1e293b" },
      },
      crosshair: { mode: CrosshairMode.Normal },
      rightPriceScale: { borderColor: "#334155" },
      timeScale: {
        borderColor: "#334155",
        timeVisible: true,
        secondsVisible: false,
        rightOffset: 8,
      },
      handleScroll: {
        mouseWheel: true,
        pressedMouseMove: true,
        horzTouchDrag: true,
      },
      handleScale: {
        axisPressedMouseMove: true,
        mouseWheel: true,
        pinch: true,
      },
    });

    const candleSeries = chart.addCandlestickSeries({
      upColor: "#22c55e",
      downColor: "#ef4444",
      borderVisible: false,
      wickUpColor: "#22c55e",
      wickDownColor: "#ef4444",
    });

    chartRef.current = chart;
    candleSeriesRef.current = candleSeries;

    const ro = new ResizeObserver(() => {
      layoutChart();
    });
    ro.observe(host);
    if (wrapRef.current) ro.observe(wrapRef.current);

    chart.timeScale().subscribeVisibleLogicalRangeChange(async (range) => {
      if (
        !range ||
        !onLoadOlder ||
        loadingHistoryRef.current ||
        historyExhaustedRef.current
      )
        return;
      if (range.from < 15 && candles.length > 0) {
        loadingHistoryRef.current = true;
        setLoadStatus("Loading older candles…");
        try {
          const older = await onLoadOlder(candles[0].time);
          if (!older || older.length === 0) {
            historyExhaustedRef.current = true;
            setLoadStatus("No more history on MT5 for this symbol.");
          } else {
            setLoadStatus(`${candles.length + older.length} candles loaded`);
          }
        } catch (e: any) {
          setLoadStatus(e.message || "Failed to load older candles");
        } finally {
          loadingHistoryRef.current = false;
        }
      }
      redrawDrawings();
    });

    chart.subscribeCrosshairMove(() => {
      redrawDrawings();
    });

    layoutChart();

    return () => {
      ro.disconnect();
      try {
        chart.remove();
      } catch (_) {}
      chartRef.current = null;
      candleSeriesRef.current = null;
    };
  }, []);

  // Update candles data
  useEffect(() => {
    if (!candleSeriesRef.current || !candles.length) return;
    candleSeriesRef.current.setData(
      candles.map((c) => ({
        time: c.time as any,
        open: c.open,
        high: c.high,
        low: c.low,
        close: c.close,
      })),
    );
    if (!selectedOccurrence) {
      chartRef.current?.timeScale().fitContent();
    }
    layoutChart();
  }, [candles, layoutChart]);

  // Render selected occurrence lines & markers
  useEffect(() => {
    if (!chartRef.current || !candleSeriesRef.current) return;

    // Clear old lines
    for (const s of lineSeriesRef.current) {
      try {
        chartRef.current.removeSeries(s);
      } catch (_) {}
    }
    lineSeriesRef.current = [];
    candleSeriesRef.current.setMarkers([]);

    if (!selectedOccurrence) return;

    // Draw lines
    const lines = selectedOccurrence.lines || [];
    for (const ln of lines) {
      const pts = (ln.points || [])
        .map((p) => ({ time: p.time as any, value: p.price }))
        .filter((p) => p.time != null && p.value != null);
      if (pts.length < 2) continue;

      const series = chartRef.current.addLineSeries({
        color: ln.color || "#ef4444",
        lineWidth: (ln.width as any) || 2,
        lineStyle: ln.style === "dashed" ? LineStyle.Dashed : LineStyle.Solid,
        lastValueVisible: false,
        priceLineVisible: false,
      });
      series.setData(pts);
      lineSeriesRef.current.push(series);
    }

    // Role markers
    const roleStyle: Record<string, { color: string; shape: any }> = {
      LEFT_PEAK: { color: "#22d3ee", shape: "circle" },
      RIGHT_PEAK: { color: "#22d3ee", shape: "circle" },
      NECKLINE: { color: "#f97316", shape: "circle" },
      BREAKOUT: { color: "#a78bfa", shape: "circle" },
    };
    const markers: any[] = [];
    for (const pt of selectedOccurrence.points || []) {
      if (pt.time == null || pt.price == null) continue;
      const st = roleStyle[pt.role || ""] || {
        color: "#e2e8f0",
        shape: "circle",
      };
      markers.push({
        time: pt.time as any,
        position:
          pt.role === "NECKLINE" || pt.role === "BREAKOUT"
            ? "belowBar"
            : "aboveBar",
        color: st.color,
        shape: st.shape,
        text: (pt.role || "").replace("_", " "),
      });
    }
    candleSeriesRef.current.setMarkers(markers);

    // Focus chart on occurrence
    const times: number[] = [];
    for (const ln of lines)
      for (const p of ln.points || []) if (p.time) times.push(p.time);
    for (const pt of selectedOccurrence.points || [])
      if (pt.time) times.push(pt.time);
    if (selectedOccurrence.confirmation_time)
      times.push(selectedOccurrence.confirmation_time);

    if (times.length > 0) {
      const pad = 3600 * 24;
      const lo = Math.min(...times) - pad;
      const hi = Math.max(...times) + pad;
      try {
        chartRef.current
          .timeScale()
          .setVisibleRange({ from: lo as any, to: hi as any });
      } catch (_) {
        chartRef.current.timeScale().fitContent();
      }
    }
  }, [selectedOccurrence]);

  // Canvas drawing event handlers
  const xyToTimePrice = (x: number, y: number) => {
    if (!chartRef.current || !candleSeriesRef.current)
      return { time: null, price: null };
    const time = chartRef.current.timeScale().coordinateToTime(x);
    const price = candleSeriesRef.current.coordinateToPrice(y);
    return { time, price };
  };

  const handleMouseDown = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (activeToolRef.current === "crosshair") return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const { time, price } = xyToTimePrice(
      e.clientX - rect.left,
      e.clientY - rect.top,
    );
    if (time == null || price == null) return;

    if (activeToolRef.current === "hline") {
      drawingsRef.current.push({ type: "hline", points: [{ time, price }] });
      redrawDrawings();
      return;
    }

    drawPtsRef.current = [{ time, price }];
  };

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (
      activeToolRef.current === "crosshair" ||
      drawPtsRef.current.length !== 1
    )
      return;
    redrawDrawings();
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const { time, price } = xyToTimePrice(
      e.clientX - rect.left,
      e.clientY - rect.top,
    );
    if (time == null || price == null) return;

    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const a = drawPtsRef.current[0];

    if (activeToolRef.current === "fib") {
      // preview fib
      const p0 = a.price,
        p1 = price;
      const t0 = a.time,
        t1 = time;
      const timeToX = (t: any) =>
        chartRef.current?.timeScale().timeToCoordinate(t);
      const priceToY = (p: number) =>
        candleSeriesRef.current?.priceToCoordinate(p);

      const xL = Math.min(timeToX(t0) ?? 0, timeToX(t1) ?? canvas.width);
      const xR = Math.max(timeToX(t0) ?? 0, timeToX(t1) ?? canvas.width);
      const left = Math.max(0, xL - 40);
      const right = Math.min(canvas.width, xR + 40);
      const width = right - left;

      const ys = FIB_LEVELS.map((lv) => {
        const pr = p0 + (p1 - p0) * lv;
        return { lv, price: pr, y: priceToY(pr) };
      }).filter((r) => r.y != null);

      for (let i = 0; i < ys.length - 1; i++) {
        const yA = ys[i].y!;
        const yB = ys[i + 1].y!;
        const top = Math.min(yA, yB);
        const h = Math.abs(yB - yA);
        if (h >= 0.5) {
          ctx.fillStyle = FIB_FILL[i % FIB_FILL.length];
          ctx.fillRect(left, top, width, h);
        }
      }
    } else {
      // preview line or measure
      const x1 = chartRef.current?.timeScale().timeToCoordinate(a.time);
      const y1 = candleSeriesRef.current?.priceToCoordinate(a.price);
      const x2 = chartRef.current?.timeScale().timeToCoordinate(time);
      const y2 = candleSeriesRef.current?.priceToCoordinate(price);
      if (x1 != null && y1 != null && x2 != null && y2 != null) {
        ctx.strokeStyle =
          activeToolRef.current === "measure" ? "#eab308" : "#60a5fa";
        ctx.lineWidth = 1.5;
        ctx.beginPath();
        ctx.moveTo(x1, y1);
        ctx.lineTo(x2, y2);
        ctx.stroke();
      }
    }
  };

  const handleMouseUp = (e: React.MouseEvent<HTMLCanvasElement>) => {
    if (
      activeToolRef.current === "crosshair" ||
      drawPtsRef.current.length !== 1
    )
      return;
    const canvas = canvasRef.current;
    if (!canvas) return;
    const rect = canvas.getBoundingClientRect();
    const { time, price } = xyToTimePrice(
      e.clientX - rect.left,
      e.clientY - rect.top,
    );
    if (time == null || price == null) {
      drawPtsRef.current = [];
      return;
    }

    drawingsRef.current.push({
      type: activeToolRef.current,
      points: [drawPtsRef.current[0], { time, price }],
    });
    drawPtsRef.current = [];
    redrawDrawings();
  };

  const handleClearDraw = () => {
    drawingsRef.current = [];
    drawPtsRef.current = [];
    redrawDrawings();
  };

  const handleFit = () => {
    chartRef.current?.timeScale().fitContent();
  };

  const toggleFullscreen = () => {
    const wrap = wrapRef.current;
    if (!wrap) return;
    if (!document.fullscreenElement) {
      wrap.requestFullscreen?.();
    } else {
      document.exitFullscreen?.();
    }
  };

  const titleText = selectedOccurrence
    ? `${selectedOccurrence.symbol || symbol} · ${selectedOccurrence.timeframe || timeframe} · ${selectedOccurrence.pattern}`
    : "Chart";

  return (
    <section className="card chart-panel">
      <div className="panel-head">
        <h2 id="pat-chart-title">{titleText}</h2>
      </div>

      <div ref={wrapRef} className="chart-wrap">
        <div className="tools chart-toolbar">
          <button
            type="button"
            onClick={() => setActiveTool("crosshair")}
            className={`tool ${activeTool === "crosshair" ? "active" : ""}`}
            title="Crosshair / pan / zoom"
          >
            Cross
          </button>
          <button
            type="button"
            onClick={() => setActiveTool("trend")}
            className={`tool ${activeTool === "trend" ? "active" : ""}`}
            title="Trend line"
          >
            Trend
          </button>
          <button
            type="button"
            onClick={() => setActiveTool("hline")}
            className={`tool ${activeTool === "hline" ? "active" : ""}`}
            title="Horizontal line"
          >
            H-Line
          </button>
          <button
            type="button"
            onClick={() => setActiveTool("fib")}
            className={`tool ${activeTool === "fib" ? "active" : ""}`}
            title="Fibonacci retracement"
          >
            Fib
          </button>
          <button
            type="button"
            onClick={() => setActiveTool("measure")}
            className={`tool ${activeTool === "measure" ? "active" : ""}`}
            title="Measure"
          >
            Measure
          </button>
          <button
            type="button"
            onClick={handleClearDraw}
            className="tool"
            title="Clear drawings"
          >
            Clear
          </button>
          <button
            type="button"
            onClick={handleFit}
            className="tool"
            title="Fit content"
          >
            Fit
          </button>
          <button
            type="button"
            onClick={toggleFullscreen}
            className="tool"
            title="Fullscreen"
          >
            Fullscreen
          </button>
        </div>

        <div className="relative">
          <div ref={containerRef} className="chart-host"></div>
          <canvas
            ref={canvasRef}
            className="draw-layer"
            onMouseDown={handleMouseDown}
            onMouseMove={handleMouseMove}
            onMouseUp={handleMouseUp}
            style={{
              pointerEvents: activeTool === "crosshair" ? "none" : "auto",
            }}
          />
        </div>
      </div>

      <div className="muted mt-1.5 text-xs">{loadStatus}</div>

      <div className="detail muted">
        {selectedOccurrence ? (
          <div>
            <strong>{selectedOccurrence.pattern}</strong>{" "}
            {selectedOccurrence.direction || ""} · confidence{" "}
            {selectedOccurrence.confidence ?? "—"} · status{" "}
            {selectedOccurrence.status || "—"}
            {selectedOccurrence.outcome && (
              <>
                {" "}
                · outcome <strong>{selectedOccurrence.outcome}</strong>
              </>
            )}
            {selectedOccurrence.r_multiple != null && (
              <> · R {selectedOccurrence.r_multiple}</>
            )}
            {selectedOccurrence.target != null && (
              <> · target {Number(selectedOccurrence.target).toFixed(4)}</>
            )}
            {selectedOccurrence.invalidation != null && (
              <>
                {" "}
                · invalidation{" "}
                {Number(selectedOccurrence.invalidation).toFixed(4)}
              </>
            )}
          </div>
        ) : (
          "Select an occurrence to focus the chart and draw red pattern lines."
        )}
      </div>
    </section>
  );
}
