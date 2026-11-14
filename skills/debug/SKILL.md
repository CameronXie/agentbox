---
name: debug
description: Use on every bug, failing test, or surprising behavior before any fix is proposed — the root cause is found and proven first; a fix without one is a guess
license: MIT
---

## Purpose

Close bugs at their cause. A change that removes the symptom but not the
cause moves the bug; it does not end it.

## When

Any failure — bug, failing test, build break, behavior that surprises —
before a fix is proposed. Also mid-repair: a second failed attempt is a
signal, not a setback.

## Method

1. **Reproduce on demand.** Find the shortest reliable trigger and its
   exact steps. A failure that cannot be reproduced is an evidence
   problem; collect evidence, do not patch.
2. **Date the bug.** What changed around it — recent commits, the diff,
   new dependencies, configuration. A bug is almost always younger than
   the code it appears in.
3. **Find the healthy twin.** Locate the closest code that does this
   correctly and enumerate every difference from the broken path,
   including the ones that look harmless.
4. **Commit to one cause.** Name it — "the cause is X, the evidence is
   Y" — and test it with the least change that could falsify it,
   changing nothing else alongside.
5. **Repair at the origin.** Where the wrong value is born, not where
   it finally exploded. One repair; drive-by improvements ride
   separately.
6. **Demonstrate the end.** Re-run the trigger and the project's tests;
   where a test framework exists, land the failing case first and show
   it green after.

## When the repairs keep failing

Two failed repairs are information; a third attempt without new
information is ritual. Stop, re-read the failure from scratch, suspect
the surrounding architecture or the premise itself, and lay out what is
known for the user before touching anything again.

## Writes

Post-mortems, only when the cause was non-obvious — a race, a stale
assumption, a cross-component surprise:

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/postmortems/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/postmortems/`.
- Filename: `YYYY-MM-DD-kebab-case-symptom.md`.

## Format

    # Post-mortem: <symptom>

    ## Symptom

    < what was observed >

    ## Root cause

    < the proven cause and the evidence >

    ## How it was found

    < the step that cracked it >

    ## The fix

    < the change at the origin >

    ## Keeping it out

    < what now prevents its return >
