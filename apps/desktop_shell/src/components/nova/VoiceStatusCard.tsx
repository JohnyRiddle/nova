import { Mic, Volume2, Waves } from "lucide-react";
import type { DashboardStatus } from "../../lib/types";

type VoiceStatusCardProps = {
  status: DashboardStatus;
};

export function VoiceStatusCard({ status }: VoiceStatusCardProps) {
  return (
    <div className="glass-panel rounded-lg p-5">
      <div className="flex items-center justify-between">
        <div>
          <div className="text-sm text-nova-muted">Voice Status</div>
          <h3 className="mt-1 text-xl font-semibold">Manual voice runtime</h3>
        </div>
        <Mic className="text-cyan-200" size={22} />
      </div>
      <div className="mt-5 grid gap-3">
        <Row label="Microphone" value={status.microphone} />
        <Row label="STT provider" value={status.sttProvider} />
        <Row label="TTS provider" value={status.ttsProvider} />
        <Row label="TTS engine" value={status.ttsEngine} />
        <Row label="Fallback" value={status.fallback} />
        <Row label="Last spoken" value={status.lastSpoken} />
      </div>
      <div className="mt-5 flex items-center gap-2 rounded-lg border border-cyan-300/15 bg-cyan-300/[0.06] px-3 py-2 text-sm text-cyan-100">
        <Waves size={16} />
        Push-to-talk endpoint ready
        <Volume2 className="ml-auto" size={16} />
      </div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-4 text-sm">
      <span className="text-nova-muted">{label}</span>
      <span className="max-w-[12rem] truncate text-right text-nova-text">{value}</span>
    </div>
  );
}
