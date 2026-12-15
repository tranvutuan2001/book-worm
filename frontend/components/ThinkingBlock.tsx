interface ThinkingBlockProps {
  /** The reasoning text to display, already accumulated. */
  text: string;
  /** Whether the block is expanded. */
  open: boolean;
  /** Called when the toggle button is clicked. */
  onToggle: () => void;
  /** Label shown in the toggle button, e.g. "Thinking…" or "Thought for 3s". */
  label: string;
}

/**
 * A collapsible block that shows the model's reasoning separately from its
 * answer, as plain muted text (not rendered as Markdown) so the two are
 * visually distinct. Used for both the live thinking stream and stored
 * messages, so reasoning renders the same way after a reload.
 */
export default function ThinkingBlock({ text, open, onToggle, label }: ThinkingBlockProps) {
  return (
    <div className="mb-3 border-b border-purple-100 pb-2">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex items-center gap-1.5 text-xs font-medium text-gray-500 hover:text-gray-700 transition-colors"
      >
        <svg
          className={`w-3 h-3 transition-transform ${open ? 'rotate-90' : ''}`}
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
          aria-hidden="true"
        >
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5l7 7-7 7" />
        </svg>
        {label}
      </button>
      {open && (
        <div className="mt-1.5 max-h-40 overflow-y-auto text-xs italic text-gray-500 whitespace-pre-wrap">
          {text}
        </div>
      )}
    </div>
  );
}