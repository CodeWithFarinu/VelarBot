"use client";

import React, { useState, useEffect } from "react";
import { getApiBase } from "../../lib/api";

interface LoginModalProps {
  onSuccess?: () => void;
}

export default function LoginModal({ onSuccess }: LoginModalProps) {
  const [visible, setVisible] = useState<boolean>(false);
  const [password, setPassword] = useState<string>("");
  const [error, setError] = useState<string>("");
  const [loading, setLoading] = useState<boolean>(false);

  useEffect(() => {
    const handleUnauthorized = () => {
      setVisible(true);
    };

    window.addEventListener("velar:unauthorized", handleUnauthorized);
    return () =>
      window.removeEventListener("velar:unauthorized", handleUnauthorized);
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!password) return;
    setError("");
    setLoading(true);

    try {
      const base = getApiBase();
      const res = await fetch(`${base}/login`, {
        method: "POST",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-Requested-With": "dash",
        },
        body: JSON.stringify({ password }),
      });

      const data = await res.json().catch(() => ({}));
      if (res.ok && data.ok) {
        setVisible(false);
        setPassword("");
        if (onSuccess) onSuccess();
      } else {
        setError(data.error || "Incorrect password.");
      }
    } catch (_) {
      setError("Cannot reach the server. Please check your connection.");
    } finally {
      setLoading(false);
    }
  };

  if (!visible) return null;

  return (
    <div className="fixed inset-0 z-[100] bg-black/80 backdrop-blur-md flex items-center justify-center p-4">
      <div className="bg-cardbg border border-bordercol rounded-2xl p-8 w-full max-w-sm shadow-2xl space-y-6 animate-in fade-in zoom-in-95 duration-150">
        <div className="flex items-center space-x-3">
          <img
            src="/icons/icon-192.png"
            alt="VelarBot logo"
            className="w-12 h-12 rounded-xl border border-blue-500/30 object-cover"
          />
          <div>
            <h2 className="font-bold text-lg text-white">
              VelarBot{" "}
              <span className="text-xs text-blue-400 font-semibold">
                v2.1.0
              </span>
            </h2>
            <p className="text-xs text-slate-400">Restricted Control Access</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-400 mb-2">
              Password
            </label>
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="Enter dashboard password..."
              autoFocus
              required
              className="w-full px-3.5 py-2.5 bg-darkbg border border-bordercol rounded-xl text-sm text-slate-200 placeholder-slate-500 focus:outline-none focus:border-blue-500 transition-all"
            />
          </div>

          {error && (
            <div className="text-xs text-rose-400 min-h-[16px]">{error}</div>
          )}

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-500 text-white font-semibold text-xs rounded-xl shadow-lg shadow-blue-600/30 transition-all flex items-center justify-center space-x-2 disabled:opacity-50"
          >
            <span>{loading ? "Authenticating..." : "Authenticate"}</span>
          </button>
        </form>
      </div>
    </div>
  );
}
