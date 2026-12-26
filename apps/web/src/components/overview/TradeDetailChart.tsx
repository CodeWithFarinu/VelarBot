"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  createChart,
  IChartApi,
  ISeriesApi,
  LineStyle,
  CrosshairMode,
  SeriesMarker,
  Time,
} from "lightweight-charts";
import { get } from "../../lib/api";

interface TradeDetailChartProps {
  symbol: string;
  direction: string;
  entryPrice?: number | null;
  exitPrice?: number | null;
  openTime?: string | null;
  closeTime: string;
  strategy?: string;
  ticket?: number;
  pnl: number;
}

interface ChartCandle {
  time: number;
  open: number;
  high: number;
  low: number;
  close: number;
  volume?: number;
}

interface LinePoint {
  time: number;
  value: number;
}

interface TradeChartResponse {
  ok: boolean;
  symbol: string;
  direction: string;
  strategy: string;
  ticket?: number;
  candles: ChartCandle[];
  ema10: LinePoint[];
  ema20: LinePoint[];
  ema50: LinePoint[];
  markers: any[];
  levels: {
    entry: number;
    exit: number;
    stop_loss: number;
    take_profit: number;
  };
  summary: {
    pnl: number;
    is_win: boolean;
    confluence: string;
    diagnosis: string;
  };
}

export default function TradeDetailChart({
  symbol,
  direction,
  entryPrice,
  exitPrice,
  openTime,
  closeTime,
  strategy = "TrendFollowing",
  ticket,
  pnl,
}: TradeDetailChartProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const [loading, setLoading] = useState(true);
  const [chartData, setChartData] = useState<TradeChartResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let isMounted = true;
    setLoading(true);
    setError(null);

    get<TradeChartResponse>("analytics/trade-chart", {
      symbol,
      direction,
      entry_price: entryPrice,
      exit_price: exitPrice,
      open_time: openTime || undefined,
      close_time: closeTime,
      strategy,
      ticket,
    })
      .then((data) => {
        if (isMounted) {
          setChartData(data);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (isMounted) {
          setError(err.message || "Failed to load candle chart");
          setLoading(false);
        }
      });

    return () => {
      isMounted = false;
    };
  }, [
    symbol,
    direction,
    entryPrice,
    exitPrice,
    openTime,
    closeTime,
    strategy,
    ticket,
  ]);

  useEffect(() => {
    if (!containerRef.current || !chartData || chartData.candles.length === 0)
      return;

    // Clean up previous chart if any
    if (chartRef.current) {
      chartRef.current.remove();
      chartRef.current = null;
    }

    const chart = createChart(containerRef.current, {
      width: containerRef.current.clientWidth,
      height: 320,
      layout: {
        background: { color: "#090d16" },
        textColor: "#94a3b8",
        fontSize: 11,
      },
      grid: {
        vertLines: { color: "rgba(51, 65, 85, 0.25)" },
        horzLines: { color: "rgba(51, 65, 85, 0.25)" },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
      },
      timeScale: {
        timeVisible: true,
        secondsVisible: false,
        borderColor: "#1e293b",
      },
      rightPriceScale: {
        borderColor: "#1e293b",
        scaleMargins: {
          top: 0.15,
          bottom: 0.15,
        },
      },
    });

    chartRef.current = chart;

    // 1. Candlestick Series
    const candleSeries = chart.addCandlestickSeries({
      upColor: "#10b981",
      downColor: "#f43f5e",
      borderUpColor: "#10b981",
      borderDownColor: "#f43f5e",
      wickUpColor: "#10b981",
      wickDownColor: "#f43f5e",
    });

    const formattedCandles = chartData.candles.map((c) => ({
      time: c.time as Time,
      open: c.open,
      high: c.high,
      low: c.low,
      close: c.close,
    }));

    candleSeries.setData(formattedCandles);

    // 2. Technical Indicator Lines: EMA 10, EMA 20, EMA 50
    if (chartData.ema10 && chartData.ema10.length > 0) {
      const ema10Series = chart.addLineSeries({
        color: "#f59e0b",
        lineWidth: 1,
        title: "EMA 10",
        priceLineVisible: false,
      });
      ema10Series.setData(
        chartData.ema10.map((p) => ({ time: p.time as Time, value: p.value })),
      );
    }

    if (chartData.ema20 && chartData.ema20.length > 0) {
      const ema20Series = chart.addLineSeries({
        color: "#38bdf8",
        lineWidth: 1,
        title: "EMA 20",
        priceLineVisible: false,
      });
      ema20Series.setData(
        chartData.ema20.map((p) => ({ time: p.time as Time, value: p.value })),
      );
    }

    if (chartData.ema50 && chartData.ema50.length > 0) {
      const ema50Series = chart.addLineSeries({
        color: "#a855f7",
        lineWidth: 2,
        title: "EMA 50",
        priceLineVisible: false,
      });
      ema50Series.setData(
        chartData.ema50.map((p) => ({ time: p.time as Time, value: p.value })),
      );
    }

    // 3. Trade Entry, Exit, SL, TP Price Lines
    if (chartData.levels) {
      if (chartData.levels.entry) {
        candleSeries.createPriceLine({
          price: chartData.levels.entry,
          color: "#38bdf8",
          lineWidth: 1,
          lineStyle: LineStyle.Dashed,
          axisLabelVisible: true,
          title: `ENTRY (${direction})`,
        });
      }
      if (chartData.levels.take_profit) {
        candleSeries.createPriceLine({
          price: chartData.levels.take_profit,
          color: "#10b981",
          lineWidth: 1,
          lineStyle: LineStyle.Dotted,
          axisLabelVisible: true,
          title: "TP",
        });
      }
      if (chartData.levels.stop_loss) {
        candleSeries.createPriceLine({
          price: chartData.levels.stop_loss,
          color: "#f43f5e",
          lineWidth: 1,
          lineStyle: LineStyle.Dotted,
          axisLabelVisible: true,
          title: "SL",
        });
      }
    }

    // 4. Trade Markers (Entry & Exit Points)
    if (chartData.markers && chartData.markers.length > 0) {
      const seriesMarkers: SeriesMarker<Time>[] = chartData.markers.map(
        (m) => ({
          time: m.time as Time,
          position: m.position,
          color: m.color,
          shape: m.shape,
          text: m.text,
        }),
      );
      candleSeries.setMarkers(seriesMarkers);
    }

    chart.timeScale().fitContent();

    const handleResize = () => {
      if (containerRef.current && chartRef.current) {
        chartRef.current.applyOptions({
          width: containerRef.current.clientWidth,
        });
      }
    };

    window.addEventListener("resize", handleResize);

    return () => {
      window.removeEventListener("resize", handleResize);
      if (chartRef.current) {
        chartRef.current.remove();
        chartRef.current = null;
      }
    };
  }, [chartData, direction]);

  return (
    <div className="bg-slate-950/80 border border-bordercol rounded-xl p-4 flex flex-col space-y-3">
      {/* Chart Top Header & Technical Indicator Legend */}
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-bordercol/50 text-xs">
        <div className="flex items-center space-x-2">
          <i className="fa-solid fa-chart-candlestick text-blue-400"></i>
          <span className="font-semibold text-slate-200">
            {symbol} M5 Trade Execution Chart
          </span>
          <span className="text-[10px] text-slate-400 font-mono">
            ({direction} &bull; {strategy})
          </span>
        </div>

        {/* Indicator Legend Pills */}
        <div className="flex flex-wrap items-center gap-2 text-[10px] font-mono">
          <span className="flex items-center space-x-1 text-amber-400">
            <span className="w-2 h-2 rounded-full bg-amber-400"></span>
            <span>EMA 10</span>
          </span>
          <span className="flex items-center space-x-1 text-sky-400">
            <span className="w-2 h-2 rounded-full bg-sky-400"></span>
            <span>EMA 20</span>
          </span>
          <span className="flex items-center space-x-1 text-purple-400">
            <span className="w-2 h-2 rounded-full bg-purple-400"></span>
            <span>EMA 50</span>
          </span>
          <span className="flex items-center space-x-1 text-emerald-400">
            <span className="w-2 h-0.5 bg-emerald-400"></span>
            <span>TP</span>
          </span>
          <span className="flex items-center space-x-1 text-rose-400">
            <span className="w-2 h-0.5 bg-rose-400"></span>
            <span>SL</span>
          </span>
        </div>
      </div>

      {/* Chart Canvas Area */}
      <div className="relative w-full h-[320px] rounded-lg overflow-hidden bg-[#090d16]">
        {loading && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-slate-950/80 backdrop-blur-sm">
            <div className="flex flex-col items-center space-y-2 text-slate-400 text-xs">
              <i className="fa-solid fa-circle-notch fa-spin text-blue-500 text-lg"></i>
              <span>Loading pictorial trade candles &amp; indicators...</span>
            </div>
          </div>
        )}

        {error && (
          <div className="absolute inset-0 z-10 flex items-center justify-center bg-slate-950/90 text-rose-400 text-xs p-4 text-center">
            <i className="fa-solid fa-triangle-exclamation mr-2"></i>
            <span>{error}</span>
          </div>
        )}

        <div ref={containerRef} className="w-full h-full" />
      </div>

      {/* Technical Narrative & Confluence Explanation */}
      {chartData && (
        <div className="p-3 bg-slate-900/60 rounded-lg border border-bordercol/40 text-[11px] space-y-1.5">
          <div className="flex items-center justify-between text-slate-300">
            <span className="font-semibold text-cyan-300 flex items-center space-x-1">
              <i className="fa-solid fa-compass-drafting text-cyan-400"></i>
              <span>Technical Indicator Setup:</span>
            </span>
            <span
              className={`font-bold ${
                pnl > 0
                  ? "text-emerald-400"
                  : pnl < 0
                    ? "text-rose-400"
                    : "text-slate-400"
              }`}
            >
              {pnl > 0 ? "WIN" : pnl < 0 ? "LOSS" : "BREAKEVEN"}
            </span>
          </div>
          <p className="text-slate-300 leading-relaxed">
            {chartData.summary.confluence}. Price entered at{" "}
            <strong className="text-white font-mono">
              {chartData.levels.entry}
            </strong>{" "}
            and exited at{" "}
            <strong className="text-white font-mono">
              {chartData.levels.exit}
            </strong>
            . {chartData.summary.diagnosis}
          </p>
        </div>
      )}
    </div>
  );
}
