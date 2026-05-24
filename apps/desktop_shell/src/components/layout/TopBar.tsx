import { Activity, Bell, RefreshCw, Search } from "lucide-react";
import type { BackendStatus } from "../../lib/useBackendStatus";

type TopBarProps = {
  backendStatus: BackendStatus;
};

export function TopBar({ backendStatus }: TopBarProps) {
  const label =
    backendStatus.state === "online" ? "Backend Online" : backendStatus.state === "offline" ? "Backend Offline" : "Connecting";
  const tone =
    backendStatus.state === "online"
      ? "border-emerald-400/20 bg-emerald-400/10 text-emerald-200"
      : backendStatus.state === "offline"
        ? "border-red-400/20 bg-red-500/10 text-red-100"
        : "border-amber-300/20 bg-amber-300/10 text-amber-100";

  return (
    <header className="relative z-10 flex h-[72px] items-center justify-between px-5 py-4">
      <div>
        <div className="text-xs uppercase tracking-[0.24em] text-nova-muted">AI cockpit</div>
        <h1 className="text-2xl font-semibold text-nova-text">NOVA Control</h1>
      </div>
      <div className="flex items-center gap-2">
        <button
          className="grid h-10 w-10 place-items-center rounded-md border border-nova-border bg-white/[0.03] text-nova-muted hover:text-nova-text"
          title="Search"
          type="button"
        >
          <Search size={18} />
        </button>
        <button
          className="grid h-10 w-10 place-items-center rounded-md border border-nova-border bg-white/[0.03] text-nova-muted hover:text-nova-text"
          title="Notifications"
          type="button"
        >
          <Bell size={18} />
        </button>
        <button
          className={`flex h-10 items-center gap-2 rounded-md border px-3 text-sm ${tone}`}
          onClick={backendStatus.retry}
          title={backendStatus.error ?? "Retry local API connection"}
          type="button"
        >
          <RefreshCw className={backendStatus.state === "connecting" ? "animate-spin" : ""} size={16} />
          {label}
        </button>
        <div className="flex h-10 items-center gap-2 rounded-md border border-cyan-300/20 bg-cyan-300/10 px-3 text-sm text-cyan-100">
          <Activity size={16} />
          Last Sync {backendStatus.lastSync ?? "never"}
        </div>
      </div>
    </header>
  );
}
