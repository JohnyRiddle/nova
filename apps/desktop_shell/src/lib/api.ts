import { getApiBaseUrl, REQUEST_TIMEOUT_MS } from "./config";
import type {
  ApiResult,
  ChatRequest,
  ChatResponse,
  ControlAuditEvent,
  ControlCapability,
  ControlOverview,
  FullHealth,
  NovaHealth,
  RuntimeStatus,
  VoicePushToTalkResponse,
  VoiceStatus,
} from "./types";

export class ApiError extends Error {
  status: number;
  detail: unknown;

  constructor(status: number, message: string, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

export class NetworkError extends Error {
  constructor(message = "Local NOVA API is unavailable") {
    super(message);
    this.name = "NetworkError";
  }
}

type RequestOptions = RequestInit & {
  timeoutMs?: number;
};

async function request<T>(path: string, init: RequestOptions = {}): Promise<T> {
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), init.timeoutMs ?? REQUEST_TIMEOUT_MS);

  try {
    const response = await fetch(`${getApiBaseUrl()}${path}`, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...init.headers,
      },
    });

    if (!response.ok) {
      let detail: unknown = null;
      try {
        detail = await response.json();
      } catch {
        detail = await response.text();
      }
      throw new ApiError(response.status, `${response.status} ${response.statusText}`, detail);
    }

    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new NetworkError("Local NOVA API request timed out");
    }
    throw new NetworkError();
  } finally {
    window.clearTimeout(timeout);
  }
}

export async function safeRequest<T>(path: string, init?: RequestOptions): Promise<ApiResult<T>> {
  try {
    return { data: await request<T>(path, init), error: null, ok: true };
  } catch (error) {
    return {
      data: null,
      error: error instanceof Error ? error.message : "NOVA API request failed",
      ok: false,
    };
  }
}

export function getHealth(): Promise<NovaHealth> {
  return request<NovaHealth>("/health");
}

export function getRuntimeStatus(): Promise<RuntimeStatus> {
  return request<RuntimeStatus>("/runtime/status");
}

export function getControlOverview(): Promise<ControlOverview> {
  return request<ControlOverview>("/control/overview");
}

export function getFullHealth(): Promise<FullHealth> {
  return request<FullHealth>("/control/health/full");
}

export function getCapabilities(): Promise<ControlCapability[]> {
  return request<ControlCapability[]>("/control/capabilities");
}

export function getRecentAudit(limit = 8): Promise<ControlAuditEvent[]> {
  return request<ControlAuditEvent[]>(`/control/audit/recent?limit=${limit}`);
}

export function getVoiceStatus(): Promise<VoiceStatus> {
  return request<VoiceStatus>("/voice/session/status");
}

export function pushToTalk(textHint?: string, speak = true): Promise<VoicePushToTalkResponse> {
  return request<VoicePushToTalkResponse>("/voice/push-to-talk", {
    method: "POST",
    timeoutMs: 20_000,
    body: JSON.stringify({
      text_hint: textHint || null,
      speak,
    }),
  });
}

export function sendChat(requestBody: ChatRequest): Promise<ChatResponse> {
  return request<ChatResponse>("/chat", {
    method: "POST",
    timeoutMs: 30_000,
    body: JSON.stringify({
      source: "desktop_shell",
      ...requestBody,
    }),
  });
}

export async function getDashboardData() {
  const [health, overview, fullHealth, runtime, voice, audit] = await Promise.all([
    safeRequest<NovaHealth>("/health"),
    safeRequest<ControlOverview>("/control/overview"),
    safeRequest<FullHealth>("/control/health/full"),
    safeRequest<RuntimeStatus>("/runtime/status"),
    safeRequest<VoiceStatus>("/voice/session/status"),
    safeRequest<ControlAuditEvent[]>("/control/audit/recent?limit=8"),
  ]);

  return {
    health: health.data,
    overview: overview.data,
    fullHealth: fullHealth.data,
    runtime: runtime.data,
    voice: voice.data,
    audit: audit.data ?? [],
  };
}
