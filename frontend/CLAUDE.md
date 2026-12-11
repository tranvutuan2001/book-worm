# Agent Instructions: Book Worm Frontend

The UI for uploading documents and asking questions about them. Next.js 16 App Router, React 19,
strict TypeScript, Tailwind 4 and Zod 4.

## 1. Core Mandates

- **No `any`.** Use exact types. For data of unknown shape, use `unknown` and parse it with Zod.
- **Validate at the boundary.** Every backend response is parsed by a Zod schema before a component
  sees it. Types come from the schema with `z.infer`; never write the same shape twice.
- **One API client.** Every backend call is a function in `lib/api.ts`. Components never call `fetch`.
- **Backend only.** The browser talks to the backend and never to llm-server.
- **Business-centric naming.** `DocumentList`, not `DataGrid`. `askQuestion`, not `postData`.

## 2. Where Things Go

| Path | Contents |
|---|---|
| `app/<route>/page.tsx` | Route entry. Composes components and owns page state. |
| `app/<route>/_components/`, `_utils/` | Code used by that route only. |
| `components/` | Components shared by several routes. One exported component per file. |
| `lib/schemas.ts` | Zod schemas that mirror the backend DTOs, and the types inferred from them. |
| `lib/api.ts` | Typed backend client. |

## 3. Components

- Start with a server component. Add `'use client'` only for state, effects, event handlers or
  browser APIs, and on the smallest component that needs it.
- Memoise when identity or cost matters, such as an editor instance or an expensive computation, and not
  by default. The React Compiler is installed but not enabled, so nothing memoises for you.
- Derive values while rendering. Use an effect only to synchronise with something outside React.
- Style with Tailwind utilities and the theme variables in `app/globals.css`, not new hex colours.

## 4. Every Request Has Four States

Local inference is slow, so waiting is a normal state. Anything that calls the backend handles:

- **Pending:** visible progress, with the trigger disabled so the request is not sent twice.
- **Success**
- **Empty:** what is missing and what the user can do next.
- **Failure:** a readable message that keeps the user's input so they can retry.

## 5. Accessibility

Use real `button`, `label` and `input` elements. Everything works from the keyboard with visible
focus, icon-only buttons have an accessible name, and new answers are announced with `aria-live`.

## 6. Untrusted Content

Answers and document text can contain anything the PDF contained. Render them as Markdown or text.
Do not pass them to `dangerouslySetInnerHTML`, and do not enable `rehype-raw` for them without
sanitising.

## 7. Checks

Run `npx tsc --noEmit` and `npm run lint`, and add no new warnings. Run `npm run build` when routes,
configuration or dependencies change. There is no test runner yet, so exercise the changed behaviour
in the browser with the `run-app` skill and report what you checked.
