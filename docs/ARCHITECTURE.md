# Book Worm: architecture

How the suite is put together and what must stay true. Owned by the `architect` agent. Coding rules are in
each service's `CLAUDE.md`, and what the product does is in [PRODUCT.md](PRODUCT.md).

## Overview

```
Browser ──▶ frontend (Next.js)
   │
   └──────▶ backend (FastAPI) ──▶ llm-server (FastAPI, MLX)
              │      /v1, OpenAI-compatible      │
              ▼                                  ▼
        document storage (files)           model files
```

The browser loads the pages from the frontend and calls the backend directly. Everything runs on one
Apple Silicon machine.

| Part | Responsible for | Must not |
|---|---|---|
| `frontend/` | Presentation and interaction; the PDF editor, which runs entirely in the browser | Call llm-server, or decide what an answer says |
| `backend/` | Documents and their analysis, retrieval, prompts, answering, checking answers | Know which model or vendor is used |
| `llm-server/` | Loading models, generating text and embeddings, chat templates and tool-call parsing | Know about documents, or contain product prompts |
| `deployment/` | Kubernetes manifests, applied by ArgoCD | |

## Contracts

| From → to | Interface | Defined in |
|---|---|---|
| frontend → backend | `POST /upload`, `GET /documents`, `POST /documents/{name}/summarize`, `POST /ask` | `backend/app/api/dto/`, mirrored in `frontend/lib/schemas.ts` |
| backend → llm-server | `POST /v1/chat/completions`, `POST /v1/embeddings` | `llm-server/app/api/dto/`, following the OpenAI API |

llm-server also has `GET /health`. The `api-contract` skill describes how to change a contract.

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
| Models | `llm-server/models/` | Downloaded |
| Conversations | Browser memory only | The client sends the whole conversation with each question |
| Traces | Langfuse on this machine | Contain questions and document text |

There is no database. Analysis files are valid only for the chunking settings and embedding model that
produced them.

## Deployment

A push to `main` builds the backend and frontend images and pushes them to Docker Hub, and ArgoCD applies
`deployment/` from the same branch. Envoy Gateway is the entry point. llm-server is not deployed, because MLX
needs macOS on Apple Silicon.

## Decisions

Dates before December 2026 are taken from the git history.

| # | Date | Decision | Why | Rules out |
|---|---|---|---|---|
| 1 | 2026-02-19 | Deploy from `main` through ArgoCD | One source of truth for what runs | Manual changes to the cluster; pushing unreviewed work to `main` |
| 2 | 2026-05-01 | Model serving is a service of its own with an OpenAI-compatible API | Models and vendors can change without touching the product, and any OpenAI client can talk to it | Vendor SDKs or model-specific prompts in the backend; custom fields in `/v1` |
| 3 | 2026-05-02 | llm-server picks its provider from `LLM_BACKEND` | Switching is configuration, not code | Choosing a provider per request |
| 4 | 2026-05-03 | Four layers (API, services, domain, infrastructure) wired with dependency-injector | Business rules can be tested without models or files | Services importing infrastructure |
| 5 | 2026-12-11 | Document content, questions and traces stay on this machine | It is the reason the product exists | Hosted models, analytics or tracing as a default or fallback |
| 6 | 2026-12-11 | Reviews run against disposable copies with a stand-in model | Failures can be tried on demand, and the user's documents are not touched | Testing against `backend/0_data` |

## Deviations

Where reality departs from the structure above, worst first. Found by reading the code and manifests and by
running the app on 2026-12-11; the deployed system was not tested.

| Deviation | Consequence |
|---|---|
| The deployed backend has no address for llm-server, so it uses `localhost:8001` inside its own container | Analysis and questions cannot work in the cluster |
| The frontend calls `http://localhost:8000` directly, and the gateway only routes to the frontend | The deployed UI reaches a backend only on a machine that happens to run one |
| `backend/Dockerfile` copies a `requirements.txt` that was removed on 2026-05-02 and uses Python 3.11, while the Pipfile needs 3.13 | The backend image cannot be built |
| `frontend/next.config.ts` was removed, but `frontend/Dockerfile` needs its `standalone` output | The frontend image probably cannot be built; the React Compiler is off |
| `docker-compose.yaml` builds `llm-server/`, which has no Dockerfile | `docker compose up` fails |
| A document is identified by its uploaded file name plus the time in seconds, and that is also its folder name | A crafted name is stored outside the library, and two uploads in the same second overwrite each other |
| Analysis runs inside the web process, and its result is inferred from which files exist | A failed or interrupted analysis looks like one that is still running, forever |
| Analysis files do not record the settings and model that produced them | After a change to either, old documents give wrong results without an error |
| The cluster keeps `0_data` on a volume, but not `pdf/` | Generated summaries are lost when the backend restarts |
| Backend services import infrastructure directly, and the domain has no Protocols | Decision 4 holds only in llm-server |
| `llm-server/.env.example` selects `openai` | A fresh setup can break decision 5 |
