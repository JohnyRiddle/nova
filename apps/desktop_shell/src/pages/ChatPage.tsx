import { Send } from "lucide-react";
import { FormEvent, useCallback, useEffect, useState } from "react";
import { safeRequest, sendChat } from "../lib/api";
import type { ChatResponse, NovaHealth } from "../lib/types";

type ChatMessage = {
  id: string;
  role: "user" | "assistant" | "system";
  text: string;
};

export function ChatPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([
    { id: "system", role: "system", text: "Chat endpoint: /chat" },
  ]);
  const [input, setInput] = useState("");
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [online, setOnline] = useState(false);
  const [checking, setChecking] = useState(true);
  const [sending, setSending] = useState(false);

  const checkConnection = useCallback(async () => {
    setChecking(true);
    const response = await safeRequest<NovaHealth>("/health");
    setOnline(response.ok);
    setChecking(false);
  }, []);

  useEffect(() => {
    void checkConnection();
    const apiListener = () => void checkConnection();
    window.addEventListener("nova-api-base-url-change", apiListener);
    return () => window.removeEventListener("nova-api-base-url-change", apiListener);
  }, [checkConnection]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const message = input.trim();
    if (!message || !online || sending) {
      return;
    }
    const userMessage: ChatMessage = { id: crypto.randomUUID(), role: "user", text: message };
    setMessages((current) => [...current, userMessage]);
    setInput("");
    setSending(true);
    try {
      const response: ChatResponse = await sendChat({ message, session_id: sessionId });
      setSessionId(response.session_id ?? sessionId);
      setMessages((current) => [
        ...current,
        {
          id: response.task_id || crypto.randomUUID(),
          role: "assistant",
          text: response.response || response.text || response.error || "No response text returned.",
        },
      ]);
    } catch (error) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "system",
          text: error instanceof Error ? error.message : "Chat request failed",
        },
      ]);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="flex h-full min-h-[560px] flex-col">
      <div className="mb-4 flex items-center justify-between gap-4">
        <div>
          <div className="text-sm uppercase tracking-[0.22em] text-nova-muted">Chat</div>
          <h2 className="mt-1 text-3xl font-semibold">Runtime chat</h2>
        </div>
        <div className={`rounded-md border px-3 py-2 text-sm ${online ? "border-emerald-400/20 bg-emerald-400/10 text-emerald-100" : "border-red-400/20 bg-red-500/10 text-red-100"}`}>
          {checking ? "checking" : online ? "connected" : "offline"}
        </div>
      </div>

      <div className="glass-panel min-h-0 flex-1 overflow-y-auto rounded-lg p-4">
        <div className="space-y-3">
          {messages.map((message) => (
            <div
              className={`max-w-[84%] rounded-lg border border-nova-border px-4 py-3 text-sm ${
                message.role === "user"
                  ? "ml-auto bg-cyan-300/10 text-cyan-50"
                  : message.role === "assistant"
                    ? "bg-white/[0.04] text-nova-text"
                    : "bg-amber-400/10 text-amber-100"
              }`}
              key={message.id}
            >
              {message.text}
            </div>
          ))}
        </div>
      </div>

      <form className="mt-4 flex gap-3" onSubmit={(event) => void submit(event)}>
        <input
          className="h-12 min-w-0 flex-1 rounded-lg border border-nova-border bg-black/20 px-4 outline-none focus:border-cyan-300/40 disabled:opacity-50"
          disabled={!online || sending}
          onChange={(event) => setInput(event.target.value)}
          placeholder={online ? "Message NOVA runtime" : "Backend offline"}
          value={input}
        />
        <button
          className="flex h-12 items-center gap-2 rounded-lg border border-cyan-300/20 bg-cyan-300/10 px-5 text-cyan-100 disabled:cursor-not-allowed disabled:opacity-50"
          disabled={!online || sending || !input.trim()}
          type="submit"
        >
          <Send size={18} />
          Send
        </button>
      </form>
    </div>
  );
}
