# Book Worm

Local-first document Q&A. A user uploads a PDF, the backend analyses it, and a model running on
this machine answers questions about it.

| Service | Role | Stack | Local port |
|---|---|---|---|
| `frontend/` | UI | Next.js 16 App Router, React 19, TypeScript, Tailwind 4, Zod | 3000 |
| `backend/` | Document analysis, retrieval, Q&A | Python 3.13, FastAPI, dependency-injector, Pydantic | 8000 |

Calls go one way: frontend → backend → oMLX (localhost:7001). The frontend never calls oMLX directly.

## Who decides what

| Role | Decides and records | Document |
|---|---|---|
| `product-manager` agent | What the product does for its users: features, changes, known issues | `docs/PRODUCT.md` |
| `architect` agent | How the suite is structured: responsibilities, contracts, data, decisions | `docs/ARCHITECTURE.md` |
| `python-engineer`, `frontend-engineer` agents | How a planned story is implemented | |
| `code-reviewer` agent | Whether a story's code does what the story says, and only that, by reading its diff. Never edits | |
| `experience-reviewer` agent | Whether it works for a user, by using the browser UI and the APIs. Never reads code | |

Each document has one owner. Ask the owning agent to change it instead of editing it yourself. The one
exception is a typo.

## Which rules win

Each service has its own `CLAUDE.md` with its engineering rules. Read the one for the service you are
changing before you write code. Those rules describe the target, and some existing code predates
them. Where nearby code and the rules disagree, follow the rules in the lines you write and leave the
rest alone: no drive-by refactors.

## Product rules

1. **Documents stay on this machine.** Document text, questions, answers, embeddings and traces go
   only to services running locally.
2. **Answers come from the document.** An answer is grounded in retrieved passages and says which
   part it used. When the document does not contain the answer, the product says so.
3. **User data is not test data.** `backend/0_data` and `backend/pdf` hold real documents.
   Never delete, rewrite or commit them.

## Working here

- Build features with the `implement-feature` skill. It covers defining and designing the feature, splitting
  it into stories, building, reviewing and committing each story, integration, user review and the product
  record.
- To run or try the app, use the `run-app` skill. It starts a disposable copy with temporary storage.
- `.claude/skills/verify-change/scripts/verify.sh` runs the checks for the services you changed.
  Work is not finished until it passes.
- Python dependencies go through `pipenv install <package>` in the service's directory, and frontend
  ones through `npm install`. Commit the lockfile with the manifest.
- Commit and push with the `commit-and-push` skill. Commit subjects follow `type: summary` with `feat`,
  `fix`, `refactor`, `test`, `docs` or `chore`.
- Never push to `main` unless the user asks for that push. It publishes the Docker images, and ArgoCD
  applies whatever `main` contains.
- Avoid git worktrees for Python work. Virtualenvs are tied to the checkout path, and `.env` files
  and models are not in git.
