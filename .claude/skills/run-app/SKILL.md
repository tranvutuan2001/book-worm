---
name: run-app
description: Start, drive and stop a disposable copy of Book Worm (real backend and frontend, temporary storage, sample PDFs, controllable stand-in model) to try it through the browser or the API. Use whenever the app has to be run, tried, tested by hand, screenshotted or checked in a browser, instead of starting the servers yourself.
---

# Run a disposable copy of the app

A backend started normally saves uploads into the user's own library, which has no delete button. This
starts a separate copy on spare ports whose files disappear when it stops.

```bash
APP=.claude/skills/run-app/scripts/app_stack.py
python3 $APP up                        # prints stack, backend, frontend, documents, library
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
| Is | A stand-in that quotes the best-matching sentence | oMLX running on localhost:7001 |
| Shows | Whether the app works, and what it does when the model is slow or down | Whether the answers are any good, and how long they take |
| Cannot show | Answer quality, wording or language | Failure on demand |

Control the stand-in while the app runs:

```bash
python3 $APP model <stack> slow 8      # each generated text takes 8 seconds; a question needs several.
                                       # Embeddings stay fast, so short documents still become ready quickly.
python3 $APP model <stack> down        # every request fails
python3 $APP model <stack> normal
```

If the real model is needed and oMLX is not running, start oMLX on port 7001. Loading takes time and many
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

Drive the browser through the playwright MCP server. It runs a Chromium instance and exposes tools for
navigation, interaction, screenshots, console output and network requests.

**Before you start, set up request interception.** The frontend hardcodes `http://localhost:8000` as its
backend address. The MCP server has no dedicated URL-rewrite tool, so use `browser_run_code_unsafe` to
redirect requests to your disposable backend and block requests to other machines. Pass this function to the
tool, replacing `<frontend>` and `<backend>` with the stack's URLs:

```js
async (page) => {
  await page.route('**/*', (route) => {
    const url = route.request().url();
    const { origin, protocol } = new URL(url);
    if (!protocol.startsWith('http') || origin === '<frontend>') return route.continue();
    if (origin === 'http://localhost:8000') return route.continue({ url: url.replace('http://localhost:8000', '<backend>') });
    return route.abort();
  });
}
```

This keeps the page talking to your copy's backend and not to the user's real one.

**Then operate the app:**

- `browser_navigate` to open the stack's frontend URL.
- `browser_snapshot` to see the accessibility tree. Find elements the way a person would: look for roles,
  labels and text. If you cannot find an element, a screen reader user cannot find it either.
- `browser_click`, `browser_type`, `browser_file_upload`, etc. to interact.
- `browser_wait_for` to wait for something to appear, not for a fixed time.
- `browser_take_screenshot` to capture the page. Open the screenshots with the Read tool. A script that
  passes does not mean the page looks right.
- `browser_console_messages` and `browser_network_requests` to see what happened behind the scenes. The app
  should make no requests to other machines.

**What the MCP server cannot do:**

- Operate the native print dialog. The helper's `savePrint` captured what the page sent to the print dialog
  as a PDF. The MCP server has no equivalent.
- Wait for a download to complete. Use `browser_network_requests` to see the download request, but you cannot
  wait for it.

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
