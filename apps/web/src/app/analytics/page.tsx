"use client";

import React, { useEffect } from "react";
import { useNavigation } from "../../context/NavigationContext";
import SinglePageApp from "../page";

export default function AnalyticsPage() {
  const { setActiveTab } = useNavigation();

  useEffect(() => {
    setActiveTab("analytics");
  }, [setActiveTab]);

  return <SinglePageApp />;
}
