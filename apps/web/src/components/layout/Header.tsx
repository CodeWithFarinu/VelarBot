"use client";

import React, { useEffect, useState } from "react";
import { useBotState } from "../../hooks/useBotState";
import { useUI } from "../../context/UIContext";
import { useNavigation } from "../../context/NavigationContext";
import { post } from "../../lib/api";

const BTN =
  "px-3 py-1.5 rounded-md text-xs font-semibold transition-all border flex items-center space-x-1.5";

export default function Header() {
  const { activeTab, setActiveTab } = useNavigation();
  const {
    state,
    connectionLost,
    pendingAction,
    executeAction,
    togglePause,
    logout,
  } = useBotState({ lite: activeTab === "analytics" });
  const { toast } = useUI();

  const [installPrompt, setInstallPrompt] = useState<any>(null);
  const [alertsEnabled, setAlertsEnabled] = useState<boolean>(false);

  useEffect(() => {
    const handler = (e: any) => {
      e.preventDefault();
      setInstallPrompt(e);
    };
    window.addEventListener("beforeinstallprompt", handler);
    return () => window.removeEventListener("beforeinstallprompt", handler);
  }, []);

  const handleInstall = async () => {
    if (!installPrompt) return;
    installPrompt.prompt();
    const { outcome } = await installPrompt.userChoice;
    if (outcome === "accepted") setInstallPrompt(null);
  };

  const handleTestAlert = async () => {
    const res = await post<any>("push/test");
    toast(
      res.sent ? "Test alert sent!" : res.error || "No subscribers",
      !res.error,
    );
  };

  const handleToggleAlerts = async () => {
    if (!("Notification" in window)) {
      toast("Notifications not supported in this browser", false);
      return;
    }
    const perm = await Notification.requestPermission();
    if (perm === "granted") {
      setAlertsEnabled(true);
      toast("Alerts enabled on this device!");
    } else {
      setAlertsEnabled(false);
      toast("Notification permission was denied", false);
    }
  };

  const known = !!state && !connectionLost;
  const running = known && state.running;
  const paused = known && state.paused;
  const busy = pendingAction !== null || !known;
  const hbAge = state?.hb_age;
  const stale = running && hbAge != null && hbAge > 90;

  // Status pill config
  let pillText = "Connecting...";
  let pillDot = "bg-slate-500 animate-pulse";
  let pillContainer = "bg-slate-900/80 border-bordercol";

  if (connectionLost) {
    pillText = "cannot reach control.py (connection lost)";
    pillDot = "bg-rose-500 animate-ping";
    pillContainer = "bg-rose-950/50 border-rose-500/40";
  } else if (state) {
    const baseText = state.running
      ? state.paused
        ? "PAUSED"
        : "RUNNING"
      : "STOPPED";
    pillText = baseText + (hbAge != null ? ` · heartbeat ${hbAge}s ago` : "");

    if (!state.running || stale) {
      pillDot = "bg-rose-500";
      pillContainer = "bg-rose-950/30 border-rose-500/30";
    } else if (state.paused) {
      pillDot = "bg-amber-500 animate-pulse";
      pillContainer = "bg-amber-950/30 border-amber-500/30";
    } else {
      pillDot = "bg-emerald-500 animate-pulse";
      pillContainer = "bg-emerald-950/30 border-emerald-500/30";
    }
  }

  const isPending = (act: string) => pendingAction === act;

  return (
    <header className="bg-cardbg border-b border-bordercol sticky top-0 z-40 px-4 lg:px-8 py-3.5 flex flex-wrap items-center justify-between gap-4 shadow-lg">
      {/* Brand logo & title */}
      <div className="flex items-center space-x-3">
        <img
          src="/icons/icon-192.png"
          alt="VelarBot logo"
          className="w-11 h-11 rounded-xl border border-blue-500/30 shadow-inner object-cover"
        />
        <div>
          <div className="flex items-center space-x-2">
            <h1 className="font-bold text-lg tracking-tight text-white">
              {state?.app || "VelarBot"}
            </h1>
            <span className="text-xs bg-blue-500/20 text-blue-400 font-semibold px-2 py-0.5 rounded border border-blue-500/30">
              v{state?.version || "2.1.0"}
            </span>
            <span
              className="w-2 h-2 rounded-full bg-emerald-500 animate-pulse"
              title="Live"
            ></span>
          </div>
          <p className="text-xs text-slate-400">
            Algorithmic Trading &amp; Execution Engine
          </p>
        </div>
      </div>

      {/* Navigation tabs - Instant Single Page Transitions */}
      <nav className="flex items-center space-x-1 bg-slate-900/60 p-1 rounded-lg border border-bordercol">
        <button
          type="button"
          onClick={() => setActiveTab("overview")}
          className={`${BTN} ${
            activeTab === "overview"
              ? "bg-blue-600 text-white border-blue-500"
              : "text-slate-300 border-transparent hover:bg-slate-800"
          }`}
        >
          <i className="fa-solid fa-gauge"></i>
          <span>Overview</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("analytics")}
          className={`${BTN} ${
            activeTab === "analytics"
              ? "bg-blue-600 text-white border-blue-500"
              : "text-slate-300 border-transparent hover:bg-slate-800"
          }`}
        >
          <i className="fa-solid fa-chart-line"></i>
          <span>Analytics</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("patterns")}
          className={`${BTN} ${
            activeTab === "patterns"
              ? "bg-blue-600 text-white border-blue-500"
              : "text-slate-300 border-transparent hover:bg-slate-800"
          }`}
        >
          <i className="fa-solid fa-shapes"></i>
          <span>Patterns</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("backtest")}
          className={`${BTN} ${
            activeTab === "backtest"
              ? "bg-blue-600 text-white border-blue-500"
              : "text-slate-300 border-transparent hover:bg-slate-800"
          }`}
        >
          <i className="fa-solid fa-flask-vial"></i>
          <span>Backtest Lab</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("intelligence")}
          className={`${BTN} ${
            activeTab === "intelligence"
              ? "bg-blue-600 text-white border-blue-500"
              : "text-slate-300 border-transparent hover:bg-slate-800"
          }`}
        >
          <i className="fa-solid fa-brain"></i>
          <span>Intelligence</span>
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("stocks")}
          className={`${BTN} ${
            activeTab === "stocks"
              ? "bg-blue-600 text-white border-blue-500"
              : "text-slate-300 border-transparent hover:bg-slate-800"
          }`}
        >
          <i className="fa-solid fa-arrow-trend-up text-emerald-400"></i>
          <span>Stocks &amp; NGX</span>
        </button>
      </nav>

      {/* Status pill & Controls */}
      <div className="flex flex-wrap items-center gap-3">
        {/* Status pill */}
        <div
          className={`flex items-center space-x-2 px-3 py-1.5 rounded-lg border shadow-sm ${pillContainer}`}
        >
          <span className={`w-2.5 h-2.5 rounded-full ${pillDot}`}></span>
          <span className="text-xs font-medium tracking-wide text-slate-300">
            {pillText}
          </span>
        </div>

        {/* Engine action buttons */}
        <div className="flex items-center space-x-2 bg-slate-900/60 p-1 rounded-lg border border-bordercol">
          {/* Start */}
          <button
            type="button"
            onClick={() => executeAction("start")}
            disabled={busy || running}
            title="Start Bot"
            style={{
              opacity: isPending("start") ? 0.85 : busy || running ? 0.4 : 1,
              pointerEvents: busy || running ? "none" : "auto",
            }}
            className={`${BTN} bg-emerald-600/20 text-emerald-400 hover:bg-emerald-600 hover:text-white border-emerald-500/30`}
          >
            <i
              className={
                isPending("start")
                  ? "fa-solid fa-spinner animate-spin"
                  : "fa-solid fa-play"
              }
            ></i>
            <span>{isPending("start") ? "Starting..." : "Start"}</span>
          </button>

          {/* Stop */}
          <button
            type="button"
            onClick={() => executeAction("stop")}
            disabled={busy || !running}
            title="Stop Bot"
            style={{
              opacity: isPending("stop") ? 0.85 : busy || !running ? 0.4 : 1,
              pointerEvents: busy || !running ? "none" : "auto",
            }}
            className={`${BTN} bg-rose-600/20 text-rose-400 hover:bg-rose-600 hover:text-white border-rose-500/30`}
          >
            <i
              className={
                isPending("stop")
                  ? "fa-solid fa-spinner animate-spin"
                  : "fa-solid fa-stop"
              }
            ></i>
            <span>{isPending("stop") ? "Stopping..." : "Stop"}</span>
          </button>

          {/* Restart */}
          <button
            type="button"
            onClick={() => executeAction("restart")}
            disabled={busy || !running}
            title="Restart Bot"
            style={{
              opacity: isPending("restart") ? 0.85 : busy || !running ? 0.4 : 1,
              pointerEvents: busy || !running ? "none" : "auto",
            }}
            className={`${BTN} bg-amber-600/20 text-amber-400 hover:bg-amber-600 hover:text-white border-amber-500/30`}
          >
            <i
              className={
                isPending("restart")
                  ? "fa-solid fa-spinner animate-spin"
                  : "fa-solid fa-rotate-right"
              }
            ></i>
            <span>{isPending("restart") ? "Restarting..." : "Restart"}</span>
          </button>

          {/* Pause / Resume */}
          <button
            type="button"
            onClick={togglePause}
            disabled={busy || !(running || paused)}
            title="Pause / Resume new entries"
            style={{
              opacity:
                isPending("pause") || isPending("resume")
                  ? 0.85
                  : busy || !(running || paused)
                    ? 0.4
                    : 1,
              pointerEvents: busy || !(running || paused) ? "none" : "auto",
            }}
            className={`${BTN} ${
              paused
                ? "bg-amber-600/20 text-amber-400 hover:bg-amber-600 hover:text-white border-amber-500/30"
                : "bg-slate-800 text-slate-300 hover:bg-slate-700 border-bordercol"
            }`}
          >
            <i
              className={
                isPending("pause") || isPending("resume")
                  ? "fa-solid fa-spinner animate-spin"
                  : paused
                    ? "fa-solid fa-play"
                    : "fa-solid fa-pause"
              }
            ></i>
            <span>
              {isPending("pause")
                ? "Pausing..."
                : isPending("resume")
                  ? "Resuming..."
                  : paused
                    ? "Resume"
                    : "Pause"}
            </span>
          </button>

          {/* Logout */}
          {state?.auth && (
            <button
              type="button"
              onClick={logout}
              disabled={pendingAction !== null}
              title="Logout"
              className={`${BTN} bg-slate-800 text-slate-300 hover:bg-slate-700 border-bordercol`}
            >
              <i className="fa-solid fa-right-from-bracket"></i>
              <span>Logout</span>
            </button>
          )}
        </div>

        {/* PWA & Notification buttons */}
        <div className="flex items-center space-x-2 bg-slate-900/60 p-1 rounded-lg border border-bordercol">
          <button
            type="button"
            onClick={handleToggleAlerts}
            title="Enable / disable push notifications"
            className={`${BTN} bg-slate-800 text-slate-300 hover:bg-slate-700 border-bordercol`}
          >
            <i className="fa-regular fa-bell"></i>
            <span>{alertsEnabled ? "Alerts enabled" : "Enable alerts"}</span>
          </button>
          <button
            type="button"
            onClick={handleTestAlert}
            title="Send a test notification"
            className={`${BTN} bg-slate-800 text-slate-300 hover:bg-slate-700 border-bordercol`}
          >
            <i className="fa-solid fa-paper-plane"></i>
            <span>Test</span>
          </button>
          {installPrompt && (
            <button
              type="button"
              onClick={handleInstall}
              title="Install as an app"
              className={`${BTN} bg-blue-600/20 text-blue-400 hover:bg-blue-600 hover:text-white border-blue-500/30`}
            >
              <i className="fa-solid fa-download"></i>
              <span>Install</span>
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
