import { Bot, Gauge, Mic, MessageSquare, Settings, ShieldCheck } from "lucide-react";
import clsx from "clsx";
import type { PageKey } from "../../App";
import { getApiBaseUrl } from "../../lib/config";
import type { BackendStatus } from "../../lib/useBackendStatus";

const items: Array<{ key: PageKey; label: string; icon: typeof Gauge }> = [
  { key: "dashboard", label: "Dashboard", icon: Gauge },
  { key: "chat", label: "Chat", icon: MessageSquare },
  { key: "runtime", label: "Runtime", icon: Bot },
  { key: "voice", label: "Voice", icon: Mic },
  { key: "security", label: "Security", icon: ShieldCheck },
  { key: "settings", label: "Settings", icon: Settings },
];

type SidebarProps = {
  activePage: PageKey;
  backendStatus: BackendStatus;
  onNavigate: (page: PageKey) => void;
};

export function Sidebar({ activePage, backendStatus, onNavigate }: SidebarProps) {
  return (
    <aside className="relative z-20 flex h-full w-64 shrink-0 flex-col border-r border-nova-border bg-[#080B10]/92 px-4 py-5">
      <div className="mb-8 flex items-center gap-3 px-2">
        <div className="grid h-10 w-10 place-items-center rounded-lg border border-cyan-300/20 bg-cyan-300/10 shadow-nova-glow">
          <span className="text-sm font-semibold text-cyan-200">N</span>
        </div>
        <div>
          <div className="text-lg font-semibold tracking-wide">NOVA</div>
          <div className="text-xs text-nova-muted">Desktop Shell</div>
        </div>
      </div>
      <nav className="space-y-1">
        {items.map((item) => {
          const Icon = item.icon;
          const active = item.key === activePage;
          return (
            <button
              key={item.key}
              className={clsx(
                "flex h-11 w-full items-center gap-3 rounded-md px-3 text-left text-sm transition",
                active
                  ? "border border-cyan-300/20 bg-cyan-300/10 text-cyan-100"
                  : "text-nova-muted hover:bg-white/[0.04] hover:text-nova-text",
              )}
              onClick={() => onNavigate(item.key)}
              type="button"
            >
              <Icon aria-hidden="true" size={18} />
              {item.label}
            </button>
          );
        })}
      </nav>
      <div className="mt-auto space-y-3">
        <div className="rounded-lg border border-nova-border bg-white/[0.03] p-3 text-xs text-nova-muted">
          Desktop App
          <div className="mt-1 text-sm font-semibold text-nova-text">
            {backendStatus.state === "online" ? "Backend Online" : backendStatus.state === "offline" ? "Backend Offline" : "Connecting"}
          </div>
          <div className="mt-1 text-[11px]">Last Sync {backendStatus.lastSync ?? "never"}</div>
        </div>
        <div className="rounded-lg border border-nova-border bg-white/[0.03] p-3 text-xs text-nova-muted">
        Local API
          <div className="mt-1 break-all font-mono text-[11px] text-cyan-100">{getApiBaseUrl()}</div>
        </div>
      </div>
    </aside>
  );
}
