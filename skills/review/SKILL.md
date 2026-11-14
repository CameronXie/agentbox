---
name: review
description: Use when asked to review a diff, branch, or design — produce a severity-ranked review with a clear verdict in the AgentBox artifacts area
license: MIT
---

## Purpose

Record a review of a diff, branch, or design as a ranked list of
findings and a verdict, written for the person deciding whether to
merge.

## When

Asked to review — a diff, a branch, a design document. Not for
self-review of work in progress; the verify skill covers that.

## Method

1. Establish the scope: the commits or files under review, and what the
   work claims to do.
2. Read the change against its claim, then against its consequences:
   correctness, security, tests, naming, the project's conventions.
3. Write each finding once, with its location and why it matters; rank
   it by what it costs if shipped.
4. End in a verdict.

## Writes

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/reviews/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/reviews/`.
- `<project>` is the mounted directory name under `/work/`.
- Filename: `YYYY-MM-DD-<branch-or-scope>-review.md`.

## Format

    # Review: <branch / diff / design>

    Date: <YYYY-MM-DD>
    Scope: < commits or files covered >

    ## Findings

    - **blocker**: < issue and where >
    - **major**: < issue and where >
    - **minor**: < issue and where >
    - **nit**: < issue and where >

    ## Verdict

    < approve | approve-with-changes | reject — one-line rationale >

## Rules

- Every finding names its exact location.
- Findings rank by consequence if shipped, not by confidence.
- An empty Findings section is a statement; make it deliberately.
