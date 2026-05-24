import { useCallback, useEffect, useState } from "react";
import { safeRequest } from "./api";
import { getAutoRefreshMs } from "./settings";
import type { NovaHealth } from "./types";

export type BackendConnectionState = "connecting" | "online" | "offline";

export type BackendStatus = {
  state: BackendConnectionState;
  lastSync: string | null;
  error: string | null;
  retry: () => void;
};

export function useBackendStatus(): BackendStatus {
  const [state, setState] = useState<BackendConnectionState>("connecting");
  const [lastSync, setLastSync] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [intervalMs, setIntervalMs] = useState(getAutoRefreshMs());

  const check = useCallback(async () => {
    setState("connecting");
    const response = await safeRequest<NovaHealth>("/health", { timeoutMs: 2_500 });
    setState(response.ok ? "online" : "offline");
    setError(response.error);
    setLastSync(new Date().toLocaleTimeString());
  }, []);

  useEffect(() => {
    void check();
    const timer = window.setInterval(() => void check(), intervalMs);
    const refresh = () => {
      setIntervalMs(getAutoRefreshMs());
      void check();
    };
    window.addEventListener("nova-api-base-url-change", refresh);
    window.addEventListener("nova-desktop-settings-change", refresh);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("nova-api-base-url-change", refresh);
      window.removeEventListener("nova-desktop-settings-change", refresh);
    };
  }, [check, intervalMs]);

  return {
    state,
    lastSync,
    error,
    retry: () => void check(),
  };
}
