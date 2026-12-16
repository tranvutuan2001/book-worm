'use client';

import { useState, useEffect } from 'react';
import { getConversation, listConversations } from '@/lib/api';
import { ConversationRecord, ConversationSummary } from '@/lib/schemas';

interface ConversationListProps {
  /** Called with the whole record once an entry was clicked and its record has loaded. */
  onOpen: (conversation: ConversationRecord) => void;
  /** Raised by the page whenever a conversation has been opened or continued, so this reads the storage again. */
  refreshToken: number;
}

// Two conversations on the same document with the same first question are still told apart by when
// each one was last stored, so an entry shows that too.
function storedAtLabel(milliseconds: number): string {
  return new Date(milliseconds).toLocaleString([], {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

// An entry is told apart by the document it was about, its first question and the time it was last
// stored. The backend returns them most recent first. Clicking an entry loads its whole record into
// the chat, so a follow-up question continues that conversation.
export default function ConversationList({ onOpen, refreshToken }: ConversationListProps) {
  const [conversations, setConversations] = useState<ConversationSummary[]>([]);
  // True while a read of the stored conversations is in flight, on first load and on every refresh.
  // Entries keep their place while a refresh runs, so a list you were reading does not vanish.
  const [loading, setLoading] = useState(true);
  // Why the last read failed, or null. The entries stay on screen to retry from.
  const [error, setError] = useState<string | null>(null);
  // The id of the conversation being opened, or null while no record is loading. While one
  // is loading every entry is disabled, so the same conversation cannot be requested twice.
  const [openingId, setOpeningId] = useState<string | null>(null);
  const [openError, setOpenError] = useState<string | null>(null);

  const loadConversations = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await listConversations();
      setConversations(response.conversations);
    } catch (err) {
      console.error('Failed to load conversations:', err);
      setError('Could not load your conversations.');
    } finally {
      setLoading(false);
    }
  };

  // Read the storage again whenever the page raises the token, so a conversation you have just had
  // shows up without a manual reload. Entries stay on screen while that read runs.
  useEffect(() => {
    loadConversations();
  }, [refreshToken]);

  const handleOpen = async (conversationId: string) => {
    setOpeningId(conversationId);
    setOpenError(null);
    try {
      onOpen(await getConversation(conversationId));
    } catch (err) {
      console.error('Failed to open the conversation:', err);
      setOpenError('Could not open this conversation. Please try again.');
    } finally {
      setOpeningId(null);
    }
  };

  const hasEntries = conversations.length > 0;

  if (error && !hasEntries) {
    return (
      <div className="p-4 text-center">
        <p className="text-red-600 mb-2">{error}</p>
        <button
          onClick={loadConversations}
          className="px-4 py-2 text-sm bg-purple-600 text-white rounded hover:bg-purple-700 transition-colors"
        >
          Retry
        </button>
      </div>
    );
  }

  if (loading && !hasEntries) {
    return (
      <div className="flex items-center justify-center p-4">
        <div className="w-6 h-6 border-2 border-purple-600 border-t-transparent rounded-full animate-spin"></div>
        <span className="ml-2 text-gray-600">Loading conversations...</span>
      </div>
    );
  }

  return (
    <div>
      <h3 className="font-medium text-gray-900 mb-3">Past Conversations</h3>
      {/* A list that could not be read keeps its reason here, with the entries on screen to try again. */}
      {error && (
        <p className="mb-2 text-sm text-red-600">
          {error}{' '}
          <button
            type="button"
            onClick={loadConversations}
            className="font-medium text-red-700 underline"
          >
            Retry
          </button>
        </p>
      )}
      {/* A record that could not be loaded keeps its reason here; the entries stay clickable to retry. */}
      {openError && <p className="mb-2 text-sm text-red-600">{openError}</p>}
      {loading && (
        <p className="mb-2 text-xs text-gray-500" role="status">
          Updating the list...
        </p>
      )}

      {!hasEntries && (
        <div className="p-4 text-center text-gray-600">
          <svg
            className="w-12 h-12 mx-auto mb-2 text-gray-400"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
            />
          </svg>
          <p>No past conversations yet</p>
          <p className="text-sm">Ask a question about a document and it will be kept here.</p>
        </div>
      )}

      {hasEntries && (
        <ul className="space-y-2">
          {conversations.map((conversation) => (
            <li key={conversation.id}>
              <button
                type="button"
                onClick={() => handleOpen(conversation.id)}
                disabled={openingId !== null}
                className={`w-full text-left p-3 rounded-xl border-2 border-gray-200 bg-white transition-colors ${
                  openingId === conversation.id
                    ? 'border-purple-300 bg-purple-50'
                    : 'hover:bg-purple-50 hover:border-purple-300'
                } disabled:opacity-60`}
              >
                <div className="flex items-start">
                  {openingId === conversation.id ? (
                    <div
                      className="w-5 h-5 mr-3 mt-0.5 border-2 border-purple-600 border-t-transparent rounded-full animate-spin"
                      aria-hidden="true"
                    ></div>
                  ) : (
                    <svg
                      className="w-5 h-5 mr-3 mt-0.5 text-gray-400"
                      fill="none"
                      stroke="currentColor"
                      viewBox="0 0 24 24"
                    >
                      <path
                        strokeLinecap="round"
                        strokeLinejoin="round"
                        strokeWidth={2}
                        d="M8 12h.01M12 12h.01M16 12h.01M21 12c0 4.418-4.03 8-9 8a9.863 9.863 0 01-4.255-.949L3 20l1.395-3.72C3.512 15.042 3 13.574 3 12c0-4.418 4.03-8 9-8s9 3.582 9 8z"
                      />
                    </svg>
                  )}
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-medium text-gray-900 line-clamp-2">
                      {conversation.first_question}
                    </p>
                    <p className="text-xs text-gray-600">
                      {conversation.document_name ? conversation.document_name : 'No document selected'}
                    </p>
                    <p className="text-xs text-gray-500">{storedAtLabel(conversation.updated_at)}</p>
                    {openingId === conversation.id && (
                      <p className="text-xs text-gray-600 mt-1" role="status">
                        Opening conversation...
                      </p>
                    )}
                  </div>
                </div>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}