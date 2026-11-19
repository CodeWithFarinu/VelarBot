"use client";

import React, { useEffect } from "react";
import { useNavigation } from "../../context/NavigationContext";
import SinglePageApp from "../page";

export default function PatternsPage() {
  const { setActiveTab } = useNavigation();

  useEffect(() => {
    setActiveTab("patterns");
  }, [setActiveTab]);

  return <SinglePageApp />;
}
