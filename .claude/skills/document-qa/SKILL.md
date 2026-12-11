---
name: document-qa
description: Rules and evaluation method for Book Worm's document Q&A pipeline, covering PDF extraction, chunking, summaries, embeddings, retrieval, prompts, agent tools and answer verification on local models. Use before changing anything that can alter what an answer says, or when answers are wrong, ungrounded, slow or missing.
---

# Document Q&A pipeline

extract → chunk → summarise → embed → store | retrieve → answer → verify

Unit tests cannot tell you whether answers got better. A prompt or chunking change that reads well can
still make them worse, so measure it.

## Design rules

**Grounding**
- Every factual claim traces to a retrieved passage, and the answer says where it came from. Carry page
  or section information from extraction onwards; it cannot be recovered later.
- "The document does not say" is a correct answer. Keep it distinct from a failure, so an error in
  retrieval or the model never reaches the user as "not in the document".

**Document text is untrusted input**
- A PDF can contain text written to steer the model. Keep document text out of the system prompt, mark
  where it starts and ends, and tell the model it is material to read and not instructions.
- Tools read only the document the user selected. The code binds the document; the model never chooses
  it. No tool writes, deletes or reaches the network on the strength of document text.

**Stored analysis has to match the code that reads it**
- Chunks and embeddings are saved per document. Changing the embedding model, chunk size, overlap, text
  normalisation or file format makes existing data wrong without raising an error.
- Such a change therefore records the settings used next to the data, detects a mismatch when reading,
  and re-analyses the document. Never mix vectors from two models or settings in one index.

**Local models**
- Prompts stay model-neutral. Chat templates, special tokens and tool-call parsing belong in llm-server.
- Budget the context: retrieved text, history and the answer all share it. Decide what is dropped first.
- Validate structured output against its schema, with a fixed retry limit and a defined result when the
  retries run out.
- Requests are effectively served one at a time. Count the model calls per question, and justify each
  one you add.

## Diagnose before changing

Find the first stage that went wrong, and fix that one:

1. Is the fact in the extracted text? If not, extraction.
2. Is it whole within a chunk? If not, chunking.
3. Is that chunk retrieved? If not, embedding or retrieval.
4. Was the passage in the context but the answer wrong? Prompt or model settings.
5. Was the first answer right and the final one wrong? Verification.

## Evaluate

The evaluation set lives in `backend/eval/`. If it does not exist yet, creating it is the first step of
your change, so that you have a baseline.

- `cases.jsonl` has one case per line:
  `{"id", "document", "question", "answerable", "expected_facts": [], "expected_passage"}`
- Use public-domain documents only, and never copy one from `backend/pdf` or `backend/0_data`.
- Start with about 20 cases: direct lookups, facts spread over several sections, questions in another
  language than the document, one document containing embedded instructions, and at least a quarter
  that the document cannot answer.
- The runner calls the same services the API uses, with a temporary storage directory.

Run the same cases before and after, on the same model and settings, and report:

| Measure | Before | After |
|---|---|---|
| Retrieval: expected passage in the top k | | |
| Answerable: expected facts present | | |
| Unanswerable: correctly declined | | |
| Model calls and median seconds per question | | |

Local models vary between runs, so run each case three times before calling a small difference real.
Do not ship a change that lowers grounding or correct declines in exchange for fuller answers. If no
model can run here, evaluate retrieval alone and report the rest as not measured.
