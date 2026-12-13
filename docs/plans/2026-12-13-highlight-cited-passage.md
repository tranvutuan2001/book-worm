# Highlight the cited passage

## Request

Make answers explainable: when the user clicks a citation, the PDF viewer shows them the exact passage the
answer came from.

### Already built (commit 7f7b154), do not rebuild

- Chat on the left, PDF viewer on the right.
- `/ask` returns `citations: [{page, text}]`, and they appear as clickable chips under the answer.
- Switching documents clears the chat.

### What is missing

1. `frontend/components/PDFViewer.tsx` shows the PDF in the browser's built-in viewer through an `<object>`
   tag, and citation clicks reach it through `window.location.hash`. That viewer can jump to a page but
   cannot highlight text.
2. The cited passage is never highlighted. `docs/PRODUCT.md` lists this as a limitation.
3. `app/page.tsx` keeps a single `citations` list, replaces it on every answer and passes it to every message.
   Older answers show the newest answer's citations.

### Behaviour wanted

#### Viewer: simple, read-only

- All pages are stacked vertically and the user moves through them by scrolling with the mouse wheel or
  trackpad. There are no page buttons, zoom, search, thumbnails, download or print.
- The header shows the document name and "Page X of Y", which updates as the user scrolls.
- Pages fit the width of the pane and stay sharp. Pages are rendered as they come into view, so a long
  document opens quickly.
- The viewer has a loading state, a failure state ("Couldn't load this PDF") and a no-document state.

#### Citations

- Each answer keeps its own citations. A chip on an older answer still works.
- Clicking a citation scrolls the viewer to the cited page and highlights the paragraph or paragraphs that
  contain the cited text. The highlight is a translucent theme colour. It stays until another citation is
  clicked or the document changes. Clicking the same citation again scrolls back to it.
- `Citation.text` is the whole retrieved chunk and can cover several paragraphs. Highlight everything it
  covers. Narrowing the highlight to the one sentence that supports the answer is out of scope.
- If the cited text cannot be found on the page (for example a scanned page, or text extracted differently),
  still jump to the page, with no highlight and no error.
- Chips are real buttons that work from the keyboard.

#### One document per chat

- Switching documents, or deselecting the current one, clears the messages, citations and highlight. The
  viewer opens the new document at page 1.

### Constraints

- Product rule 1: the PDF renderer and its worker are bundled and served locally. Nothing loads from a CDN.
- A new frontend dependency (for example pdf.js) needs the architect's approval. Commit the lockfile with it.
- The architect decides how the cited paragraph is found:
  (a) the frontend matches the citation text against the page's text layer, or
  (b) the backend stores paragraph positions at analysis time and returns them with each citation.
  If the choice changes the `/ask` response or stored data, use the api-contract skill. Documents that were
  analysed before this change must still jump to the right page.
- Answer text and document text are untrusted. Do not use `dangerouslySetInnerHTML`.

### Acceptance criteria

1. With a multi-page sample PDF, ask a question whose answer is on page 3 or later. Clicking its citation
   shows that page with the passage containing the cited text highlighted.
2. Scrolling with the mouse wheel moves through the whole document, and "Page X of Y" follows.
3. Ask a second question, then click a citation on the first answer. The first answer's passage is
   highlighted.
4. A citation whose text cannot be found still jumps to its page, with no error.
5. Switching documents leaves an empty chat, no highlight, and the new PDF at page 1.
6. `docs/PRODUCT.md` no longer lists "does not highlight" as a limitation.

## Goal

Today the viewer can jump to a cited page but never shows which passage the answer came from, and every
answer shows the newest answer's citations. After this change, clicking a citation scrolls the viewer to the
cited page and highlights the passage containing the cited text, and each answer keeps its own citations, so
a user can always see exactly which part of the document informed each answer.

## Acceptance criteria

- [ ] AC1: With a multi-page sample PDF, ask a question whose answer is on page 3 or later. Clicking its
  citation shows that page with the passage containing the cited text highlighted.
- [ ] AC2: Scrolling with the mouse wheel moves through the whole document, and "Page X of Y" follows.
- [ ] AC3: Ask a second question, then click a citation on the first answer. The first answer's passage is
  highlighted.
- [ ] AC4: A citation whose text cannot be found still jumps to its page, with no error.
- [ ] AC5: Switching documents leaves an empty chat, no highlight, and the new PDF at page 1.
- [ ] AC6: `docs/PRODUCT.md` no longer lists "does not highlight" as a limitation.
- [ ] AC7: If the PDF fails to load, the viewer shows "Couldn't load this PDF" instead of a blank pane.

## Out of scope

- Narrowing the highlight to the one sentence that supports the answer: the highlight covers everything the
  cited chunk covers.
- Viewer controls: page buttons, zoom, search, thumbnails, download or print. The viewer is scroll-only.

## Contract

No change to the `/ask` response. It already returns `citations: [{page, text}]`, where `text` is the
whole retrieved chunk (truncated to 500 characters) and `page` is the 1-indexed page number.

The frontend matches that text against the page's text layer at render time, using pdf.js's
`page.getTextContent()`, and highlights the matching glyphs. No new endpoint, field or stored data.

## Stories

- [ ] S1 frontend: Replace the `<object>` viewer with a pdf.js viewer that stacks all pages vertically,
  scrolls with the wheel, shows the document name and "Page X of Y" in a header that updates as the user
  scrolls, and has loading, failure ("Couldn't load this PDF") and no-document states.
  - Covers: AC2, AC7, and the viewer part of AC5 (the new PDF opens at page 1).
  - After: none
  - Done when: with a multi-page PDF, scrolling with the mouse wheel moves through the whole document and
    "Page X of Y" follows; a PDF that fails to load shows "Couldn't load this PDF"; no document shows the
    no-document state.

- [ ] S2 frontend: Give each answer its own citations, and highlight the cited passage. Clicking a citation
  scrolls the viewer to the cited page and highlights the paragraph or paragraphs containing the cited text
  in a translucent theme colour; the highlight stays until another citation is clicked or the document
  changes; clicking the same citation again scrolls back to it.
  - Covers: AC1, AC3, AC4, and the citation part of AC5 (switching documents clears the highlight).
  - After: S1 (the viewer must exist before a citation can be highlighted).
  - Done when: asking a second question and then clicking a citation on the first answer highlights the
    first answer's passage; a citation whose text cannot be found still jumps to its page with no error.

## Decisions

- **Renderer: pdf.js (`pdfjs-dist`), bundled locally.** The browser's built-in viewer (the current `<object>`
  tag) can jump to a page but cannot highlight text, so a renderer that exposes the page's text layer is
  needed. pdf.js renders pages and exposes `page.getTextContent()`, and its worker and library are bundled
  and served from the app, so nothing loads from a CDN. The dependency is approved and the lockfile is
  committed with it.

- **Option (a): the frontend matches the citation text against the page's text layer, rather than the
  backend storing paragraph positions.** Matching at render time needs no backend change, no new field and no
  new stored data, and it works for every document — including documents analysed before this change — because
  it never depends on position data that only exists after the change. The alternative (the backend storing
  paragraph positions and returning them with each citation) would change the `/ask` response and the stored
  data, and documents analysed before the change would have no positions to return, so they would jump to the
  page without a highlight.

- **Per-answer citations, not one shared list.** The current code keeps a single `citations` list, replaces it
  on every answer and passes it to every message, so an older answer shows the newest answer's citations. Each
  answer keeps its own citations, so a chip on an older answer still works.

- **The highlight covers the whole cited chunk, not one sentence.** `Citation.text` is the whole retrieved
  chunk and can cover several paragraphs; the highlight covers everything it covers. Narrowing the highlight to
  the one sentence that supports the answer is out of scope.

- **If the cited text cannot be found on the page, jump to the page with no highlight and no error.** A
  scanned page, or text extracted differently, still gets the page jump, and the chip still works.