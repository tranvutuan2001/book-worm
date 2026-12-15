# Streamed message in the chat

## Request
implement a new feature. in the chat window, I want to see the thought and the output as a stream. During thinking session, I should be able to see a box in the chat showing the thought of the agent. When the thinking session ends, the box disappear and we see only the answer being writen. If something goes wrong during the stream, just end it halfway and output the error message.

## Goal

You can now watch the model's message stream into the chat as it generates, so you see each token being written in real time instead of waiting for a complete response. Until now the chat showed only a waiting indicator while you waited; now you see progress as it happens.

## Acceptance criteria

- [x] AC1 (live message display): While the model is generating, new text appears in the chat as each token is produced (not all at once after the fact).
- [x] AC2 (stream completes successfully): When the model finishes generating, the complete message is displayed in the conversation and the user can ask another question.
- [x] AC3 (error ends the stream): If something goes wrong while the model is producing, the stream stops where it was — the text produced so far stays visible and nothing further appears — and an error message is shown in the chat.
- [x] AC4 (conversation survives an error): After a stream is cut short by an error, your question and any partial text remain in the chat, and you can ask another question; the conversation is not wiped or frozen.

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

- [x] **F2 backend**: fix the TypeError that prevents the done event from being emitted with citations.
  - Covers: AC2 (stream completes successfully), AC4 (conversation survives an error).
  - The experience reviewer found that `TypeError: Object of type Citation is not JSON serializable` aborts the stream and displays no response.
  - After: S1, S2, F1.
  - Done when: `pytest backend/` passes and a manual test shows that the feature works end-to-end with a real model.

## Decisions

- **2026-12-14 (initial plan rejected):** The Qwen model does not expose "reasoning" tokens separately from answer tokens — all output is the answer. A two-phase design (thought box, then answer) cannot be delivered without changing the model's prompt to separate reasoning from answer, which changes how answers are produced (Out of scope). The user confirmed: "no need to show AI reasoning, just show the message from the model as a stream." The feature now streams the model's message token by token with no separate "thinking" phase.
- **2026-12-14 (contract simplified):** Removed the `thought` event type and thought-box UI. The contract now has three event types (`message`, `done`, `error`) instead of four. ACs reduced from seven to four, matching the user's actual goal: transparency and a better UX than a waiting indicator.
- **2026-12-14 (F1 bug):** After `done` is emitted, the route handler breaks out of the loop, but an exception in cleanup or later code can cause the except block to emit an additional `error` event. The fix should ensure that once either `done` or `error` is emitted, no further events are sent.
- **2026-12-15 (F2 bug):** The `_extract_citations` method returns a list of Pydantic Citation models, which are not JSON serializable. The done event data must convert them to plain dictionaries before the route handler can serialize the event.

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

- **2026-12-15 (evidence, case A):** The earlier assumption that the model does not expose
  reasoning separately was wrong for Qwen4-35B-A3B, the model this app uses. Raw probes through
  the real client (langfuse-wrapped `AsyncOpenAI` at `host.docker.internal:7001/v1`, model
  `Qwen4-35B-A3B-MLX-4bit`, question "What is 12 * 7? Think it through.") showed: chunks 3–9
  carried `reasoning_content` (e.g. `'\nThe'`, `' user asks "What is 12 * 7? Think it
  through." Simple:'`) with `content=None`; chunks 10–12 carried `content` (e.g.
  `"**12 × 7 = 84**\n\nHere's the reasoning, broken into pieces"`) with `reasoning_content=None`.
  With `reasoning_effort: "off"` the stream carried only `content` — no reasoning deltas at all.
  oMLX also accepts `reasoning_content` on input assistant messages (status 200, and the model
  recalled its prior question and reasoning). The split is field-based; no string parsing is needed
  anywhere, so the task's streaming-parser fallback (case B) does not apply.

# Show the model's thinking separately from the answer (2026-12-15)

## Request
Show the model's thinking separately from the answer in the chat UI. Read reasoning and answer
from their separate fields (oMLX puts reasoning in a dedicated `reasoning_content` field on the
message and on each stream delta — verified above before changing anything). Expose the thinking
level per request, keep reasoning and answer as separate fields in the stored message so history
renders correctly after a reload, and send assistant turns' reasoning back in the field the server
expects, never mixed into `content`.

## Goal
The user sees how the model thinks, separately from what it answers: a collapsible "Thinking…"
block streams the reasoning live above the answer and collapses when the answer starts (showing
elapsed time), the thinking level is selectable per request, and stored messages keep reasoning
and answer as separate fields.

## Acceptance criteria
- [x] AC1 (separate thought stream): While the model is generating, its reasoning appears in a
  "Thinking…" block above the answer, streamed live as plain muted text styled differently from
  the answer; a thinking-level selector (off / low / high / xhigh, default high) is exposed in
  the UI.
- [x] AC2 (collapse when answer starts): When the first answer token arrives, the thinking block
  collapses automatically showing the elapsed thinking time; the user can re-expand it at any time.
- [x] AC3 (thinking off): With the level set to "off" no reasoning is produced; the chat shows
  only the answer and nothing thought-related is rendered.
- [x] AC4 (separate fields everywhere): Reasoning and answer are stored as separate fields:
  `reasoning` on the message, sent back to the model in `reasoning_content` on assistant turns,
  and carried in the `done` event; a past turn's thought renders as a muted collapsible block
  above its answer.

## Contract
### Request (`POST /ask`, `POST /ask/stream`) — additive
| Field | Type | Notes |
|---|---|---|
| `message_list[].reasoning` | `string` (optional) | prior assistant turns' reasoning, sent back to the model in oMLX's `reasoning_content` field, never mixed into `content` |
| `thinking_level` | `"off" \| "low" \| "high" \| "xhigh"` (optional, default `high`) | per-request thinking level, mapped to oMLX's top-level `reasoning_effort` |

### SSE events — four event types
| Event | Payload | When |
|---|---|---|
| `thought` | `{ "delta": "<partial thought>" }` | as each reasoning token is produced |
| `message` | `{ "delta": "<partial text>" }` | as each answer token is produced (unchanged) |
| `done` | `{ "message", "reasoning", "conversation_id", "timestamp", "citations" }` | terminal; now carries the full reasoning alongside the answer |
| `error` | `{ "message": "<safe error message>" }` | terminal; unchanged |

**Lifecycle:** `thought` events arrive while the model is in its reasoning phase, then `message`
events carry the answer, then `done`. If the stream ends while the model is still thinking, the
partial thought stays visible — the frontend keeps it as the message's `reasoning` field rather
than discarding it, and never mixes it into the answer text.

### Upstream (oMLX)
- Request: top-level `reasoning_effort` is the only mechanism used — no `enable_thinking` /
  `chat_template_kwargs` is ever sent, so conflicting settings are impossible by construction.
  (oMLX does not reject conflicting settings either — verified: `enable_thinking: false` +
  `reasoning_effort: "high"` returned 200 with thinking on, i.e. `reasoning_effort` silently wins.
  The task's third mechanism, `chat_template_kwargs: {"thinking": {"type": "disabled"}}`, is not
  a field of oMLX's `ChatCompletionRequest` and is not used.)
- History: assistant turns carry `reasoning_content` (the field oMLX expects; verified accepted).
  `preserve_thinking` is left at its server default; the app never sends `chat_template_kwargs`.
- Stream deltas: `delta.reasoning_content` during the thinking phase, `delta.content` for the
  answer. The OpenAI SDK retains the non-standard field (`extra: 'allow'`), so it is read with
  `getattr` — no string parsing, no tag splitting.

### Internal chunk contract (LLMService → ChatService)
The fake-OpenAI-chunk dict gains an optional `reasoning_content` key on each delta, present only
when non-empty. ChatService accumulates it, emits `thought` events for non-empty reasoning deltas,
and carries the full accumulated reasoning in the `done` event.

### Frontend
- Zod (`lib/schemas.ts`): `ThoughtEventSchema` (`{delta}`); optional `reasoning` on
  `MessageSchema` and `DoneEventSchema`; `ThinkingLevelSchema`
  (`z.enum(['off', 'low', 'high', 'xhigh'])`) and optional `thinking_level` on
  `ConversationSchema`.
- `lib/api.ts`: `StreamingMessageCallbacks` gains `onThought`; the event union gains `'thought'`.
- `app/page.tsx`: `streamingThought` + `thinkingLevel` state; live "Thinking…" block above the
  streaming answer, auto-collapsing when the answer starts (elapsed time shown); level selector.
- `components/MessageBubble.tsx`: renders `message.reasoning` as muted italic plain text (not
  markdown) in a collapsible block above the answer.
- `components/ChatInput.tsx`: thinking-level selector (real `label`/`select` elements).

## Stories
- [x] **T1 backend**: read `reasoning_content` from stream deltas, emit a `thought` event per
  reasoning delta, accumulate the reasoning and carry it in the `done` event; accept
  `thinking_level` per request and send `reasoning_effort` upstream; send assistant turns'
  reasoning back in history under `reasoning_content`.
  - Covers: AC1, AC3, AC4 (backend side).
  - Tests first (TDD), mocks for the external API: extend `test_chat_stream_service.py` and add
    `app/infrastructure/llm_connector/unit_test/test_llm_service.py` (the adapter has no tests
    yet; the rules require one per module).
- [x] **T2 frontend**: consume `thought` events; render a collapsible "Thinking…" block that
  streams live and collapses when the answer starts (showing elapsed time); expose the thinking
  level in the UI; store reasoning as a separate field on the message and render it muted above
  the answer in history.
  - Covers: AC1, AC2, AC3, AC4 (frontend side).

## Decisions
- **2026-12-15 (levels):** The UI exposes off / low / high / xhigh — oMLX's own
  `reasoning_levels` — with **high** as the app default, sent explicitly as top-level
  `reasoning_effort` on every request. The server's own default is "low"
  (`reasoning_effort_default: "low"` in its admin metadata), so being explicit keeps behaviour
  deterministic. Only one mechanism is ever sent, so the conflicting-settings case the task warns
  about cannot arise.
- **2026-12-15 (history):** Assistant turns are sent back with their reasoning in oMLX's
  `reasoning_content` field, never mixed into `content`. The task's alternative
  (`chat_template_kwargs: {"preserve_thinking": false}`) is not used — reasoning is preserved and
  sent back. Noted in a code comment in `llm_service.py` as the task requires.
- **2026-12-15 (storage):** Reasoning and answer are separate fields everywhere:
  `message_list[].reasoning` in the request, `reasoning` in the `done` event, and an optional
  `reasoning` field on the stored frontend message. The non-streaming `POST /ask` response is
  unchanged (out of scope: the task targets the streaming UI, and the Pydantic AI path used by
  `/ask` has no place for reasoning in its `TextPart` history).
- **2026-12-15 (UI):** The "Thinking…" block is open by default while thought deltas arrive and
  collapses automatically when the first answer token arrives, showing elapsed time ("Thought for
  Ns"). The elapsed time is computed from the first thought delta to the first non-empty answer
  delta — empty leading deltas (oMLX sends a chunk with `content=''` at stream start) do not start
  the answer. On an error mid-thought, the partial thought is kept as the message's `reasoning`
  field and the partial answer text as its `content`, again never mixed.