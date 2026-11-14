---
name: handoff
description: Write a session summary when work pauses or a context ends — done, in-flight, blocked, and ordered next steps — so a fresh agent in a new box can resume cold
license: MIT
---

## Purpose

Record where the work stands, written for a reader with none of this
session's context: the next agent, in a fresh box.

## When

Work pauses, a box is about to go down, a session ends with work
unfinished — any moment continuity matters more than memory.

## Method

1. Re-read the active plan; its step states are the backbone of the
   summary.
2. Re-verify what you are about to report as done — re-run it, then
   write it down.
3. Write the summary below for a reader who cannot ask follow-ups.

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

    ## Goal

    < what this work is trying to achieve >

    ## Done

    < each item with how it was verified — command and result >

    ## In-flight

    < uncommitted state: branch, changed files, half-finished steps >

    ## Blocked

    < what is stuck and why — include the exact error or denial >

    ## Next steps

    < ordered, each independently actionable, starting from the plan's
    remaining steps >

## Rules

- Every done item carries its evidence — the reader cannot ask.
- Name files and artifacts by path; assume no conversation history.
- The onboard skill reads this file on the next arrival — write what
  it needs.
