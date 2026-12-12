# In-chat citations with a PDF viewer that jumps to the cited passage

## Goal

Make the chat more explainable by showing which parts of the document informed each answer. Users see inline citations in the response, click them to jump to the exact paragraph in the PDF viewer, and read the conversation alongside the document.

## Acceptance criteria

- [ ] The main layout shows chat on the left and a PDF viewer on the right side by side
- [ ] When a document is selected, the PDF viewer displays it
- [ ] Each assistant message shows a "Sources" section listing the cited passages with page numbers
- [ ] Each citation is clickable and jumps the PDF viewer to that page
- [ ] The PDF viewer highlights the cited paragraph after jumping
- [ ] Switching to a different document clears the chat and shows an empty conversation
- [ ] Users can upload a PDF, ask a question, see the answer with citations, and click a citation to jump to the source

## Out of scope

- Multi-document conversations (each chat is bound to one document)
- Editing or annotating the PDF
- Copying or downloading the PDF
- Full-text search across multiple documents
- Persistent conversations (they live in browser memory only)

## Contract

### Backend changes

**New endpoint: `GET /documents/{name}/file`**

Returns the PDF file bytes.

Request:
- Path parameter: `name` (the document name, e.g. `mydoc_20261212_143022`)

Response:
- Status 200 with the PDF bytes and `Content-Type: application/pdf`
- Status 404 if the document does not exist

**Updated endpoint: `POST /ask`**

The response now includes citations in addition to the existing fields.

Response schema (added to `AskResponse`):
```json
{
  "message": "The answer text...",
  "conversation_id": "conv_123",
  "timestamp": 1710000000000,
  "citations": [
    {
      "page": 3,
      "text": "The passage that informed the answer..."
    }
  ]
}
```

The `citations` field is an array of objects, each with:
- `page` (int): the 1-indexed page number where the passage appears
- `text` (str): the exact passage text that was cited

### Frontend changes

**New components:**
- `PDFViewer`: renders the PDF using an iframe and supports jumping to a specific page
- `CitationList`: displays the citations for an assistant message
- `Citation`: a clickable citation that jumps to the page

**Updated schemas:**
- `AskResponseSchema` gains a `citations` field: `z.array(CitationSchema).optional()`
- New `CitationSchema`: `z.object({ page: z.number(), text: z.string() })`

**Updated layout:**
- The main content area splits into two panes: chat on the left, PDF viewer on the right
- The PDF viewer appears when a document is selected
- Clicking a citation in a message jumps the viewer to that page

## Steps

- [ ] Backend: add a `citations` field to the `AskResponse` DTO
- [ ] Backend: update `ChatService` to return citations from the retrieved chunks
- [ ] Backend: add a `GET /documents/{name}/file` endpoint that serves the PDF bytes
- [ ] Backend: update the document retrieval tool to return page numbers with chunks
- [ ] Backend: update `DocumentAnalysisService` to carry page numbers through the chunking process
- [ ] Frontend: update `AskResponseSchema` to include citations
- [ ] Frontend: create `PDFViewer` component that displays the PDF and supports jumping to a page
- [ ] Frontend: create `CitationList` and `Citation` components
- [ ] Frontend: update `MessageBubble` to show citations for assistant messages
- [ ] Frontend: update the main layout to show chat and PDF viewer side by side
- [ ] Frontend: update `page.tsx` to clear the chat when switching documents
- [ ] Test: verify the backend returns citations with page numbers
- [ ] Test: verify the frontend jumps to the correct page when clicking a citation

## Decisions

**Why page numbers instead of paragraph indices?**

Page numbers are stable and meaningful to users. Paragraph indices would require a custom PDF renderer to highlight text, which is complex. With page numbers, we can use a simple iframe with the PDF URL and a hash fragment (e.g., `#page=3`) to jump to the page.

**Why show citations as a separate list instead of inline markers?**

Inline markers (e.g., `[1]`, `[2]`) would require parsing the model's output and inserting clickable elements, which is fragile. A separate "Sources" list at the bottom of the message is simpler and more reliable.

**Why clear the chat when switching documents?**

Each chat is bound to one document. Switching documents changes the context, so the old conversation no longer applies. Clearing the chat makes this explicit and avoids confusion.

**Why use an iframe instead of a custom PDF renderer?**

An iframe with the PDF URL is simple and works immediately. Custom renderers (using pdf.js or similar) would enable paragraph-level highlighting but add significant complexity. The iframe approach is good enough for now and can be upgraded later if needed.