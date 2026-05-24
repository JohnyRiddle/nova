import { Activity, Bell, Search } from "lucide-react";

export function TopBar() {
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
        <div className="flex h-10 items-center gap-2 rounded-md border border-emerald-400/20 bg-emerald-400/10 px-3 text-sm text-emerald-200">
          <Activity size={16} />
          Local-first
        </div>
      </div>
    </header>
  );
}
