---
name: onboard
description: Use on every arrival in a project — read the brief, newest handoff, and active plan to report open work before starting; build the brief (stack, layout, conventions, build and test) when it is missing or stale
license: MIT
---

## Purpose

Orient on arrival. Two duties, one per arrival: report where the work
stands, and keep the brief that lets any newcomer — human or agent —
start without a tour.

## When

Every arrival in a project, fresh or returning, before any other work.

## Method

1. Read what is already recorded: the brief, the newest handoff (its
   Next steps), the newest plan with Status `active` (its unfinished
   steps).
2. Report the open work in one screen — goal, what remains, what is
   blocked — and stop there unless asked to continue.
3. Rebuild the brief only when it is missing or its recorded commit is
   far behind HEAD; otherwise leave it as found.

## Writes

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/briefs/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/briefs/`.
- `<project>` is the mounted directory name under `/work/`.
- One living file per project: `brief.md`, updated in place.

## Format

    # Brief: <project>

    Written at: <commit hash of HEAD when written>

    ## What this is

    < one paragraph, with file evidence >

    ## Stack

    < language, frameworks, key dependencies — cite files >

    ## Layout

    < what lives where — cite directories >

    ## Conventions

    < naming, style, branch and commit rules visible in the repo >

    ## Build

    < the exact command(s), and the file that declares them >

    ## Test

    < the exact command(s), and how to run a single test >

    ## Gotchas

    < traps that are not obvious from the outside, with evidence >

## Rules

- Manifests first: README, package manifest, build config, CI config,
  test layout — then the source tree, until every claim has evidence.
- Each claim cites the file or directory that proves it; "unknown"
  beats a guess, because the next reader trusts this file.
- Update a mostly-right brief rather than rewriting it.
