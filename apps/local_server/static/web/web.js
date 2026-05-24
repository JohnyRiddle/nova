const config = {
  maxMessageChars: Number("__MAX_MESSAGE_CHARS__"),
  requestTimeoutMs: Number("__REQUEST_TIMEOUT_SECONDS__") * 1000,
  showRuntimeStatus: "__SHOW_RUNTIME_STATUS__" === "true",
  showControlLink: "__SHOW_CONTROL_LINK__" === "true",
};

const activeSessionKey = "nova.web.active_session.v1";
const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const sendButton = document.getElementById("send-button");
const clearButton = document.getElementById("clear-button");
const deleteButton = document.getElementById("delete-button");
const newChatButton = document.getElementById("new-chat-button");
const messageList = document.getElementById("message-list");
const sessionList = document.getElementById("session-list");
const currentSessionTitle = document.getElementById("current-session-title");
const statusPanel = document.getElementById("runtime-status");
const controlLink = document.getElementById("control-link");
const voiceState = document.getElementById("voice-state");
const voiceInputState = document.getElementById("voice-input-state");
const voiceDuration = document.getElementById("voice-duration");
const voiceFormat = document.getElementById("voice-format");
const voiceTtsState = document.getElementById("voice-tts-state");
const voiceLastResult = document.getElementById("voice-last-result");
const voiceRecordStartButton = document.getElementById("voice-record-start-button");
const voiceRecordStopButton = document.getElementById("voice-record-stop-button");
const voiceRecordCancelButton = document.getElementById("voice-record-cancel-button");
const voicePushButton = document.getElementById("voice-push-button");
const memoryDialog = document.getElementById("memory-dialog");
const memoryForm = document.getElementById("memory-form");
const memoryCancelButton = document.getElementById("memory-cancel-button");
const memoryType = document.getElementById("memory-type");
const memoryTitle = document.getElementById("memory-title");
const memoryTags = document.getElementById("memory-tags");
const memoryConfidence = document.getElementById("memory-confidence");
const memoryContent = document.getElementById("memory-content");

let messages = [];
let sessions = [];
let activeSessionId = localStorage.getItem(activeSessionKey) || null;
let selectedMemoryMessage = null;
let sending = false;
let mediaRecorder = null;
let mediaStream = null;
let audioChunks = [];
let recordingStartedAt = 0;
let recordingTimer = null;
let cancelRecording = false;

function setText(id, value, className) {
  const node = document.getElementById(id);
  node.textContent = value;
  node.className = className || "";
}

function addMessage(role, text) {
  messages.push({ id: null, role, text, createdAt: new Date().toISOString() });
  renderMessages();
}

function setVoiceInputState(state, className) {
  voiceInputState.textContent = state;
  voiceInputState.className = className || "";
}

function setRecorderButtons(state) {
  const recording = state === "recording";
  const processing = state === "processing" || sending;
  voiceRecordStartButton.disabled = recording || processing;
  voiceRecordStopButton.disabled = !recording || processing;
  voiceRecordCancelButton.disabled = !recording || processing;
}

function renderMessages() {
  messageList.innerHTML = "";
  if (!messages.length) {
    const empty = document.createElement("div");
    empty.className = "message system";
    empty.textContent = "This session is empty.";
    messageList.appendChild(empty);
    return;
  }
  for (const message of messages) {
    const item = document.createElement("div");
    item.className = "message " + message.role;
    const content = document.createElement("div");
    content.className = "message-content";
    content.textContent = message.text;
    item.appendChild(content);
    if ((message.role === "user" || message.role === "assistant") && message.id) {
      if (message.role === "assistant") {
        const memory = renderMemoryUsage(message);
        if (memory) {
          item.appendChild(memory);
        }
      }
      const actions = document.createElement("div");
      actions.className = "message-actions";
      const saveButton = document.createElement("button");
      saveButton.type = "button";
      saveButton.className = "secondary save-memory-button";
      saveButton.textContent = "Save to Memory";
      saveButton.addEventListener("click", () => openMemoryDialog(message));
      actions.appendChild(saveButton);
      item.appendChild(actions);
    }
    messageList.appendChild(item);
  }
  messageList.scrollTop = messageList.scrollHeight;
}

function renderMemoryUsage(message) {
  const memory = message.metadata && message.metadata.memory;
  if (!memory || !memory.used || !Array.isArray(memory.nodes) || !memory.nodes.length) {
    return null;
  }
  const details = document.createElement("details");
  details.className = "message-memory";
  const summary = document.createElement("summary");
  summary.textContent = `Used memory: ${memory.nodes.length} nodes`;
  details.appendChild(summary);
  const list = document.createElement("div");
  list.className = "message-memory-list";
  for (const node of memory.nodes) {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "memory-node-chip";
    item.textContent = `[${node.type}] ${node.title}`;
    item.addEventListener("click", () => showMemoryNodeDetails(node.id, item));
    list.appendChild(item);
  }
  details.appendChild(list);
  return details;
}

async function showMemoryNodeDetails(nodeId, target) {
  const existing = target.nextElementSibling;
  if (existing && existing.className === "memory-node-detail") {
    existing.remove();
    return;
  }
  const node = await fetchJson(`/memory/nodes/${encodeURIComponent(nodeId)}`);
  const detail = document.createElement("div");
  detail.className = "memory-node-detail";
  const content = (node.content || "").split(/\s+/).join(" ").slice(0, 260);
  detail.textContent = `${node.title} | ${node.type} | ${node.id}\n${content}\nconfidence: ${node.confidence}\nsource: ${JSON.stringify(node.source || {})}`;
  target.insertAdjacentElement("afterend", detail);
}

async function fetchJson(path, options = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), config.requestTimeoutMs);
  try {
    const response = await fetch(path, { ...options, signal: controller.signal });
    const text = await response.text();
    const payload = text ? JSON.parse(text) : {};
    if (!response.ok) {
      throw new Error(payload.detail || payload.error || path + " failed");
    }
    return payload;
  } finally {
    clearTimeout(timer);
  }
}

function extractAssistantText(payload) {
  return payload.response || payload.text || payload.message || payload.content || payload.reply || JSON.stringify(payload, null, 2);
}

function suggestedTitle(text) {
  return text.split(/\s+/).join(" ").slice(0, 60) || "Saved memory";
}

function openMemoryDialog(message) {
  selectedMemoryMessage = message;
  memoryType.value = "fact";
  memoryTitle.value = suggestedTitle(message.text);
  memoryTags.value = "";
  memoryConfidence.value = "1";
  memoryContent.value = message.text;
  if (typeof memoryDialog.showModal === "function") {
    memoryDialog.showModal();
  } else {
    memoryDialog.setAttribute("open", "open");
  }
}

async function saveSelectedMessageToMemory() {
  if (!selectedMemoryMessage) return;
  const tags = memoryTags.value
    .split(",")
    .map((tag) => tag.trim())
    .filter(Boolean);
  const payload = {
    type: memoryType.value,
    title: memoryTitle.value.trim() || suggestedTitle(memoryContent.value),
    content: memoryContent.value.trim(),
    tags,
    confidence: Number(memoryConfidence.value || "1"),
    source: {
      source: "web",
      type: "manual",
      session_id: activeSessionId,
      message_id: selectedMemoryMessage.id,
      message_role: selectedMemoryMessage.role,
    },
    metadata: {},
  };
  await fetchJson("/memory/nodes", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  addMessage("system", "Saved to Memory Graph.");
}

async function loadRuntimeStatus() {
  if (!config.showRuntimeStatus) {
    statusPanel.hidden = true;
    return;
  }
  try {
    const status = await fetchJson("/runtime/status");
    setText("runtime-state", status.runtime_id ? "available" : "available", "ok");
    setText("runtime-mode", status.mode || "unknown");
    const llm = status.llm || {};
    setText("llm-state", `${llm.provider || "unknown"} / ${llm.model || "unknown"} / ${llm.available ? "available" : "unavailable"}`, llm.available ? "ok" : "warn");
    setText("cpu-mode", String(llm.cpu_mode));
  } catch (error) {
    setText("runtime-state", "unavailable", "bad");
    setText("runtime-mode", "unknown");
    setText("llm-state", error.message, "warn");
    setText("cpu-mode", "unknown");
  }
}

async function loadVoiceStatus() {
  try {
    const status = await fetchJson("/voice/session/status");
    voiceState.textContent = `${status.enabled ? "enabled" : "disabled"} / ${status.state || "unknown"}`;
    voiceState.className = status.enabled ? "ok" : "warn";
    voiceTtsState.textContent = status.tts_provider || "unknown";
    voiceTtsState.className = status.tts_provider ? "ok" : "warn";
  } catch (error) {
    voiceState.textContent = "unavailable";
    voiceState.className = "warn";
    voiceTtsState.textContent = "unknown";
    voiceTtsState.className = "warn";
  }
}

async function sendMessage(message) {
  sending = true;
  sendButton.disabled = true;
  sendButton.textContent = "Sending";
  try {
    if (!activeSessionId) {
      await createSession();
    }
    const payload = await fetchJson("/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, source: "web", session_id: activeSessionId }),
    });
    activeSessionId = payload.session_id || activeSessionId;
    localStorage.setItem(activeSessionKey, activeSessionId);
    addMessage("assistant", extractAssistantText(payload));
    await loadSessions();
    await loadSession(activeSessionId);
  } catch (error) {
    addMessage("system", "NOVA Web error: " + error.message);
  } finally {
    sending = false;
    sendButton.disabled = false;
    sendButton.textContent = "Send";
  }
}

async function pushToTalkTest() {
  if (sending) return;
  const textHint = input.value.trim();
  if (!textHint) {
    addMessage("system", "Type text first, then use Push to Talk test.");
    return;
  }
  if (textHint.length > config.maxMessageChars) {
    addMessage("system", `Voice test text is too long. Limit: ${config.maxMessageChars} characters.`);
    return;
  }
  sending = true;
  voicePushButton.disabled = true;
  sendButton.disabled = true;
  voicePushButton.textContent = "Listening";
  try {
    if (!activeSessionId) {
      await createSession();
    }
    const payload = await fetchJson("/voice/push-to-talk", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text_hint: textHint, session_id: activeSessionId, speak: true }),
    });
    if (!payload.success) {
      addMessage("system", "Voice test failed: " + (payload.error || "unknown error"));
      return;
    }
    const tts = payload.tts && payload.tts.metadata ? payload.tts.metadata : {};
    voiceTtsState.textContent = `${tts.provider || "unknown"} / ${tts.fallback_used ? "fallback used" : (tts.spoken ? "spoken" : "not spoken")}`;
    voiceTtsState.className = tts.fallback_used ? "warn" : "ok";
    activeSessionId = payload.session_id || activeSessionId;
    localStorage.setItem(activeSessionKey, activeSessionId);
    input.value = "";
    await loadSessions();
    await loadSession(activeSessionId);
    await loadVoiceStatus();
  } catch (error) {
    addMessage("system", "Voice test error: " + error.message);
  } finally {
    sending = false;
    voicePushButton.disabled = false;
    sendButton.disabled = false;
    voicePushButton.textContent = "Push to Talk test";
  }
}

async function startBrowserRecording() {
  if (sending || mediaRecorder) return;
  if (!navigator.mediaDevices || !window.MediaRecorder) {
    addMessage("system", "Browser audio recording is not supported here.");
    setVoiceInputState("error", "bad");
    return;
  }
  try {
    setVoiceInputState("requesting microphone permission", "warn");
    mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
    audioChunks = [];
    cancelRecording = false;
    const preferredType = MediaRecorder.isTypeSupported("audio/webm") ? "audio/webm" : "";
    mediaRecorder = new MediaRecorder(mediaStream, preferredType ? { mimeType: preferredType } : undefined);
    voiceFormat.textContent = mediaRecorder.mimeType || "browser default";
    mediaRecorder.addEventListener("dataavailable", (event) => {
      if (event.data && event.data.size > 0) {
        audioChunks.push(event.data);
      }
    });
    mediaRecorder.addEventListener("stop", () => {
      finishBrowserRecording();
    });
    recordingStartedAt = Date.now();
    recordingTimer = window.setInterval(updateRecordingDuration, 100);
    mediaRecorder.start();
    setVoiceInputState("recording", "ok");
    setRecorderButtons("recording");
  } catch (error) {
    cleanupRecorder();
    setVoiceInputState("error", "bad");
    addMessage("system", "Microphone error: " + error.message);
  }
}

function stopBrowserRecording({ cancel = false } = {}) {
  if (!mediaRecorder) return;
  cancelRecording = cancel;
  setVoiceInputState(cancel ? "canceling" : "processing", cancel ? "warn" : "ok");
  setRecorderButtons("processing");
  mediaRecorder.stop();
}

async function finishBrowserRecording() {
  window.clearInterval(recordingTimer);
  recordingTimer = null;
  const chunks = audioChunks.slice();
  const mimeType = mediaRecorder ? mediaRecorder.mimeType || "audio/webm" : "audio/webm";
  cleanupRecorder();
  if (cancelRecording) {
    setVoiceInputState("idle", "");
    return;
  }
  const blob = new Blob(chunks, { type: mimeType });
  voiceFormat.textContent = mimeType || "unknown";
  await sendVoiceAudioBlob(blob, mimeType);
}

async function sendVoiceAudioBlob(blob, mimeType) {
  if (!blob.size) {
    addMessage("system", "No audio was recorded.");
    setVoiceInputState("error", "bad");
    return;
  }
  sending = true;
  setRecorderButtons("processing");
  setVoiceInputState("processing", "warn");
  try {
    if (!activeSessionId) {
      await createSession();
    }
    const extension = mimeType.includes("ogg") ? "ogg" : mimeType.includes("wav") ? "wav" : "webm";
    const formData = new FormData();
    formData.append("file", blob, `speech.${extension}`);
    formData.append("speak", "true");
    formData.append("session_id", activeSessionId || "");
    const payload = await fetchJson("/voice/push-to-talk", {
      method: "POST",
      body: formData,
    });
    if (!payload.success) {
      addMessage("system", "Voice recording failed: " + (payload.error || "unknown error"));
      setVoiceInputState("error", "bad");
      return;
    }
    activeSessionId = payload.session_id || activeSessionId;
    localStorage.setItem(activeSessionKey, activeSessionId);
    updateVoiceResult(payload);
    await loadSessions();
    await loadSession(activeSessionId);
    setVoiceInputState("success", "ok");
  } catch (error) {
    addMessage("system", "Voice upload error: " + error.message);
    setVoiceInputState("error", "bad");
  } finally {
    sending = false;
    setRecorderButtons("idle");
  }
}

function updateVoiceResult(payload) {
  const tts = payload.tts && payload.tts.metadata ? payload.tts.metadata : {};
  voiceLastResult.textContent = `${payload.transcript || "no transcript"} -> ${payload.response_text || "no response"}`;
  voiceTtsState.textContent = `${tts.provider || "unknown"} / ${tts.fallback_used ? "fallback used" : (tts.spoken ? "spoken" : "not spoken")}`;
  voiceTtsState.className = tts.fallback_used ? "warn" : "ok";
}

function updateRecordingDuration() {
  const seconds = (Date.now() - recordingStartedAt) / 1000;
  voiceDuration.textContent = `${seconds.toFixed(1)}s`;
}

function cleanupRecorder() {
  if (mediaStream) {
    for (const track of mediaStream.getTracks()) {
      track.stop();
    }
  }
  mediaStream = null;
  mediaRecorder = null;
  audioChunks = [];
  window.clearInterval(recordingTimer);
  recordingTimer = null;
  setRecorderButtons("idle");
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  if (sending) return;
  const message = input.value.trim();
  if (!message) return;
  if (message.length > config.maxMessageChars) {
    addMessage("system", `Message is too long. Limit: ${config.maxMessageChars} characters.`);
    return;
  }
  addMessage("user", message);
  input.value = "";
  sendMessage(message);
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.ctrlKey && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

clearButton.addEventListener("click", () => {
  if (!activeSessionId) return;
  clearSession(activeSessionId);
});

deleteButton.addEventListener("click", () => {
  if (!activeSessionId) return;
  deleteSession(activeSessionId);
});

newChatButton.addEventListener("click", () => {
  createSession();
});

voicePushButton.addEventListener("click", () => {
  pushToTalkTest();
});

voiceRecordStartButton.addEventListener("click", () => {
  startBrowserRecording();
});

voiceRecordStopButton.addEventListener("click", () => {
  stopBrowserRecording();
});

voiceRecordCancelButton.addEventListener("click", () => {
  stopBrowserRecording({ cancel: true });
});

memoryCancelButton.addEventListener("click", () => {
  memoryDialog.close();
});

memoryForm.addEventListener("submit", (event) => {
  event.preventDefault();
  saveSelectedMessageToMemory()
    .then(() => memoryDialog.close())
    .catch((error) => addMessage("system", "Memory save failed: " + error.message));
});

if (!config.showControlLink) {
  controlLink.hidden = true;
}

input.maxLength = config.maxMessageChars;

async function createSession() {
  const payload = await fetchJson("/chat/sessions", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({}),
  });
  activeSessionId = payload.session_id;
  localStorage.setItem(activeSessionKey, activeSessionId);
  await loadSessions();
  await loadSession(activeSessionId);
}

async function loadSessions() {
  const payload = await fetchJson("/chat/sessions");
  sessions = payload.sessions || [];
  renderSessions();
  if (!sessions.length) {
    await createSession();
    return;
  }
  if (!activeSessionId || !sessions.some((session) => session.id === activeSessionId)) {
    activeSessionId = sessions[0].id;
    localStorage.setItem(activeSessionKey, activeSessionId);
  }
}

function renderSessions() {
  sessionList.innerHTML = "";
  for (const session of sessions) {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "session-item" + (session.id === activeSessionId ? " active" : "");
    item.innerHTML = `<span class="session-title"></span><span class="session-meta"></span>`;
    item.querySelector(".session-title").textContent = session.title || "New Chat";
    item.querySelector(".session-meta").textContent = `${session.message_count || 0} messages`;
    item.addEventListener("click", () => loadSession(session.id));
    sessionList.appendChild(item);
  }
}

async function loadSession(sessionId) {
  const session = await fetchJson(`/chat/sessions/${encodeURIComponent(sessionId)}`);
  activeSessionId = session.id;
  localStorage.setItem(activeSessionKey, activeSessionId);
  currentSessionTitle.textContent = session.title || "New Chat";
  messages = (session.messages || []).map((message) => ({
    id: message.id,
    role: message.role,
    text: message.content,
    createdAt: message.created_at,
    metadata: message.metadata || {},
  }));
  renderSessions();
  renderMessages();
}

async function clearSession(sessionId) {
  await fetchJson(`/chat/sessions/${encodeURIComponent(sessionId)}/clear`, { method: "POST" });
  await loadSession(sessionId);
  await loadSessions();
}

async function deleteSession(sessionId) {
  await fetchJson(`/chat/sessions/${encodeURIComponent(sessionId)}`, { method: "DELETE" });
  activeSessionId = null;
  localStorage.removeItem(activeSessionKey);
  await loadSessions();
  if (activeSessionId) {
    await loadSession(activeSessionId);
  }
}

loadSessions()
  .then(() => activeSessionId && loadSession(activeSessionId))
  .catch((error) => addMessage("system", "Could not load chat sessions: " + error.message));
loadRuntimeStatus();
loadVoiceStatus();
