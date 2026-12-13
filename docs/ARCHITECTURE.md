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
        document storage (files)
```

The browser loads the pages from the frontend and calls the backend directly. Everything runs on one
Apple Silicon machine.

| Part | Responsible for | Must not |
|---|---|---|
| `frontend/` | Presentation and interaction; the PDF editor and the PDF viewer, which run entirely in the browser | Call oMLX directly, or decide what an answer says |
| `backend/` | Documents and their analysis, retrieval, prompts, answering, checking answers | Know which model or vendor is used |
| `deployment/` | Kubernetes manifests, applied by ArgoCD | |

## Contracts

| From → to | Interface | Defined in |
|---|---|---|
| frontend → backend | `POST /upload`, `GET /documents`, `POST /documents/{name}/summarize`, `POST /ask` | `backend/app/api/dto/`, mirrored in `frontend/lib/schemas.ts` |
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

## Data

| Data | Place | Notes |
|---|---|---|
| Documents and their analysis | `backend/0_data/<name>_<timestamp>/` | The PDF plus JSON files for chunks, summaries and embeddings. These files are also the record of a document's status. |
| Generated summaries | `backend/pdf/` | |
| Conversations | Browser memory only | The client sends the whole conversation with each question |
| Traces | Langfuse on this machine | Contain questions and document text |

There is no database. Analysis files are valid only for the chunking settings and embedding model that
produced them.

## Deployment

A push to `main` builds the backend and frontend images and pushes them to Docker Hub, and ArgoCD applies
`deployment/` from the same branch. Envoy Gateway is the entry point.

## Decisions

Dates before December 2026 are taken from the git history.

| # | Date | Decision | Why | Rules out |
|---|---|---|---|---|
| 1 | 2026-02-19 | Deploy from `main` through ArgoCD | One source of truth for what runs | Manual changes to the cluster; pushing unreviewed work to `main` |
| 2 | 2026-12-11 | Connect directly to oMLX on localhost:7001 instead of running llm-server | oMLX provides an OpenAI-compatible API, so the backend can use it directly without a separate service | Running a dedicated model server; loading models in the backend process |
| 3 | 2026-12-11 | Hard-code model IDs (Qwen4-35B-A3B-MLX-4bit for chat, Qwen3-Embedding-0.6B-4bit-DWQ for embeddings) | Models are chosen once and do not change per request | User choice of model in the UI; dynamic model switching |
| 4 | 2026-05-03 | Four layers (API, services, domain, infrastructure) wired with dependency-injector | Business rules can be tested without models or files | Services importing infrastructure |
| 5 | 2026-12-11 | Document content, questions and traces stay on this machine | It is the reason the product exists | Hosted models, analytics or tracing as a default or fallback |
| 6 | 2026-12-11 | Reviews run against disposable copies with a stand-in model | Failures can be tried on demand, and the user's documents are not touched | Testing against `backend/0_data` |

## Deviations

Where reality departs from the structure above, worst first. Found by reading the code and manifests and by
running the app on 2026-12-11; the deployed system was not tested.

| Deviation | Consequence |
|---|---|
| The frontend calls `http://localhost:8000` directly, and the gateway only routes to the frontend | The deployed UI reaches a backend only on a machine that happens to run one |
| `backend/Dockerfile` copies a `requirements.txt` that was removed on 2026-05-02 and uses Python 3.11, while the Pipfile needs 3.13 | The backend image cannot be built |
| `frontend/next.config.ts` was removed, but `frontend/Dockerfile` needs its `standalone` output | The frontend image probably cannot be built; the React Compiler is off |
| A document is identified by its uploaded file name plus the time in seconds, and that is also its folder name | A crafted name is stored outside the library, and two uploads in the same second overwrite each other |
| Analysis runs inside the web process, and its result is inferred from which files exist | A failed or interrupted analysis looks like one that is still running, forever |
| Analysis files do not record the settings and model that produced them | After a change to either, old documents give wrong results without an error |
| The cluster keeps `0_data` on a volume, but not `pdf/` | Generated summaries are lost when the backend restarts |
| Backend services import infrastructure directly, and the domain has no Protocols | Decision 4 does not hold in the backend |
