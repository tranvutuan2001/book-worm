# Book Worm: architecture

How the suite is put together and what must stay true. Owned by the `architect` agent. Coding rules are in
each service's `CLAUDE.md`, and what the product does is in [PRODUCT.md](PRODUCT.md).

## Overview

```
Browser ──▶ frontend (Next.js)
   │
   └──────▶ backend (FastAPI) ──▶ oMLX (localhost:7001, OpenAI-compatible)
              │
              ▼
      documents and conversations (files)
```

The browser loads the pages from the frontend and calls the backend directly. Everything runs on one
Apple Silicon machine.

| Part | Responsible for | Must not |
|---|---|---|
| `frontend/` | Presentation and interaction; the PDF viewer that Document Chat uses, which runs entirely in the browser | Call oMLX directly, or decide what an answer says |
| `backend/` | Documents and their analysis, retrieval, prompts, answering, checking answers, and the conversations stored on this machine | Load or run models, or depend on a particular model outside its settings and `infrastructure/llm_connector/` |

## Contracts

| From → to | Interface | Defined in |
|---|---|---|
| frontend → backend | `POST /upload`, `GET /documents`, `GET /documents/{name}/file`, `POST /documents/{name}/summarize`, `POST /ask` | `backend/app/api/dto/`, mirrored in `frontend/lib/schemas.ts` |
| frontend → backend | `POST /ask/stream`, the same request as `/ask`, answered with server-sent events. The chat uses this one | `backend/app/api/route/chat.py`, mirrored in `frontend/lib/schemas.ts` and read by `frontend/lib/event-stream.ts` |
| frontend → backend | `GET /conversations`, which lists every stored conversation as a summary, most recent first, and `GET /conversations/{conversation_id}`, which returns one whole record. An id matches `^[A-Za-z0-9_-]+$` on both, 422 on a malformed one, 404 "Conversation not found" for an unknown one | `backend/app/api/route/conversation.py`, mirrored in `frontend/lib/schemas.ts` and called by `frontend/lib/api.ts` |
| backend → oMLX | `POST /v1/chat/completions`, `POST /v1/embeddings` | oMLX provides an OpenAI-compatible API on localhost:7001 |

The `api-contract` skill describes how to change a contract.

## How a question is answered

1. **Upload.** The backend stores the PDF and returns at once. Analysis continues inside the same process.
2. **Analysis.** Extract text, split it into chunks, embed them, then summarise sections and chapters and
   embed those.
3. **Question.** The model is given tools that are bound to the selected document (search, summary, title)
   and writes an answer from what they return.
4. **Check.** A second model call goes through the answer with the same tools and removes what they do not
   support.

`/ask/stream` shows this work as it happens:

| Event | Carries | Sent |
|---|---|---|
| `thought` | The next piece of the model's reasoning or of its draft answer. Often empty | During step 3, any number of times |
| `verifying` | Nothing | Once, when step 4 starts |
| `done` | The checked answer, the reasoning without the draft, and the citations | Last |
| `error` | A fixed sentence that is safe to show | Last, instead of `done`, at any point |

What must stay true:

- Only the text in `done` is an answer. A draft is shown as working text and never as the answer.
- No draft goes back to the model with a later question. Requests are built from the message list, so text kept
  from a failed stream is stored outside it.
- A stream ends with exactly one `done` or `error`. If it closes without one, it has failed, and the frontend
  says so.
- After the stream has started, every failure is an `error` event, because the status 200 has already been sent.
- The frontend ignores events it does not know, so the backend can add one first.
- `/ask` and `/ask/stream` both store the completed exchange — the messages the request carried plus the answer
  just produced — before the turn ends. A failed store fails the turn, never a silent loss.

## Data

| Data | Place | Notes |
|---|---|---|
| Documents and their analysis | `backend/0_data/<name>_<timestamp>/` | The PDF plus JSON files for chunks, summaries and embeddings. These files are also the record of a document's status. |
| Generated summaries | `backend/pdf/` | |
| Conversations | `backend/conversations/<id>.json`, one file per conversation, overridable with `CONVERSATION_STORAGE_PATH` | The whole exchange: its id, the document it was about, its message list and its update time. Written before a turn ends, so a failed store fails the turn |
| Traces | Langfuse on this machine | Contain questions and document text |
| Logs | `logs/` in the folder the backend was started from, so `backend/logs/` in real use. `start-app` also keeps its own in `.claude/skills/start-app/scripts/.running/` until it stops the app | Contain section summaries, and questions and answers from `/ask` |

There is no database. Analysis files are valid only for the chunking settings and embedding model that
produced them.

## Running

Nothing is deployed, and a push to `main` builds or publishes nothing (decision 7). oMLX runs on the host.
The backend and frontend run on the same machine, either as local processes or as containers that
`docker-compose.yaml` builds from `backend/Dockerfile` and `frontend/Dockerfile` and publishes on ports
8000 and 3000. Images are built on this machine and pushed nowhere.

Two skills start the local processes (decision 10):

| | `start-app` | `run-app` |
|---|---|---|
| For | The user's own use | Trying, testing and reviewing |
| Documents and conversations | The user's library | Temporary, deleted when it stops |
| Ports | 8000 and 3000 on 0.0.0.0 | Any free ports |

`start-app` imports its process handling from `run-app/scripts/app_stack.py`. No automated check covers either
script, so try both after a change to that file.

The backend finds oMLX through `LLM_SERVER_URL`. Its default, `host.docker.internal`, is meant for a backend in a
container. `start-app` sets it to localhost:7001 if something answers there and otherwise, as in a Docker sandbox,
leaves the default. An address in the user's environment wins. `run-app` sets it to the stand-in model or to
localhost:7001.

## Decisions

Dates before December 2026 are taken from the git history. A replaced decision stays in the table and
names the decision that replaced it.

| # | Date | Decision | Why | Rules out |
|---|---|---|---|---|
| 1 | 2026-02-19 | Deploy from `main` through ArgoCD. Replaced by 7 | One source of truth for what runs | Manual changes to the cluster; pushing unreviewed work to `main` |
| 2 | 2026-12-11 | Connect directly to oMLX on localhost:7001 instead of running llm-server | oMLX provides an OpenAI-compatible API, so the backend can use it directly without a separate service | Running a dedicated model server; loading models in the backend process |
| 3 | 2026-12-11 | Hard-code model IDs (Qwen4-35B-A3B-MLX-4bit for chat, Qwen3-Embedding-0.6B-4bit-DWQ for embeddings) | Models are chosen once and do not change per request | User choice of model in the UI; dynamic model switching |
| 4 | 2026-05-03 | Four layers (API, services, domain, infrastructure) wired with dependency-injector | Business rules can be tested without models or files | Services importing infrastructure |
| 5 | 2026-12-11 | Document content, questions and traces stay on this machine | It is the reason the product exists | Hosted models, analytics or tracing as a default or fallback |
| 6 | 2026-12-11 | Reviews run against disposable copies with a stand-in model | Failures can be tried on demand, and the user's documents are not touched | Testing against `backend/0_data` |
| 7 | 2026-12-14 | Remove the build and deploy pipeline: the GitHub Actions workflows that built the images and pushed them to Docker Hub, and `deployment/` (ArgoCD, Kubernetes manifests, kind scripts, Envoy Gateway, kube-prometheus). Keep the Dockerfiles, their `.dockerignore` files and `docker-compose.yaml` for running on this machine. Replaces 1 | Asked for by the user. Everything runs on one Apple Silicon machine, so a cluster, a gateway and an image registry were more to run and keep working than the product needs, and the backend image had not built since 2026-05-02 | Building, publishing or deploying anything on a push to `main`; images leaving this machine; running the suite on a cluster or across machines without a new decision |
| 8 | 2026-12-15 | In a streamed answer, reasoning and draft are both `thought` events, `verifying` marks the start of the check, and only `done` carries an answer. The `message` event is removed | The user wants to watch the work but get only the checked answer as the message. The client cannot tell by itself when the draft ends, because `thought` events also pause during tool calls | Showing or storing a draft as the answer; a second event that carries answer text |
| 9 | 2026-12-15 | Delete the llm-server code, which decision 2 took out of use but left in the repository | Nothing depends on it, and it kept checks, skills and rules alive for a service that does not run. Git history has the code | Falling back to our own model server without a new decision |
| 10 | 2026-12-15 | Start the app for real use and for trying it out with two separate commands, `start-app` and `run-app`. They share process handling, not options. `start-app` stops only processes it can prove it started. It listens on 0.0.0.0, which the user chose later the same day; it was 127.0.0.1 only | No wrong option can point a test at the user's documents (decision 6). The user runs the app in a Docker sandbox, whose published ports reach it only on 0.0.0.0 | A `run-app` option for the real library; stopping processes by name |
| 11 | 2026-12-15 | Delete the PDF Editor feature: the `/pdf-editor` route with its components and utils, the `config/` modules, `lib/pdf-document-converter.ts` and `lib/pdf-document-schema.ts`, the three `slate` dependencies and its navigation link. The PDF viewer that Document Chat uses stays | The user no longer needs the feature. It ran entirely in the browser, so nothing in the backend referred to it. Git history has the code | Offering document writing, formatting or PDF export in the web app without a new decision |
| 12 | 2026-12-16 | Store a conversation on this machine as one JSON file per conversation under `backend/conversations/`, written before a turn ends and read back by two GET endpoints. No database and no separate "save conversation" endpoint | A conversation is one small object, so a directory of files reads, writes and reviews by hand like the analysis files beside it, and nothing new has to run. `/ask` and `/ask/stream` already carry the whole message list, so a second endpoint would repeat that shape and let a turn end unstored | SQLite or another database, to migrate and query; best-effort storage that loses an exchange without saying so; a conversation file inside `0_data/`, which is read as one document |

## Deviations

Where reality departs from the structure above, worst first. Found on 2026-12-11 by reading the code and the
deployment manifests (removed by decision 7) and by running the app, and revised on 2026-12-14, 2026-12-15
and 2026-12-16. The images and `docker-compose.yaml` were not built or run.

| Deviation | Consequence |
|---|---|
| The backend has no login and accepts requests from any web origin. `start-app`, `python main.py` and `docker-compose.yaml` also open it on every network interface | A web page the user has open can list, read and add documents, and to list and read every stored conversation, unless the browser blocks it. Other machines on the same network can too, except when `start-app` runs in the user's Docker sandbox, whose ports are open to this machine only. This breaks decision 5. For `start-app` the user chose this address (decision 10) |
| Nothing in the code keeps traces on this machine. Where they go depends only on Langfuse's own environment variables, and its SDK uses the hosted service when no address is set | With Langfuse keys but no address in the environment, questions and document text leave this machine. This breaks decision 5 |
| The backend logs section summaries, and questions and answers from `/ask` | Whoever shares a log, or an agent that reads one, takes document text off this machine |
| `backend/Dockerfile` copies a `requirements.txt` that was removed on 2026-05-02 and uses Python 3.11, while the Pipfile needs 3.13 | The backend image cannot be built |
| `backend/Pipfile` and its lockfile do not list `langfuse`, which the backend imports when it starts | A virtualenv created from them cannot start the backend. It works today only where the package was installed by hand |
| `frontend/next.config.ts` was removed, but `frontend/Dockerfile` needs its `standalone` output | The frontend image probably cannot be built; the React Compiler is off |
| A document is identified by its uploaded file name plus the time in seconds, and that is also its folder name | A crafted name is stored outside the library, and two uploads in the same second overwrite each other |
| Analysis runs inside the web process, and its result is inferred from which files exist | A failed or interrupted analysis looks like one that is still running, forever |
| The chat does not tie a running answer to the document it was asked about | If the user switches documents while waiting, the answer lands in the other document's chat and goes to the model with the next question there |
| Analysis files do not record the settings and model that produced them | After a change to either, old documents give wrong results without an error |
| `docker-compose.yaml` gives the backend no volume, and `backend/.dockerignore` leaves out `0_data/` but not `pdf/` or `conversations/` | Once the image builds, documents uploaded to the backend container are lost when it is recreated, and the image carries a copy of the generated summaries in `backend/pdf/` and any conversation stored in `backend/conversations/` |
| The domain now has one Protocol (`ConversationStore`), and `ConversationService` depends on that abstraction, but the remaining services (`ChatService`, `DocumentService`, and the rest) still import infrastructure directly | Decision 4 holds only in part in the backend: one service depends on a domain abstraction, and the others still couple the service layer to infrastructure |
| `backend/README.md` still describes the backend loading models itself, and `backend/Pipfile` still installs `mlx`, `mlx-lm`, `mlx-vlm`, `torch` and `transformers`, which no backend code imports | Contradicts decision 2. The README leads to downloads and settings that nothing uses, and `mlx-metal` is only for macOS, so it also stands in the way of the backend image |
