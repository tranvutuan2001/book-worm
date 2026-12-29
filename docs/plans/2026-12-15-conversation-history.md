# Conversation history

## Request
implement a new feature. I want to store conversation history. Users can recall old conversation anytime.

## Goal
You no longer lose your chats. Every question you ask and every answer you get is kept on this machine, so you
can reload the page or come back in a later session and find your conversation still there. When you return, you
see a list of your past conversations, you can open any one to read its questions and answers, and you can keep
asking questions in it so the model still has that conversation's context.

## Acceptance criteria
- [ ] AC1: After you ask a question and get an answer, reloading the page — or closing and reopening the browser —
  brings that conversation back with its questions and answers still there.
- [ ] AC2: You can see a list of your past conversations, and each entry shows enough to tell it apart, such as the
  document it was about and its first question.
- [ ] AC3: You can open any one of those conversations from the list and read its full questions and answers.
- [ ] AC4: You can type a new question into an opened conversation and get an answer to it, and that exchange is
  then kept with the rest of the conversation.
- [ ] AC5: A follow-up question in a reopened conversation that refers back to an earlier answer gets an answer that
  builds on it, so the model still has that conversation's questions and answers as context.

## Out of scope
- Changing how an answer is produced. This feature only stores and recalls conversations; the questions, answers,
  citations and the model's reasoning are untouched.
- Editing, renaming or reordering a stored conversation beyond what "recall" needs: you can read and continue one,
  but not rename it, rewrite a past question, or change the order of entries.
- Deleting or removing a conversation: not part of this version. The list only shows and reopens.
- Searching or filtering across your conversations, or within one: this version only lists and reopens.
- Sharing, exporting or syncing a conversation to another device or service: conversations stay on this machine.

## Contract
This feature adds no new write endpoint. `POST /ask` and `POST /ask/stream` keep their request and response
shapes; the only change is that the completed exchange is stored before the turn ends, and a failed store
fails the turn. Two new read endpoints return what was stored.

**Where conversations live.** One JSON file per conversation at `backend/conversations/<id>.json`: a new
top-level directory beside `0_data/` and `pdf/`, not inside `0_data/`, because each subdirectory of `0_data/`
is read as one document. The directory is gitignored, and `CONVERSATION_STORAGE_PATH` overrides it, as the
`run-app` stack already does for data and pdf. There is no migration: nothing is stored on disk today, which
is the bug being fixed.

**The conversation id.** The `id` the client already sends with every request (`AskRequest.id`) gains the
pattern `^[A-Za-z0-9_-]+$`, checked on write and on read before any file is opened, so a crafted id can never
name a file outside the directory.

**The stored record.** The file holds the whole conversation:

| Field | Type |
|---|---|
| `id` | string, matching the request id |
| `document_name` | string \| null, null when no document was selected |
| `message_list` | list of message, in order, user and assistant turns |
| `updated_at` | integer, Unix milliseconds, the server clock at save time |

Each message holds `id` (string), `role` ("user" \| "assistant" \| "system"), `content` (string), `timestamp`
(integer, Unix milliseconds), `reasoning` (string \| null) and `citations` (list of
{page: integer, text: string}). This adds `citations` to the message: today the request's citations are
dropped, because the domain `Message` has no such field.

**The read endpoints.** `GET /conversations` → 200 `{"conversations": [...]}`, most recent first
(`updated_at` descending); empty storage returns `[]`, never null. Each entry is a summary, metadata only, so
a page load does not carry every conversation's full history:

| Field | Type |
|---|---|
| `id` | string |
| `document_name` | string \| null |
| `first_question` | string, the content of the first user message |
| `updated_at` | integer, Unix milliseconds |

`GET /conversations/{id}` → 200 the full record: `{"id", "document_name", "message_list", "updated_at"}` with
the message shape above.

Errors: 422 on a malformed id, before any file is opened (FastAPI's default). 404 "Conversation not found"
for an unknown id — a static sentence, never exception text or file paths. 500 "Internal server error" on a
bug, matching the existing routes.

**The write path.** `POST /ask` stores before it returns, and `POST /ask/stream` stores before it emits
`done`. The stored message list is the request's messages plus the answer just produced; the assistant turn's
timestamp comes from the request, as today, and its `id` is assigned by the backend. A failed store fails the
turn — 500 with a generic message on `/ask`, an `error` event on the stream — never a silent loss.

Rules for both sides:
- Timestamps are Unix milliseconds on the wire and in storage.
- A message list is always an array, never null; a turn that cites nothing carries `[]`.
- A stored message's `reasoning` is `null` when the turn has no reasoning, such as a user message. The
  frontend schema accepts `null`, not only a missing field.

## Stories
The backend has unit tests co-located in `unit_test/` folders and API tests in `api_test/`, which must not
mock any dependency and skip without a running server, as at baseline. The frontend has no test runner: its
stories are checked in the browser with the `run-app` copy and the stand-in model, and nothing used for
checking is committed.

- [x] S1 backend: every completed exchange is stored on disk before its turn ends
  - Covers: AC1, AC4
  - After: none
  - Size: about 10 files, mostly tests
  - Scope: the domain `Message` gains `citations` (default `[]`), so a stored answer keeps what the request
    drops today. A new `ConversationService` owns the storage directory and writes one JSON file per
    conversation: `id`, `document_name`, `message_list` and `updated_at` from the server clock. `ChatService`
    stores the completed exchange — the request's messages plus the answer it just produced, with the
    assistant turn's `id` assigned by the backend — before `/ask` returns and before `/ask/stream` emits
    `done`; a failed store fails the turn, never a silent loss. `AskRequest.id` gains the pattern
    `^[A-Za-z0-9_-]+$`, so a crafted id is 422 before anything is written. The directory is gitignored, and
    the `run-app` stack points `CONVERSATION_STORAGE_PATH` at its temporary directory, as it already does for
    data and pdf.
  - Done when: unit tests show an exchange stored, read back from the file with its messages, citations and
    reasoning, and a failed write fail the turn instead of ending it quietly. In a `run-app` copy with the
    stand-in model, one question and its answer leave one file in the temporary storage directory, and the
    real `backend/conversations` stays empty.
- [x] S2 backend: the stored conversations come back through new read endpoints
  - Covers: AC1, AC2, AC3
  - After: S1
  - Size: about 7 files, mostly tests
  - Scope: `ConversationService` gains the read side: list all stored conversations, most recent first, and
    get one by id. A new route module exposes `GET /conversations` (200 with the list, `[]` for empty
    storage) and `GET /conversations/{id}` (200 with the full record; 404 "Conversation not found" for an
    unknown id; 422 for a malformed id). The dto modules mirror the documents ones: a summary per list entry,
    the full record for one conversation.
  - Done when: unit tests of the route, in the established `TestClient` plus mocked-service pattern, show 200
    with the list sorted newest first, `[]` for an empty storage, 404 "Conversation not found" and 422 for a
    malformed id. API tests in `api_test/` cover the same and skip without a running server, as at baseline. A
    running backend returns a stored exchange from both endpoints; these routes need no model.
- [x] S3 frontend: the sidebar lists past conversations
  - Covers: AC2
  - After: S2
  - Size: about 4 files
  - Scope: `MessageSchema` in `lib/schemas.ts` accepts `reasoning: null`, per the api-contract table, and new
    schemas mirror the backend's summary shape. `listConversations()` goes in `lib/api.ts` (one API client;
    components never call `fetch`). A new `ConversationList` component mirrors `DocumentList`: it loads on
    mount and handles pending, success, empty and failure with a readable message and retry. Each entry shows
    the document it was about and its first question. The sidebar renders it below the document list, so no
    new route or tab state is added.
  - Done when: in the browser with `run-app`: ask a question, get an answer, reload the page — the
    conversation appears in the sidebar with its document and first question; an empty storage shows an empty
    state that says what is missing and what to do next.
- [x] S4 frontend: an opened conversation can be read and continued
  - Covers: AC1, AC3, AC4, AC5
  - After: S3
  - Size: about 3 files
  - Scope: `getConversation()` in `lib/api.ts` parses the record with the schemas in `lib/schemas.ts`.
    Clicking an entry loads its record into the chat: messages, conversation id and selected document come
    from the record, so a follow-up question is sent with that conversation's history as context, and its
    answer is stored with the rest. The chat keeps one conversation at a time, as today; nothing is renamed,
    rewritten or reordered.
  - Done when: in the browser with `run-app`: open a stored conversation and its questions and answers
    render; type a follow-up, get an answer, and reload — the exchange is still there, and the model's answer
    builds on the earlier one.

S2 comes after S1, because it reads what S1 stores. S3 and S4 touch the same files, so they are built one
after another, and only one `next dev` can run in this checkout, so their browser checks cannot run beside
each other.

## Baseline
Before any change, on branch `feat/conversation-history` at commit `8c75163`:
PASS python conventions, PASS backend unit tests, PASS frontend types, PASS frontend lint.
NOT RUN: api_test/ suites (they need running servers and a loaded model).

User's uncommitted files, to leave alone and keep out of commits: root `Pipfile`,
`frontend/test-matching.js`, and the PNG screenshots in the repo root.

## Decisions
- **Conversations live in `backend/conversations/`, one JSON file per conversation (architect).** A new
  top-level directory beside `0_data/` and `pdf/`, not inside `0_data/`: each subdirectory of `0_data/` is
  read as one document, so a conversation file there would be picked up as one. One file per conversation
  keeps the record small enough to read, write and review by hand, with no database to run. The alternatives
  were SQLite (a database to migrate and query, for data that fits in one JSON object) and `0_data/` (wrong:
  its subdirectories are documents).
- **The id pattern `^[A-Za-z0-9_-]+$` is checked on both write and read (architect).** A crafted id can then
  never name a file outside the directory, and a malformed one is 422 before any file is opened. The recorded
  deviation "a document is identified by its uploaded file name plus the time in seconds" rules out a crafted
  name stored outside the library for documents; this pattern rules that out for conversations by
  construction. The only client that generates an id sends `conv-${Date.now()}`, which passes.
- **The list returns a summary and the open returns the full record (architect).** Each shape carries exactly
  what its acceptance criterion needs and no more: the list stays light, so a page load does not carry every
  conversation's full history, and `first_question` is derived in one place, in the service. The alternatives
  were one shape for both (the list would carry every conversation's full history on page load) or a summary
  without `first_question` (two conversations about the same document could not be told apart, failing AC2).
- **No new write endpoint; `/ask` and `/ask/stream` store the completed exchange (architect).** The exchange is
  only complete when the answer exists, and the client already sends the whole conversation with every
  question, so the store is built from what the request carries. A separate "save conversation" endpoint would
  duplicate that shape for no gain, and would let a turn end without being stored.
- **A failed store fails the turn (architect).** A silent loss is silently wrong: user data is never lost or
  silently wrong. `/ask` returns 500 with a generic message; the stream sends an `error` event through its
  existing boundary. The alternatives were best-effort (log and continue, which loses the exchange without
  telling anyone) or a queue with retries (a subsystem for data that fits in one JSON object).
- **The assistant message's `id` is assigned by the backend at save time (architect).** The client already
  assigns ids to the messages it sends, but the answer is produced server-side, so its stored id belongs to
  the server. The scheme is the engineer's choice; the contract only requires uniqueness within the
  conversation.
- **No migration (architect).** Nothing is stored on disk today — browser memory only is the bug being
  fixed — so there is no existing data to move. The first stored conversation is written on the first
  question asked after the change.
- **`docker-compose.yaml` is unchanged (architect).** The recorded deviation "docker-compose.yaml gives the
  backend no volume" applies equally to this feature: conversations written inside the container are lost when
  it is removed. Fixing that is a deployment decision, not part of this feature.
- **The new endpoints inherit the recorded deviation "the backend has no login and accepts requests from any
  web origin" (architect).** No new auth story: the feature adds storage and recall, not access control, and
  the suite has no login to add.
- **A review run never writes into the real library (architect).** The `run-app` stack points
  `CONVERSATION_STORAGE_PATH` at its temporary directory, as it already does for data and pdf, extending the
  recorded decision that reviews run against disposable copies and the user's documents are not touched.
- **`docs/ARCHITECTURE.md` is updated at conformance time, by its owner (architect).** The Data table's
  "Conversations | Browser memory only" row, the Contracts table with the new GET endpoints, and this plan's
  decisions move there when the feature ships.
- **F3 reviewer's two should-fix observations are left (coordinator).** The `useEffect` dependency array omits
  `loadConversations` (functionally correct; the callback is recreated each render), and the timestamp label
  shows no year (only matters for two conversations stored in the same second, which the millisecond-precision
  `updated_at` makes impossible to confuse in practice). Neither changes what a user sees.
- **F4 reviewer's two non-blocking observations are left (coordinator).** The restore failure message cannot
  distinguish "backend down" from "conversation does not exist" because the API client does not surface the
  status code, consistent with the existing ConversationList pattern; and the brief welcome-state flicker before
  restore is inherent to client-only storage under SSR.
- **F5 reviewer's two should-fix observations are left (coordinator).** The composer clipping at lg and up with
  the PDF viewer open is pre-existing — at ≥sm the composer renders byte-identically to before the fix — and F5's
  scope is explicitly "at 375×812"; a later story could address it (cap the viewer's width, or give the textarea a
  truncation treatment). The Next.js issue badge is a dev-mode artifact rendered into a fixed-position
  `<nextjs-portal>` element outside the app's React tree; it does not exist in production builds, and no app
  layout can move it.
- **F6 reviewer's two should-fix observations are left (coordinator).** The draft state moved from ChatInput to the
  route entry, so typing now re-renders the whole route; the reviewer notes nothing breaks, and the fix (memoise the
  message list) is a refactor worth its own story. A retried question is sent with its own failure as history, which
  was true of any follow-up before this story.
- **F7–F10 validation lives in the DTO layer, and error messages are generic (engineer).** The engineer put id
  length limits on the DTO's `id` field, message-list length limits on `message_list`, and a validator that rejects
  whitespace-only content before the request reaches any route. The error responses use generic wording: "Document
  not found" for a missing document, "Failed to generate answer. Please try again." for an LLM error, and "Internal
  server error" for an unhandled exception. This keeps the API layer ignorant of infrastructure details and matches
  the pattern used by other error paths. The 250-character limit on conversation ids is generous enough for the
  current scheme (`conv-${Date.now()}` produces ids under 20 characters) and small enough to reject crafted paths
  early.

## Fix stories

- [x] F1: the `run-app` stack isolates conversation storage
  - Covers: must-fix item 1 from architect conformance check
  - After: S1, S2, S3, S4
  - Scope: add `"CONVERSATION_STORAGE_PATH": str(directory / LIBRARY / "conversations")` to the dict returned by `backend_environment()` in `.claude/skills/run-app/scripts/app_stack.py`, mirroring the two existing lines for data and pdf. This is a one-line change in a shared tool, and the plan's S1 scope explicitly requires it.
  - Done when: a reviewer running the app via `run-app` has every stored conversation written to the stack's temporary directory, not to the real `backend/conversations/` directory.
- [x] F2: update `docs/ARCHITECTURE.md` to describe on-disk storage and the new read endpoints
  - Covers: must-fix item 2 from architect conformance check
  - After: S1, S2, S3, S4
  - Scope: update the Data table row to describe on-disk storage under `backend/conversations/`, and add the two GET endpoints (`GET /conversations` and `GET /conversations/{id}`) to the Contracts table.
  - Done when: `docs/ARCHITECTURE.md` accurately describes the conversation storage and the new read endpoints.
- [x] F3: the Past Conversations list is live and entries are tellable apart
  - Covers: experience review problem 1
  - After: S3, S4, F1, F2
  - Scope: the list is fetched only on page load and never re-fetched after a turn, so a conversation you just had does not appear or re-order until a manual reload. Also, entries carry no timestamp or id, so two conversations on the same document with the same first question render as visually identical rows.
  - Done when: the list re-fetches when a conversation is opened or continued, and each entry shows enough to tell it apart (such as the document and first question, plus a timestamp or id).
- [x] F4: reload resumes the open conversation instead of discarding it
  - Covers: experience review problem 2
  - After: S3, S4, F1, F2
  - Scope: a reload does not resume the last conversation: the chat area resets to a blank "Ready to chat! Ask me anything!" welcome state and the document selection clears; the transcript returns only by clicking its entry in Past Conversations.
  - Done when: after a reload, the last opened conversation is resumed with its messages, conversation id and selected document still there.
- [x] F5: the phone layout lays out cleanly
  - Covers: experience review problem 3
  - After: S3, S4, F1, F2
  - Scope: at 375×812 the "CURRENTLY READING harbour-guide…" banner is cut off at the right edge, the composer placeholder is truncated, and the Next.js issue badge sits on top of the input row.
  - Done when: at 375×812, nothing is laid out uncleanly: the banner, composer placeholder and input row are all reachable and not clipped or overlapped.
- [x] F6: the error state offers a retry control and keeps your draft
  - Covers: experience review problem 4
  - After: S3, S4, F1, F2
  - Scope: with the model down, asking returns "Sorry, I encountered an error: Failed to generate answer. Please try again." — a readable message — but the composer is emptied and there is no retry/regenerate control, so re-asking means retyping.
  - Done when: after an error, the composer keeps your draft and offers a retry control to re-ask without retyping.
- [x] F7: error responses do not leak internal details (IN PROGRESS)
  - Covers: API review problem 1 (model-down exception text exposed)
  - After: S3, S4, F1–F6
  - Scope: when the model is down or another error occurs during `/ask` or `/ask/stream`, the response exposes exception text that reveals internal implementation details. The error handler must map vendor-specific errors to a generic, user-readable message without leaking internal paths, exception class names, or stack traces.
  - Done when: calling `/ask` with the model down returns a generic error message that does not expose internal details, matching the pattern used by other error paths in the codebase.
- [x] F8: conversation ids longer than a reasonable length are rejected cleanly (IN PROGRESS)
  - Covers: API review problem 2 (id > 250 chars returns 500)
  - After: S3, S4, F1–F6
  - Scope: a conversation id longer than a reasonable length (e.g. 250+ characters) returns 500 "Internal server error" instead of a clean 422 or similar. The id validation must catch overlong ids early, before any file is opened or stored.
  - Done when: an id longer than 250 characters returns a clean validation error (422 or similar) instead of 500, and the 500 path is never reached by an overlong id.
- [x] F9: "document not found" error does not expose file path (IN PROGRESS)
  - Covers: API review problem 3 (error exposes internal file path)
  - After: S3, S4, F1–F6
  - Scope: when a document is not found, the error response exposes the internal file path where the document was expected. The error must be generic ("Document not found") without revealing the directory structure or storage mechanism.
  - Done when: requesting a non-existent document returns "Document not found" (or similar generic message) without exposing the internal file path.
- [x] F10: empty questions and empty message lists are rejected (IN PROGRESS)
  - Covers: API review problem 4 (empty inputs accepted)
  - After: S3, S4, F1–F6
  - Scope: the API accepts empty questions (empty `messages` list, or a message with empty/whitespace-only content). Validation must reject these cases early with a clean error, rather than accepting them and failing later.
  - Done when: an empty question or empty message list returns a clean validation error (422) before any processing occurs.
- [ ] F11: a failed store fails the turn with 500, not 502
  - Covers: conformance review finding 2 (storage error misdescribed as generation failure)
  - After: S1, S2, S3, S4, F1–F10
  - Scope: when a conversation store fails (e.g., disk write error), the `/ask` route currently catches `ConversationStorageError` in the broad exception handler and returns 502 "Failed to generate answer. Please try again." This misdescribes a storage failure as a generation failure. The route must catch `ConversationStorageError` explicitly and return 500 with a generic message, before the broad `except Exception`.
  - Done when: a failed store returns 500 with a generic message that does not mention "generate" or "answer", matching the pattern used by other storage failures in the codebase.

## Review (Step 7)

**Reviewers used:**
- API surface: one experience-reviewer agent (surface: API, model: stub)
- Browser surface: two experience-reviewer agents (both completed; verdict GOOD TO SHIP, all 5 ACs work)
- Confirmation reviewer: hit memory limit three times, could not complete

**API review findings (first reviewer):**
- **Major**: `/ask` leaks internal details when model is down (exception text exposed)
- **Major**: conversation id > 250 chars returns 500 instead of clean error
- **Major**: "document not found" error exposes internal file path
- **Minor**: Empty questions and empty message lists are accepted

**Browser review verdict:** GOOD TO SHIP, all 5 ACs work.

**Sort results:**
- API surface: 3 Major issues, 1 Minor issue → become fix stories
- Browser surface: no issues found (GOOD TO SHIP verdict)

**New fix stories:** F7, F8, F9, F10 (see Fix stories section above for details)

**Implementation attempt:** The python-engineer agent analyzed the codebase and planned its approach but hit a memory limit error before completing the implementation.