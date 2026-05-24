export type AutoRefreshSeconds = 5 | 10 | 30;

export type DesktopShellSettings = {
  minimizeToTray: boolean;
  closeToTray: boolean;
  autoRefreshSeconds: AutoRefreshSeconds;
};

export const DESKTOP_SETTINGS_STORAGE_KEY = "nova.desktopShell.settings";

export const defaultDesktopShellSettings: DesktopShellSettings = {
  minimizeToTray: true,
  closeToTray: true,
  autoRefreshSeconds: 5,
};

export function getDesktopShellSettings(): DesktopShellSettings {
  try {
    const parsed = JSON.parse(window.localStorage.getItem(DESKTOP_SETTINGS_STORAGE_KEY) || "{}") as Partial<DesktopShellSettings>;
    return {
      minimizeToTray: parsed.minimizeToTray ?? defaultDesktopShellSettings.minimizeToTray,
      closeToTray: parsed.closeToTray ?? defaultDesktopShellSettings.closeToTray,
      autoRefreshSeconds: isRefreshSeconds(parsed.autoRefreshSeconds)
        ? parsed.autoRefreshSeconds
        : defaultDesktopShellSettings.autoRefreshSeconds,
    };
  } catch {
    return defaultDesktopShellSettings;
  }
}

export function saveDesktopShellSettings(settings: DesktopShellSettings): DesktopShellSettings {
  window.localStorage.setItem(DESKTOP_SETTINGS_STORAGE_KEY, JSON.stringify(settings));
  window.dispatchEvent(new Event("nova-desktop-settings-change"));
  return settings;
}

export function getAutoRefreshMs(): number {
  return getDesktopShellSettings().autoRefreshSeconds * 1_000;
}

function isRefreshSeconds(value: unknown): value is AutoRefreshSeconds {
  return value === 5 || value === 10 || value === 30;
}
