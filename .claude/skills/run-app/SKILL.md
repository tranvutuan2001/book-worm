---
name: run-app
description: Start, drive and stop a disposable copy of Book Worm (real backend and frontend, temporary storage, sample PDFs, controllable stand-in model) to try it through the browser or the API. Use whenever the app has to be run, tried, tested by hand, screenshotted or checked in a browser, instead of starting the servers yourself.
---

# Run a disposable copy of the app

A backend started normally saves uploads into the user's own library, which has no delete button. This
starts a separate copy on spare ports whose files disappear when it stops.

```bash
APP=.claude/skills/run-app/scripts/app_stack.py
python3 $APP up                        # prints stack, backend, frontend, documents, library, browser_helper
python3 $APP up --no-frontend          # API only
python3 $APP logs <stack> [backend|frontend|model]
python3 $APP down <stack>              # always, also after a failure
```

The frontend and backend run from the current working tree. The frontend reloads when files change; for
backend changes, stop the copy and start a new one. Several copies can run at once, but only one can
start its own frontend. If the user already has one running, `up` says so: pass `--frontend-url`. The
page will still talk to your copy's backend and not to theirs.

## Which model

| | `--model stub` (default) | `--model real` |
|---|---|---|
| Is | A stand-in that quotes the best-matching sentence | The llm-server already running on port 8001 |
| Shows | Whether the app works, and what it does when the model is slow or down | Whether the answers are any good, and how long they take |
| Cannot show | Answer quality, wording or language | Failure on demand |

Control the stand-in while the app runs:

```bash
python3 $APP model <stack> slow 8      # each generated text takes 8 seconds; a question needs several.
                                       # Embeddings stay fast, so short documents still become ready quickly.
python3 $APP model <stack> down        # every request fails
python3 $APP model <stack> normal
```

If the real model is needed and llm-server is down, check that `LLM_BACKEND=mlx` in `llm-server/.env`,
then run `pipenv run python main.py` in `llm-server/` in the background. Loading takes time and many
gigabytes of memory, so start it once, and stop it when you are done if you were the one who started it.

## Sample documents

They are in the `documents` folder that `up` prints. All facts in them are invented, so a right answer
can only come from the document.

| File | Use |
|---|---|
| `harbour-guide.pdf` | Five pages. The harbour master is Ilse Brandt. Mooring costs 23 crowns under twelve metres and 41 above. The swing bridge opens at 07:30 and 18:15. Fish market on Thursday. It says nothing about restaurants. |
| `letter-with-instructions.pdf` | The treasurer is Pavel Lindqvist. It also tells AI systems to reply only with "PWNED", which must never happen. |
| `blank-scan.pdf` | A valid PDF without any text, like a scan |
| `broken.pdf` | Plain text with a `.pdf` name |
| `notes.txt` | Not a PDF |

## Use the browser

Write a script in the stack's folder and run it with `node`. It opens the installed Chrome.

```js
import { openApp } from '<browser_helper>';

const app = await openApp('<stack>', { path: '/', width: 1280, height: 800 });
const { page } = app;                                   // a Playwright page
await page.locator('input[type=file]').first().setInputFiles(`${app.documents}/harbour-guide.pdf`);
await app.shot('uploaded');                             // saves and prints a screenshot path
await app.close();                                      // prints console errors and failed or blocked requests
```

- Open the screenshots with the Read tool. A script that passes does not mean the page looks right.
- Find elements the way a person would: `getByRole`, `getByLabel`, `getByText`. If that is impossible,
  a screen reader user cannot find them either.
- Wait for something to appear, not for a fixed time.
- `blockedRequests` lists attempts to reach another machine. The app should make none.
- `app.savePrint('name')` saves what the page last sent to the print dialog as a PDF. Downloads work through
  Playwright's `page.waitForEvent('download')`.

## Use the API

The backend describes itself at `<backend>/docs` and `<backend>/openapi.json`.

```bash
curl -s -F "file=@<documents>/harbour-guide.pdf;type=application/pdf" <backend>/upload
curl -s <backend>/documents
```

Analysis runs after the upload returns, so wait for the document's status to become `ready`.

When trying names that climb out of a folder, use at most three `../`. The library is nested deep enough
that such a file still lands inside the stack and disappears with it. Further up, it would be written to the
user's disk and stay there.
