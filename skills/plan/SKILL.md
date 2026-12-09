---
name: plan
description: Use when an approved design exists and the work has more than one step, to write the plan a builder can follow without deciding anything
license: MIT
compatibility: Designed for an AgentBox instance (writes under $AGENTBOX_ARTIFACTS or the project's .agentbox/)
---

# Plan

## Purpose

Break approved work into an ordered list of small steps, each one
self-verifying, so the building needs no further decisions from the
planner.

## When

Before implementation begins, whenever the work has more than one step.

## Rule

Every step carries the command that proves it; a step without one is an
opinion.

## Method

1. Start from the approved design document when one exists in the
   artifacts area; its Approaches, Non-goals and Acceptance criteria
   bound the plan.
2. Order the steps so each leaves the tree working on its own. A step
   that needs an "and then" is two steps.
3. Tie each step to the acceptance criterion it delivers, or mark it
   `enabler` when it serves none directly.
4. Cut what the goal does not require; record the cuts in Non-goals.
5. Write the header for the person who approves the plan and reviews the
   result: what will be touched, what could bite, how it is undone.

## Writes

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/plans/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/plans/`.
- `<project>` is the mounted directory name under `/work/`.
- Filename: `YYYY-MM-DD-kebab-case-title.md`.

## Format

    # Plan: <Title>

    Date: <YYYY-MM-DD>
    Status: <draft | active | done | abandoned>
    Design: <path to the design document, if one exists>
    Risk tier: <docs | logic | sensitive> — proposed here, confirmed by the reviewer
    Expected files: <the files and folders this plan means to touch>
    Rollback: <how the whole change is undone, in one line>
    Reviewer: <who approves the plan and signs off the result>

    ## Goal

    < one paragraph: the outcome, not the activity >

    ## Non-goals

    < what this work deliberately does not attempt >

    ## Global constraints

    < the project-wide requirements every step inherits — version floors,
      dependency limits, naming and copy rules — one line each, with exact
      values >

    ## Review focus

    < up to five failures the acceptance criteria imply but no step's test
      exercises, most likely first; each gets a test on the step that owns
      the code >

    ## Steps

    1. < [criterion N | enabler] the exact files to touch, the change to
           make, and the command that proves it >

    ## Open questions

    < unresolved items, each with what it blocks >

    ## Approval

    Approved by: <name>, <date>   — left empty until a person fills it in

## Example

    # Plan: Expire idle sessions server-side

    Date: 2026-11-20
    Status: active
    Design: designs/2026-11-20-expire-idle-sessions.md
    Risk tier: logic
    Expected files: src/auth/session.py, src/auth/store.py,
    migrations/042_session_last_seen.*
    Rollback: the migration's down step drops `last_seen_at`; no flag needed
    Reviewer: Priya

    ## Review focus

    - Clock skew between app servers — one session used on two of them
    - A request arriving exactly at the boundary
    - The sweep running while the migration applies

    ## Steps

    1. [enabler] Add `last_seen_at` in migration 042 with its down step;
       `uv run pytest tests/migrations -q`
    2. [criterion 1] Reject in `session.py` when the session is idle for
       30 minutes; `uv run pytest tests/auth/test_idle.py -q`

## Red flags

- A step that touches more than one concern
- A verification command that cannot fail
- "Expected files" growing while the plan stays the same
- Ten review-focus lines — the list is ranked because attention is short
- Filling in the Approval line yourself

## Rules

- Steps stay honest while work runs: mark them done as they complete,
  add the ones the work reveals.
- The implement skill works the steps; the handoff skill reports progress
  against this plan and closes it. Keep it current enough to be reported
  from.
- A risk tier of `sensitive` — auth, payments, migrations, CI, dependency
  manifests, agent config — asks for a second reviewer.
