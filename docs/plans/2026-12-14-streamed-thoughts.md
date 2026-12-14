# Streamed message in the chat

## Request
implement a new feature. in the chat window, I want to see the thought and the output as a stream. During thinking session, I should be able to see a box in the chat showing the thought of the agent. When the thinking session ends, the box disappear and we see only the answer being writen. If something goes wrong during the stream, just end it halfway and output the error message.

## Goal

You can now watch the model's message stream into the chat as it generates, so you see each token being written in real time instead of waiting for a complete response. Until now the chat showed only a waiting indicator while you waited; now you see progress as it happens.

## Acceptance criteria

- [ ] AC1 (live message display): While the model is generating, new text appears in the chat as each token is produced (not all at once after the fact).
- [ ] AC2 (stream completes successfully): When the model finishes generating, the complete message is displayed in the conversation and the user can ask another question.
- [ ] AC3 (error ends the stream): If something goes wrong while the model is producing, the stream stops where it was — the text produced so far stays visible and nothing further appears — and an error message is shown in the chat.
- [ ] AC4 (conversation survives an error): After a stream is cut short by an error, your question and any partial text remain in the chat, and you can ask another question; the conversation is not wiped or frozen.

## Out of scope

- Showing internal reasoning separate from the answer; the user asked to see the model's message as a stream, not its hidden reasoning.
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

**SSE events** — three event types, each a single `data:` line of JSON:

| Event | Payload | When |
|---|---|---|
| `message` | `{ "delta": "<partial text>" }` | as each token is produced by the model |
| `done` | `{ "message": "<full answer>", "conversation_id": "<id>", "timestamp": <int>, "citations": [{"page": int, "text": "<=500 chars>"}] }` | terminal; carries the final answer and citations so the frontend can render citation links |
| `error` | `{ "message": "<safe error message>" }` | terminal; the stream stops here. The message is a fixed string chosen by the backend — never exception text, file paths, or document content (api-contract rule). |

**Stream lifecycle:**

1. On a successful connection the backend emits `message` events (one per token the model produces).
2. When the model finishes generating, the backend runs the existing verification step silently
   (no events are emitted for it), then emits `done` with the verified answer and citations.
3. If anything goes wrong at any point, the backend emits `error` with a safe message and
   closes the stream. Text produced so far is not retracted — the frontend keeps it visible.

### Frontend consumption

The frontend consumes the SSE stream via `fetch()` + `ReadableStream` (`getReader()`),
parsing `event:` and `data:` lines. No new dependencies. The existing non-streaming
`sendMessage` in `lib/api.ts` is kept; a new `sendStreamingMessage` function is added
alongside it.

### Zod schemas (`lib/schemas.ts`)

New schemas for the streaming events, mirroring the SSE payload shapes:

- `MessageEventSchema`: `{ delta: z.string() }`
- `DoneEventSchema`: `{ message: z.string(), conversation_id: z.string(), timestamp: z.number(), citations: z.array(CitationSchema) }`
- `ErrorEventSchema`: `{ message: z.string() }`

Existing schemas (`AskResponseSchema`, `MessageSchema`, `ConversationSchema`, etc.) are
unchanged.

### Component tree (changed)

- `app/page.tsx` — owns streaming state and renders the partial message while it is being
  generated. Replaces the `isLoading` bouncing-dots indicator with live text.
- `components/MessageBubble.tsx` — unchanged; renders completed messages.

## Stories

- [ ] **S1 backend**: change the streaming contract from two event types (`thought`,
  `answer`) to one (`message`), simplifying the API and removing the thought-box UI.
  - Covers: AC1 (live message display), AC2 (stream completes successfully), AC3
    (error ends the stream), AC4 (conversation survives an error — the endpoint does not
    mutate or wipe conversation state).
  - After: none (first story).
  - Done when: `pytest backend/` passes (note: one pre-existing unit-test failure exists on
    `main`; the story's new tests must pass and the pre-existing failure must not grow),
    and a manual `curl` against a running backend shows `message` events arriving live,
    then a `done` event with the full message and citations.

- [x] **S1 backend**: expose a streaming `POST /ask/stream` endpoint that emits `message`,
  `done` and `error` SSE events, wrapping the existing `ChatService` flow.
  - Covers: AC1 (live message display), AC2 (stream completes successfully), AC3
    (error ends the stream), AC4 (conversation survives an error — the endpoint does not
    mutate or wipe conversation state).
  - After: none (first story).
  - Done when: `pytest backend/` passes (note: one pre-existing unit-test failure exists on
    `main`; the story's new tests must pass and the pre-existing failure must not grow),
    and a manual `curl` against a running backend shows `message` events arriving live,
    then a `done` event with the full message and citations.

- [x] **S2 frontend**: consume `POST /ask/stream` in the chat window — render the message
  as it streams in, show an error message if the stream fails.
  - Covers: AC1 (live message display), AC2 (stream completes successfully), AC3
    (error ends the stream), AC4 (conversation survives an error).
  - After: S1 (needs the streaming endpoint to exist).
  - Done when: `npm run lint` and `npx tsc --noEmit` pass in `frontend/`, and the
    `run-app` skill shows the message being written out token by token. (The frontend has no
    test runner; behaviour is verified in the browser per its CLAUDE.md.)

- [x] **F1 backend**: fix the bug where both `done` AND `error` events are emitted on every stream.
  - Covers: AC2 (stream completes successfully), AC3 (error ends the stream).
  - The contract says the stream should be terminal after either `done` OR `error`, not both.
  - After: S1, S2.
  - Done when: `pytest backend/` passes and a manual test shows that only one terminal event (`done` OR `error`) is emitted, never both.

## Decisions

- **2026-12-14 (initial plan rejected):** The Qwen model does not expose "reasoning" tokens separately from answer tokens — all output is the answer. A two-phase design (thought box, then answer) cannot be delivered without changing the model's prompt to separate reasoning from answer, which changes how answers are produced (Out of scope). The user confirmed: "no need to show AI reasoning, just show the message from the model as a stream." The feature now streams the model's message token by token with no separate "thinking" phase.
- **2026-12-14 (contract simplified):** Removed the `thought` event type and thought-box UI. The contract now has three event types (`message`, `done`, `error`) instead of four. ACs reduced from seven to four, matching the user's actual goal: transparency and a better UX than a waiting indicator.
- **2026-12-14 (F1 bug):** After `done` is emitted, the route handler breaks out of the loop, but an exception in cleanup or later code can cause the except block to emit an additional `error` event. The fix should ensure that once either `done` or `error` is emitted, no further events are sent.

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