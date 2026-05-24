import { BrainCircuit, RadioTower } from "lucide-react";
import { NovaOrb } from "./NovaOrb";
import type { DashboardStatus } from "../../lib/types";

type RuntimeCardProps = {
  status: DashboardStatus;
};

export function RuntimeCard({ status }: RuntimeCardProps) {
  return (
    <div className="glass-panel rounded-lg p-6">
      <div className="flex items-start justify-between gap-6">
        <div>
          <div className="text-sm uppercase tracking-[0.22em] text-nova-muted">NOVA Core</div>
          <h2 className="mt-2 text-4xl font-semibold nova-gradient-text">Core Systems</h2>
          <div className="mt-4 flex items-center gap-2">
            <span
              className={`h-2.5 w-2.5 rounded-full ${status.online ? "bg-nova-success" : "bg-nova-danger"}`}
            />
            <span className="text-sm text-nova-muted">{status.online ? "online" : "offline"}</span>
          </div>
        </div>
        <NovaOrb online={status.online} />
      </div>
      <div className="mt-6 grid gap-3 md:grid-cols-3">
        <Metric icon={BrainCircuit} label="Active provider" value={status.provider} />
        <Metric icon={RadioTower} label="Active model" value={status.model} />
        <Metric icon={BrainCircuit} label="Runtime mode" value={status.runtimeMode} />
      </div>
    </div>
  );
}

type MetricProps = {
  icon: typeof BrainCircuit;
  label: string;
  value: string;
};

function Metric({ icon: Icon, label, value }: MetricProps) {
  return (
    <div className="rounded-lg border border-nova-border bg-white/[0.03] p-4">
      <div className="flex items-center gap-2 text-sm text-nova-muted">
        <Icon size={16} />
        {label}
      </div>
      <div className="mt-2 truncate text-lg font-semibold text-nova-text">{value}</div>
    </div>
  );
}
