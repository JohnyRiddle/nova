import { Mic, Send } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { pushToTalk, safeRequest } from "../lib/api";
import type { ApiState, VoicePushToTalkResponse, VoiceStatus } from "../lib/types";

const initialState: ApiState<VoiceStatus> = {
  data: null,
  error: null,
  loading: true,
  lastUpdated: null,
};

export function VoicePage() {
  const [state, setState] = useState<ApiState<VoiceStatus>>(initialState);
  const [textHint, setTextHint] = useState("");
  const [speak, setSpeak] = useState(true);
  const [result, setResult] = useState<VoicePushToTalkResponse | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setState((current) => ({ ...current, loading: true }));
    const response = await safeRequest<VoiceStatus>("/voice/session/status");
    setState({
      data: response.data,
      error: response.ok ? null : response.error,
      loading: false,
      lastUpdated: new Date().toLocaleTimeString(),
    });
  }, []);

  useEffect(() => {
    void load();
    const apiListener = () => void load();
    window.addEventListener("nova-api-base-url-change", apiListener);
    return () => window.removeEventListener("nova-api-base-url-change", apiListener);
  }, [load]);

  async function submitPushToTalk() {
    setSubmitting(true);
    try {
      const response = await pushToTalk(textHint || undefined, speak);
      setResult(response);
      await load();
    } catch (error) {
      setResult({
        success: false,
        transcript: "",
        response_text: null,
        state: "error",
        error: error instanceof Error ? error.message : "Push-to-talk failed",
      });
    } finally {
      setSubmitting(false);
    }
  }

  const voice = state.data;

  return (
    <div className="space-y-5">
      <div>
        <div className="text-sm uppercase tracking-[0.22em] text-nova-muted">Voice</div>
        <h2 className="mt-1 text-3xl font-semibold">Voice runtime</h2>
      </div>
      {state.error ? <div className="rounded-lg border border-red-400/20 bg-red-500/10 px-4 py-3 text-sm text-red-100">{state.error}</div> : null}

      <div className="grid gap-4 lg:grid-cols-3">
        <Metric label="STT provider" value={voice?.stt_provider ?? "offline"} />
        <Metric label="TTS provider" value={voice?.tts_provider ?? "offline"} />
        <Metric label="Microphone mode" value={voice?.mode ?? "manual"} />
        <Metric label="whisper.cpp" value={whisperSummary(voice)} wide />
        <Metric label="Voice status" value={voice?.state ?? "offline"} />
      </div>

      <div className="glass-panel rounded-lg p-5">
        <div className="flex items-center gap-2">
          <Mic className="text-cyan-200" size={20} />
          <h3 className="text-xl font-semibold">Push-to-talk test</h3>
        </div>
        <textarea
          className="mt-4 min-h-28 w-full resize-none rounded-lg border border-nova-border bg-black/20 p-3 text-sm outline-none focus:border-cyan-300/40"
          disabled={Boolean(state.error)}
          onChange={(event) => setTextHint(event.target.value)}
          placeholder="Optional text hint for manual voice test"
          value={textHint}
        />
        <div className="mt-4 flex items-center justify-between gap-3">
          <label className="flex items-center gap-2 text-sm text-nova-muted">
            <input checked={speak} onChange={(event) => setSpeak(event.target.checked)} type="checkbox" />
            speak response
          </label>
          <button
            className="flex h-10 items-center gap-2 rounded-md border border-cyan-300/20 bg-cyan-300/10 px-4 text-sm text-cyan-100 disabled:cursor-not-allowed disabled:opacity-50"
            disabled={Boolean(state.error) || submitting}
            onClick={() => void submitPushToTalk()}
            type="button"
          >
            <Send size={16} />
            Send
          </button>
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Metric label="Last transcript" value={result?.transcript || voice?.last_transcript || "none"} />
        <Metric label="Last assistant response" value={result?.response_text || voice?.last_response || result?.error || "none"} />
      </div>
    </div>
  );
}

function whisperSummary(voice: VoiceStatus | null): string {
  if (!voice) {
    return "offline";
  }
  return [
    voice.stt_whisper_cpp_enabled ? "enabled" : "disabled",
    voice.stt_whisper_cpp_language ? `lang ${voice.stt_whisper_cpp_language}` : null,
    voice.stt_whisper_cpp_threads ? `${voice.stt_whisper_cpp_threads} threads` : null,
  ]
    .filter(Boolean)
    .join(" | ");
}

function Metric({ label, value, wide = false }: { label: string; value: string; wide?: boolean }) {
  return (
    <div className={`glass-panel rounded-lg p-4 ${wide ? "lg:col-span-2" : ""}`}>
      <div className="text-sm text-nova-muted">{label}</div>
      <div className="mt-2 break-words text-lg font-semibold">{value}</div>
    </div>
  );
}
