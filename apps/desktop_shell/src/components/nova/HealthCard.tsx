import { CheckCircle2, ShieldAlert } from "lucide-react";
import type { DashboardStatus } from "../../lib/types";

type HealthCardProps = {
  status: DashboardStatus;
};

export function HealthCard({ status }: HealthCardProps) {
  const rows = [
    ["API health", status.apiHealth],
    ["Memory", status.memory],
    ["Permissions", status.permissions],
    ["Audit", status.audit],
  ];

  return (
    <div className="glass-panel rounded-lg p-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-sm text-nova-muted">Health</div>
          <h3 className="mt-1 text-xl font-semibold">System integrity</h3>
        </div>
        {status.online ? (
          <CheckCircle2 className="text-emerald-300" size={22} />
        ) : (
          <ShieldAlert className="text-red-300" size={22} />
        )}
      </div>
      <div className="mt-5 space-y-3">
        {rows.map(([label, value]) => (
          <div className="rounded-lg border border-nova-border bg-white/[0.03] p-3" key={label}>
            <div className="flex items-center justify-between gap-3">
              <span className="text-sm text-nova-muted">{label}</span>
              <span className="text-sm font-medium text-nova-text">{value}</span>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
