export type ApiState<T> = {
  data: T | null;
  error: string | null;
  loading: boolean;
  lastUpdated: string | null;
};

export type ApiResult<T> = {
  data: T | null;
  error: string | null;
  ok: boolean;
};

export type NovaHealth = {
  status: string;
};

export type LlmStatus = {
  provider: string;
  model: string;
  available: boolean;
  cpu_mode?: boolean | null;
  base_url?: string | null;
  error?: string | null;
};

export type RuntimeStatus = {
  runtime_id: string;
  node_type: string;
  mode: string;
  nova_home: string;
  portable_state_enabled: boolean;
  remote_enabled: boolean;
  server_connected: boolean;
  capabilities: string[];
  state_categories: string[];
  llm: LlmStatus;
};

export type VoiceStatus = {
  enabled: boolean;
  state: string;
  mode: string;
  stt_provider: string;
  tts_provider: string;
  tts_fallback_enabled?: boolean | null;
  tts_fallback_provider?: string | null;
  tts_system_enabled?: boolean | null;
  tts_system_engine?: string | null;
  stt_whisper_cpp_enabled?: boolean | null;
  stt_whisper_cpp_language?: string | null;
  stt_whisper_cpp_threads?: number | null;
  active_session_id?: string | null;
  last_transcript?: string | null;
  last_response?: string | null;
  last_error?: string | null;
  updated_at?: string | null;
};

export type ControlOverview = {
  runtime: {
    status: string;
    mode: string;
    nova_home: string;
    runtime_id: string;
    node_type: string;
  };
  llm: LlmStatus;
  desktop: {
    runtime_mode: string;
    server_base_url: string;
    fallback_to_in_process: boolean;
  };
  security: {
    permission_engine: string;
    audit_logger: string;
  };
  storage: {
    nova_home_available: boolean;
    audit_writable: boolean;
  };
  chat_history: Record<string, unknown>;
  memory_graph: Record<string, unknown>;
  voice_runtime: VoiceStatus;
};

export type HealthCheck = {
  ok?: boolean;
  count?: number;
  path?: string;
  provider?: string;
  model?: string;
  state?: string;
  error?: string | null;
  enabled?: boolean;
  language?: string | null;
  threads?: number | null;
};

export type FullHealth = {
  status: string;
  checks: Record<string, HealthCheck>;
  tools_registered?: number;
  capabilities_registered?: number;
};

export type ControlCapability = {
  name: string;
  risk: string;
  enabled: boolean;
  description: string;
};

export type ControlAuditEvent = {
  timestamp?: string | null;
  event_type?: string | null;
  identity?: string | null;
  capability?: string | null;
  decision?: string | null;
  metadata?: Record<string, unknown>;
};

export type ChatRequest = {
  message: string;
  source?: string;
  session_id?: string | null;
};

export type ChatResponse = {
  success: boolean;
  response: string;
  task_id: string;
  agent_id: string;
  error?: string | null;
  session_id?: string | null;
  text?: string | null;
  metadata?: Record<string, unknown>;
  memory?: Record<string, unknown>;
};

export type VoicePushToTalkResponse = {
  success: boolean;
  transcript: string;
  response_text?: string | null;
  session_id?: string | null;
  state: string;
  error?: string | null;
  metadata?: Record<string, unknown>;
};

export type DashboardData = {
  health: NovaHealth | null;
  overview: ControlOverview | null;
  fullHealth: FullHealth | null;
  runtime: RuntimeStatus | null;
  voice: VoiceStatus | null;
  audit: ControlAuditEvent[];
};

export type DashboardStatus = {
  online: boolean;
  provider: string;
  model: string;
  runtimeMode: string;
  microphone: string;
  sttProvider: string;
  ttsProvider: string;
  ttsEngine: string;
  fallback: string;
  lastSpoken: string;
  apiHealth: string;
  memory: string;
  permissions: string;
  audit: string;
};

export type NovaEvent = {
  id: string;
  level: "info" | "success" | "warning" | "danger";
  title: string;
  detail: string;
  time: string;
  sample?: boolean;
};
