---
name: implement-feature
description: End-to-end workflow for building or changing behaviour in Book Worm, from request to reviewed local commits. Sizes the request and splits it into stories like an epic, has engineer agents build each story and a code reviewer check each one before it is committed, then integrates the stories and reviews the whole feature as its users would. Use for any feature, enhancement or non-trivial bug fix in the frontend or backend, and for continuing a plan in docs/plans. Not for questions, code reading, or one-line edits.
argument-hint: "[what to build, or a path in docs/plans]"
---

# Implement a feature

Request: $ARGUMENTS

## Your role

Treat the request as an epic and yourself as its lead. You hold the request, the plan and the reports, and
the agents hold the code. Your job is to make sure that what gets built is what the user asked for. You
understand the request, split it into stories small enough to build and review well, brief each agent, judge
each result against the plan, and check the assembled feature against the user's own words.

Spend your context on that. Engineers read and write the code and reviewers read the diffs. Open code
yourself only to settle something their reports leave unclear. A feature with several stories outlasts one
context, so keep the plan file current. The plan file, not your memory, is what lets you or a later session
carry on.

Keep going without check-ins, except for the cases under "When to stop and ask".

## Which steps apply

| Change | Steps |
|---|---|
| New or different behaviour across services | All |
| New or different behaviour inside one service | All, but skip Design if no contract, stored data, dependency or deployment changes |
| Bug fix users can notice | Start, Split, Build, Integrate, Review, Record, Report |
| Nothing users can notice (refactoring, tooling) | Start, Split, Build, Integrate, Report. Add Design if the structure changes |

## 1. Start

Read `docs/PRODUCT.md`, `docs/ARCHITECTURE.md` and enough of the code to know which services the request
touches. If the request is a path in `docs/plans/`, go to "Resuming".

Run `git status`. Uncommitted work that was there before you belongs to the user. Leave it in place, never
stash or revert it, keep it out of your commits, and note which files hold it, because reviewers will need
to ignore them. If you are on `main`, create a branch named `feat/<slug>` or `fix/<slug>`.

Run `.claude/skills/verify-change/scripts/verify.sh <services>` before changing anything, so you can tell a
failure you caused from one that was already there.

Then size the request:

| Size | Looks like | What to do |
|---|---|---|
| Small | One service, one outcome you can say in a sentence, a handful of files | One story |
| Medium | Several services, or one service with parts that can be built and checked separately | Two to about six stories |
| Large | Several outcomes a user would name separately, or more stories than you can keep in view | One plan per feature. Run this whole process for each in turn, starting with the one the others rely on |

Size measures how much has to be understood at once, not how much code gets typed. A story too big for one
agent to hold in mind comes back half right, and a review of a 2,000-line diff finds little.

## 2. Define: `product-manager`

Create `docs/plans/<yyyy-mm-dd>-<slug>.md` from the template below and copy the user's request into Request
word for word. Give the agent the plan path. It fills in Goal, Acceptance criteria and Out of scope.

```markdown
# <Feature>

## Request
<The user's words, unedited>
## Goal
## Acceptance criteria
- [ ] AC1: <Something a user could check>
## Out of scope
## Contract
## Stories
- [ ] S1 <service>: <one outcome>
  - Covers: AC1
  - After: none
  - Done when: <tests or checks that show it works before the later stories exist>
## Decisions
```

The plan is what everyone works from. Agents see only what you hand them, and a later session may have to
resume from this file, so it has to stand on its own. Request stays as the user wrote it. Every later check
of whether the feature is right goes back to it.

When Define is skipped, create the plan yourself. For a bug, each criterion says what the user does, what
happens now and what should happen. For a change users cannot notice, the Goal says what must stay the
same.

## 3. Design: `architect`

Give it the plan path. It fills in Contract, Stories and Decisions and updates `docs/ARCHITECTURE.md`. If it
says a criterion is expensive and offers a cheaper variant, let the `product-manager` choose. If Design is
skipped, write the Stories yourself.

## 4. Split: check the stories

Whoever wrote the stories, you own the split. Check it before anyone builds:

- **Every criterion is covered.** Each AC appears under at least one story's Covers, and each story covers
  a criterion or is groundwork that one needs. A criterion that no story covers is only noticed at the end,
  which is the most expensive time to find it.
- **Each story is one outcome in one service.** If its outcome needs an "and", or it spans services, split
  it. Engineers work in one service. That is also what lets stories run side by side.
- **Each story stands on its own.** Its Done when can be checked before the later stories exist, and the
  checks pass after it, so it can be committed alone.
- **Each story fits one agent.** As a rough guide, a story that changes more than about ten files or 400
  lines, tests included, should be two stories.
- **Order follows dependencies.** A story that uses what another produces comes after it. One exception:
  code that needs only the contract can be built against the plan's contract while the other side is built.

Patterns that split well here:

| Pattern | Example |
|---|---|
| Along the contract | S1 backend serves the endpoint; S2 frontend calls it |
| Through the layers of the backend | Domain and service with unit tests, then the adapter, then the route |
| Make room, then change | A refactor with no change in behaviour, then the new behaviour |
| By capability | One story per endpoint, or per state of a screen |

Fix the stories in the plan, or send them back to the `architect` if the contract has to change. Then stage
the plan and the document updates from Define and Design by name and commit them as `docs: plan <feature>`.
Every story's diff then starts from an agreed plan.

## 5. Build each story

Go through the stories in order. Two stories may run at the same time only when they are in different
services and neither comes after the other. Everyone shares one working tree, and git worktrees do not work
for the backend. While one story is building, you can review another that has finished.

| Story in | Who builds it |
|---|---|
| `backend/` | `python-engineer` agent |
| `frontend/` | `frontend-engineer` agent |
| `deployment/`, `.github/`, Dockerfiles | You |
| The only story of a Small request, if it is a few lines | You, with the same skills |

### Brief

Note `git rev-parse HEAD` as the story's base, then brief the engineer. Agents see only what you hand them,
so the brief carries the part of the big picture that the story needs and no more:

```text
Story <S2> of <plan path>. Read the plan, then your service's CLAUDE.md.
Outcome: <the story's one sentence>
Covers: <AC ids, with their text>
Contract: <the part this story serves or calls, exactly as in the plan>
Done when: <from the plan>
Already built: <earlier stories it relies on, and what they provide>
Running alongside: <any story being built at the same time, and its service>
Not in this story: <the neighbouring stories' outcomes, so it does not build them>
```

Anything that can change what an answer says also needs the `document-qa` skill, with measurements from
before and after, in the story that makes the change. That covers prompts, chunking, embeddings, retrieval,
agent tools and model settings.

A frontend story built alongside a Python story may not be able to run the app while the backend is half
changed. Tell it in the brief that its check in the running app can wait until Integrate.

### Review the story

When the engineer reports:

1. Run `verify.sh <service>` yourself. An agent's report that checks passed does not replace it.
2. Launch a `code-reviewer`. Give it the plan path, the story id, the story's base, the paths the story
   owns (normally its service directory), and the files that held the user's own edits. Do not pass on the
   engineer's report: a reviewer who knows the engineer's account tends to check that account instead of
   the code.
3. Compare the engineer's report and the reviewer's findings with the plan. This part only you can do:
   - Did the story deliver its outcome, and nothing that the plan leaves to another story or to Out of
     scope?
   - Do the decisions the engineer made where the plan was silent still fit the goal and the later stories?
     Settle them now and write them under Decisions. By Integrate they are tangled with everything else.
   - Did the story reveal something that changes a later story or the contract? Update the plan before you
     brief anyone else. If the contract has to change, hold the stories that depend on it and go back to
     the `architect`.
4. If something must change, send the must-fix findings to the same engineer with SendMessage, so it keeps
   its context. Say what is wrong, where, and what is expected. Then verify again and ask the same reviewer
   to check the fixes. Should-fix findings are yours to take or leave. Record the ones you leave under
   Decisions.
5. Once the story is accepted, tick it in the plan. Stage its files and the plan by name and commit them as
   `feat: <the story's outcome>`, or with `fix`, `refactor` or `test` if one of those fits better. Each
   ticked story is then a commit that works on its own.

If a file the story changed already held the user's uncommitted edits, commit only the story's own hunks.
Where they cannot be separated, as is always the case for lockfiles, leave the file and its manifest
uncommitted and say so in the report.

## 6. Integrate

The accepted stories already sit together on the branch. What is left to check is whether they work as one
feature, and whether that feature is the one the user asked for.

1. Run `verify.sh` with no arguments, which covers every service the branch changed. Run the API tests too
   if an endpoint or the path to the model changed. The `verify-change` skill says how.
2. If Design ran, or the feature added a module, dependency, stored format or network call, ask the
   `architect` for a conformance check of the branch against `main`. Fix what it marks "must fix".
3. Read the plan's Request again, then the criteria and the stories. For each criterion, name the story
   that delivered it. Look for anything the user asked for that got lost, narrowed or reinterpreted along
   the way. If it is missing and not deliberately in Out of scope, it needs a story. Seeing it work comes
   in the next step.
4. Each problem becomes a fix story (`F1`, `F2` and so on) in the plan. It goes through Brief and Review
   the story like any other.

## 7. Review: `experience-reviewer`

Run the `review-change` skill on the whole feature. Reviewers use the app as customers and know nothing
about the code, so do not tell them how it was built or how it was split. Tick a criterion in the plan only
when a reviewer, or you, saw it work. Confirmed problems become fix stories, as in Integrate. Once those are
committed, the reviewer looks again.

## 8. Record: `product-manager`

Give it the plan path and the reviewers' reports. It updates the feature, the change log and the known
issues in `docs/PRODUCT.md`. Stage that file and the plan by name and commit them as
`docs: record <feature>`.

## 9. Report

Do not push, open a pull request or merge unless the user asked.

Report:

- what users can now do
- the stories, one line each, with their commits
- the decisions made on the user's behalf
- anything not verified, with the reason

"Answer quality not judged: no real model running" is a useful sentence. Leaving it out is not.

## Resuming

A plan in `docs/plans/` with unticked stories is work in progress. Read it and `git log main..HEAD`, and
continue from the first unticked story. Ticked stories are committed. Uncommitted changes in the next
story's service may be that story's unfinished build, or the user's own work. Compare them with the story
before treating them as either, and ask if you cannot tell. Give an unfinished build to an engineer to
continue instead of starting over.

## When to stop and ask

Ask only when the answer changes what you build and cannot be undone cheaply:

- the request contradicts a product rule in the root `CLAUDE.md` or a recorded decision
- it would delete or migrate stored documents or analysis data
- it would send document content off this machine, or add a hosted or paid service
- two readings of the request lead to clearly different products
- a story still has must-fix findings after three rounds, or the feature still has blocking problems after
  three rounds of user review

For everything else, take the simplest option that fits the rules and record it under Decisions.
