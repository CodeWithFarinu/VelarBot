"use client";

import { useState, useEffect, useCallback, useRef } from "react";
import { get, post } from "../lib/api";
import { BotState } from "../lib/types";
import { useUI } from "../context/UIContext";

interface UseBotStateOptions {
  lite?: boolean;
}

export function useBotState({ lite = false }: UseBotStateOptions = {}) {
  const [state, setState] = useState<BotState | null>(null);
  const [connectionLost, setConnectionLost] = useState<boolean>(false);
  const [pendingAction, setPendingAction] = useState<string | null>(null);
  const { toast, confirmModal } = useUI();
  const stateRef = useRef<BotState | null>(null);
  stateRef.current = state;

  const refresh = useCallback(
    async (isLite = lite) => {
      try {
        const data = await get<BotState>(
          "state",
          isLite ? { lite: 1 } : undefined,
        );
        setState(data);
        setConnectionLost(false);
        return data;
      } catch (err) {
        console.error("Failed to fetch state:", err);
        setConnectionLost(true);
        return null;
      }
    },
    [lite],
  );

  const withPending = useCallback(
    async <T>(name: string, job: () => Promise<T>): Promise<T | undefined> => {
      if (pendingAction) return;
      setPendingAction(name);
      try {
        return await job();
      } finally {
        setPendingAction(null);
      }
    },
    [pendingAction],
  );

  const executeAction = useCallback(
    async (action: string) => {
      if (action === "stop" || action === "restart") {
        const ok = await confirmModal(
          action === "stop" ? "Stop Bot" : "Restart Bot",
          `Are you sure you want to ${action} the forex bot?`,
        );
        if (!ok) return;
      }

      await withPending(action, async () => {
        const res = await post<any>(action);
        toast(res.msg || res.error || "Done", !res.error);
        await refresh();
      });
    },
    [confirmModal, refresh, toast, withPending],
  );

  const togglePause = useCallback(async () => {
    const s = stateRef.current;
    if (!s) {
      toast("Still connecting - try again in a moment", false);
      return;
    }
    const nextAction = s.paused ? "resume" : "pause";
    await executeAction(nextAction);
  }, [executeAction, toast]);

  const logout = useCallback(async () => {
    const ok = await confirmModal(
      "Logout",
      "Are you sure you want to log out of the control panel?",
    );
    if (!ok) return;

    try {
      await fetch("/logout", {
        method: "POST",
        headers: { "X-Requested-With": "dash" },
      });
    } catch (_) {
      // Reload anyway
    }
    window.location.href = "/login";
  }, [confirmModal]);

  useEffect(() => {
    let timer: NodeJS.Timeout;
    let active = true;

    const poll = async () => {
      if (!active) return;
      await refresh();
      if (!active) return;
      const delay = stateRef.current?.running ? 2000 : 25000;
      timer = setTimeout(poll, delay);
    };

    poll();

    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [refresh]);

  return {
    state,
    connectionLost,
    pendingAction,
    isBusy: pendingAction !== null,
    refresh,
    executeAction,
    togglePause,
    logout,
    withPending,
  };
}
