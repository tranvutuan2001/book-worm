# Streamed thoughts and answer in the chat

## Request
implement a new feature. in the chat window, I want to see the thought and the output as a stream. During thinking session, I should be able to see a box in the chat showing the thought of the agent. When the thinking session ends, the box disappear and we see only the answer being writen. If something goes wrong during the stream, just end it halfway and output the error message.

## Goal

You can now watch the model's thinking stream into a box in the chat while it reasons about your question, then see the box disappear once the thinking ends and only the answer being written out. Until now there was no way to see what the model is thinking: the chat showed only a waiting indicator while you waited.

## Acceptance criteria

- [ ] AC1 (live thought display): While the model is in a thinking session, a box appears in the chat showing its thought, and new thought text appears in that box as it is produced (not all at once after the fact).
- [ ] AC2 (box disappears when thinking ends): When the thinking session ends, the thought box disappears and no empty or leftover box remains in the chat.
- [ ] AC3 (answer is written out after thinking): After the thought box disappears, the answer appears and is written out into the chat as it is produced.
- [ ] AC4 (thought and answer stay separate): Once the answer has been written, it stands in the conversation as its own message, and any thought seen during the session is not shown on top of or mixed into it.
- [ ] AC5 (error ends the stream): If something goes wrong while the model is producing, the stream stops where it was — the text produced so far stays and nothing further appears — and an error message is shown in the chat.
- [ ] AC6 (conversation survives an error): After a stream is cut short by an error, your question and any partial text remain in the chat, and you can ask another question; the conversation is not wiped or frozen.
- [ ] AC7 (nothing to show): If the model has no thought to display, no empty thought box appears and only the answer is written out.

## Out of scope

- Showing the thinking of an internal check or verification call; only the thinking of answering your question is shown.
- Keeping, saving or revisiting a thought after its session ends; thoughts are live in the moment and are not written to disk or into a log.
- Changing how answers are produced, checked or verified.
- Adding a new page, changing the two-pane layout, or altering how citations or highlighting work.

## Contract

### New endpoint: `POST /ask/stream`

Returns a `text/event-stream` (SSE) response. The existing non-streaming `POST /ask` stays
unchanged so the contract is additive.

**Request body** — identical to `AskRequest`:

| Field | Type | Notes |
|---|---|---|
| `id` | `string` | conversation id, echoed back in `done` |
| `message_list` | `Message[]` | full conversation history |
| `timestamp` | `integer` | echoed back in `done` |
| `document_name` | `string \| null` (optional) | selected document |

**SSE events** — four event types, each a single `data:` line of JSON:

| Event | Payload | When |
|---|---|---|
| `thought` | `{ "delta": "<partial thought text>" }` | as each reasoning token is produced by the answering model |
| `answer` | `{ "delta": "<partial answer text>" }` | as each answer token is produced, after thinking ends |
| `done` | `{ "message": "<full answer>", "conversation_id": "<id>", "timestamp": <int>, "citations": [{"page": int, "text": "<=500 chars>"}] }` | terminal; carries the final verified answer and citations so the frontend can render citation links |
| `error` | `{ "message": "<safe error message>" }` | terminal; the stream stops here. The message is a fixed string chosen by the backend — never exception text, file paths, or document content (api-contract rule). |

**Stream lifecycle:**

1. On a successful connection the backend emits zero or more `thought` events (one per
   reasoning token the model produces).
2. When the model's reasoning phase ends and it begins producing the answer, the backend
   emits `answer` events (one per answer token). There is no explicit "thinking ended"
   marker — the frontend removes the thought box on the first `answer` event.
3. After the answer is complete, the backend runs the existing verification step silently
   (no events are emitted for it), then emits `done` with the verified answer and citations.
4. If anything goes wrong at any point, the backend emits `error` with a safe message and
   closes the stream. Text produced so far is not retracted — the frontend keeps it visible.

**What is NOT streamed:** the verification model call's reasoning. Only the answering
model's thought is shown (Out of scope).

### Frontend consumption

The frontend consumes the SSE stream via `fetch()` + `ReadableStream` (`getReader()`),
parsing `event:` and `data:` lines. No new dependencies. The existing non-streaming
`sendMessage` in `lib/api.ts` is kept; a new `sendStreamingMessage` function is added
alongside it.

### Zod schemas (`lib/schemas.ts`)

New schemas for the streaming events, mirroring the SSE payload shapes:

- `ThoughtEventSchema`: `{ delta: z.string() }`
- `AnswerEventSchema`: `{ delta: z.string() }`
- `DoneEventSchema`: `{ message: z.string(), conversation_id: z.string(), timestamp: z.number(), citations: z.array(CitationSchema) }`
- `ErrorEventSchema`: `{ message: z.string() }`

Existing schemas (`AskResponseSchema`, `MessageSchema`, `ConversationSchema`, etc.) are
unchanged.

### Component tree (new/changed)

- `app/page.tsx` — owns streaming state (`isThinking`, `thoughtText`, `streamedAnswer`);
  replaces the `isLoading` bouncing-dots indicator with the thought box while a stream is
  active.
- New component `components/ThoughtBox.tsx` — renders the live thought text in a distinct
  box (visually separate from message bubbles). Disappears when the first `answer` event
  arrives (AC2, AC4).
- `components/MessageBubble.tsx` — unchanged; renders the final answer message once
  streaming is done. During streaming, the partial answer is rendered in a temporary
  "streaming" bubble (or directly into the message list — the engineer's choice, as long
  as the final state matches AC4).

## Stories

- [ ] **S1 backend**: expose a streaming `POST /ask/stream` endpoint that emits `thought`,
  `answer`, `done` and `error` SSE events, wrapping the existing `ChatService` flow.
  - Covers: AC1 (live thought display), AC3 (answer written out after thinking), AC5
    (error ends the stream), AC6 (conversation survives an error — the endpoint does not
    mutate or wipe conversation state), AC7 (no thought events when the model produces no
    reasoning).
  - After: none (first story).
  - Done when: `pytest backend/` passes (note: one pre-existing unit-test failure exists on
    `main`; the story's new tests must pass and the pre-existing failure must not grow),
    and a manual `curl` against a running backend shows `thought` and `answer` events
    arriving live, then a `done` event with the full message and citations.

- [ ] **S2 frontend**: consume `POST /ask/stream` in the chat window — render a live
  thought box, remove it when thinking ends, write out the answer, and show an error
  message if the stream fails.
  - Covers: AC1 (live thought display), AC2 (box disappears when thinking ends), AC3
    (answer written out after thinking), AC4 (thought and answer stay separate), AC5
    (error ends the stream), AC6 (conversation survives an error), AC7 (nothing to show
    — no empty box if no thought).
  - After: S1 (needs the streaming endpoint to exist).
  - Done when: `npm run lint` and `npx tsc --noEmit` pass in `frontend/`, and the
    `run-app` skill shows a thought box appearing live, disappearing when thinking ends,
    and the answer being written out. (The frontend has no test runner; behaviour is
    verified in the browser per its CLAUDE.md.)

## Decisions
<!-- recorded as work proceeds -->

## Baseline
Checks before any change, on `main` at 8ae498b:

- python conventions: PASS
- backend unit tests: FAIL (pre-existing failure, before any feature work; log kept at /tmp/tmp.WMvL3HyLGW)
- frontend types: PASS
- frontend lint: PASS
- api_test/ suites: NOT RUN (need running servers and a loaded model)

Uncommitted user files on the branch (leave alone, never commit or delete): screenshots (`*.png`
at repo root) and `frontend/test-matching.js`.

## Decisions
<!-- recorded as work proceeds -->