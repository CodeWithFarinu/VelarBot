"use client";

import React, { useEffect } from "react";
import { useNavigation } from "../../context/NavigationContext";
import SinglePageApp from "../page";

export default function BacktestPage() {
  const { setActiveTab } = useNavigation();

  useEffect(() => {
    setActiveTab("backtest");
  }, [setActiveTab]);

  return <SinglePageApp />;
}
