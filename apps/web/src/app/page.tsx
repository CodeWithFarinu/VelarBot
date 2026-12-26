"use client";

import React from "react";
import { useNavigation } from "../context/NavigationContext";
import OverviewView from "../components/views/OverviewView";
import AnalyticsView from "../components/views/AnalyticsView";
import PatternsView from "../components/views/PatternsView";
import BacktestView from "../components/views/BacktestView";
import IntelligenceView from "../components/views/IntelligenceView";
import StocksView from "../components/views/StocksView";
import LoginModal from "../components/views/LoginModal";

export default function SinglePageApp() {
  const { activeTab } = useNavigation();

  return (
    <>
      {/* Overview tab */}
      <div className={activeTab === "overview" ? "block space-y-6" : "hidden"}>
        <OverviewView />
      </div>

      {/* Analytics tab */}
      <div className={activeTab === "analytics" ? "block space-y-6" : "hidden"}>
        <AnalyticsView />
      </div>

      {/* Patterns tab */}
      <div className={activeTab === "patterns" ? "block" : "hidden"}>
        <PatternsView />
      </div>

      {/* Backtest tab */}
      <div className={activeTab === "backtest" ? "block space-y-6" : "hidden"}>
        <BacktestView />
      </div>

      {/* Intelligence tab */}
      <div
        className={activeTab === "intelligence" ? "block space-y-6" : "hidden"}
      >
        <IntelligenceView />
      </div>

      {/* Stocks & NGX Portfolio tab */}
      <div className={activeTab === "stocks" ? "block space-y-6" : "hidden"}>
        <StocksView />
      </div>

      {/* In-place password authentication modal (never causes page reload) */}
      <LoginModal />
    </>
  );
}
