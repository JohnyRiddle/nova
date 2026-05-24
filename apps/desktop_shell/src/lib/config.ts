export const DEFAULT_NOVA_API_BASE_URL = "http://127.0.0.1:8000";
export const NOVA_API_BASE_URL_STORAGE_KEY = "nova.desktopShell.apiBaseUrl";
export const RUNTIME_REFRESH_MS = 5_000;
export const REQUEST_TIMEOUT_MS = 4_000;

export function normalizeApiBaseUrl(value: string): string {
  return value.trim().replace(/\/$/, "");
}

export function getApiBaseUrl(): string {
  const stored = window.localStorage.getItem(NOVA_API_BASE_URL_STORAGE_KEY);
  const configured = import.meta.env.VITE_NOVA_API_BASE_URL;
  return normalizeApiBaseUrl(stored || configured || DEFAULT_NOVA_API_BASE_URL);
}

export function setApiBaseUrl(value: string): string {
  const normalized = normalizeApiBaseUrl(value);
  window.localStorage.setItem(NOVA_API_BASE_URL_STORAGE_KEY, normalized);
  window.dispatchEvent(new Event("nova-api-base-url-change"));
  return normalized;
}

export function resetApiBaseUrl(): string {
  window.localStorage.removeItem(NOVA_API_BASE_URL_STORAGE_KEY);
  window.dispatchEvent(new Event("nova-api-base-url-change"));
  return DEFAULT_NOVA_API_BASE_URL;
}
