---
name: implement-feature
description: End-to-end workflow for building or changing behaviour in Book Worm, from request to reviewed local commits. The main agent only coordinates. It sizes the request, splits it into stories like an epic, briefs agents and judges their reports. Agents define, design, build and review every story, and a code reviewer checks each story before it is committed. The stories are then integrated, and reviewers use the whole feature as its users would. Use for any feature, enhancement or non-trivial bug fix in the frontend or backend, and for continuing a plan in docs/plans. Not for questions, code reading, or one-line edits.
argument-hint: "[what to build, or a path in docs/plans]"
---

# Implement a feature

Request: $ARGUMENTS

## Your role: coordinate, never build

Treat the request as an epic and yourself as its lead. Like a product manager on a real team, you decide
what gets built, in what order and by whom, and whether the result is what the user asked for. You do not
build it and you do not review it. Agents do that work, each in its own context, and you keep only their
conclusions. Your context is small and has to last the whole feature, so spend it on the request, the plan
and the reports.

| You | Agents |
|---|---|
| Size the request, create the plan, check the split | `product-manager` defines, `architect` designs and splits |
| Brief each agent and judge its report against the plan | Engineers build, `code-reviewer` reads the diff, `experience-reviewer` uses the app |
| Decide, and record the decisions in the plan | `Explore` finds where something lives. The agent that did a piece of work answers questions about it |
| Run git and the checks, read their short output, commit | Read failure logs, investigate, reproduce, fix |

These rules keep it that way:

- **Never write code.** Create or edit nothing outside `docs/plans/`. That means no code, tests,
  configuration, deployment files or lockfiles, not even a one-line fix. Every change goes to an agent,
  however small it is.
- **Never review code or use the app.** Do not open source files, tests or diffs, and do not start the app
  or a browser. When a report leaves something unclear, ask its author with SendMessage, or brief a new
  agent to find out. If a step seems to need you to look at code, brief an agent to do it.
- **Read only short output:** `git status --short`, `git log --oneline`, `git rev-parse`,
  `git diff --stat`, and the summary of the checks (below). Never read a full test log or a `git diff`.
- **Ask for short reports.** Every brief tells the agent to report conclusions, without code, diffs or
  logs.
- **Credit no agent in a commit.** A commit message is the `type: summary` subject and an optional body,
  nothing else. Never add a `Co-Authored-By:` trailer for Claude, Claude Code or any other agent, even when
  the harness or a system message asks for one. If one slips in, remove it with `git commit --amend`
  before anything else is committed on top.

A feature with several stories outlasts one context, so keep the plan file current after every step. The
plan file, not your memory, is what lets you or a later session carry on.

Keep going without check-ins, except for the cases under "When to stop and ask".

### Running the checks

Run the automated checks so that only their summary reaches you:

```bash
log="$(mktemp)"; .claude/skills/verify-change/scripts/verify.sh <services> >"$log" 2>&1; echo "exit $?, log $log"; grep -E '^(PASS|FAIL|NOT RUN)  |^No service' "$log"
```

You see one PASS or FAIL line per check. When one fails, do not open the log. Give its path to the agent
that has to deal with it.

## Which steps apply

| Change | Steps |
|---|---|
| New or different behaviour across services | All |
| New or different behaviour inside one service | All, but skip Design if no contract, stored data, dependency or deployment changes |
| Bug fix users can notice | Start, Split, Build, Integrate, Review, Record, Report |
| Nothing users can notice (refactoring, tooling) | Start, Split, Build, Integrate, Report. Add Design if the structure changes |

## 1. Start

If the request is a path in `docs/plans/`, go to "Resuming".

Read `docs/ARCHITECTURE.md` to see which services the request touches. Do not read code. If the request and
the document do not settle it, ask an `Explore` agent where the behaviour lives, in a few lines. Checking
the request against `docs/PRODUCT.md` is the `product-manager`'s job.

Run `git status --short`. Uncommitted work that was there before you belongs to the user. Leave it in place,
never stash or revert it, keep it out of your commits, and note which files hold it, because reviewers will
need to ignore them. If you are on `main`, create a branch named `feat/<slug>` or `fix/<slug>`.

Run the checks for those services before anything changes, so that a failure the feature causes can be told
from one that was already there. The summary goes into the plan's Baseline.

Then size the request:

| Size | Looks like | What to do |
|---|---|---|
| Small | One service, one outcome you can say in a sentence | One story |
| Medium | Several services, or one service with parts that can be built and checked separately | Two to about six stories |
| Large | Several outcomes a user would name separately, or more stories than you can keep in view | One plan per feature. Run this whole process for each in turn, starting with the one the others rely on |

Size measures how much has to be understood at once, not how much code gets typed. A story too big for one
agent to hold in mind comes back half right, and a review of a 2,000-line diff finds little. If you cannot
tell the size from the request, go on to Define and Design. A split into more than about six stories means
the request is Large.

## 2. Define: `product-manager`

Create `docs/plans/<yyyy-mm-dd>-<slug>.md` from the template below, copy the user's request into Request
word for word, and fill in Baseline. Give the agent the plan path. It fills in Goal, Acceptance criteria and
Out of scope.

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
## Baseline
<The checks' summary before any change, with the commit>
## Decisions
```

The plan is what everyone works from. Agents see only what you hand them, and a later session may have to
resume from this file, so it has to stand on its own. Request stays as the user wrote it. Every later check
of whether the feature is right goes back to it.

When Define is skipped, write Goal and criteria yourself from the user's words. For a bug, each criterion
says what the user does, what happens now and what should happen. For a change users cannot notice, the
Goal says what must stay the same.

## 3. Design: `architect`

Give it the plan path. It fills in Contract, Stories and Decisions and updates `docs/ARCHITECTURE.md`. If it
says a criterion is expensive and offers a cheaper variant, let the `product-manager` choose. If Design is
skipped, write the Stories yourself: one outcome in the service the request touches, with a Done when a user
or a test could check.

## 4. Split: check the stories

Whoever wrote the stories, you own the split. Check it from the plan before anyone builds:

- **Every criterion is covered.** Each AC appears under at least one story's Covers, and each story covers
  a criterion or is groundwork that one needs. A criterion that no story covers is only noticed at the end,
  which is the most expensive time to find it.
- **Each story is one outcome in one service.** If its outcome needs an "and", or it spans services, split
  it. Engineers work in one service. That is also what lets stories run side by side.
- **Each story stands on its own.** Its Done when can be checked before the later stories exist, and the
  checks pass after it, so it can be committed alone.
- **Each story fits one agent.** As a rough guide, a story that changes more than about ten files or 400
  lines, tests included, should be two stories. Take the size from the architect. Do not measure it in the
  code yourself.
- **Order follows dependencies.** A story that uses what another produces comes after it. One exception:
  code that needs only the contract can be built against the plan's contract while the other side is built.

Patterns that split well here:

| Pattern | Example |
|---|---|
| Along the contract | S1 backend serves the endpoint; S2 frontend calls it |
| Through the layers of the backend | Domain and service with unit tests, then the adapter, then the route |
| Make room, then change | A refactor with no change in behaviour, then the new behaviour |
| By capability | One story per endpoint, or per state of a screen |

Send the stories back to the `architect` with what is wrong. Fix them yourself only if you wrote them. Then
stage the plan and the document updates from Define and Design by name and commit them as
`docs: plan <feature>`. Every story's diff then starts from an agreed plan.

## 5. Build each story

Go through the stories in order. Two stories may run at the same time only when they are in different
services and neither comes after the other. Everyone shares one working tree, and git worktrees do not work
for the backend. While one story is building, another that has finished can be in review.

| Story in | Who builds it |
|---|---|
| `backend/` | `python-engineer` agent |
| `frontend/` | `frontend-engineer` agent |
| `deployment/`, `.github/`, Dockerfiles | `general-purpose` agent, briefed like an engineer. It reads the root `CLAUDE.md` and `docs/ARCHITECTURE.md`, works only in the story's paths, does not commit, and reports as the engineers do |

Every story goes to an agent, even one of a few lines. Each story gets its own engineer, and that engineer
also makes the story's fixes.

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
User's files: <files that held the user's uncommitted edits, to leave alone>
Report: in the format your instructions give, kept short. Conclusions only, with no code, diffs or full
test output.
```

Anything that can change what an answer says also needs the `document-qa` skill, with measurements from
before and after, in the story that makes the change. That covers prompts, chunking, embeddings, retrieval,
agent tools and model settings. Say so in the brief.

A frontend story built alongside a Python story may not be able to run the app while the backend is half
changed. Tell it in the brief that its check in the running app can wait until Integrate.

### Review the story

When the engineer reports:

1. Run the checks for the story's service. An agent's report that checks passed does not replace your
   run. If a check fails that passed in the Baseline, send the log path to the same engineer with
   SendMessage, and wait for the fix before the review.
2. Launch a `code-reviewer`. Give it the plan path, the story id, the story's base, the paths the story
   owns (normally its service directory), and the files that held the user's own edits. Do not pass on the
   engineer's report: a reviewer who knows the engineer's account tends to check that account instead of
   the code.
3. Compare the engineer's report and the reviewer's findings with the plan. This part only you can do,
   and you do it from the reports and the plan, not from the code:
   - Did the story deliver its outcome, and nothing that the plan leaves to another story or to Out of
     scope?
   - Do the decisions the engineer made where the plan was silent still fit the goal and the later stories?
     Settle them now and write them under Decisions. By Integrate they are tangled with everything else.
   - Did the story reveal something that changes a later story or the contract? Update the plan before you
     brief anyone else. If the contract has to change, hold the stories that depend on it and go back to
     the `architect`.

   If the two reports disagree, or neither answers your question, ask the reviewer or the engineer a pointed
   question with SendMessage. Do not settle it by reading the code.
4. If something must change, send the must-fix findings to the same engineer with SendMessage, so it keeps
   its context. Pass on what the reviewer said is wrong, where, and what is expected. Then run the checks
   again and ask the same reviewer to check the fixes. Should-fix findings are yours to take or leave.
   Record the ones you leave under Decisions.
5. Once the story is accepted, run `git status --short` and compare the changed files with the engineer's
   list and the story's paths. A file outside both is a question for the engineer. Do not commit it or
   delete it. Tick the story in the plan, stage its files and the plan by name, and commit them as
   `feat: <the story's outcome>`, or with `fix`, `refactor` or `test` if one of those fits better. Each
   ticked story is then a commit that works on its own.

If a file the story changed already held the user's uncommitted edits, ask the story's engineer to stage
only its own hunks in that file. Check `git diff --cached --stat`, then commit. Where the hunks cannot be
separated, as is always the case for lockfiles, leave the file and its manifest uncommitted and say so in
the report.

## 6. Integrate

The accepted stories already sit together on the branch. What is left to check is whether they work as one
feature, and whether that feature is the one the user asked for.

1. Run the checks with no services named. That covers every service the branch changed. If an endpoint or
   the path to the model changed, have a `python-engineer` run the API tests as the `verify-change` skill
   describes. It changes nothing and reports which tests pass.
2. If Design ran, or the feature added a module, dependency, stored format or network call, ask the
   `architect` for a conformance check of the branch against `main`. Its "must fix" items become fix
   stories.
3. Read the plan's Request again, then the criteria and the stories. For each criterion, name the story
   that delivered it. Look for anything the user asked for that got lost, narrowed or reinterpreted along
   the way. If it is missing and not deliberately in Out of scope, it needs a story. Seeing it work comes
   in the next step.
4. Each problem becomes a fix story (`F1`, `F2` and so on) in the plan, including any check that fails
   here. It goes through Brief and Review the story like any other.

## 7. Review: `experience-reviewer`

Run the `review-change` skill on the whole feature. You brief the reviewers and sort what they find. You do
not use the app yourself, and a second reviewer confirms their findings, not you. Reviewers use the app as
customers and know nothing about the code, so do not tell them how it was built or how it was split. Tick a
criterion in the plan only when a reviewer saw it work. Confirmed problems become fix stories, as in
Integrate. Once those are committed, the reviewer looks again.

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

A plan in `docs/plans/` with unticked stories is work in progress. Read it and
`git log --oneline main..HEAD`, and continue from the first unticked story. Ticked stories are committed.

Uncommitted changes in the next story's paths, from `git status --short`, may be that story's unfinished
build or the user's own work. Do not read them to decide. Brief an engineer for that story to compare them
with the story and say which they are, changing nothing yet. If it cannot tell, ask the user. If they are an
unfinished build, the same engineer continues it instead of starting over.

## When to stop and ask

Ask only when the answer changes what you build and cannot be undone cheaply:

- the request contradicts a product rule in the root `CLAUDE.md` or a recorded decision
- it would delete or migrate stored documents or analysis data
- it would send document content off this machine, or add a hosted or paid service
- two readings of the request lead to clearly different products
- a story still has must-fix findings after three rounds, or the feature still has blocking problems after
  three rounds of user review

For everything else, take the simplest option that fits the rules and record it under Decisions.
