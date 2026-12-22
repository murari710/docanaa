import type {
  BatchUploadResponse,
  ChatStreamEvent,
  ConversationRecord,
  DocumentRecord,
  DocumentSummary,
  HealthStatus,
  MessageRecord,
  SourceCitation,
} from "../types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "";

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
    ...init,
  });

  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const payload = await response.json();
      if (payload?.detail) detail = String(payload.detail);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

export const apiClient = {
  getHealth: (): Promise<HealthStatus> => requestJson("/api/health"),

  listDocuments: async (): Promise<DocumentRecord[]> => {
    const res = await requestJson<{ documents: DocumentRecord[] }>("/api/documents");
    return res.documents;
  },

  uploadDocuments: (
    files: File[],
    onProgress?: (percent: number) => void
  ): Promise<BatchUploadResponse> =>
    new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      const formData = new FormData();
      files.forEach((file) => formData.append("files", file));

      xhr.open("POST", `${API_BASE}/api/documents/upload`);
      xhr.upload.onprogress = (event) => {
        if (event.lengthComputable && onProgress) {
          onProgress(Math.round((event.loaded / event.total) * 100));
        }
      };
      xhr.onload = () => {
        if (xhr.status >= 200 && xhr.status < 300) {
          try {
            resolve(JSON.parse(xhr.responseText) as BatchUploadResponse);
          } catch {
            reject(new Error("Invalid upload response from server."));
          }
        } else {
          let detail = `Upload failed (${xhr.status})`;
          try {
            const err = JSON.parse(xhr.responseText);
            if (err?.detail) detail = String(err.detail);
          } catch {
            // ignore
          }
          reject(new Error(detail));
        }
      };
      xhr.onerror = () => reject(new Error("Network error while uploading documents."));
      xhr.send(formData);
    }),

  deleteDocument: (documentId: string): Promise<{ deleted: boolean }> =>
    requestJson(`/api/documents/${encodeURIComponent(documentId)}`, { method: "DELETE" }),

  listConversations: async (): Promise<ConversationRecord[]> => {
    const res = await requestJson<{ conversations: ConversationRecord[] }>("/api/conversations");
    return res.conversations;
  },

  createConversation: (title = "New Conversation"): Promise<ConversationRecord> =>
    requestJson("/api/conversations", {
      method: "POST",
      body: JSON.stringify({ title }),
    }),

  renameConversation: (conversationId: string, title: string): Promise<ConversationRecord> =>
    requestJson(`/api/conversations/${encodeURIComponent(conversationId)}`, {
      method: "PATCH",
      body: JSON.stringify({ title }),
    }),

  deleteConversation: (conversationId: string): Promise<{ deleted: boolean }> =>
    requestJson(`/api/conversations/${encodeURIComponent(conversationId)}`, {
      method: "DELETE",
    }),

  getMessages: async (conversationId: string): Promise<MessageRecord[]> => {
    const res = await requestJson<{ messages: MessageRecord[] }>(
      `/api/conversations/${encodeURIComponent(conversationId)}/messages`
    );
    return res.messages;
  },

  streamChat: async (
    payload: {
      conversation_id: string;
      question: string;
      document_ids?: string[] | null;
    },
    onEvent: (event: ChatStreamEvent) => void
  ): Promise<void> => {
    await _consumeSse(`${API_BASE}/api/chat/stream`, payload, onEvent);
  },

  streamRegenerate: async (
    conversationId: string,
    payload: { document_ids?: string[] | null },
    onEvent: (event: ChatStreamEvent) => void
  ): Promise<void> => {
    await _consumeSse(
      `${API_BASE}/api/chat/${encodeURIComponent(conversationId)}/regenerate/stream`,
      payload,
      onEvent
    );
  },

  summarizeDocuments: (documentIds: string[]): Promise<DocumentSummary> =>
    requestJson("/api/summarize", {
      method: "POST",
      body: JSON.stringify({ document_ids: documentIds }),
    }),

  exportAnswer: async (payload: {
    question: string;
    answer: string;
    sources: SourceCitation[];
    format: "txt" | "pdf";
  }): Promise<void> => {
    const response = await fetch(`${API_BASE}/api/export`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!response.ok) {
      throw new Error(`Export failed (${response.status})`);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `docana-answer.${payload.format}`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  },
};

async function _consumeSse(
  url: string,
  body: unknown,
  onEvent: (event: ChatStreamEvent) => void
): Promise<void> {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!response.ok || !response.body) {
    let detail = `Streaming request failed (${response.status})`;
    try {
      const payload = await response.json();
      if (payload?.detail) detail = String(payload.detail);
    } catch {
      // ignore
    }
    throw new Error(detail);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";

    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line.startsWith("data:")) continue;
      const jsonStr = line.slice(5).trim();
      if (!jsonStr) continue;
      try {
        onEvent(JSON.parse(jsonStr) as ChatStreamEvent);
      } catch {
        // skip
      }
    }
  }
}
