"use client";

import React, { useState, useEffect } from "react";
import { get, post } from "../../lib/api";
import { useUI } from "../../context/UIContext";

interface StrategyControlsProps {
  initialConfig?: any;
  availableStrategies?: string[];
  initialRegime?: any;
  isRunning?: boolean;
}

export default function StrategyControls({
  initialConfig,
  availableStrategies = [],
  initialRegime,
  isRunning = false,
}: StrategyControlsProps) {
  const { toast } = useUI();
  const [strategies, setStrategies] = useState<string[]>(availableStrategies);
  const [enabledMap, setEnabledMap] = useState<Record<string, boolean>>({});
  const [fundWeight, setFundWeight] = useState<number>(0.35);
  const [minScore, setMinScore] = useState<number>(0.15);
  const [regimeScore, setRegimeScore] = useState<number>(0.0);
  const [riskOn, setRiskOn] = useState<number>(0.5);
  const [saving, setSaving] = useState<boolean>(false);

  const fetchStrategyData = async () => {
    try {
      const data = await get<any>("strategies");
      if (data.available) setStrategies(data.available);
      if (data.config) {
        setFundWeight(data.config.fundamental_weight ?? 0.35);
        setMinScore(data.config.min_regime_score ?? 0.15);
        if (data.config.global_enabled) {
          setEnabledMap(data.config.global_enabled);
        }
      }
      if (data.regime) {
        setRegimeScore(data.regime.score ?? 0);
        setRiskOn(data.regime.risk_on ?? 0.5);
      }
    } catch (_) {
      // transient
    }
  };

  useEffect(() => {
    if (initialConfig) {
      setFundWeight(initialConfig.fundamental_weight ?? 0.35);
      setMinScore(initialConfig.min_regime_score ?? 0.15);
      if (initialConfig.global_enabled) {
        setEnabledMap(initialConfig.global_enabled);
      }
    }
    if (availableStrategies.length > 0) {
      setStrategies(availableStrategies);
    }
    if (initialRegime) {
      setRegimeScore(initialRegime.score ?? 0);
      setRiskOn(initialRegime.risk_on ?? 0.5);
    }
    fetchStrategyData();
    if (!isRunning) return;

    const interval = setInterval(fetchStrategyData, 30000);
    return () => clearInterval(interval);
  }, [initialConfig, availableStrategies, initialRegime, isRunning]);

  const handleToggle = (name: string) => {
    setEnabledMap((prev) => ({
      ...prev,
      [name]: prev[name] === false ? true : false,
    }));
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const res = await post<any>("strategies", {
        global_enabled: enabledMap,
        fundamental_weight: fundWeight,
        min_regime_score: minScore,
      });
      toast(res.ok ? "Strategy config saved" : res.error || "Failed", !!res.ok);
    } catch (_) {
      toast("Failed to save strategy config", false);
    } finally {
      setSaving(false);
    }
  };

  return (
    <section className="bg-cardbg border border-bordercol rounded-2xl p-4 lg:p-5 shadow-xl">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-xs uppercase font-bold tracking-wider text-slate-400 flex items-center space-x-2">
          <i className="fa-solid fa-sliders text-blue-500"></i>
          <span>Strategy &amp; Fundamental Control</span>
        </h2>
        <button
          type="button"
          onClick={handleSave}
          disabled={saving}
          className="px-3 py-1.5 rounded-md text-xs font-semibold bg-blue-600 hover:bg-blue-500 text-white transition-all disabled:opacity-50"
        >
          {saving ? "Saving..." : "Save Config"}
        </button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4 text-xs">
        {strategies.map((name) => {
          const isEnabled = enabledMap[name] !== false;
          return (
            <label
              key={name}
              className="flex items-center space-x-2 bg-slate-900/40 p-3 rounded-xl border border-bordercol cursor-pointer hover:border-blue-500/30 transition-all"
            >
              <input
                type="checkbox"
                checked={isEnabled}
                onChange={() => handleToggle(name)}
                className="accent-blue-500 rounded cursor-pointer"
              />
              <span className="font-semibold text-slate-200">{name}</span>
            </label>
          );
        })}
      </div>

      <div className="mt-4 grid grid-cols-2 md:grid-cols-4 gap-3 text-xs">
        <div className="bg-slate-900/50 p-3 rounded-xl border border-bordercol">
          <div className="text-slate-400">Regime Score</div>
          <div className="font-mono text-lg text-white">
            {regimeScore.toFixed(2)}
          </div>
        </div>

        <div className="bg-slate-900/50 p-3 rounded-xl border border-bordercol">
          <div className="text-slate-400">Risk-On</div>
          <div className="font-mono text-lg text-white">
            {(riskOn * 100).toFixed(0)}%
          </div>
        </div>

        <div className="bg-slate-900/50 p-3 rounded-xl border border-bordercol">
          <div className="flex items-center justify-between mb-2">
            <span className="text-slate-400">Fundamental Weight</span>
            <span className="font-mono text-blue-400">
              {fundWeight.toFixed(2)}
            </span>
          </div>
          <input
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={fundWeight}
            onChange={(e) => setFundWeight(parseFloat(e.target.value))}
            className="w-full accent-blue-500 cursor-pointer"
          />
        </div>

        <div className="bg-slate-900/50 p-3 rounded-xl border border-bordercol">
          <div className="flex items-center justify-between mb-2">
            <span className="text-slate-400">Min Regime Score</span>
            <span className="font-mono text-blue-400">
              {minScore.toFixed(2)}
            </span>
          </div>
          <input
            type="range"
            min="0"
            max="0.5"
            step="0.05"
            value={minScore}
            onChange={(e) => setMinScore(parseFloat(e.target.value))}
            className="w-full accent-blue-500 cursor-pointer"
          />
        </div>
      </div>
    </section>
  );
}
