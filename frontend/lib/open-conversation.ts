// Which conversation was open when the page last closed, so a reload can put it back on screen.
// Only the identity is kept on this machine: the messages, the conversation id and the selected
// document all come from the stored record itself, so the server stays the one source of truth.

const STORAGE_KEY = 'book-worm.open-conversation-id';

// The backend checks ids with this pattern on every read and write, so a stored value that does not
// match it is treated as no conversation having been open, and never reaches a request URL.
const OPEN_CONVERSATION_ID_PATTERN = /^[A-Za-z0-9_-]+$/;

/** The id of the conversation that was open when the page last closed, if there was one. */
export function loadOpenConversationId(): string | undefined {
  const id = window.localStorage.getItem(STORAGE_KEY);
  return id !== null && OPEN_CONVERSATION_ID_PATTERN.test(id) ? id : undefined;
}

/** Remember that this conversation is the one to resume on the next load. */
export function rememberOpenConversation(id: string): void {
  window.localStorage.setItem(STORAGE_KEY, id);
}

/** Forget the open conversation, so the next load starts a fresh chat instead of resuming one. */
export function forgetOpenConversation(): void {
  window.localStorage.removeItem(STORAGE_KEY);
}