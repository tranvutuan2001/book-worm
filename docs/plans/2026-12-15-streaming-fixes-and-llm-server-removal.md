# Streaming fixes and llm-server removal

## Request
yes, fix those problem. ALso check whether the folder llm-server is still required? If not, remove it

"Those problems" are the four reported to the user after the streamed-thoughts work was merged:

1. **Answers can get lost:** `sendStreamingMessage` in `frontend/lib/api.ts` doesn't handle an event that arrives split across two network chunks. If that happens to the final `done` event, the answer never appears.
2. **The "Verifying answer…" indicator never shows:** the backend now sends the draft answer as `thought` events and never sends `message` events. The indicator and the "Thought for Ns" label both depend on `message` events.
3. **Streamed text disappears on an error:** the error handler in `frontend/app/page.tsx` reads outdated values, so the user sees only the error message. The plan (`2026-12-14-streamed-thoughts.md`, AC3) says the partial text should stay.
4. **The new `start-app` skill can't start the backend:** it runs `app.main:app`, but the file is `backend/main.py`, so it should be `main:app`. It also stops every `uvicorn` and `next dev` process on the machine, not just Book Worm's.

## Goal
A streamed answer always reaches the user, the chat says when an answer is being checked, and a failed
stream keeps what it had shown. The `start-app` skill starts Book Worm and touches nothing else. The retired
`llm-server` code and the references that present it as a live service are gone, with no change to how the
product answers questions.

## Acceptance criteria
- [x] AC1: The user asks a question and the answer arrives in pieces of any size, including an event or a
  multi-byte character cut in two. Now: the cut event is dropped, and a cut `done` means no answer ever
  appears. Should: the full answer and its citations always appear. If the connection closes without a
  final event, the user sees an error instead of nothing.
- [x] AC2: The model finishes its draft and the product checks it. Now: the thought box stays on
  "Thinking…" and nothing says a check is running. Should: the box reads "Thought for Ns" and
  "Verifying answer…" shows until the final answer or an error appears. Until then the draft can be read in
  the collapsible box, and it is never shown as the answer.
- [x] AC3: The stream fails halfway. Now: everything streamed so far disappears and only the error is shown.
  Should: the text streamed so far stays available in the chat together with the error message, and the user
  can ask another question.
- [ ] AC4: Someone follows the `start-app` skill. Now: the backend does not start, and every `uvicorn` and
  `next dev` process on the machine is killed. Should: backend and frontend answer on ports 8000 and 3000,
  only on this machine, and stopping them stops only what the skill started. If a port is taken, it says so
  instead of killing the other process.
- [x] AC5: `llm-server/` holds no tracked files, no skill, script or document presents it as a live service,
  and every check passes.

## Out of scope
- Changing how answers are written, retrieved or verified, and showing the draft as the main answer.
- Renaming the `llm_server_url` setting (`LLM_SERVER_URL`): it would break existing `.env` files.
- Rewriting history: older plans, and recorded decisions that mention llm-server.

## Contract
Replaces the event contract in `2026-12-14-streamed-thoughts.md`. Only `POST /ask/stream` changes. `POST /ask`
and the request body stay as they are.

**Response:** 200 `text/event-stream`, UTF-8. A malformed body is 422 before the stream starts. Every other
failure, including an unknown document, is an `error` event inside the 200 stream.

| Event | Data | How often | Meaning |
|---|---|---|---|
| `thought` | `{ "delta": string }` | 0 to many | The next piece of reasoning or draft answer. Both are working text |
| `verifying` (new) | `{}` | 0 or 1 | The draft is finished and the check starts. Sent after the last `thought`, before the check's first model call |
| `done` | `{ "message": string, "reasoning": string, "conversation_id": string, "timestamp": integer, "citations": [{ "page": integer, "text": string }] }` | terminal | The checked answer. `reasoning` holds the reasoning without the draft and may be `""`. `citations` may be `[]` |
| `error` | `{ "message": string }` | terminal | A fixed, safe sentence. Can come at any point |

`message` is removed. The service stopped sending it, and an event for unchecked answer text invites showing it
as the answer.

Rules for both sides:
- The order is `thought`*, `verifying`, `done`. `error` can replace anything that has not been sent yet. Exactly
  one terminal event is sent and nothing follows it.
- An event is one `event:` line, one `data:` line of JSON and a blank line. It is complete only at the blank
  line. The client assumes nothing about where the network cuts the bytes.
- The client ignores event names it does not know. A stream that closes without a valid `done` or `error` has
  failed.
- `message_list[].reasoning` carries only what a `done` event delivered as `reasoning`. Text from a failed
  stream is shown to the user and never sent back to the model.

Either side can be updated first: today's frontend ignores `verifying`, and the new frontend keeps showing
"Thinking…" if it never comes. No stored data changes, because conversations live in browser memory.

## Stories
The frontend has no test runner and gets no new dependency. Its stories are checked in two ways, and nothing
used for checking is committed:
- **Script:** Node 24 runs TypeScript files directly, so a throwaway script in the scratchpad can exercise a
  module that has no `@/` imports.
- **Browser:** the `run-app` copy with the stand-in model. `slow 8` makes each phase visible, and `down` while
  the check runs gives an error after text was streamed. For cut events and dropped connections, send only
  `/ask/stream` to a throwaway local server in the scratchpad that replays fixed events in chosen pieces. It has
  to answer the CORS preflight.

- [x] S1 backend: `POST /ask/stream` announces that the check has started
  - Covers: AC2
  - After: none
  - Size: about 5 files and 200 lines, mostly tests
  - Scope: the service sends `verifying`. The route forwards only named events, so it has to let `verifying`
    through, and it drops `message`. The endpoint's description matches the contract. Prompts, model calls and
    the content of `done` do not change.
  - Done when: unit tests show `thought`, `verifying`, `done` in that order, `verifying` sent before the check is
    called, no `verifying` when the draft fails, and `verifying` then `error` when the check fails. A unit test
    of the route shows `verifying` reaching the client. An API test in `api_test/` covers the order (run in
    Integrate, needs the real model). `curl -N` against a `run-app` copy with `slow 8` shows `verifying` well
    before `done`.
- [x] S2 frontend: the client reads the stream correctly wherever the network cuts it
  - Covers: AC1
  - After: none
  - Size: 2 files, about 120 lines
  - Scope: turning bytes into events moves to its own module in `lib/` without `@/` imports.
    `sendStreamingMessage` finishes normally only after it has delivered one valid `done` or `error`. Otherwise
    it fails with a sentence a user can read, also when the connection breaks or `done` is not valid. The
    callbacks keep their current names, and `page.tsx` does not change.
  - Done when: a script feeds the module a stream with multi-byte text and long citations, whole, one byte at a
    time and cut at every position, and gets the same events each time. In the browser, an answer sent in small
    pieces appears with its citations, and a stream closed before its final event shows an error and frees the
    input.
- [x] S3 frontend: the chat shows when thinking ended and that the answer is being checked
  - Covers: AC2
  - After: S1, S2
  - Size: 3 files, about 80 lines, half of them removed
  - Scope: `verifying` sets "Thought for Ns", collapses the box unless the user has toggled it, and shows
    "Verifying answer…" as a status that screen readers announce. The indicator also shows when no `thought`
    came. The backend also sends `thought` events with an empty `delta`, so whether there is a thought is judged
    by its text, not by an event having arrived. `message` goes, with its schema, callback and the separate streamed-answer text in `page.tsx`.
  - Done when: in the browser with `slow 8`, the box reads "Thinking…" while the draft arrives, then "Thought for
    Ns" with "Verifying answer…" until the answer replaces it. The draft can be opened in the box during the
    check and never appears as the answer. With `down` during the check, the indicator gives way to the error.
- [x] S4 frontend: a failed stream keeps the text it had shown
  - Covers: AC3
  - After: S3
  - Size: 2 to 4 files, about 70 lines
  - Scope: an `error` event and a failed `sendStreamingMessage` are handled the same way. The chat keeps one
    message with the streamed text in the thought box and the error as its content. No box when no text was
    streamed (empty `thought` deltas do not count). The text is for display only (see the last contract rule), so it does not go into `reasoning`.
  - Done when: in the browser, the streamed text can still be opened next to the error after `down` during the
    check and after a connection cut halfway through the draft. After `normal`, the next question is answered,
    and its request body holds the error text for the failed turn, as today, but not the streamed text.
- [x] S5 start-app skill: starts Book Worm for real use and stops only what it started
  - Covers: AC4
  - After: none
  - Size: 2 or 3 files, about 130 lines
  - Scope: a small script in `.claude/skills/start-app/scripts/` to start and stop, and a `SKILL.md` with the
    usual front matter that describes it. It reuses the process handling in `run-app/scripts/app_stack.py`
    instead of writing it again, and keeps its state where that script's clean-up of old copies does not look.
    It stays a separate command, so that `run-app` can never reach the user's library.
  - Watch for: a port is taken if anything accepts a connection on it at 127.0.0.1 or ::1. Trying to bind is not
    enough, because macOS can allow it next to a listener on all interfaces. `next dev` listens on all interfaces
    unless given a host, and `npm run dev` hides the port that the stop code looks for, so start `next` directly
    as `run-app` does. `run-app` also sets `KMP_DUPLICATE_LIB_OK` before Python starts.
  - Done when: after starting, `http://localhost:8000/openapi.json` and `http://localhost:3000` answer, and both
    ports listen on 127.0.0.1 only. Stopping ends both and leaves an unrelated `uvicorn` and any `run-app` copy
    running. With either port taken, it names the port, starts nothing and stops nothing. If one part fails to
    start, the other is stopped. This runs on the user's real library, so the check reads only those two
    addresses: no uploads, no questions. If the user's own app holds the ports, that is the port-taken case; leave
    it running and report what could not be checked.
- [x] S6 repository: llm-server is gone from git, the tooling and the documents
  - Covers: AC5
  - After: S1, S2, S3, S4, S5
  - Size: 59 files deleted, about 11 edited with about 60 lines. Large only in deletions
  - Scope: remove the tracked files with `git rm`. The folder holds nothing else (see Decisions). Update `verify.sh`, `check_conventions.py`,
    `app_stack.py`, `model_stub.py`, the `api-contract`, `document-qa` and `python-slice` skills,
    `backend/CLAUDE.md`, `frontend/CLAUDE.md`, and the docstring in
    `backend/app/infrastructure/llm_connector/dto/completion_request.py`. Where a rule still holds, it now names
    oMLX. Where it only made sense inside llm-server (its settings, running MLX in the process, adding a
    provider), it goes.
  - Watch for: `SERVICES` in `check_conventions.py` has to stay a tuple.
    `start-app/scripts/book_worm.py` imports `REAL_MODEL`, `Stack`, `StackError` and `repository_root` from
    `app_stack.py`, so those names stay, and no check covers that script.
  - Done when: `git ls-files llm-server` prints nothing and the folder is gone from disk. `git grep -niE 'llm[-_ ]?server'` outside `docs/` finds only the
    `llm_server_url` setting, the API test named after it and general uses of "LLM server". `verify.sh all` passes
    with backend and frontend only, a `run-app` copy still starts, and `book_worm.py` still runs.

S1 and S2 can be built side by side. S5 can run beside S1, but not beside a frontend check, because only one
`next dev` can run in this checkout. S6 goes last and alone: it edits files in both services and the scripts that
check every other story.

## Baseline
At `92c2418`: PASS python conventions, backend unit tests, frontend types, frontend lint. NOT RUN `api_test/`
suites (they need running servers and a loaded model).

## Decisions
- **llm-server is not required.** `docs/ARCHITECTURE.md` decision 2 replaced it with oMLX. oMLX reports its
  models under its own folder, and it loaded the embedding model with `llm-server/models` renamed away
  (checked 2026-12-15).
- **One plan for both parts of the request.** The llm-server removal is one story of tooling and documents.
- **A separate `verifying` event (architect).** The end of the draft cannot be seen from the outside: `thought`
  events also pause while the model uses its tools. The alternatives were to send the draft as `message` again,
  which the user decided against, or to guess from a pause, which would be wrong during tool calls.
- **`message` is removed and not kept for later (architect).** Nothing sends it, so nothing breaks, and a second
  way to deliver answer text would let an unchecked draft be shown as the answer.
- **Streamed text from a failed turn is not sent back to the model (architect).** It can contain an unchecked
  draft. Today it is lost, so the model never sees it. Sending it would change later answers, which is out of
  scope.
- **The draft leaves the box when the answer arrives, as today.** AC2 covers the time until the answer appears. After that the box holds `done.reasoning`, which is
  the reasoning without the draft, and there is no box if the model sent no reasoning. Keeping the draft there for
  good would take about ten more lines in S4 and no contract change.
- **The untracked files in `llm-server/` are already gone.** The user approved deleting `models/`, `.env` and
  `local_test.py` on 2026-12-15, and that was done the same day. Nothing is left to protect with an ignore rule.
- **What the user reads when a stream fails (S2).** A stream that ends without a valid final event, or breaks,
  gives "The answer did not arrive completely. Please ask again." A request that never starts gives "Your question
  could not be sent. Please try again." An unreadable `thought` is skipped, so it cannot cost the user the answer.
- **`start-app` has no command that prints logs (S5 review).** The backend logs section summaries, questions and
  answers, so an agent that printed them would take document text off this machine (product rule 1).
- **`stop` proves that a process is its own (S5 review).** A port number in the command line is not enough after a
  restart, when the process id can belong to something else.
- **Text kept from a failed stream lives outside the message list (S4).** Requests are built from the message list
  only, so they cannot carry it. Its box is collapsed and labelled "Thought", like the box on a finished answer.
- **Left for the user to decide, not in this plan.** An answer that is still running when the user switches documents
  lands in the other document's chat, after S4 also with its streamed text if it fails. Nothing shows between
  sending a question and the first thought. New answers are not announced to screen readers.
- **Not checked for S5: a real start on ports 8000 and 3000.** The user's Docker sandbox held both on 2026-12-15.
  Start and stop were checked on spare ports with empty storage, and the port-taken case on the real ones.
- **A failed start prints the backend's log only up to "Uvicorn running on" (S5).** Nothing about a request is
  written before that line in uvicorn 0.46.0. Check it again when uvicorn is upgraded.

## Review
Done on 2026-12-15 at `a856354`, after all checks passed.

- **Real model:** `test_ask_stream.py` 2 passed, `test_llm_server_integration.py` 4 passed. Two questions asked three
  times each by hand: the answers were right, or said that the document does not hold the answer, and `verifying`
  came 3 to 7 seconds before `done`.
- **Browser and API, stand-in model:** AC1, AC2 and AC3 were seen to work.
- **AC4 stays open** until `start-app` has been started on ports 8000 and 3000, which the user's sandbox held.
- **Confirmed by a second reviewer, and there before this plan:** nothing shows between sending a question and the
  first text; an answer lands in the other document's chat after a switch (S4 adds its streamed text when it
  fails); a hanging model gives no message and no way to stop; citations do nothing below 1024 px; stream errors do
  not name the cause; a late model failure gives an answer without citations and without a warning; `/ask` errors and
  `GET /documents` show disk paths; names such as `../` are not refused, and a PDF uploaded under such a name is stored
  outside the library; an unreadable PDF stays on "processing".
