import { AlertTriangle, CheckCircle2, Info, XCircle } from "lucide-react";
import type { NovaEvent } from "../../lib/types";

const icons = {
  info: Info,
  success: CheckCircle2,
  warning: AlertTriangle,
  danger: XCircle,
};

const colors = {
  info: "text-cyan-200",
  success: "text-emerald-300",
  warning: "text-amber-300",
  danger: "text-red-300",
};

type EventStreamProps = {
  events: NovaEvent[];
};

export function EventStream({ events }: EventStreamProps) {
  return (
    <div className="glass-panel rounded-lg p-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-sm text-nova-muted">Event Stream</div>
          <h3 className="mt-1 text-xl font-semibold">Recent activity</h3>
        </div>
        <div className="h-2 w-2 rounded-full bg-cyan-300 shadow-[0_0_18px_rgba(34,211,238,0.9)]" />
      </div>
      <div className="mt-5 space-y-3">
        {events.map((event) => {
          const Icon = icons[event.level];
          return (
            <div className="flex gap-3 rounded-lg border border-nova-border bg-black/15 p-3" key={event.id}>
              <Icon className={colors[event.level]} size={18} />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-3">
                  <div className="truncate text-sm font-medium">
                    {event.title}
                    {event.sample ? <span className="ml-2 text-xs text-amber-200">sample</span> : null}
                  </div>
                  <div className="text-xs text-nova-muted">{event.time}</div>
                </div>
                <div className="mt-1 text-sm text-nova-muted">{event.detail}</div>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
