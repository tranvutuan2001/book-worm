---
name: api-contract
description: Add or change data that crosses a service boundary in Book Worm, keeping both sides in step. Use when adding or editing an endpoint, a request or response field, a status value or an error code between frontend and backend, or between backend and oMLX.
---

# Change an API contract

No generated client links the services, so a mismatch shows up only at runtime. Treat both sides as
one change. For oMLX, only the backend side changes, after checking that oMLX supports the field.

| Boundary | Provider | Consumer |
|---|---|---|
| frontend → backend | `backend/app/api/dto/`, `backend/app/api/route/` | `frontend/lib/schemas.ts`, `frontend/lib/api.ts` |
| backend → oMLX | oMLX's OpenAI-compatible API on localhost:7001, which is not ours to change | `backend/app/infrastructure/llm_connector/` |

## Steps

1. **Write the contract down** before any code. The `architect` agent does this in the plan: method, path, each field
   with type and nullability, each error status and when it happens.
2. **Prefer additive changes.** New request fields are optional with a default. Removing or renaming a
   field, or narrowing a type, changes both sides in the same commit.
3. **Build the provider** and its API test, then the consumer.
4. **Compare the two sides** field by field using the table below, then make one real call through
   both when the services can run.

## Matching types

| Pydantic | Zod | Watch for |
|---|---|---|
| `str \| None = None` | `z.string().nullable().optional()` | FastAPI sends `null`, so `.optional()` alone rejects it |
| `StrEnum` | `z.enum([...])` | A new value breaks every client that has not been updated |
| `int` | `z.number().int()` | Timestamps are Unix milliseconds |
| `list[X]` | `z.array(XSchema)` | Send `[]` for empty, not `null` |

Field names are `snake_case` on the wire and in the Zod schemas.

## Errors

| Status | Meaning |
|---|---|
| 400 | The uploaded file is not acceptable |
| 404 | The document does not exist |
| 422 | The request is malformed (FastAPI's default) |
| 502 / 503 | The model server failed / is not available |
| 500 | A bug; return a generic message and log the detail |

Never put exception text, file paths or document content in an error response.

## Rules for oMLX

`/v1` is compatible with the OpenAI API, so the official `openai` client works against it without
changes. Use only fields that oMLX already supports. Anything specific to one model family is handled
inside oMLX and never reaches the backend.
