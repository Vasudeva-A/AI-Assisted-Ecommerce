import { apiRequest } from "./client";

const API_BASE = (import.meta.env.VITE_API_BASE_URL || "/api/v1").replace(/\/$/, "");

function readCookie(name) {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

async function getCsrfToken() {
  let token = readCookie("csrftoken");
  if (token) return token;
  const response = await fetch(`${API_BASE}/auth/csrf/`, {
    method: "GET",
    credentials: "include",
  });
  if (response.ok) {
    const data = await response.json();
    token = data.csrfToken || readCookie("csrftoken");
  }
  return token;
}

function parseSseBlock(rawBlock) {
  let event = "message";
  const dataLines = [];
  for (const line of rawBlock.split("\n")) {
    if (line.startsWith("event:")) {
      event = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trim());
    }
  }
  if (!dataLines.length) return null;
  try {
    return { event, data: JSON.parse(dataLines.join("\n")) };
  } catch {
    return null;
  }
}

export const agentApi = {
  getStatus: () => apiRequest("/agent/status/"),
  getHistory: () => apiRequest("/agent/history/"),
  clearHistory: () => apiRequest("/agent/history/", { method: "DELETE" }),
  confirmAction: (actionId) =>
    apiRequest(`/agent/actions/${actionId}/confirm/`, { method: "POST" }),
  cancelAction: (actionId) => apiRequest(`/agent/actions/${actionId}/cancel/`, { method: "POST" }),

  async streamChat(message, handlers = {}, signal) {
    const csrfToken = await getCsrfToken();
    const response = await fetch(`${API_BASE}/agent/chat/`, {
      method: "POST",
      credentials: "include",
      signal,
      headers: {
        "Content-Type": "application/json",
        ...(csrfToken ? { "X-CSRFToken": csrfToken } : {}),
      },
      body: JSON.stringify({ message }),
    });

    if (!response.ok) {
      let detail = "Could not send message right now. Please try again.";
      try {
        const body = await response.json();
        detail = body?.message?.[0] || body?.detail || detail;
      } catch {
        // Keep generic fallback text when body is not JSON.
      }
      throw new Error(detail);
    }

    if (!response.body) {
      throw new Error("Streaming is not supported in this browser.");
    }

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let separatorIndex = buffer.indexOf("\n\n");
      while (separatorIndex !== -1) {
        const rawBlock = buffer.slice(0, separatorIndex).trim();
        buffer = buffer.slice(separatorIndex + 2);
        if (rawBlock) {
          const parsed = parseSseBlock(rawBlock);
          if (parsed && handlers[parsed.event]) {
            handlers[parsed.event](parsed.data);
          }
        }
        separatorIndex = buffer.indexOf("\n\n");
      }
    }
  },
};
