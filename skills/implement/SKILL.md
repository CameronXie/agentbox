---
name: implement
description: Use when a plan is active and it is time to write code — one step at a time, test first, in commits a reviewer can follow
license: MIT
compatibility: Designed for an AgentBox instance (reads plans under $AGENTBOX_ARTIFACTS or the project's .agentbox/); needs the project's test runner and git
---

# Implement

## Purpose

Turn an active plan into working code, one verifiable step at a time,
without new decisions sneaking in on the way.

## When

A plan with Status `active` exists and code is about to be written. A
trivial fix that needed no plan needs no implement pass either: do it,
prove it with `verify`, and say what was done.

## Rule

Never code before the test that proves it: where the project has a test
framework, the step's failing test exists and has failed before the
implementation starts.

## Method

1. Take the first step that is not done. Re-read its line and the
   criterion it serves.
2. Write the test first and watch it fail for the right reason. No test
   framework in the project: state what "working" looks like before
   writing anything, and check it by hand afterwards.
3. Make the smallest change that turns the test green. Refactor only
   what this step touched.
4. Run the step's verification command, then the project's fast check,
   and read both outputs to the end.
5. Mark the step done in the plan. Commit when the project uses commits —
   one step, one commit, a message that says why.
6. Stop and return to `design` or `plan` the moment a step needs a
   decision the plan did not make.

## Writes

Nothing of its own. Progress lives in the plan's steps; commits carry
the work.

## Format

Where the project uses commits, a finished step is one commit that says
why, ending with a trailer that says a model wrote it:

    feat(auth): expire idle sessions server-side

    Requests on an idle session are rejected after 30 minutes.
    Co-authored-by: <agent and model>
    Signed-off-by: <the person who takes responsibility> <email>

The agent adds the first trailer; the second is the reviewer's, added
when the work is accepted (`git cherry-pick --signoff`, or an amended
commit). Until then the commit is a proposal.

## Example

    Plan step 2 reads: "[criterion 1] reject in session.py when idle for
    30 minutes; pytest tests/auth/test_idle.py -q".

    tests/auth/test_idle.py            a session idle 31 minutes → 401:
                                       fails (200 was returned)
    src/auth/session.py                the smallest check that passes it
    pytest tests/auth/test_idle.py -q  3 passed
    uv run pytest tests/unit -q        212 passed
    git commit                         "feat(auth): expire idle sessions
                                        server-side" + Co-authored-by
    plan                               step 2 marked done

## Red flags

- Writing the implementation and its test in one pass, so the test never failed
- A step that needs "just one more" file outside Expected files
- Fixing a failing test by editing the test
- Three failed repairs in a row — that is `debug`'s job now
- Filling in a `Signed-off-by` line that is not yours

## Rules

- One step at a time: the plan's order exists because each step leaves
  the tree working.
- Scope is the plan. Anything better that occurs to you on the way is a
  note for the user, not a change.
- Before saying a step or the plan is done, run `verify`. When the plan is
  finished, `handoff` writes the walkthrough a reviewer reads.
