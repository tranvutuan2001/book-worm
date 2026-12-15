import { useState } from 'react';
import { Citation, Message } from '@/lib/schemas';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import ThinkingBlock from '@/components/ThinkingBlock';

interface MessageBubbleProps {
  message: Message;
  /** Text that was streamed before this answer failed. It is only shown, and is not part of the message. */
  unfinishedThought?: string;
  onCitationClick?: (citation: Citation) => void;
}

export default function MessageBubble({ message, unfinishedThought, onCitationClick }: MessageBubbleProps) {
  const isUser = message.role === 'user';
  const citations = message.citations || [];
  const thought = message.reasoning || unfinishedThought;
  // A stored thought starts collapsed; the user can expand it to read it.
  const [thoughtOpen, setThoughtOpen] = useState(false);

  return (
    <div className={`flex ${isUser ? 'justify-end' : 'justify-start'} mb-4`}>
      <div
        className={`max-w-[70%] rounded-2xl px-4 py-3 ${
          isUser
            ? 'bg-purple-600 text-white shadow-lg shadow-purple-300/50'
            : 'bg-white/90 backdrop-blur-sm text-gray-800 border border-purple-200 shadow-sm'
        }`}
      >
        {/* The model's working text, separate from the answer */}
        {!isUser && thought && (
          <ThinkingBlock
            text={thought}
            open={thoughtOpen}
            onToggle={() => setThoughtOpen((prev) => !prev)}
            label="Thought"
          />
        )}
        <div className={`text-sm leading-relaxed prose prose-sm max-w-none prose-headings:mt-3 prose-headings:mb-2 prose-p:my-2 prose-pre:my-2 prose-ul:my-2 prose-ol:my-2 ${isUser ? 'text-white prose-invert' : 'text-gray-800'}`}>
          <ReactMarkdown
            remarkPlugins={[remarkGfm]}
            components={{
              // Style code blocks
              code: ({ className, children, ...props }) => {
                const isInline = !className;
                return isInline ? (
                  <code
                    className={`${isUser ? 'bg-purple-700' : 'bg-purple-100'} px-1.5 py-0.5 rounded text-xs`}
                    {...props}
                  >
                    {children}
                  </code>
                ) : (
                  <code
                    className={`block ${isUser ? 'bg-purple-700' : 'bg-purple-50'} p-2 rounded-lg text-xs overflow-x-auto`}
                    {...props}
                  >
                    {children}
                  </code>
                );
              },
              // Style links
              a: ({ children, ...props }) => (
                <a
                  className={`${isUser ? 'text-purple-200 hover:text-purple-100' : 'text-purple-600 hover:text-purple-700'} underline`}
                  target="_blank"
                  rel="noopener noreferrer"
                  {...props}
                >
                  {children}
                </a>
              ),
              // Style lists
              ul: ({ children, ...props }) => (
                <ul className="list-disc list-inside space-y-1" {...props}>
                  {children}
                </ul>
              ),
              ol: ({ children, ...props }) => (
                <ol className="list-decimal list-inside space-y-1" {...props}>
                  {children}
                </ol>
              ),
              // Style headings
              h1: ({ children, ...props }) => (
                <h1 className="text-lg font-bold" {...props}>{children}</h1>
              ),
              h2: ({ children, ...props }) => (
                <h2 className="text-base font-bold" {...props}>{children}</h2>
              ),
              h3: ({ children, ...props }) => (
                <h3 className="text-sm font-bold" {...props}>{children}</h3>
              ),
              // Style blockquotes
              blockquote: ({ children, ...props }) => (
                <blockquote
                  className={`border-l-4 ${isUser ? 'border-purple-400' : 'border-purple-300'} pl-3 italic my-2`}
                  {...props}
                >
                  {children}
                </blockquote>
              ),
              // Style tables
              table: ({ children, ...props }) => (
                <div className="overflow-x-auto my-2">
                  <table className="min-w-full border-collapse" {...props}>
                    {children}
                  </table>
                </div>
              ),
              th: ({ children, ...props }) => (
                <th
                  className={`border ${isUser ? 'border-purple-500 bg-purple-700' : 'border-purple-300 bg-purple-100'} px-3 py-1 text-left font-semibold`}
                  {...props}
                >
                  {children}
                </th>
              ),
              td: ({ children, ...props }) => (
                <td
                  className={`border ${isUser ? 'border-purple-500' : 'border-purple-300'} px-3 py-1`}
                  {...props}
                >
                  {children}
                </td>
              ),
            }}
          >
            {message.content}
          </ReactMarkdown>
        </div>
        <span className="text-xs opacity-70 mt-1 block">
          {new Date(message.timestamp).toLocaleTimeString([], {
            hour: '2-digit',
            minute: '2-digit',
          })}
        </span>

        {/* Citation chips */}
        {citations.length > 0 && (
          <div className="mt-2 pt-2 border-t border-purple-200">
            <p className="text-xs font-medium mb-2 opacity-70">
              Citations from document:
            </p>
            <div className="flex flex-wrap gap-2">
              {citations.map((citation, index) => (
                <button
                  key={index}
                  onClick={() => onCitationClick?.(citation)}
                  className="inline-flex items-center gap-1 px-2.5 py-1 text-xs bg-purple-100 hover:bg-purple-200 text-purple-800 rounded-full transition-colors border border-purple-300"
                  title={`Go to page ${citation.page}`}
                >
                  <svg
                    className="w-3 h-3"
                    fill="none"
                    stroke="currentColor"
                    viewBox="0 0 24 24"
                  >
                    <path
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      strokeWidth={2}
                      d="M7 21h10a2 2 0 002-2V9.414a1 1 0 00-.293-.707l-5.414-5.414A1 1 0 0012.586 3H7a2 2 0 00-2 2v14a2 2 0 002 2z"
                    />
                  </svg>
                  Page {citation.page}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
