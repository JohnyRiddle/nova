import { Cpu, Database, LockKeyhole, Server } from "lucide-react";

const items = [
  { label: "Runtime", value: "Standby", icon: Cpu },
  { label: "Memory", value: "Local", icon: Database },
  { label: "Security", value: "Permissioned", icon: LockKeyhole },
  { label: "API", value: "localhost", icon: Server },
];

export function StatusPanel() {
  return (
    <aside className="hidden w-72 shrink-0 flex-col gap-3 overflow-y-auto xl:flex">
      {items.map((item) => {
        const Icon = item.icon;
        return (
          <div className="glass-panel rounded-lg p-4" key={item.label}>
            <div className="flex items-center justify-between">
              <div className="text-sm text-nova-muted">{item.label}</div>
              <Icon className="text-cyan-200" size={18} />
            </div>
            <div className="mt-3 text-lg font-semibold">{item.value}</div>
          </div>
        );
      })}
    </aside>
  );
}
