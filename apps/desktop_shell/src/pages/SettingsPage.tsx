import { RotateCcw, Wifi } from "lucide-react";
import { useEffect, useState } from "react";
import { safeRequest } from "../lib/api";
import { DEFAULT_NOVA_API_BASE_URL, getApiBaseUrl, resetApiBaseUrl, setApiBaseUrl } from "../lib/config";
import {
  type AutoRefreshSeconds,
  type DesktopShellSettings,
  getDesktopShellSettings,
  saveDesktopShellSettings,
} from "../lib/settings";
import type { NovaHealth } from "../lib/types";

export function SettingsPage() {
  const [value, setValue] = useState(getApiBaseUrl());
  const [desktopSettings, setDesktopSettings] = useState<DesktopShellSettings>(getDesktopShellSettings());
  const [status, setStatus] = useState<string>("not checked");
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    const listener = () => setValue(getApiBaseUrl());
    window.addEventListener("nova-api-base-url-change", listener);
    return () => window.removeEventListener("nova-api-base-url-change", listener);
  }, []);

  async function save() {
    setValue(setApiBaseUrl(value));
    await testConnection();
  }

  async function reset() {
    setValue(resetApiBaseUrl());
    setStatus("reset to default");
  }

  async function testConnection() {
    setChecking(true);
    const response = await safeRequest<NovaHealth>("/health");
    setStatus(response.ok ? `connected: ${response.data?.status ?? "ok"}` : response.error ?? "offline");
    setChecking(false);
  }

  function updateDesktopSettings(update: Partial<DesktopShellSettings>) {
    setDesktopSettings((current) => saveDesktopShellSettings({ ...current, ...update }));
  }

  return (
    <div className="space-y-5">
      <div>
        <div className="text-sm uppercase tracking-[0.22em] text-nova-muted">Settings</div>
        <h2 className="mt-1 text-3xl font-semibold">Desktop shell settings</h2>
      </div>

      <div className="glass-panel rounded-lg p-5">
        <div className="text-sm text-nova-muted">API base URL</div>
        <input
          className="mt-3 h-12 w-full rounded-lg border border-nova-border bg-black/20 px-4 font-mono text-sm outline-none focus:border-cyan-300/40"
          onChange={(event) => setValue(event.target.value)}
          value={value}
        />
        <div className="mt-2 text-xs text-nova-muted">Default: {DEFAULT_NOVA_API_BASE_URL}. Keep this pointed at a local NOVA backend.</div>
        <div className="mt-4 flex flex-wrap gap-3">
          <button className="rounded-md border border-cyan-300/20 bg-cyan-300/10 px-4 py-2 text-sm text-cyan-100" onClick={() => void save()} type="button">
            Save
          </button>
          <button className="flex items-center gap-2 rounded-md border border-nova-border bg-white/[0.04] px-4 py-2 text-sm text-nova-muted" onClick={() => void testConnection()} type="button">
            <Wifi size={16} />
            {checking ? "Checking" : "Test connection"}
          </button>
          <button className="flex items-center gap-2 rounded-md border border-nova-border bg-white/[0.04] px-4 py-2 text-sm text-nova-muted" onClick={() => void reset()} type="button">
            <RotateCcw size={16} />
            Reset
          </button>
        </div>
        <div className="mt-4 rounded-lg border border-nova-border bg-black/20 px-4 py-3 text-sm text-nova-muted">{status}</div>
      </div>

      <div className="glass-panel rounded-lg p-5">
        <div className="text-sm text-nova-muted">Native app behavior</div>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          <Toggle
            checked={desktopSettings.minimizeToTray}
            label="Minimize to tray"
            onChange={(checked) => updateDesktopSettings({ minimizeToTray: checked })}
          />
          <Toggle
            checked={desktopSettings.closeToTray}
            label="Close to tray"
            onChange={(checked) => updateDesktopSettings({ closeToTray: checked })}
          />
        </div>
        <div className="mt-5">
          <div className="text-sm text-nova-muted">Auto-refresh interval</div>
          <div className="mt-3 flex flex-wrap gap-2">
            {([5, 10, 30] as AutoRefreshSeconds[]).map((seconds) => (
              <button
                className={`rounded-md border px-4 py-2 text-sm ${
                  desktopSettings.autoRefreshSeconds === seconds
                    ? "border-cyan-300/30 bg-cyan-300/10 text-cyan-100"
                    : "border-nova-border bg-white/[0.04] text-nova-muted"
                }`}
                key={seconds}
                onClick={() => updateDesktopSettings({ autoRefreshSeconds: seconds })}
                type="button"
              >
                {seconds}s
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-lg border border-amber-300/20 bg-amber-300/10 px-4 py-3 text-sm text-amber-100">
        No provider keys, filesystem access, privileged commands, or external remote APIs are configured in the desktop shell.
      </div>
    </div>
  );
}

function Toggle({ checked, label, onChange }: { checked: boolean; label: string; onChange: (checked: boolean) => void }) {
  return (
    <label className="flex cursor-pointer items-center justify-between rounded-lg border border-nova-border bg-black/20 px-4 py-3 text-sm">
      <span>{label}</span>
      <input checked={checked} onChange={(event) => onChange(event.target.checked)} type="checkbox" />
    </label>
  );
}
