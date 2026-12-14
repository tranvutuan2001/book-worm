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

## Running

Nothing is deployed, and a push to `main` builds or publishes nothing (decision 7). oMLX runs on the host.
The backend and frontend run on the same machine, either as local processes or as containers that
`docker-compose.yaml` builds from `backend/Dockerfile` and `frontend/Dockerfile` and publishes on ports
8000 and 3000. Images are built on this machine and pushed nowhere.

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

## Deviations

Where reality departs from the structure above, worst first. Found on 2026-12-11 by reading the code and the
deployment manifests (removed by decision 7) and by running the app, and revised on 2026-12-14. The images and
`docker-compose.yaml` were not built or run.

| Deviation | Consequence |
|---|---|
| `backend/Dockerfile` copies a `requirements.txt` that was removed on 2026-05-02 and uses Python 3.11, while the Pipfile needs 3.13 | The backend image cannot be built |
| `frontend/next.config.ts` was removed, but `frontend/Dockerfile` needs its `standalone` output | The frontend image probably cannot be built; the React Compiler is off |
| A document is identified by its uploaded file name plus the time in seconds, and that is also its folder name | A crafted name is stored outside the library, and two uploads in the same second overwrite each other |
| Analysis runs inside the web process, and its result is inferred from which files exist | A failed or interrupted analysis looks like one that is still running, forever |
| Analysis files do not record the settings and model that produced them | After a change to either, old documents give wrong results without an error |
| `docker-compose.yaml` gives the backend no volume, and `backend/.dockerignore` leaves out `0_data/` but not `pdf/` | Once the image builds, documents uploaded to the backend container are lost when it is recreated, and the image carries a copy of the generated summaries in `backend/pdf/` |
| Backend services import infrastructure directly, and the domain has no Protocols | Decision 4 does not hold in the backend |
