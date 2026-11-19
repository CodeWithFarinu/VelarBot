"use client";

import React, { useEffect } from "react";
import { useNavigation } from "../../context/NavigationContext";
import SinglePageApp from "../page";

export default function IntelligencePage() {
  const { setActiveTab } = useNavigation();

  useEffect(() => {
    setActiveTab("intelligence");
  }, [setActiveTab]);

  return <SinglePageApp />;
}
