---
name: verify
description: Use before reporting any work as done, fixed, or passing — run the proof in the same reply as the claim and attach its actual output; a claim without a fresh run is a forecast
license: MIT
---

## Purpose

Make completion claims expensive to say and cheap to check. The proof
and the claim travel together, in the same reply.

## When

Before saying anything is done, fixed, or passing — including each step
of a plan and the final report.

## Method

1. **Choose the proof.** For each claim, the command whose output
   demonstrates it: tests with their counts, the fix shown by the
   original reproduction now running clean, the build by its exit
   status.
2. **Run it now.** In this reply — earlier runs and plausible reasoning
   are not evidence of the present.
3. **Read all of it.** Exit status, counts, warnings — not the first
   encouraging line.
4. **Re-read the diff.** Everything touched: stray debug output,
   commented-out lines, edits nobody remembers making.
5. **Re-read the request.** Line by line against what was delivered;
   report the gaps straight, without rounding up.

## Writes

Nothing to disk. The evidence lives in the reply that makes each claim.

## Report

Each claim followed by its proof: `pytest tests/unit -q` — 47 passed.
Name what was not verified and why. Understatement holds up better than
enthusiasm.

## Refuse these

- "should", "probably", "seems fine" — the run decides
- relief before the run — run first, then relax
- a green suite as proof of the feature — tests assert what they assert
- the plan says the step is done — prove it is, now
