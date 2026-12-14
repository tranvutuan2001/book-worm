---
name: review-change
description: Review Book Worm from the end user's point of view by having reviewers use the running app, in the browser for the frontend and through the APIs for the backend, then confirm what they find. Use after building a change and before committing it, or when asked to review, test or try out a feature or the whole product.
argument-hint: "[feature, plan in docs/plans, or nothing for the current change]"
---

# Review a change as its users

Subject: $ARGUMENTS

The question is whether people can do what they came for. Code quality is not part of it: `verify-change`
and the `architect` agent cover that.

## 1. Know what was promised

Take the acceptance criteria from the plan, or else from the feature's entry in `docs/PRODUCT.md`. With
neither, write down in two or three sentences what a user should now be able to do. With no subject and no
pending change, review the main journey: upload a document, ask about it, read the answer.

Run `verify-change` first. There is no point in trying something whose checks fail.

## 2. Choose the surfaces

| Changed | Review |
|---|---|
| `frontend/` only | Browser |
| `backend/`, not visible in the UI | API |
| Anything the UI shows or sends | Browser and API |
| Prompts, retrieval or model settings | Both, with the real model, plus the measurements from `document-qa` |
| Nothing a user could notice | No review needed. Say so and stop. |

Use the stand-in model unless the answers themselves are in question. The real one needs oMLX running on localhost:7001.

## 3. Brief the reviewers

Launch one `experience-reviewer` per surface, at the same time. Each starts its own copy of the app. Give it:

- its surface, browser or API
- what users should now be able to do, in the users' words
- the acceptance criteria
- which model to use
- for the browser, the address of a frontend the user already has running, if there is one

Leave out the diff, file names, how it was built, and where you expect problems. A reviewer who knows how it
works stops noticing that it is confusing.

## 4. Confirm the findings

Reviewers can be wrong, so launch a fresh `experience-reviewer` per surface to reproduce each Blocker and
Major in its own copy of the app. Give it each finding's steps and what was expected, and ask what
happened. Leave out the first reviewer's verdict and its account of what went wrong. Do not reproduce the
findings yourself: browser sessions and screenshots use up the context you need to judge. Merge duplicates
from the two surfaces, then sort them:

| Result | What happens |
|---|---|
| Confirmed, caused by this change | Must be fixed |
| Confirmed, was there before | Not this change's fault. Goes to Known issues, unless it blocks this feature's goal |
| Cannot be reproduced | Report as unconfirmed, with what you tried |
| Works as intended, but surprised the reviewer | The `product-manager` agent decides |

## 5. Fix and look again

When reviewing as part of `implement-feature`, each confirmed problem becomes a fix story there, which is
code-reviewed and committed like the others. Hand it to the engineer as steps, result and
expectation. Every fixed Blocker gets an automated test that failed before the fix. Then run `verify-change`
again and send the same reviewer back to check the fixes and the main journey.

After three rounds, stop and report what is left. When you were only asked for a review, change nothing.

## 6. Report

- **Verdict:** ready or not ready, in one sentence.
- **Criteria:** each one with works, fails or not tested, and who saw it.
- **Confirmed problems,** worst first, with steps. Keep existing problems apart from new ones.
- **Not tested,** and why. If the stand-in model was used, say that answer quality was not judged.

Make sure every copy of the app is stopped.
