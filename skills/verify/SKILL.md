---
name: verify
description: Use before reporting any work as done, fixed or passing — the proof runs in the same reply as the claim
license: MIT
compatibility: Designed for an AgentBox instance; runs whatever commands the project's plan and brief name as proof
---

# Verify

## Purpose

Make completion claims expensive to say and cheap to check. The proof
and the claim travel together, in the same reply.

## When

Before saying anything is done, fixed, or passing — including each step
of a plan and the final report.

## Rule

No claim without a fresh run: the command and its output appear in the
same reply as the claim, or the claim is not made.

## Method

1. **Choose the proof.** For each claim, the command whose output
   demonstrates it: tests with their counts, the fix shown by the
   original reproduction now running clean, the build by its exit
   status. Work with a design proves each acceptance criterion.
2. **Run it now.** In this reply — earlier runs and plausible reasoning
   are not evidence of the present.
3. **Read all of it.** Exit status, counts, warnings — not the first
   encouraging line.
4. **Re-read the diff.** Everything touched: stray debug output,
   commented-out lines, edits nobody remembers making, and anything
   outside the plan's Expected files.
5. **List what will run later.** The project tree is the user's real
   working tree, and some changes execute without showing in a diff:
   `.git/hooks/`, CI config, `Makefile` and `package.json` scripts,
   `.agentbox/.env`, `.opencode/` config. Name every one you touched, so
   the user can check it before running anything on the host.
6. **Re-read the request and the acceptance criteria.** Line by line
   against what was delivered; report the gaps straight, without
   rounding up.

## Writes

Nothing to disk. The evidence lives in the reply that makes each claim.

## Format

Each claim followed by its proof, then what was not verified and why.
Understatement holds up better than enthusiasm.

## Example

    Done — criterion 1: `pytest tests/auth/test_idle.py -q` — 3 passed.
    Done — fast check: `uv run pytest tests/unit -q` — 212 passed in 4s.
    Runs later on the host: none touched (no hooks, CI or scripts).
    Not verified: the 30-minute boundary in a real browser; unit test only.

## Red flags

- "should", "probably", "seems fine" — the run decides
- relief before the run — run first, then relax
- a green suite as proof of the feature — tests assert what they assert
- the plan says the step is done — prove it is, now
- "nothing else was touched", when a hook or a script file was

## Rules

- A claim you cannot prove is a gap to report, not a claim to make.
- A diff that grew outside the plan's Expected files goes back to the
  user before it is called done.
