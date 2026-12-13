# Book Worm: product

What Book Worm does for its users today. Owned by the `product-manager` agent. How it is built is in
[ARCHITECTURE.md](ARCHITECTURE.md).

Book Worm is for people who want to ask questions about their own PDF documents without sending them to
someone else's service. It is a web app with two pages, **Document Chat** and **PDF Editor**, and an API for
developers.

**Today the main purpose is not met: no question is answered.** Uploading documents and writing in the editor
work, with the problems listed under [Known issues](#known-issues).

## What users are promised

| Promise | Today |
|---|---|
| Everything runs on your own machine, and your documents stay there | No requests to other machines were seen in the reviews |
| Answers come only from your document, say which part they used, and say so when the document has no answer | Cannot be judged until questions are answered |

## Features

This record is based on two reviews on 2026-12-11, one in the browser and one through the API. Both used a
stand-in for the language model, so they say nothing about the quality of answers.

| Feature | Where | Status |
|---|---|---|
| [Upload and list documents](#upload-and-list-documents) | Document Chat, API | Partly working |
| [Ask questions about a document](#ask-questions-about-a-document) | Document Chat, API | Not working |
| [Highlight the cited passage](#highlight-the-cited-passage) | Document Chat | Available |
| [Summarise a document](#summarise-a-document) | API only | Not verified |
| [Write a document and export it as PDF](#write-a-document-and-export-it-as-pdf) | PDF Editor | Partly working |
| [API for developers](#api-for-developers) | API | Partly working |

- **Available:** somebody has seen it work.
- **Partly working:** the main use was seen working, but a Blocker or Major issue affects it.
- **Not working:** users cannot reach the goal.
- **Not verified:** it is offered, but nobody has seen it succeed.
- **Planned:** decided, but not there yet. Nothing has this status today.

### Upload and list documents

**Partly working.** You can upload a PDF and see your documents with their status. The status
changes to "Ready to chat" when the analysis is finished. A file that is not a PDF is refused with a clear
message.

Limits:
- Only PDFs are accepted.
- You have to reload the page to see a document you just uploaded.
- Scans without text are accepted, but there is nothing in them to ask about.

### Ask questions about a document

**Partly working.** You can pick a document, ask questions about it in a chat, and each answer includes
citations that jump to the corresponding passage in the PDF viewer. Answers are checked a second time before
being shown.

The chat interface shows a two-pane layout: conversation on the left, PDF on the right. When you ask
a question, the response appears with a "Citations from document" section listing the passages that informed
the answer. Each citation is clickable and jumps the PDF viewer to that page.

These parts were seen working: while you wait, moving dots show that something is happening, you cannot send
twice by accident, and the rest of the page stays usable. Pasted markup is shown as plain text.

Limits:
- The conversation is not kept when you reload the page or visit the editor.

### Highlight the cited passage

**Available.** The PDF viewer shows you the exact passage an answer came from. Each answer keeps its own
citations. Clicking a citation scrolls the viewer to the cited page and highlights the passage containing the
cited text in a translucent colour. The highlight stays until you click another citation or change the
document. The viewer is read-only: pages stack vertically and you move through them by scrolling, and the
header shows the document name and "Page X of Y".

### Summarise a document

**Not verified.** A developer can request a summary of a document as structured content for a PDF. No summary
has been seen to succeed yet.

Limits:
- Offered only through the API, not in the web app.

### Write a document and export it as PDF

**Partly working.** You can write and format a document with a live preview, save it as a definition file to
continue later, and export it as a PDF through the browser's print window. The export of a 45-paragraph
document gave four clean pages.

- Formatting on offer: headings, fonts, sizes, bold, italic, underline, strikethrough, quotes, lists,
  alignment, horizontal rules, undo and redo.
- Seen to survive saving and opening: headings, fonts, sizes, bold, italic, underline, strikethrough, quotes.

Limits:
- Saving can lose text and centring, and unsaved work is not protected. Read the known issues before you
  rely on it.
- The editor is not connected to your uploaded documents.
- It cannot be used on a phone-sized screen.

### API for developers

**Partly working.** Developers can upload a document, list documents with their status, ask a question and
request a summary. Uploading, listing and status were seen working. Malformed requests get a clear 4xx, and
other requests are still answered while the model is slow.

Limits:
- Asking does not work, and summaries are not verified (see above).
- The published API description is incomplete, so a client has to find out some of the behaviour by trying.

## Known issues

"Confirmed" means the problem was reproduced a second time. The others were reported by a reviewer and not
reproduced since.

### Blockers

Users cannot reach their goal, or lose work. All confirmed, the last one only in part.

- **Chat, API:** No question is ever answered. Every question ends in an error, although the model replies.
- **API:** An uploaded file whose name contains `../` is stored outside the document library, and can then be
  used as the document for a question.
- **Upload:** When two files with the same name are uploaded within the same second, both are reported as
  successful, but one is lost.
- **Editor:** Text written after a horizontal rule that follows a list is missing from the saved file, without
  a warning.
- **Editor:** Unsaved work disappears without a warning when you leave the page, reload it or open another
  file. (Confirmed for leaving the page.)

### Major

Users get there only with a detour, or are misled.

- **Upload:** A newly uploaded document does not appear in the list until you reload the page. (Confirmed)
- **Upload:** A document whose analysis fails stays "Processing" forever. This happens with a broken PDF, or
  when the model is unavailable during the upload. (Confirmed for the broken PDF)
- **Upload:** A scan without text is shown as "Ready to chat".
- **Chat:** When the model is unavailable, the chat says "Bad Gateway", the badge still says "Online", and
  there is no way to retry.
- **Chat:** If you switch documents while waiting, the old question and its reply appear under the name of the
  new document.
- **Chat:** The conversation is lost when you reload the page or visit the editor.
- **Chat, API:** There is no time limit when the model hangs. One client waited more than eight minutes.
- **API:** Several errors have the wrong status. Summaries report 500 when the model is down, and a document
  that is not ready gives 502.
- **API:** Some error messages contain internal file paths and program errors.
- **API:** Empty questions are accepted.
- **API:** The published description covers only success and validation errors, and does not describe the
  structure of a summary.
- **Editor:** Centred text is no longer centred after saving and opening.
- **Editor:** It cannot be used on a phone-sized screen.

### Minor

- **Upload:** Documents get a date stamp in their name and the name is cut short, so two uploads of the same
  file look alike.
- **Chat:** On a phone, the document panel stays open after you pick a document.
- **Chat:** On a phone, the menu button has no name for screen readers.
- **Chat:** Very long words run out of the chat bubble.
- **Whole app:** "Book" and "document" are used for the same thing.
- **Editor:** The labels "JSON Schema" and "Upload Minified" mean nothing to a writer.

## Not known yet

- Whether answers are right, name their source, and decline when the document has no answer.
- Whether follow-up questions keep their context.
- Whether instructions hidden in a document can influence an answer.
- Whether a summary succeeds.
- How long answers and summaries take with a real model.

The first three cannot be checked while no question is answered.

## Change log

What changed for users, newest first.

### 2026-12-13

- **Document Chat:** Highlight the cited passage. The PDF viewer now highlights the passage containing the
  cited text in a translucent colour when you click a citation. Each answer keeps its own citations, so a
  chip on an older answer still works. The viewer is read-only and shows "Page X of Y" in the header.

### 2026-12-11

- This record was started. Earlier changes are not listed.
