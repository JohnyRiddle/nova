import type { ReactNode } from "react";
import type { PageKey } from "../../App";
import { useBackendStatus } from "../../lib/useBackendStatus";
import { Sidebar } from "./Sidebar";
import { StatusPanel } from "./StatusPanel";
import { TopBar } from "./TopBar";

type AppShellProps = {
  activePage: PageKey;
  children: ReactNode;
  onNavigate: (page: PageKey) => void;
};

export function AppShell({ activePage, children, onNavigate }: AppShellProps) {
  const backendStatus = useBackendStatus();

  return (
    <div className="relative flex h-full w-full overflow-hidden bg-nova-bg text-nova-text">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_28%_12%,rgba(34,211,238,0.14),transparent_28%),radial-gradient(circle_at_82%_24%,rgba(139,92,246,0.16),transparent_32%),linear-gradient(180deg,rgba(255,255,255,0.02),transparent_36%)]" />
      <Sidebar activePage={activePage} backendStatus={backendStatus} onNavigate={onNavigate} />
      <main className="relative z-10 flex min-w-0 flex-1 flex-col">
        <TopBar backendStatus={backendStatus} />
        <div className="flex min-h-0 flex-1 gap-4 px-5 pb-5">
          <section className="min-w-0 flex-1 overflow-y-auto rounded-lg border border-nova-border bg-black/10 p-5">
            {children}
          </section>
          <StatusPanel />
        </div>
      </main>
    </div>
  );
}
