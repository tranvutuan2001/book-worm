---
name: implement-feature
description: End-to-end workflow for building or changing behaviour in Book Worm, from request to reviewed local commit, with the product manager, architect, engineers and end-user reviewers each doing their part. Use for any feature, enhancement or non-trivial bug fix in frontend, backend or llm-server, and for continuing a plan in docs/plans. Not for questions, code reading, or one-line edits.
argument-hint: "[what to build, or a path in docs/plans]"
---

# Implement a feature

Request: $ARGUMENTS

You own the outcome and run the process: the agents decide and build, and you pass the right things between
them. Keep going without check-ins, except for the cases under "When to stop and ask".

## Which steps apply

| Change | Steps |
|---|---|
| New or different behaviour across services | All |
| New or different behaviour inside one service | All, but skip Design if no contract, stored data, dependency or deployment changes |
| Bug fix users can notice | Start, Build, Verify, Review, Record, Commit |
| Nothing users can notice (refactoring, tooling) | Start, Build, Verify, Commit. Add Design and the conformance check if the structure changes |

## 1. Start

Read `docs/PRODUCT.md`, `docs/ARCHITECTURE.md` and the code the change touches. If the request is a path in
`docs/plans/`, continue from the first unticked step.

Run `git status`. Uncommitted work that was there before you belongs to the user: leave it in place, never
stash or revert it, and keep it out of your commits. If you are on `main`, create a branch named
`feat/<slug>` or `fix/<slug>`.

Run `.claude/skills/verify-change/scripts/verify.sh <services>` before changing anything, so you can tell a
failure you caused from one that was already there.

## 2. Define: `product-manager`

Create `docs/plans/<yyyy-mm-dd>-<slug>.md` from the template below and give the agent its path and the
request in the user's own words. It fills in Goal, Acceptance criteria and Out of scope.

```markdown
# <Feature>

## Goal
## Acceptance criteria
- [ ] <Something a user could check>
## Out of scope
## Contract
## Steps
- [ ] <service>: <outcome>
## Decisions
```

The plan is what everyone works from. Agents see only what you hand them, and a later session may have to
resume from this file, so it has to stand on its own.

## 3. Design: `architect`

Give it the plan path. It fills in Contract, Steps and Decisions and updates `docs/ARCHITECTURE.md`. If it
says a criterion is expensive and offers a cheaper variant, let the `product-manager` choose. If Design is
skipped, write the Steps yourself.

## 4. Build

| Change | Who builds it |
|---|---|
| `backend/` or `llm-server/` | `python-engineer` agent |
| `frontend/` | `frontend-engineer` agent |
| Small change in one service | You, with the same skills |
| `deployment/`, `.github/`, Dockerfiles | You |

Run agents at the same time only when they work in different services, since they share one working tree.
Give each one the plan path and its steps. Agents do not commit.

Anything that can change what an answer says (prompts, chunking, embeddings, retrieval, agent tools, model
settings) also needs the `document-qa` skill, with measurements from before and after.

## 5. Verify

Run the `verify-change` skill yourself. An agent's report that checks passed does not replace it.

If Design ran, or the change added a module, dependency, stored format or network call, ask the `architect`
for a conformance check against the base ref. Fix what it marks "must fix".

## 6. Review: `experience-reviewer`

Run the `review-change` skill. Reviewers use the app as customers and know nothing about the code, so do not
tell them how it was built. Tick a criterion in the plan only when a reviewer, or you, saw it work.

## 7. Record: `product-manager`

Give it the plan path and the reviewers' reports. It updates the feature, the change log and the known
issues in `docs/PRODUCT.md`.

## 8. Commit and report

Stage files by name and commit on the branch, with the documents and the plan in the same commit as the
change. Split commits only where each one works on its own. Do not push, open a pull request or merge unless
the user asked.

If a file you changed already held the user's uncommitted edits, commit only your own hunks. Where they
cannot be separated, which is always the case for lockfiles, leave the file and its manifest uncommitted and
say so in the report.

Report what users can now do, the decisions made on the user's behalf, and anything not verified, with the
reason. "Answer quality not judged: no real model running" is a useful sentence; leaving it out is not.

## When to stop and ask

Ask only when the answer changes what you build and cannot be undone cheaply:

- the request contradicts a product rule in the root `CLAUDE.md` or a recorded decision
- it would delete or migrate stored documents or analysis data
- it would send document content off this machine, or add a hosted or paid service
- two readings of the request lead to clearly different products
- blocking problems remain after three rounds of review

For everything else, take the simplest option that fits the rules and record it under Decisions.
