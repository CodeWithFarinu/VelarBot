"use client";

import React from "react";
import { useBotState } from "../../hooks/useBotState";
import SessionBar from "../overview/SessionBar";
import PropFirmGuardianCard from "../overview/PropFirmGuardianCard";
import WalletCommandCenter from "../overview/WalletCommandCenter";
import MarketRadar from "../overview/MarketRadar";
import MultiAgentDebateInspector from "../overview/MultiAgentDebateInspector";
import StrategyControls from "../overview/StrategyControls";
import OpenPositionsTable from "../overview/OpenPositionsTable";
import TradeHistoryTable from "../overview/TradeHistoryTable";
import TerminalLogs from "../overview/TerminalLogs";

export default function OverviewView() {
  const {
    state,
    connectionLost,
    pendingAction,
    executeAction,
    togglePause,
    refresh,
  } = useBotState({ lite: false });

  const isRunning = Boolean(state?.running);
  const isPaused = Boolean(state?.paused);
  const isBusy = pendingAction !== null;

  return (
    <div className="space-y-6">
      {/* Live global Forex sessions bar & UTC timing */}
      <SessionBar />

      {/* Prop Firm Challenge Guardian Shield */}
      <PropFirmGuardianCard />

      {/* Unified Institutional Wallet & Bot Command Center */}
      <WalletCommandCenter
        state={state}
        isRunning={isRunning}
        isPaused={isPaused}
        isBusy={isBusy}
        onStart={() => executeAction("start")}
        onStop={() => executeAction("stop")}
        onTogglePause={togglePause}
      />

      {/* Multi-Agent Adversarial Debate & Qlib Alpha Engine */}
      <MultiAgentDebateInspector />

      {/* Multi-pair live trend radar & scalp scanner across major pairs */}
      <MarketRadar isRunning={isRunning} />

      {/* Strategy and fundamental regime controls */}
      <StrategyControls
        initialConfig={state?.strategies}
        availableStrategies={state?.available_strategies}
        initialRegime={state?.regime}
        isRunning={isRunning}
      />

      {/* Main two-column dashboard grid: Active Trades / History + Terminal Logs */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-7 space-y-6">
          <OpenPositionsTable
            positions={state?.positions}
            onRefresh={refresh}
          />
          <TradeHistoryTable history={state?.history} />
        </div>

        <div className="lg:col-span-5 flex flex-col">
          <TerminalLogs isRunning={isRunning} />
        </div>
      </div>
    </div>
  );
}
