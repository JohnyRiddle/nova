import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useMemo, useState } from "react";
import { EventStream } from "../components/nova/EventStream";
import { HealthCard } from "../components/nova/HealthCard";
import { RuntimeCard } from "../components/nova/RuntimeCard";
import { VoiceStatusCard } from "../components/nova/VoiceStatusCard";
import { getDashboardData } from "../lib/api";
import { getAutoRefreshMs } from "../lib/settings";
import type { ApiState, DashboardData, DashboardStatus, NovaEvent } from "../lib/types";

const initialState: ApiState<DashboardData> = {
  data: null,
  error: null,
  loading: true,
  lastUpdated: null,
};

export function DashboardPage() {
  const [state, setState] = useState<ApiState<DashboardData>>(initialState);
  const [refreshMs, setRefreshMs] = useState(getAutoRefreshMs());

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true }));
    try {
      const data = await getDashboardData();
      const online = Boolean(data.health || data.overview || data.fullHealth || data.runtime || data.voice);
      setState({
        data,
        error: online ? null : "Local NOVA API is unavailable",
        loading: false,
        lastUpdated: new Date().toLocaleTimeString(),
      });
    } catch (error) {
      setState({
        data: null,
        error: error instanceof Error ? error.message : "Local NOVA API is unavailable",
        loading: false,
        lastUpdated: new Date().toLocaleTimeString(),
      });
    }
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

  const status = useMemo(() => deriveStatus(state.data), [state.data]);
  const events = useMemo(() => deriveEvents(status, state), [status, state]);

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between gap-4">
        <div>
          <div className="text-sm uppercase tracking-[0.22em] text-nova-muted">Dashboard</div>
          <h2 className="mt-1 text-3xl font-semibold">NOVA runtime overview</h2>
        </div>
        <button
          className="flex h-10 items-center gap-2 rounded-md border border-nova-border bg-white/[0.04] px-3 text-sm text-nova-muted hover:text-nova-text"
          disabled={state.loading}
          onClick={() => void load()}
          type="button"
        >
          <RefreshCw className={state.loading ? "animate-spin" : ""} size={16} />
          Refresh
        </button>
      </div>

      {state.error ? (
        <div className="rounded-lg border border-red-400/20 bg-red-500/10 px-4 py-3 text-sm text-red-100">
          {state.error}. Local runtime not detected.
        </div>
      ) : null}

      {!status.online ? <RuntimeLaunchHint /> : null}

      <RuntimeCard status={status} />

      <div className="grid gap-5 lg:grid-cols-[1fr_1fr]">
        <VoiceStatusCard status={status} />
        <HealthCard status={status} />
      </div>

      <EventStream events={events} />
    </div>
  );
}

function RuntimeLaunchHint() {
  return (
    <div className="glass-panel rounded-lg p-5">
      <div className="text-sm uppercase tracking-[0.18em] text-nova-muted">Local runtime not detected</div>
      <h3 className="mt-2 text-xl font-semibold">Start NOVA backend manually</h3>
      <p className="mt-2 text-sm text-nova-muted">The desktop shell does not launch backend processes in this phase.</p>
      <div className="mt-4 rounded-md border border-nova-border bg-black/30 px-3 py-2 font-mono text-sm text-cyan-100">
        python -m apps.local_server.main
      </div>
    </div>
  );
}

function deriveStatus(data: DashboardData | null): DashboardStatus {
  const overview = data?.overview;
  const runtime = data?.runtime;
  const voice = data?.voice ?? overview?.voice_runtime ?? null;
  const health = data?.fullHealth;
  const online = Boolean(data?.health || overview || health || runtime || voice);

  return {
    online,
    provider: runtime?.llm.provider ?? overview?.llm.provider ?? "not reported",
    model: runtime?.llm.model ?? overview?.llm.model ?? "not reported",
    runtimeMode: runtime?.mode ?? overview?.runtime.mode ?? (online ? "active" : "offline"),
    microphone: voice?.mode ?? "manual",
    sttProvider: voice?.stt_provider ?? "not reported",
    ttsProvider: voice?.tts_provider ?? "not reported",
    ttsEngine: voice?.tts_system_engine ?? "not reported",
    fallback: formatEnabled(voice?.tts_fallback_enabled),
    lastSpoken: voice?.last_response ? "response available" : "none",
    apiHealth: online ? "reachable" : "offline",
    memory: health?.checks.memory_graph_enabled?.ok ? "enabled" : overview?.memory_graph.enabled === true ? "enabled" : "unknown",
    permissions: health?.checks.capability_registry_loaded?.ok ? "enabled" : overview?.security.permission_engine ?? "unknown",
    audit: health?.checks.audit_writable?.ok ? "writable" : overview?.security.audit_logger ?? "unknown",
  };
}

function deriveEvents(status: DashboardStatus, state: ApiState<DashboardData>): NovaEvent[] {
  const auditEvents = state.data?.audit ?? [];
  if (auditEvents.length > 0) {
    return auditEvents.map((event, index) => ({
      id: `${event.timestamp ?? "audit"}-${index}`,
      level: event.decision === "deny" ? "danger" : "info",
      title: event.event_type ?? "audit event",
      detail: [event.identity, event.capability, event.decision].filter(Boolean).join(" | ") || "Backend audit event",
      time: event.timestamp ? new Date(event.timestamp).toLocaleTimeString() : "audit",
    }));
  }

  return [
    {
      id: "api",
      level: status.online ? "success" : "danger",
      title: status.online ? "Local API connected" : "Local API offline",
      detail: status.online ? "Dashboard received runtime data from 127.0.0.1." : "No local endpoint responded.",
      time: state.lastUpdated ?? "now",
      sample: true,
    },
    {
      id: "voice",
      level: "info",
      title: "Voice runtime",
      detail: `STT ${status.sttProvider}; TTS ${status.ttsProvider}.`,
      time: "live",
      sample: true,
    },
    {
      id: "security",
      level: "warning",
      title: "Privileged actions gated",
      detail: "Desktop shell is UI-only; backend PermissionEngine remains authoritative.",
      time: "policy",
      sample: true,
    },
  ];
}

function formatEnabled(value: boolean | null | undefined): string {
  if (value === true) {
    return "enabled";
  }
  if (value === false) {
    return "disabled";
  }
  return "not reported";
}
