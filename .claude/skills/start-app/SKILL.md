---
name: start-app
description: Start Book Worm for the user's own use, with their real library, on ports 8000 and 3000, and stop it again. Use only when the user asks to start, open or stop the app for themselves. To try, test, review or screenshot the app, use run-app, which keeps test data out of the library.
---

# Start Book Worm for real use

This starts the backend and the frontend on the user's real documents. Never upload files or ask questions
here to test something, because the library has no delete button. Use the `run-app` skill for that.

```bash
APP=.claude/skills/start-app/scripts/book_worm.py
python3 $APP start      # returns when both answer, usually within a minute
python3 $APP stop
```

Then open http://localhost:3000. The backend is at http://localhost:8000. Both keep running until `stop`, also
after the session ends.

Both listen on 0.0.0.0, so the app also works from a Docker sandbox that publishes ports 8000 and 3000. Started
directly on the user's machine, other devices on the network can reach it too, and there is no login.

Do not stop the app while a document is still being read: reading is not resumed, and the document would stay
"processing".

Reading documents and answering questions needs oMLX on port 7001 of the user's machine. The script finds it from
a sandbox too, and does not start or stop it. Set `LLM_SERVER_URL` to use another address on that machine.

## Logs

Agents must not read the logs. They hold document names, summaries, questions and answers, which must not leave
this machine, and an agent's session does not run on it. If the logs are needed, tell the user where they are:

- `.claude/skills/start-app/scripts/.running/backend.log` and `frontend.log`, until the app is stopped
- `backend/logs/app.log`, which is kept

## When it does not start

| It says | Do |
|---|---|
| A port is already in use | Something else holds it, such as a Docker sandbox or a server the user started. Tell the user which port it is and let them decide. Never stop the other process yourself. |
| This skill already started Book Worm | Open it. If it does not answer, for example after the computer restarted, run `stop` and then `start`. |
| `frontend stopped while starting`, with a lock error | Another `next dev` is running from this folder, probably a `run-app` copy. Only one can run at a time, so wait until it is done. |
| `backend stopped while starting` | The message shows the reason: what this start printed before the backend took any request. |

If one part fails to start, the script stops the other one. Stop the app only with `stop`. It ends only what
`start` started, while `pkill` would also end other projects' servers and `run-app` copies.
