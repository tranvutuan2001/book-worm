import {
  Conversation,
  AskResponse,
  AskResponseSchema,
  DocumentsResponse,
  DocumentsResponseSchema,
  UploadResponse,
  UploadResponseSchema,
  ThoughtEventSchema,
  MessageEventSchema,
  DoneEvent,
  DoneEventSchema,
  ErrorEvent,
  ErrorEventSchema,
} from '@/lib/schemas';

// PDF viewer URL helper
export function getPDFUrl(documentName: string): string {
  return `${API_BASE_URL}/documents/${encodeURIComponent(documentName)}/file`;
}

// The frontend uses Next.js rewrites (see next.config.ts) to proxy requests:
//   /api/*  -> backend service
// This keeps the browser code using relative paths only, so no URL is baked
// into the browser bundle at build time.
const API_BASE_URL = 'http://localhost:8000';

export async function sendMessage(request: Conversation): Promise<AskResponse> {
  const response = await fetch(`${API_BASE_URL}/ask`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    throw new Error(`Failed to send message: ${response.statusText}`);
  }

  const data = await response.json();
  return AskResponseSchema.parse(data);
}

export async function uploadDocument(file: File): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('file', file);

  const response = await fetch(`${API_BASE_URL}/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    throw new Error(`Failed to upload document: ${response.statusText}`);
  }

  const data = await response.json();
  return UploadResponseSchema.parse(data);
}

export async function listDocuments(): Promise<DocumentsResponse> {
  const response = await fetch(`${API_BASE_URL}/documents`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to list documents: ${response.statusText}`);
  }

  const data = await response.json();
  return DocumentsResponseSchema.parse(data);
}

interface StreamingMessageCallbacks {
  onThought: (delta: string) => void;
  onMessage: (delta: string) => void;
  onDone: (event: DoneEvent) => void;
  onError: (event: ErrorEvent) => void;
}

export async function sendStreamingMessage(
  request: Conversation,
  callbacks: StreamingMessageCallbacks
): Promise<void> {
  const response = await fetch(`${API_BASE_URL}/ask/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify(request),
  });

  if (!response.ok) {
    throw new Error(`Failed to start stream: ${response.statusText}`);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error('Response body is not readable');
  }

  const decoder = new TextDecoder();
  let currentEvent: 'thought' | 'message' | 'done' | 'error' | null = null;

  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;

      const chunk = decoder.decode(value, { stream: true });
      const lines = chunk.split('\n');

      for (const line of lines) {
        if (line.startsWith('event: ')) {
          const eventType = line.substring(7).trim();
          if (
            eventType === 'thought' ||
            eventType === 'message' ||
            eventType === 'done' ||
            eventType === 'error'
          ) {
            currentEvent = eventType;
          }
        } else if (line.startsWith('data: ')) {
          const dataStr = line.substring(6).trim();
          if (!currentEvent) continue;

          try {
            const data = JSON.parse(dataStr);

            if (currentEvent === 'thought') {
              const parsed = ThoughtEventSchema.parse(data);
              callbacks.onThought(parsed.delta);
            } else if (currentEvent === 'message') {
              const parsed = MessageEventSchema.parse(data);
              callbacks.onMessage(parsed.delta);
            } else if (currentEvent === 'done') {
              const parsed = DoneEventSchema.parse(data);
              callbacks.onDone(parsed);
            } else if (currentEvent === 'error') {
              const parsed = ErrorEventSchema.parse(data);
              callbacks.onError(parsed);
            }
          } catch (err) {
            // Skip malformed events
            console.error('Failed to parse SSE event:', err);
          }

          currentEvent = null;
        }
      }
    }
  } finally {
    reader.releaseLock();
  }
}
