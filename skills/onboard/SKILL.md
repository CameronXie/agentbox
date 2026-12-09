---
name: onboard
description: Use on every arrival in a project, fresh or returning — report where the work stands before anything starts, and keep the codebase brief up to date
license: MIT
compatibility: Designed for an AgentBox instance (writes under $AGENTBOX_ARTIFACTS or the project's .agentbox/); reads git history and runs the project's own fast check
---

# Onboard

## Purpose

Orient on arrival. Two duties, one per arrival: report where the work
stands, and keep the brief that lets any newcomer — human or agent —
start without a tour.

## When

Every arrival in a project, fresh or returning, before any other work.

## Rule

Report before you act: the open work is stated before any file changes.

## Method

1. Read what is already recorded: the brief, the newest handoff (its
   Next steps), the newest plan with Status `active` (its unfinished
   steps).
2. Run the brief's fast check when it records one, and read the result: a
   tree that is already broken changes what "start" means.
3. Report the open work in one screen — goal, what remains, what is
   blocked, the fast check's result — and stop there unless asked to
   continue.
4. Rebuild the brief only when it is missing or its recorded commit is
   far behind HEAD; otherwise leave it as found. For anything wider than
   a few files, read the code through a read-only explore subagent when
   the harness has one, so the reading stays out of this conversation.

## Writes

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/briefs/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/briefs/`.
- `<project>` is the mounted directory name under `/work/`.
- One living file per project: `brief.md`, updated in place.

## Format

    # Brief: <project>

    Written at: <commit hash of HEAD when written>

    ## What this is

    < one paragraph on what it is for and who uses it — only what the
      README and the manifests do not say plainly >

    ## Fast check

    < the quickest command that says whether the tree is healthy — a
      typecheck, a lint, the focused tests — with its usual runtime >

    ## Build and test

    < install, build, the full test command, and how to run a single test,
      each with the file that declares it >

    ## Conventions

    < the decisions a newcomer would get wrong: naming, structure and
      commit rules that matter, and where the confusing ones live >

    ## Gotchas

    < traps that are not obvious from the outside, with evidence >

## Example

    Goal: rate limiting on the public API
      (designs/2026-11-20-rate-limit.md, approved).
    Remains: plan steps 3–5 — limiter store, tests, rollout flag.
    Blocked: nothing.
    Fast check: `uv run pytest tests/unit -q` — 47 passed in 4s.
    Brief is current (written at 0b1f2a3, HEAD is 0c4d5e6).

Say that much, then stop.

## Red flags

- Editing before the open work is stated
- Rebuilding a brief that is still accurate
- A brief section that restates what `ls` and the manifests already show
- "All good" with no fast-check result behind it

## Rules

- Manifests first: README, package manifest, build config, CI config,
  test layout — then the source tree, until every claim has evidence.
- Each claim cites the file or directory that proves it; "unknown"
  beats a guess, because the next reader trusts this file.
- Update a mostly-right brief rather than rewriting it.
- The brief holds what the repo cannot tell a newcomer: how to check work,
  what is misleading, what was decided elsewhere. Layout and stack are
  one `ls` away.
