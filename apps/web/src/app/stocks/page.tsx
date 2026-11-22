"use client";

import React, { useEffect } from "react";
import { useNavigation } from "../../context/NavigationContext";
import SinglePageApp from "../page";

export default function StocksPage() {
  const { setActiveTab } = useNavigation();

  useEffect(() => {
    setActiveTab("stocks");
  }, [setActiveTab]);

  return <SinglePageApp />;
}
