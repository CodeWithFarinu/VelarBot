"use client";

import React, {
  createContext,
  useContext,
  useState,
  useEffect,
  useCallback,
} from "react";

export type TabType =
  | "overview"
  | "analytics"
  | "patterns"
  | "backtest"
  | "intelligence"
  | "stocks";

interface NavigationContextType {
  activeTab: TabType;
  setActiveTab: (tab: TabType) => void;
  isLoggedIn: boolean;
  setIsLoggedIn: (logged: boolean) => void;
}

const NavigationContext = createContext<NavigationContextType | null>(null);

function getInitialTab(): TabType {
  if (typeof window === "undefined") return "overview";
  const path = window.location.pathname.toLowerCase();
  if (path.includes("analytics")) return "analytics";
  if (path.includes("patterns")) return "patterns";
  if (path.includes("backtest")) return "backtest";
  if (path.includes("intelligence")) return "intelligence";
  if (path.includes("stocks")) return "stocks";
  const params = new URLSearchParams(window.location.search);
  const tabParam = params.get("tab")?.toLowerCase();
  if (tabParam === "analytics") return "analytics";
  if (tabParam === "patterns") return "patterns";
  if (tabParam === "backtest") return "backtest";
  if (tabParam === "intelligence") return "intelligence";
  if (tabParam === "stocks") return "stocks";
  return "overview";
}

export function NavigationProvider({
  children,
}: {
  children: React.ReactNode;
}) {
  const [activeTab, setActiveTabState] = useState<TabType>("overview");
  const [isLoggedIn, setIsLoggedIn] = useState<boolean>(true);

  useEffect(() => {
    const initial = getInitialTab();
    setActiveTabState(initial);

    const onPopState = () => {
      setActiveTabState(getInitialTab());
    };

    window.addEventListener("popstate", onPopState);
    return () => window.removeEventListener("popstate", onPopState);
  }, []);

  const setActiveTab = useCallback((tab: TabType) => {
    setActiveTabState(tab);
    if (typeof window !== "undefined") {
      const targetPath = tab === "overview" ? "/" : `/${tab}`;
      if (window.location.pathname !== targetPath) {
        window.history.pushState(null, "", targetPath);
      }
    }
  }, []);

  return (
    <NavigationContext.Provider
      value={{
        activeTab,
        setActiveTab,
        isLoggedIn,
        setIsLoggedIn,
      }}
    >
      {children}
    </NavigationContext.Provider>
  );
}

export function useNavigation(): NavigationContextType {
  const ctx = useContext(NavigationContext);
  if (!ctx) {
    throw new Error("useNavigation must be used within a NavigationProvider");
  }
  return ctx;
}
