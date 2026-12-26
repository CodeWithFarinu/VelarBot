"use client";

import React, { useState, useEffect, useRef, useCallback } from "react";
import { get } from "../../lib/api";
import { AnalyticsReport } from "../../lib/types";
import AnalyticsFilters from "../analytics/AnalyticsFilters";
import AnalyticsKpis from "../analytics/AnalyticsKpis";
import EquityChart from "../analytics/EquityChart";
import DailyPnlChart from "../analytics/DailyPnlChart";
import BreakdownSection from "../analytics/BreakdownSection";
import TradesPaginationTable from "../analytics/TradesPaginationTable";

export default function AnalyticsView() {
  const [report, setReport] = useState<AnalyticsReport | null>(null);
  const [filters, setFilters] = useState<Record<string, any>>({
    preset: "90d",
  });
  const [error, setError] = useState<string | null>(null);
  const seqRef = useRef<number>(0);

  const loadReport = useCallback(async (params: Record<string, any>) => {
    const currentSeq = ++seqRef.current;
    setError(null);
    try {
      const data = await get<AnalyticsReport>("analytics/report", params);
      if (currentSeq !== seqRef.current) return;
      setReport(data);
    } catch (e: any) {
      if (currentSeq !== seqRef.current) return;
      setError(e.message || "Failed to load analytics report");
    }
  }, []);

  useEffect(() => {
    loadReport(filters);
    const interval = setInterval(() => {
      loadReport(filters);
    }, 60000);
    return () => clearInterval(interval);
  }, [filters, loadReport]);

  const handleFilterChange = (newParams: Record<string, any>) => {
    setFilters(newParams);
  };

  return (
    <div className="space-y-6">
      {/* Filters bar */}
      <AnalyticsFilters
        options={report?.options}
        brokerTime={report?.broker_time}
        error={error}
        onChange={handleFilterChange}
      />

      {/* KPI Groups: Performance, Risk, Activity & Costs */}
      <AnalyticsKpis summary={report?.summary} account={report?.account} />

      {/* Balance curve line chart & Daily P/L bar chart */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-8">
          <EquityChart points={report?.equity} />
        </div>
        <div className="lg:col-span-4">
          <DailyPnlChart days={report?.daily} />
        </div>
      </section>

      {/* Breakdown by symbol, strategy, direction, etc. */}
      <BreakdownSection breakdowns={report?.breakdowns} />

      {/* Paginated sortable closed trades table */}
      <TradesPaginationTable filters={filters} />
    </div>
  );
}
