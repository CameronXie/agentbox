---
name: handoff
description: Use when work pauses or a session ends with work unfinished, so the next agent can resume cold
license: MIT
compatibility: Designed for an AgentBox instance (writes under $AGENTBOX_ARTIFACTS or the project's .agentbox/; names the box with $AGENTBOX_INSTANCE)
---

# Handoff

## Purpose

Record where the work stands, written for a reader with none of this
session's context: the next agent, in a fresh box — and for the person
who decides whether what was done may ship.

## When

Work pauses, a box is about to go down, a session ends with work
unfinished, or a plan is finished — any moment continuity matters more
than memory.

## Rule

Every done item carries its evidence — the reader cannot ask.

## Method

1. Re-read the active plan; its step states are the backbone of the
   summary.
2. Set the plan's Status: `done` when no steps remain, `abandoned` when
   the work is dropped, otherwise `active`.
3. Re-verify what you are about to report as done — re-run it, then
   write it down.
4. Write the summary below for a reader who cannot ask follow-ups.
5. For a finished plan, write the walkthrough: where a reviewer starts,
   the one decision worth a second look, and what changed outside the
   plan's Expected files.

## Writes

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/handoffs/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/handoffs/`.
- `<project>` is the mounted directory name under `/work/`.
- Filename: `YYYY-MM-DD-<instance>-handoff.md` (instance from
  `$AGENTBOX_INSTANCE`).

## Format

    # Handoff: <Title>

    Date: <YYYY-MM-DD>
    Instance: <$AGENTBOX_INSTANCE>
    Plan: <path to the plan artifact, if one exists>
    Plan status: <done | abandoned | active — N of M steps left>

    ## Goal

    < what this work is trying to achieve >

    ## Done

    < each item with how it was verified — command and result >

    ## In-flight

    < uncommitted state: branch, changed files, half-finished steps >

    ## Blocked

    < what is stuck and why — include the exact error or denial >

    ## Walkthrough

    < for the reviewer: start at <file>, then <file>; the one decision
      worth a second look; files changed outside the plan's Expected
      files, or "none" >

    ## Next steps

    < ordered, each independently actionable, starting from the plan's
      remaining steps >

    ## Sign-off

    Reviewed by: <name>, <date>   — left empty until a person fills it in

## Example

    # Handoff: idle-session expiry

    Date: 2026-11-21
    Instance: idle-sessions
    Plan: plans/2026-11-20-expire-idle-sessions.md
    Plan status: done — 5 of 5 steps

    ## Done

    - Steps 1–5, each green on its own command.
    - Fast check: `uv run pytest tests/unit -q` — 214 passed in 4s.

    ## In-flight

    Branch `feat/idle-sessions`, 5 commits, pushed.

    ## Walkthrough

    Start at src/auth/session.py:80, then the migration. Worth a second
    look: the boundary is "at 30 minutes", not "after". Outside Expected
    files: none.

    ## Next steps

    1. Review (`reviews/` has the author's pass; a person's is missing).

## Red flags

- "Done" items with no command behind them
- "Next steps" that restate the plan instead of ordering what is left
- A finished plan left `active`
- Naming a file from memory instead of by path
- Filling in the Sign-off line yourself

## Rules

- Name files and artifacts by path; assume no conversation history.
- The onboard skill reads this file on the next arrival — write what
  it needs.
- The sign-off is the record that a person accepted the change. The kit
  never fills it in.
