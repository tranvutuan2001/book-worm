'use client';

import { useState, useRef, useEffect } from 'react';
import MessageBubble from '@/components/MessageBubble';
import ChatInput from '@/components/ChatInput';
import ChatHeader from '@/components/ChatHeader';
import DocumentUpload from '@/components/DocumentUpload';
import DocumentList from '@/components/DocumentList';
import ConversationList from '@/components/ConversationList';
import PDFViewer from '@/components/PDFViewer';
import ThinkingBlock from '@/components/ThinkingBlock';
import { Conversation, Message, Citation, ConversationRecord, ThinkingLevel } from '@/lib/schemas';
import { getConversation, sendStreamingMessage } from '@/lib/api';
import { forgetOpenConversation, loadOpenConversationId, rememberOpenConversation } from '@/lib/open-conversation';

// Message ids must be unique because they are used as React keys. Date.now()
// alone is not enough: two messages created in the same millisecond (the user
// message and the assistant reply, whose id the backend derives from the
// request timestamp it echoes back) would collide. A module-level counter
// guarantees uniqueness for the lifetime of the page.
let messageCounter = 0;
function nextMessageId(): string {
  return `msg-${Date.now()}-${++messageCounter}`;
}

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  // Text streamed before an answer failed, by the id of the error message. It can hold an unchecked draft,
  // so it is kept apart from `messages`, which are sent back to the model with the next question.
  const [unfinishedThoughts, setUnfinishedThoughts] = useState<Record<string, string>>({});
  const [isLoading, setIsLoading] = useState(false);
  const [streamingThought, setStreamingThought] = useState<string>('');
  const [thinkingLevel, setThinkingLevel] = useState<ThinkingLevel>('high');
  // null means the user has not toggled the thought block; it then follows the
  // automatic behaviour (open while thinking, collapsed once the check starts).
  const [thoughtOverride, setThoughtOverride] = useState<boolean | null>(null);
  const [thoughtSeconds, setThoughtSeconds] = useState<number | null>(null);
  // The question in the composer, owned here rather than by the input so a turn that fails cannot take
  // what was typed away.
  const [question, setQuestion] = useState('');
  // True while the question in the composer has not been answered, because its turn failed. Its button then
  // offers to ask it again, so re-asking takes one click and no retyping.
  const [isUnanswered, setIsUnanswered] = useState(false);
  const [conversationId, setConversationId] = useState<string>();
  const [selectedDocument, setSelectedDocument] = useState<string | null>(null);
  const [showSidebar, setShowSidebar] = useState(false);
  const [uploadSuccess, setUploadSuccess] = useState<string | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [selectedCitation, setSelectedCitation] = useState<Citation | null>(null);
  const [selectionId, setSelectionId] = useState(0);
  // True while the conversation that was open when the page last closed is being read back, so the
  // chat does not offer a composer whose question would be sent without that conversation's history.
  const [isRestoring, setIsRestoring] = useState(false);
  // Why the last open conversation could not be read back, or null. The reason stays on screen until
  // the user does something that replaces it, such as asking a question or picking another document.
  const [restoreError, setRestoreError] = useState<string | null>(null);
  // Raised whenever a conversation has been opened or continued, so the sidebar reads the stored
  // conversations again instead of waiting for a manual reload.
  const [refreshToken, setRefreshToken] = useState(0);
  // True while the finished draft is being checked.
  const [isVerifying, setIsVerifying] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  // When the first thought text arrived, used to show how long the model thought.
  const thinkStartRef = useRef<number | null>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, streamingThought, isVerifying]);

  // A reload resumes the conversation that was open when the page last closed. Only its id was kept on
  // this machine; the messages, the conversation id and the selected document come from the stored record
  // itself, read back through the same client an entry click uses.
  const restoreLastOpenConversation = async () => {
    const savedId = loadOpenConversationId();
    if (!savedId) return;
    setIsRestoring(true);
    setRestoreError(null);
    try {
      const record = await getConversation(savedId);
      setMessages(record.message_list);
      setSelectedDocument(record.document_name);
      setConversationId(record.id);
    } catch (error) {
      console.error('Failed to restore the last conversation:', error);
      setRestoreError('Could not load your last conversation.');
    } finally {
      setIsRestoring(false);
    }
  };

  // The saved id is read once when the page loads, before anything can be typed: a reload puts the
  // conversation back on screen instead of discarding it.
  useEffect(() => {
    restoreLastOpenConversation();
  }, []);

  const resetStreamingState = () => {
    setStreamingThought('');
    setThoughtOverride(null);
    setThoughtSeconds(null);
    setIsVerifying(false);
    thinkStartRef.current = null;
  };

  // The thought block is open while the model is thinking and collapses once
  // the check starts, unless the user has toggled it manually.
  const thinkingOpen = thoughtOverride ?? !isVerifying;

  const thoughtLabel =
    thoughtSeconds !== null ? `Thought for ${thoughtSeconds}s` : 'Thinking…';

  const handleSendMessage = async (content: string) => {
    // Add user message
    const userMessage: Message = {
      id: nextMessageId(),
      role: 'user',
      content,
      timestamp: Date.now(),
    };

    setMessages((prev) => [...prev, userMessage]);
    // The question is on its way, so the composer is empty while the turn runs. A failed turn puts it back
    // below, so nothing that was typed is lost.
    setQuestion('');
    setIsUnanswered(false);
    setIsLoading(true);
    setRestoreError(null);
    resetStreamingState();

    let streamedText = '';

    const showFailure = (reason: string) => {
      const errorMessage: Message = {
        id: nextMessageId(),
        role: 'assistant',
        content: `Sorry, I encountered an error: ${reason}`,
        timestamp: Date.now(),
      };

      if (streamedText) {
        setUnfinishedThoughts((prev) => ({ ...prev, [errorMessage.id]: streamedText }));
      }
      setMessages((prev) => [...prev, errorMessage]);
      // Nothing was answered, so the question comes back to the composer instead of being discarded.
      setQuestion(content);
      setIsUnanswered(true);
      resetStreamingState();
    };

    try {
      // Prepare conversation with all messages including the new one
      const currentConversationId = conversationId || `conv-${Date.now()}`;
      if (!conversationId) {
        setConversationId(currentConversationId);
      }

      const conversation: Conversation = {
        id: currentConversationId,
        message_list: [...messages, userMessage],
        timestamp: Date.now(),
        document_name: selectedDocument,
        thinking_level: thinkingLevel,
      };

      // Call the streaming API
      await sendStreamingMessage(conversation, {
        onThought: (delta) => {
          // The backend also sends empty deltas, which are not a thought yet.
          if (delta && thinkStartRef.current === null) {
            thinkStartRef.current = Date.now();
          }
          streamedText += delta;
          setStreamingThought(streamedText);
        },
        onVerifying: () => {
          setIsVerifying(true);
          if (thinkStartRef.current !== null) {
            setThoughtSeconds(
              Math.max(1, Math.round((Date.now() - thinkStartRef.current) / 1000))
            );
          }
        },
        onDone: (event) => {
          // Update conversation ID from response
          setConversationId(event.conversation_id);
          // The exchange is stored only once the turn completes, so the pointer is written here:
          // a failed or interrupted turn can never leave an id naming a conversation that was not saved.
          rememberOpenConversation(event.conversation_id);

          const assistantMessage: Message = {
            id: nextMessageId(),
            role: 'assistant',
            content: event.message,
            timestamp: event.timestamp,
            citations: event.citations,
            // Reasoning and answer are kept as separate fields, so history renders
            // correctly after a reload.
            reasoning: event.reasoning,
          };

          setMessages((prev) => [...prev, assistantMessage]);
          resetStreamingState();
        },
        onError: (event) => {
          console.error('Stream error:', event.message);
          showFailure(event.message);
        },
      });
    } catch (error) {
      console.error('Failed to send message:', error);
      showFailure(error instanceof Error ? error.message : 'Unknown error');
    } finally {
      setIsLoading(false);
      // The turn has ended, so a conversation has been stored or updated: read the list again.
      setRefreshToken((token) => token + 1);
    }
  };

  const handleUploadComplete = (filename: string) => {
    setUploadSuccess(`Successfully uploaded: ${filename}`);
    setUploadError(null);
    setTimeout(() => setUploadSuccess(null), 3000);
  };

  const handleUploadError = (error: string) => {
    setUploadError(error);
    setUploadSuccess(null);
    setTimeout(() => setUploadError(null), 5000);
  };

  const handleDocumentSelect = (documentName: string) => {
    const newDocument = documentName === selectedDocument ? null : documentName;
    setSelectedDocument(newDocument);

    // Clear chat and citation when switching documents
    if (newDocument !== selectedDocument) {
      setMessages([]);
      setUnfinishedThoughts({});
      setConversationId(undefined);
      setSelectedCitation(null);
      setRestoreError(null);
      // No conversation is open any more, so a reload starts a fresh chat instead of resuming one.
      forgetOpenConversation();
    }
  };

  // Opening a stored conversation puts it back on screen exactly as it was stored: the
  // messages, the conversation id and the selected document all come from the record, so a
  // follow-up question is sent with that conversation's history as context.
  const handleOpenConversation = (record: ConversationRecord) => {
    setMessages(record.message_list);
    setUnfinishedThoughts({});
    setConversationId(record.id);
    setSelectedDocument(record.document_name);
    setSelectedCitation(null);
    setRestoreError(null);
    // A reload from now on resumes this conversation, the one that is open on screen.
    rememberOpenConversation(record.id);
    setRefreshToken((token) => token + 1);
  };

  return (
    <div className="flex flex-1 overflow-hidden bg-linear-to-br from-purple-50 via-white to-blue-50">
      {/* Left Sidebar - Documents */}
      <div className={`
        fixed inset-y-0 left-0 z-50 w-80 bg-white/95 backdrop-blur-sm border-r border-purple-200 transform transition-transform duration-300 ease-in-out shadow-xl
        ${showSidebar ? 'translate-x-0' : '-translate-x-full'}
        lg:relative lg:translate-x-0
      `}>
        <div className="flex flex-col h-full">
          <div className="flex items-center justify-between p-4 border-b border-purple-200 bg-linear-to-r from-purple-600 to-blue-600">
            <h2 className="text-lg font-bold text-white flex items-center gap-2">
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
              </svg>
              Documents
            </h2>
            <button
              onClick={() => setShowSidebar(false)}
              className="lg:hidden p-2 rounded-lg hover:bg-white/20 text-white"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
          
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {/* Upload Section */}
            <div>
              <DocumentUpload 
                onUploadComplete={handleUploadComplete}
                onError={handleUploadError}
              />
              
              {/* Upload notifications */}
              {uploadSuccess && (
                <div className="mt-3 p-3 bg-green-50 border border-green-200 rounded-lg text-green-800 text-sm">
                  {uploadSuccess}
                </div>
              )}
              
              {uploadError && (
                <div className="mt-3 p-3 bg-red-50 border border-red-200 rounded-lg text-red-800 text-sm">
                  {uploadError}
                </div>
              )}
            </div>
            
            {/* Document List */}
            <DocumentList 
              onDocumentSelect={handleDocumentSelect}
              selectedDocument={selectedDocument || undefined}
            />

            {/* Stored conversations, most recent first */}
            <ConversationList onOpen={handleOpenConversation} refreshToken={refreshToken} />
          </div>
        </div>
      </div>
      
      {/* Overlay for mobile */}
      {showSidebar && (
        <div 
          className="fixed inset-0 bg-black bg-opacity-50 z-40 lg:hidden"
          onClick={() => setShowSidebar(false)}
        />
      )}
      
      {/* Main content area */}
      <div className="flex-1 flex flex-col min-w-0">
        <ChatHeader
          onToggleSidebar={() => setShowSidebar(!showSidebar)}
          selectedDocument={selectedDocument}
        />

        {/* Two-pane layout: Chat on left, PDF viewer on right */}
        <div className="flex-1 flex overflow-hidden">
          {/* Chat Area */}
          <div className="flex-1 flex flex-col min-w-0">
            <main className="flex-1 overflow-y-auto">
              <div className="max-w-4xl mx-auto px-4 py-6">
                {/* Chat Messages */}
                {isRestoring ? (
                  <div className="flex flex-col items-center justify-center h-full text-center py-12" role="status">
                    <div className="w-6 h-6 border-2 border-purple-600 border-t-transparent rounded-full animate-spin mb-4"></div>
                    <p className="text-gray-600">Loading your last conversation...</p>
                  </div>
                ) : messages.length === 0 ? (
                  restoreError ? (
                    <div className="flex flex-col items-center justify-center h-full text-center py-12">
                      <p className="text-red-600 mb-2">{restoreError}</p>
                      <button
                        type="button"
                        onClick={restoreLastOpenConversation}
                        className="px-4 py-2 text-sm bg-purple-600 text-white rounded hover:bg-purple-700 transition-colors"
                      >
                        Retry
                      </button>
                    </div>
                  ) : (
                    <div className="flex flex-col items-center justify-center h-full text-center py-12">
                      <div className="w-20 h-20 bg-linear-to-br from-purple-600 to-blue-600 rounded-2xl flex items-center justify-center mb-6 shadow-2xl shadow-purple-400/50 animate-pulse">
                        <svg
                          className="w-10 h-10 text-white"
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
                      </div>
                      <h2 className="text-3xl font-bold bg-linear-to-r from-purple-600 to-blue-600 bg-clip-text text-transparent mb-3">
                        Ready to chat!
                      </h2>
                      <p className="text-gray-600 max-w-md text-lg">
                        Ask me anything! I can help you analyze documents and answer your questions.
                      </p>
                    </div>
                  )
                ) : (
                  <div className="space-y-4">
                    {messages.map((message) => (
                      <MessageBubble
                        key={message.id}
                        message={message}
                        unfinishedThought={unfinishedThoughts[message.id]}
                        onCitationClick={(citation) => {
                          setSelectionId((id) => id + 1);
                          setSelectedCitation(citation);
                        }}
                      />
                    ))}
                    {isLoading && (
                      <div className="flex justify-start mb-4">
                        <div
                          className={
                            streamingThought || isVerifying
                              ? 'max-w-[70%] rounded-2xl px-4 py-3 bg-white/90 backdrop-blur-sm border border-purple-200 shadow-sm'
                              : undefined
                          }
                        >
                          {streamingThought && (
                            <ThinkingBlock
                              text={streamingThought}
                              open={thinkingOpen}
                              onToggle={() => setThoughtOverride(!thinkingOpen)}
                              label={thoughtLabel}
                            />
                          )}
                          {/* Present from the start of the request, because screen readers
                              announce only changes inside a status that already exists. */}
                          <div role="status">
                            {isVerifying && (
                              <div className="flex items-center gap-2 text-xs text-gray-500">
                                <div className="animate-spin" aria-hidden="true">
                                  <svg className="w-3 h-3" fill="none" viewBox="0 0 24 24">
                                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
                                  </svg>
                                </div>
                                <span>Verifying answer…</span>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    )}
                    <div ref={messagesEndRef} />
                  </div>
                )}
              </div>
            </main>

            <ChatInput
              question={question}
              onQuestionChange={(value) => {
                // An edit is no longer the question that failed, so its button says "Send" again.
                setQuestion(value);
                setIsUnanswered(false);
              }}
              isUnanswered={isUnanswered}
              onSendMessage={handleSendMessage}
              disabled={isLoading || isRestoring}
              selectedDocument={selectedDocument}
              thinkingLevel={thinkingLevel}
              onThinkingLevelChange={setThinkingLevel}
            />
          </div>

          {/* PDF Viewer Area */}
          <div className="w-1/2 border-l border-gray-200 hidden lg:block">
            <PDFViewer
              documentName={selectedDocument}
              highlightCitation={selectedCitation}
              targetPage={selectedCitation?.page}
              selectionId={selectedCitation ? selectionId : undefined}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
