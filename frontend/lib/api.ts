import {
  Conversation,
  AskResponse,
  AskResponseSchema,
  ConversationRecord,
  ConversationRecordSchema,
  ConversationsResponse,
  ConversationsResponseSchema,
  DocumentsResponse,
  DocumentsResponseSchema,
  UploadResponse,
  UploadResponseSchema,
  ThoughtEventSchema,
  DoneEvent,
  DoneEventSchema,
  ErrorEvent,
  ErrorEventSchema,
} from '@/lib/schemas';
import { readEventStream } from '@/lib/event-stream';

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

/** The stored conversations, most recent first. An empty store returns an empty list. */
export async function listConversations(): Promise<ConversationsResponse> {
  const response = await fetch(`${API_BASE_URL}/conversations`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to list conversations: ${response.statusText}`);
  }

  const data = await response.json();
  return ConversationsResponseSchema.parse(data);
}

/** The whole record stored under one id: its messages, conversation id and selected document. */
export async function getConversation(conversationId: string): Promise<ConversationRecord> {
  const response = await fetch(`${API_BASE_URL}/conversations/${encodeURIComponent(conversationId)}`, {
    method: 'GET',
    headers: {
      'Content-Type': 'application/json',
    },
  });

  if (!response.ok) {
    throw new Error(`Failed to load the conversation: ${response.statusText}`);
  }

  const data = await response.json();
  return ConversationRecordSchema.parse(data);
}

interface StreamingMessageCallbacks {
  onThought: (delta: string) => void;
  /** The draft is finished and is being checked. Called at most once, and never after the answer or an error. */
  onVerifying: () => void;
  onDone: (event: DoneEvent) => void;
  onError: (event: ErrorEvent) => void;
}

// The page shows these sentences to the user. The technical reason goes into the error's cause.
const QUESTION_NOT_SENT = 'Your question could not be sent. Please try again.';
const ANSWER_INCOMPLETE = 'The answer did not arrive completely. Please ask again.';

/**
 * Asks a question and reports the answer through the callbacks while it arrives. Resolves only after one
 * valid `done` or `error` event was delivered, and otherwise rejects with a sentence for the user.
 */
export async function sendStreamingMessage(
  request: Conversation,
  callbacks: StreamingMessageCallbacks
): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`${API_BASE_URL}/ask/stream`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify(request),
    });
  } catch (error) {
    throw new Error(QUESTION_NOT_SENT, { cause: error });
  }

  if (!response.ok || !response.body) {
    throw new Error(QUESTION_NOT_SENT, { cause: `HTTP status ${response.status}` });
  }

  try {
    for await (const { name, data } of readEventStream(response.body)) {
      if (name === 'thought') {
        deliverThought(data, callbacks.onThought);
      } else if (name === 'verifying') {
        callbacks.onVerifying();
      } else if (name === 'done') {
        callbacks.onDone(DoneEventSchema.parse(JSON.parse(data)));
        return;
      } else if (name === 'error') {
        callbacks.onError(ErrorEventSchema.parse(JSON.parse(data)));
        return;
      }
    }
  } catch (error) {
    throw new Error(ANSWER_INCOMPLETE, { cause: error });
  }

  throw new Error(ANSWER_INCOMPLETE, { cause: 'The stream closed without a done or error event' });
}

// A thought is working text, so one that cannot be read is skipped and does not cost the user the answer.
function deliverThought(data: string, onThought: (delta: string) => void): void {
  let delta: string;
  try {
    delta = ThoughtEventSchema.parse(JSON.parse(data)).delta;
  } catch (error) {
    console.error('Skipped an unreadable stream event:', error);
    return;
  }
  onThought(delta);
}
