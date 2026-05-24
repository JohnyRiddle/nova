import { getDesktopShellSettings } from "./settings";

const WINDOW_STATE_STORAGE_KEY = "nova.desktopShell.windowState";

type StoredWindowState = {
  width?: number;
  height?: number;
  x?: number;
  y?: number;
};

export function isTauriRuntime(): boolean {
  return "__TAURI_INTERNALS__" in window;
}

export async function installNativeWindowLifecycle(): Promise<void> {
  if (!isTauriRuntime()) {
    return;
  }

  const windowApi = await import("@tauri-apps/api/window");
  const eventApi = await import("@tauri-apps/api/event");
  const appWindow = windowApi.getCurrentWindow();

  await restoreWindowState(windowApi, appWindow);

  await appWindow.onCloseRequested(async (event) => {
    if (getDesktopShellSettings().closeToTray) {
      event.preventDefault();
      await appWindow.hide();
    }
  });

  await appWindow.onResized(({ payload }) => {
    saveWindowState({ width: payload.width, height: payload.height });
  });

  await appWindow.onMoved(({ payload }) => {
    saveWindowState({ x: payload.x, y: payload.y });
  });

  window.setInterval(async () => {
    if (!getDesktopShellSettings().minimizeToTray) {
      return;
    }
    try {
      if (await appWindow.isMinimized()) {
        await appWindow.hide();
      }
    } catch {
      // Native window state is best-effort only.
    }
  }, 1_500);

  await eventApi.listen("nova-restart-connection", () => {
    window.dispatchEvent(new Event("nova-api-base-url-change"));
  });
}

async function restoreWindowState(
  windowApi: typeof import("@tauri-apps/api/window"),
  appWindow: ReturnType<typeof windowApi.getCurrentWindow>,
) {
  const stored = readWindowState();
  try {
    if (stored.width && stored.height) {
      await appWindow.setSize(new windowApi.PhysicalSize(stored.width, stored.height));
    }
    if (typeof stored.x === "number" && typeof stored.y === "number") {
      await appWindow.setPosition(new windowApi.PhysicalPosition(stored.x, stored.y));
    }
  } catch {
    // Ignore stale monitor coordinates or invalid saved dimensions.
  }
}

function readWindowState(): StoredWindowState {
  try {
    return JSON.parse(window.localStorage.getItem(WINDOW_STATE_STORAGE_KEY) || "{}") as StoredWindowState;
  } catch {
    return {};
  }
}

function saveWindowState(update: StoredWindowState) {
  const current = readWindowState();
  window.localStorage.setItem(WINDOW_STATE_STORAGE_KEY, JSON.stringify({ ...current, ...update }));
}
