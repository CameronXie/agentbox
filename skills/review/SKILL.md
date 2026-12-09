---
name: review
description: Use when asked to review a diff, branch or design, or when a plan names you its reviewer
license: MIT
compatibility: Designed for an AgentBox instance (writes under $AGENTBOX_ARTIFACTS or the project's .agentbox/); the reviewer subagent is opencode-specific
---

# Review

## Purpose

Record a review of a diff, branch, or design as a ranked list of
findings and a verdict, written for the person deciding whether to
merge — who may be reading this project for the first time.

## When

Asked to review — a diff, a branch, a design document — and at the end
of a plan that names you its reviewer. Not for self-review of work in
progress; the verify skill covers that.

## Rule

Review against the claim, not against taste: every finding says how the
work falls short of what it was meant to do. Style is not a finding.

## Method

1. Establish the scope: the commits or files under review, what the work
   claims to do (its design and acceptance criteria; its README and
   docstrings when there is no plan), and its risk tier. A later pass
   opens the earlier review of the same scope and keeps its finding IDs.
2. Let the risk tier set the depth, per the table below. The author
   proposes the tier; the reviewer confirms it. A tier set too low is
   itself a finding; with none proposed, the reviewer sets it and says so.
3. Give the reader the map before the findings. Write for someone new to
   the project unless they wrote the change: open with a few lines of
   orientation — what it is, its terms, what the work claims. When the
   change spans several areas, give each a before, an after and the why,
   the place its findings point back to.
4. Get a second read when the tier asks for one, or for code you wrote
   yourself: launch the read-only `reviewer` subagent where the harness
   provides one — it never saw the code being written — and otherwise
   ask the user for a person. Merge what it sends the way an author
   receives a review: check each finding against the code, keep what
   holds, correct or drop the rest, rank them yourself, and say which.
5. Read the change against its claim, then against its consequences:
   correctness, security, tests, the project's conventions. Name each
   claim no test would catch.
6. Run the project's own checks before you judge, where there is code to
   run. Reproduce a finding that claims a behaviour before you report
   it, and say what you ran. What could not be run is marked unverified.
7. Write each finding once: an ID, its location, how it falls short, the
   fix when it is short. Rank it by what it costs if shipped.
8. End in a verdict that says what must land before merge, and leave the
   sign-off line for a person.

The risk tiers:

| Tier        | Covers                                                              | Depth                                      |
|-------------|---------------------------------------------------------------------|--------------------------------------------|
| `docs`      | comments, documentation, tests-only changes                         | check the evidence, read no line by line   |
| `logic`     | behavior changes                                                    | read the core files' diffs in full         |
| `sensitive` | auth, payments, migrations, CI, dependency manifests, agent config | read every line, ask for a second reviewer |

## Writes

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/reviews/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/reviews/`.
- `<project>` is the mounted directory name under `/work/`.
- Filename: `YYYY-MM-DD-<branch-or-scope>-review.md`.
- The user asked for the reply, or there is no artifacts root: the same
  Format in the reply, minus the sign-off line.

## Format

    # Review: <branch / diff / design>

    Date: <YYYY-MM-DD>
    Scope: < commits or files covered >
    Risk tier: <docs | logic | sensitive> — <confirmed | raised from <tier>>
                <or: set by the reviewer, none was proposed>
    Second reviewer: < merged, each finding checked | asked, none yet >
                     (sensitive only)

    ## Orientation      — unless the reader wrote the change

    < what the project is, the terms it uses, what the work claims,
      how to read this review >

    ## Changes by area  — when the change spans several areas

    < per area: before, after, why, verified how, the claims no test
      would catch, its findings by ID >

    ## Findings

    < ranked by what it costs if shipped; each names its exact location
      and its evidence: a run that shows it, or the text that states it,
      or it is marked unverified >

    - **blocker**: < ID, issue and where >
    - **major**: < ID, issue and where >
    - **minor**: < ID, issue and where >
    - **nit**: < ID, issue and where >

    Earlier findings, this pass: < F3 fixed · F7 open · F9 withdrawn, why >
    Second reviewer's report:   < kept F4, F5 · corrected F6 · dropped F7 >

    ## Verdict

    < approve | approve-with-changes | reject — the rationale, and what
      must land first >
    < then, when there are any: what changes for users, and the changed
      files that will run later on a host >

    Reviewed by: <name>, <date>   — left empty until a person fills it in

The highest open severity decides the verdict:

- **blocker**: reject — the change breaks, or opens a hole in, something
  users rely on today
- **major**: approve-with-changes — a real gap: it falls short of what it
  claims, or bites on a narrower path; fix before merge
- **minor**: approve — narrow, or cheap to recover from
- **nit**: approve — polish

Checks that could not be run are named in the verdict, and hold it below
approve.

## Example

    # Review: feat/idle-sessions

    Date: 2026-11-21
    Scope: 0c4d5e6..1a2b3c4, three files
    Risk tier: sensitive — raised from logic, the change is under src/auth/
    Second reviewer: merged, each finding checked

    ## Findings

    - **major**: F1 — src/auth/session.py:88 compares in seconds while
      the constant is in minutes; reproduced: a session idle 31 minutes
      still answers 200, and no test covers the boundary.
    - **minor**: F2 — migrations/042_session_last_seen.py has an `up` and
      no `down`, though the plan's Rollback line promises one.

    ## Verdict

    approve-with-changes — the boundary bug is one line; fix it and merge.
    Nothing changes for users until this ships; no changed file runs
    later on a host.

## Receiving a review

When you are the author:

- Check each finding against the code before acting on it; a review is
  a claim too.
- Fix what is right, and say with evidence why the rest is not.
- Never silence a finding by deleting its test or loosening its
  criterion.

## Red flags

- A findings list with no verdict
- Twenty nits and no blocker — the ranking is the review
- A finding about naming while a criterion is unmet
- Accepting every suggestion without checking it
- Filling in the Reviewed-by line yourself
- A second reviewer's findings pasted in unchecked
- A finding that names neither a line nor a run
- A `sensitive` review with no second read and no line saying so

## Rules

- Every finding names its exact location.
- Findings rank by consequence if shipped, not by confidence.
- An empty Findings section is a statement; make it deliberately.
- Few findings, all real: a review that cries wolf trains its reader to
  skim.
- The area map earns its place on a wide diff, not on a three-file one;
  the orientation is a few lines, skipped only for the author.
- IDs label and are kept across passes; the order ranks.
