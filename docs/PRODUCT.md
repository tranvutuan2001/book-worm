# Book Worm: product

What Book Worm does for its users today. Owned by the `product-manager` agent. How it is built is in
[ARCHITECTURE.md](ARCHITECTURE.md).

Book Worm is for people who want to ask questions about their own PDF documents without sending them to
someone else's service. It is a web app with two pages, **Document Chat** and **PDF Editor**, and an API for
developers.

**Today you can upload a PDF, ask questions about it and get answers with citations.** Some serious problems
remain: an answer can land in the chat of another document, and a model that hangs blocks the chat. Read the
[Known issues](#known-issues) before you rely on it.

## What users are promised

| Promise | Today |
|---|---|
| Everything runs on your own machine, and your documents stay there | Book Worm sent nothing to other machines in the reviews. Depending on how it is started, other devices on your network may be able to reach it (see [Blockers](#blockers)) |
| Answers come only from your document, say which part they used, and say so when the document has no answer | Partly kept. In a small check with the real model, the answers were right or said that the document does not hold the answer. The citations do not show which passages were used, and some answers repeat wording from a generated summary |

## Features

This record is based on two reviews of the whole product on 2026-12-11 and a review of the chat and the API on
2026-12-15. They used a stand-in for the language model, which says nothing about the quality of answers. With
the real model, only two questions were tried on 2026-12-15, three times each.

| Feature | Where | Status |
|---|---|---|
| [Upload and list documents](#upload-and-list-documents) | Document Chat, API | Partly working |
| [Ask questions about a document](#ask-questions-about-a-document) | Document Chat, API | Partly working |
| [Highlight the cited passage](#highlight-the-cited-passage) | Document Chat | Partly working |
| [Summarise a document](#summarise-a-document) | API only | Not verified |
| [Write a document and export it as PDF](#write-a-document-and-export-it-as-pdf) | PDF Editor | Partly working |
| [API for developers](#api-for-developers) | API | Partly working |
| [Start and stop the app](#start-and-stop-the-app) | Claude Code | Partly working |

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

**Partly working.** You can pick a document, ask questions about it in a chat and get an answer with citations.
A draft is checked before you get the answer.

While you wait, a box in the chat shows the text the model is writing:
- It reads "Thinking…" while the model reasons and writes its draft.
- Then it reads "Thought for Ns", and "Verifying answer…" shows until the answer or an error appears. Until
  then you can read the draft in the box. The draft is never shown as the answer.
- Afterwards the box holds only the model's reasoning.

If something goes wrong, the chat says so and you can ask the next question:
- When the connection is lost: "The answer did not arrive completely. Please ask again."
- When the question could not be sent: "Your question could not be sent. Please try again."
- The text written so far stays in the box next to the error. It is not sent back to the model.

You can set how much the model thinks: Off, Low, High or X-High. High is the default.

Under an answer, "Citations from document" lists passages with their page. In a window at least 1024 pixels
wide, the PDF is shown next to the chat and a click on a citation takes you to the passage.

Limits:
- A chat is about one document. Switching to another document clears it.
- The conversation is not kept when you reload the page or visit the editor.
- You cannot stop an answer, or ask another question before it has arrived.
- Citations are the passages that were looked up for the question, not the ones the answer used.

### Highlight the cited passage

**Partly working.** Clicking a citation scrolls the PDF viewer to the cited page and highlights the cited
passage in a translucent colour. The highlight stays until you click another citation or change the document.
Each answer keeps its own citations. The viewer is read-only: pages stack vertically and you move through them
by scrolling, and the header shows the document name and "Page X of Y".

Limits:
- The PDF is not shown in windows narrower than 1024 pixels, so citations do nothing there.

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
request a summary. Uploading, listing, status and asking were seen working. An answer can be requested in one
piece or as a stream that also announces when the check starts. Malformed requests get a clear 4xx, and other
requests are still answered while the model is slow.

Limits:
- Summaries are not verified (see above).
- The published API description is incomplete, so a client has to find out some of the behaviour by trying.

### Start and stop the app

**Partly working.** If you use Claude Code, you can ask it to start Book Worm with your own documents and to stop
it again (the `start-app` skill). Stopping it ends only what the skill started. If port 8000 or 3000 is in use,
it says so and starts nothing.

In a Docker sandbox, it was seen to start on ports 8000 and 3000, and both could be opened from the user's
machine. Started directly on the machine, it has not been checked on those ports yet.

Limits:
- Only in the sandbox is the app limited to this machine. Started directly on your machine, it can be reached
  from other devices on your network, without a login.

## Known issues

"Confirmed" means the problem was reproduced a second time. The others were reported by a reviewer and not
reproduced since. In each group, the worst come first.

### Blockers

Users cannot reach their goal, lose work, or their documents are at risk. All confirmed, except where noted.

- **Chat:** If you switch documents while an answer is being made, the answer and its citations appear in the
  chat of the other document, without the question. They are then sent along with your next question there. If
  the answer fails, the text written so far appears there too.
- **Whole app:** Your documents are not protected from others.
  - Started with `python main.py`, docker-compose, or `start-app` directly on your machine, the API can be
    reached without a login from other devices on your network. (Seen in the setup, not tried)
  - The API tells browsers to accept requests from any website. (Seen in its replies, not tried from a website)
  - Names containing `../` are not refused. A PDF uploaded under such a name is stored outside the document
    library and can be asked about.
- **Chat, API:** When the model or the connection hangs, there is no message, no time limit and no way to stop.
  You cannot ask anything, also not about other documents, and reloading the page loses the conversation.
- **Upload:** When two files with the same name are uploaded within the same second, both are reported as
  successful, but one is lost.
- **Editor:** Unsaved work disappears without a warning when you leave the page, reload it or open another
  file. (Confirmed for leaving the page)
- **Editor:** Text written after a horizontal rule that follows a list is missing from the saved file, without
  a warning.

### Major

Users get there only with a detour, or are misled.

- **Chat, API:** If the model fails late in the check, the answer appears without citations and without a
  warning. (Confirmed)
- **Chat, API:** Some answers repeat wording from the generated summary as if it were in the document. (Confirmed
  with the real model)
- **Chat, API:** Citations are the passages that were looked up, not the ones the answer used. They also appear
  under answers that say the document does not hold the answer. (Confirmed)
- **Chat:** Nothing shows between sending a question and the first text, which took about 16 seconds with a slow
  model. (Confirmed)
- **Chat, API:** Errors do not name the cause. An unknown document, an unreadable PDF and an unavailable model
  sound alike, and "try again" never helps for an unreadable PDF. (Confirmed)
- **Upload:** A document whose analysis fails stays "Processing" forever. This happens with an unreadable PDF,
  or when the model is unavailable during the upload. (Confirmed)
- **Chat:** Clicking a citation does nothing in windows narrower than 1024 pixels, because the PDF is not shown
  there. (Confirmed)
- **Upload:** A newly uploaded document does not appear in the list until you reload the page. (Confirmed)
- **Chat:** The conversation is lost when you reload the page, visit the editor, or switch to another document
  and back. (Confirmed for reloading and switching)
- **Upload:** A scan without text is shown as "Ready to chat". (Confirmed)
- **API:** Error messages and the list of documents contain internal file paths. Some errors also contain
  details of the model. (Confirmed)
- **API:** Several errors have the wrong status. Summaries report 500 when the model is down, and a document
  that is not ready gives 502. (Confirmed)
- **API:** The published description covers only success and validation errors, and does not describe the
  structure of a summary. (Confirmed)
- **Editor:** Centred text is no longer centred after saving and opening.
- **Editor:** It cannot be used on a phone-sized screen.

### Minor

- **Chat:** The badge says "Online" while the model is down. (Confirmed)
- **Chat, API:** Some answers start with "Verified answer:". (Confirmed with the real model)
- **Chat:** "Thought for Ns" counts from the first text, so it can say 1s after a long wait. (Confirmed)
- **Chat:** A long draft does not scroll along with new text. (Confirmed)
- **Chat:** After an answer, the cursor does not return to the input. (Confirmed)
- **Chat:** New answers are not announced to screen readers. (Confirmed)
- **Chat:** On a phone, the header is cut off. (Confirmed)
- **Chat:** On a phone, the document panel stays open after you pick a document.
- **Chat:** On a phone, the menu button has no name for screen readers.
- **Chat:** There is no button to ask a failed question again.
- **Chat:** Very long words run out of the chat bubble.
- **API:** Empty questions are accepted. (Confirmed)
- **Upload:** Documents get a date stamp in their name and the name is cut short, so two uploads of the same
  file look alike.
- **Whole app:** "Book" and "document" are used for the same thing.
- **Editor:** The labels "JSON Schema" and "Upload Minified" mean nothing to a writer.

## Not known yet

- How often answers are right. Only two questions were tried with the real model.
- Whether follow-up questions keep their context.
- Whether instructions hidden in a document can influence an answer.
- What the thinking levels change in practice.
- Whether a summary succeeds.
- How long answers and summaries take with a real model. The check alone took 3 to 7 seconds.

## Change log

What changed for users, newest first.

### 2026-12-15

- **Document Chat:** You can now follow an answer while it is being written. A box shows the model's text as it
  comes, instead of moving dots.
- **Document Chat:** You can now set how much the model thinks: Off, Low, High or X-High.
- **Document Chat:** The chat now says "Verifying answer…" while an answer is being checked, and how long the
  model thought.
- **Document Chat:** Finished answers no longer go missing on the way to the chat, also long ones with many
  citations. If the connection is lost or a question cannot be sent, the chat tells you.
- **Document Chat:** When an answer fails halfway, the text written so far now stays next to the error, and you
  can ask the next question.
- **Starting the app:** You can now ask Claude Code to start Book Worm for your own use and to stop it again.
  Started directly on your machine, this has not been checked on ports 8000 and 3000 yet.
- **Correction:** This record still said that no question is answered. Questions are answered.

### 2026-12-13

- **Document Chat:** Highlight the cited passage. The PDF viewer now highlights the passage containing the
  cited text in a translucent colour when you click a citation. Each answer keeps its own citations, so a
  chip on an older answer still works. The viewer is read-only and shows "Page X of Y" in the header.

### 2026-12-11

- This record was started. Earlier changes are not listed.
