---
name: verify-change
description: Run and interpret Book Worm's automated checks (convention checker, pytest, TypeScript, ESLint, API tests). Use before calling any code change finished, before committing, and when asked whether the checks pass. To try the app as a user, see review-change and run-app.
---

# Verify a change

```bash
.claude/skills/verify-change/scripts/verify.sh              # services changed since main
.claude/skills/verify-change/scripts/verify.sh backend      # or name them: backend, llm-server, frontend, all
.claude/skills/verify-change/scripts/verify.sh --base HEAD  # uncommitted changes only
```

It prints a PASS or FAIL line for each check and exits non-zero if any failed.

## Convention checker

`scripts/check_conventions.py` enforces the `CLAUDE.md` rules a machine can decide. It reports only
lines the change added, so old violations in the same file are not yours to fix. Naming a service limits it
to that service.

| Rule | Fix |
|---|---|
| `no-any` | Exact type. `pydantic.JsonValue` for arbitrary JSON, `Protocol` or a type parameter for behaviour |
| `builtin-types` | `list`, `dict`, `X \| None` |
| `single-inheritance` | `enum.StrEnum` instead of `(str, Enum)`; otherwise composition |
| `one-public-class` | Move the class, or prefix a support class with `_` |
| `layer` | Depend on a domain `Protocol`, implement it in infrastructure, wire it in `container.py` |

A violation means the design needs a change. Do not get past it with an alias, a string import or an
edit to the checker. If a rule is wrong for a real case, tell the user.

## API tests

The script does not run `api_test/`, because those tests mock nothing and need a loaded model. Run them when
the change touches an endpoint or the path to the model:

1. Have llm-server running with the real model. The `run-app` skill explains how and when to start it.
2. For the backend, start a disposable copy and point the tests at it:

   ```bash
   python3 .claude/skills/run-app/scripts/app_stack.py up --model real --no-frontend
   cd backend && BACKEND_URL=<backend> pipenv run pytest api_test -q
   ```

   For llm-server, run `pipenv run pytest api_test -q` in `llm-server/`.
3. Stop the copy.

The stand-in model does not count here. If the real one cannot run, report these tests as not run, and never
replace them with mocked versions.

## Reading the result

- A failure that was there before your change: report it and do not fix it silently.
- A failing test after a behaviour change: decide whether the test or the code is wrong before
  touching either. Never skip, delete or loosen a test to get a pass.
- Passing checks show that nothing known broke. They do not show that the feature works for a user. The
  `review-change` skill does that.
