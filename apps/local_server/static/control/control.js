async function json(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(path + " failed");
  return response.json();
}

async function jsonRequest(path, options = {}) {
  const response = await fetch(path, options);
  const text = await response.text();
  const payload = text ? JSON.parse(text) : {};
  if (!response.ok) throw new Error(payload.detail || path + " failed");
  return payload;
}

let memoryNodes = [];
let selectedMemoryNodeId = null;

function setOverview(data) {
  document.getElementById("overview").innerHTML = `
    <dt>Runtime</dt><dd><span class="status">${data.runtime.status}</span></dd>
    <dt>Mode</dt><dd>${data.runtime.mode}</dd>
    <dt>LLM</dt><dd>${data.llm.provider} / ${data.llm.model} / ${data.llm.available ? "available" : "unavailable"}</dd>
    <dt>CPU mode</dt><dd>${data.llm.cpu_mode}</dd>
    <dt>Desktop runtime</dt><dd>${data.desktop.runtime_mode}</dd>
    <dt>Server base URL</dt><dd>${data.desktop.server_base_url}</dd>
    <dt>NOVA_HOME</dt><dd>${data.runtime.nova_home}</dd>
    <dt>Audit</dt><dd>${data.security.audit_logger}</dd>
    <dt>Memory graph</dt><dd>${data.memory_graph.enabled ? "enabled" : "disabled"} / ${data.memory_graph.nodes_count} nodes / ${data.memory_graph.edges_count} edges</dd>
    <dt>Voice runtime</dt><dd>${data.voice_runtime.enabled ? "enabled" : "disabled"} / ${data.voice_runtime.mode} / ${data.voice_runtime.state}</dd>
    <dt>STT</dt><dd>${data.voice_runtime.stt_provider} / ${data.voice_runtime.stt_whisper_cpp_language || "n/a"} / ${data.voice_runtime.stt_whisper_cpp_threads || "n/a"} threads</dd>
    <dt>TTS</dt><dd>${data.voice_runtime.tts_provider} / fallback ${data.voice_runtime.tts_fallback_enabled ? data.voice_runtime.tts_fallback_provider : "off"}</dd>
  `;
}

function setHealth(data) {
  const rows = Object.entries(data.checks).map(([name, check]) => {
    const marker = check.ok ? "ok" : "issue";
    return `<dt>${name}</dt><dd><span class="status ${check.ok ? "" : "warning"}">${marker}</span></dd>`;
  }).join("");
  document.getElementById("health").innerHTML = `<dt>Status</dt><dd>${data.status}</dd>${rows}`;
}

function setAudit(events) {
  if (!events.length) {
    document.getElementById("audit").textContent = "No audit events yet";
    return;
  }
  document.getElementById("audit").innerHTML = `<div class="audit-list">${
    events.slice(-8).map((event) => `
      <div class="audit-item">
        <strong>${event.event_type || "event"}</strong>
        <div>${event.timestamp || ""} ${event.decision || ""} ${event.capability || ""}</div>
      </div>
    `).join("")
  }</div>`;
}

function memoryQuery() {
  const params = new URLSearchParams();
  const q = document.getElementById("memory-search").value.trim();
  const type = document.getElementById("memory-type-filter").value;
  const tag = document.getElementById("memory-tag-filter").value.trim();
  const includeArchived = document.getElementById("memory-archived-filter").checked;
  if (q) params.set("q", q);
  if (type) params.set("type", type);
  if (tag) params.set("tag", tag);
  if (includeArchived) params.set("include_archived", "true");
  params.set("limit", "100");
  return params.toString();
}

async function loadMemoryStats() {
  const stats = await json("/memory/graph/stats");
  document.getElementById("memory-stats").textContent =
    `${stats.nodes_count} nodes, ${stats.edges_count} edges, ${stats.archived_nodes_count} archived nodes`;
}

async function loadMemoryNodes() {
  const payload = await json(`/memory/nodes?${memoryQuery()}`);
  memoryNodes = payload.nodes || [];
  renderMemoryNodes();
}

function renderMemoryNodes() {
  const list = document.getElementById("memory-node-list");
  list.innerHTML = "";
  if (!memoryNodes.length) {
    list.textContent = "No memory nodes found.";
    return;
  }
  for (const node of memoryNodes) {
    const item = document.createElement("button");
    item.type = "button";
    item.className = "memory-node-item" + (node.id === selectedMemoryNodeId ? " active" : "");
    item.innerHTML = `<strong></strong><small></small>`;
    item.querySelector("strong").textContent = node.title || "(untitled)";
    item.querySelector("small").textContent = `${node.type} / ${node.tags.join(", ")}${node.archived ? " / archived" : ""}`;
    item.addEventListener("click", () => selectMemoryNode(node.id));
    list.appendChild(item);
  }
}

async function selectMemoryNode(nodeId) {
  const node = await json(`/memory/nodes/${encodeURIComponent(nodeId)}`);
  selectedMemoryNodeId = node.id;
  document.getElementById("memory-node-id").value = node.id;
  document.getElementById("memory-node-title").value = node.title;
  document.getElementById("memory-node-type").value = node.type;
  document.getElementById("memory-node-tags").value = node.tags.join(", ");
  document.getElementById("memory-node-confidence").value = node.confidence;
  document.getElementById("memory-node-content").value = node.content;
  await loadMemoryEdges(node.id);
  renderMemoryNodes();
}

async function loadMemoryEdges(nodeId) {
  const payload = await json(`/memory/nodes/${encodeURIComponent(nodeId)}/edges?include_archived=true`);
  const target = document.getElementById("memory-node-edges");
  const edges = payload.edges || [];
  if (!edges.length) {
    target.textContent = "No connected edges.";
    return;
  }
  target.innerHTML = edges.map((edge) => `
    <div class="audit-item">
      <strong>${edge.relation}</strong>
      <div>${edge.source_node_id} -> ${edge.target_node_id}${edge.archived ? " / archived" : ""}</div>
    </div>
  `).join("");
}

async function saveMemoryNode(event) {
  event.preventDefault();
  const nodeId = document.getElementById("memory-node-id").value;
  if (!nodeId) return;
  const payload = {
    title: document.getElementById("memory-node-title").value.trim(),
    content: document.getElementById("memory-node-content").value.trim(),
    tags: document.getElementById("memory-node-tags").value.split(",").map((tag) => tag.trim()).filter(Boolean),
    confidence: Number(document.getElementById("memory-node-confidence").value || "1"),
  };
  await jsonRequest(`/memory/nodes/${encodeURIComponent(nodeId)}`, {
    method: "PATCH",
    headers: {"Content-Type": "application/json"},
    body: JSON.stringify(payload),
  });
  await loadMemoryNodes();
  await selectMemoryNode(nodeId);
}

async function archiveMemoryNode() {
  const nodeId = document.getElementById("memory-node-id").value;
  if (!nodeId) return;
  await jsonRequest(`/memory/nodes/${encodeURIComponent(nodeId)}`, {method: "DELETE"});
  selectedMemoryNodeId = null;
  document.getElementById("memory-detail-form").reset();
  document.getElementById("memory-node-edges").textContent = "Select a node";
  await loadMemoryStats();
  await loadMemoryNodes();
}

async function exportMemoryGraph() {
  const payload = await json("/memory/graph/export");
  const output = document.getElementById("memory-export-output");
  output.hidden = false;
  output.textContent = JSON.stringify(payload, null, 2);
}

function bindMemoryBrowser() {
  document.getElementById("memory-refresh-button").addEventListener("click", () => {
    loadMemoryStats();
    loadMemoryNodes();
  });
  document.getElementById("memory-export-button").addEventListener("click", exportMemoryGraph);
  document.getElementById("memory-detail-form").addEventListener("submit", saveMemoryNode);
  document.getElementById("memory-archive-node-button").addEventListener("click", archiveMemoryNode);
  for (const id of ["memory-search", "memory-type-filter", "memory-tag-filter", "memory-archived-filter"]) {
    document.getElementById(id).addEventListener("change", loadMemoryNodes);
  }
}

Promise.all([
  json("/control/overview"),
  json("/control/tools"),
  json("/control/capabilities"),
  json("/control/health/full"),
  json("/control/audit/recent?limit=8"),
])
  .then(([overview, tools, capabilities, health, audit]) => {
    setOverview(overview);
    document.getElementById("tools").textContent = tools.length + " registered";
    document.getElementById("capabilities").textContent = capabilities.length + " registered";
    document.getElementById("memory-graph").textContent = `${overview.memory_graph.nodes_count} nodes, ${overview.memory_graph.edges_count} edges`;
    document.getElementById("voice-runtime").textContent = `${overview.voice_runtime.state} / STT ${overview.voice_runtime.stt_provider} / TTS ${overview.voice_runtime.tts_provider}`;
    setHealth(health);
    setAudit(audit);
    bindMemoryBrowser();
    loadMemoryStats();
    loadMemoryNodes();
  })
  .catch((error) => {
    document.getElementById("overview").innerHTML = `<dt>Error</dt><dd>${error.message}</dd>`;
  });
