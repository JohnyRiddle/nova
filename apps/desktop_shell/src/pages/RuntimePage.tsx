import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { safeRequest } from "../lib/api";
import { getAutoRefreshMs } from "../lib/settings";
import type { ApiState, ControlCapability, ControlOverview, FullHealth, RuntimeStatus } from "../lib/types";

type RuntimeData = {
  runtime: RuntimeStatus | null;
  overview: ControlOverview | null;
  health: FullHealth | null;
  capabilities: ControlCapability[];
};

const initialState: ApiState<RuntimeData> = {
  data: null,
  error: null,
  loading: true,
  lastUpdated: null,
};

export function RuntimePage() {
  const [state, setState] = useState<ApiState<RuntimeData>>(initialState);
  const [refreshMs, setRefreshMs] = useState(getAutoRefreshMs());

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true }));
    const [runtime, overview, health, capabilities] = await Promise.all([
      safeRequest<RuntimeStatus>("/runtime/status"),
      safeRequest<ControlOverview>("/control/overview"),
      safeRequest<FullHealth>("/control/health/full"),
      safeRequest<ControlCapability[]>("/control/capabilities"),
    ]);
    const online = runtime.ok || overview.ok || health.ok || capabilities.ok;
    setState({
      data: {
        runtime: runtime.data,
        overview: overview.data,
        health: health.data,
        capabilities: capabilities.data ?? [],
      },
      error: online ? null : "Local NOVA API is unavailable",
      loading: false,
      lastUpdated: new Date().toLocaleTimeString(),
    });
  }, []);

  useEffect(() => {
    void load();
    const timer = window.setInterval(() => void load(), refreshMs);
    const apiListener = () => void load();
    const settingsListener = () => {
      setRefreshMs(getAutoRefreshMs());
      void load();
    };
    window.addEventListener("nova-api-base-url-change", apiListener);
    window.addEventListener("nova-desktop-settings-change", settingsListener);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener("nova-api-base-url-change", apiListener);
      window.removeEventListener("nova-desktop-settings-change", settingsListener);
    };
  }, [load, refreshMs]);

  const runtime = state.data?.runtime;
  const overview = state.data?.overview;
  const health = state.data?.health;
  const capabilities = state.data?.capabilities ?? [];

  return (
    <div className="space-y-5">
      <PageHeader loading={state.loading} lastUpdated={state.lastUpdated} onRefresh={load} />
      {state.error ? <OfflineBanner message={state.error} /> : null}
      {state.error ? <RuntimeLaunchHint /> : null}

      <div className="grid gap-4 lg:grid-cols-3">
        <Metric label="Runtime mode" value={runtime?.mode ?? overview?.runtime.mode ?? "offline"} />
        <Metric label="LLM provider" value={runtime?.llm.provider ?? overview?.llm.provider ?? "not reported"} />
        <Metric label="Active model" value={runtime?.llm.model ?? overview?.llm.model ?? "not reported"} />
        <Metric label="Config source" value={overview ? "local settings" : "unavailable"} />
        <Metric label="NOVA_HOME" value={runtime?.nova_home ?? overview?.runtime.nova_home ?? "not reported"} wide />
        <Metric label="API health" value={health?.status ?? (runtime ? "reachable" : "offline")} />
      </div>

      <div className="glass-panel rounded-lg p-5">
        <div className="flex items-center justify-between">
          <div>
            <div className="text-sm text-nova-muted">Available capabilities</div>
            <h3 className="mt-1 text-xl font-semibold">{capabilities.length || runtime?.capabilities.length || 0} registered</h3>
          </div>
          <div className="text-sm text-nova-muted">Last refresh: {state.lastUpdated ?? "never"}</div>
        </div>
        <div className="mt-4 grid gap-2 md:grid-cols-2">
          {(capabilities.length > 0
            ? capabilities.slice(0, 12).map((item) => `${item.name} (${item.risk})`)
            : runtime?.capabilities ?? ["offline"]
          ).map((item) => (
            <div className="rounded-md border border-nova-border bg-white/[0.03] px-3 py-2 text-sm" key={item}>
              {item}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function PageHeader({ loading, lastUpdated, onRefresh }: { loading: boolean; lastUpdated: string | null; onRefresh: () => void }) {
  return (
    <div className="flex items-center justify-between gap-4">
      <div>
        <div className="text-sm uppercase tracking-[0.22em] text-nova-muted">Runtime</div>
        <h2 className="mt-1 text-3xl font-semibold">Runtime integration</h2>
      </div>
      <button
        className="flex h-10 items-center gap-2 rounded-md border border-nova-border bg-white/[0.04] px-3 text-sm text-nova-muted hover:text-nova-text"
        disabled={loading}
        onClick={onRefresh}
        type="button"
      >
        <RefreshCw className={loading ? "animate-spin" : ""} size={16} />
        Refresh
      </button>
      <div className="text-sm text-nova-muted">Updated {lastUpdated ?? "never"}</div>
    </div>
  );
}

function Metric({ label, value, wide = false }: { label: string; value: string; wide?: boolean }) {
  return (
    <div className={`glass-panel rounded-lg p-4 ${wide ? "lg:col-span-2" : ""}`}>
      <div className="text-sm text-nova-muted">{label}</div>
      <div className="mt-2 break-words text-lg font-semibold">{value}</div>
    </div>
  );
}

function OfflineBanner({ message }: { message: string }) {
  return (
    <div className="rounded-lg border border-red-400/20 bg-red-500/10 px-4 py-3 text-sm text-red-100">
      {message}. Runtime data will refresh automatically when the backend is available.
    </div>
  );
}

function RuntimeLaunchHint() {
  return (
    <div className="glass-panel rounded-lg p-5">
      <div className="text-sm uppercase tracking-[0.18em] text-nova-muted">Local runtime not detected</div>
      <h3 className="mt-2 text-xl font-semibold">Start manually</h3>
      <div className="mt-4 rounded-md border border-nova-border bg-black/30 px-3 py-2 font-mono text-sm text-cyan-100">
        python -m apps.local_server.main
      </div>
    </div>
  );
}
