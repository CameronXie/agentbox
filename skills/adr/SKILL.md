---
name: adr
description: Use when a decision with lasting consequences has been made or is about to be — capture the context, options, and consequences as a numbered ADR in the AgentBox artifacts area
license: MIT
---

## Purpose

Record a decision with lasting consequences — the context, the options
weighed, the choice, and what it costs — as a numbered ADR.

## When

A significant decision is made or firmly proposed: an architectural
choice, a dependency, a trade-off the code will not explain on its own.

Not while the choice is still open — the design skill explores open
choices; this skill records closed ones. Design first, ADR after.

## Writes

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/adrs/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/adrs/`.
- `<project>` is the mounted directory name under `/work/`.
- Filename: `NNNN-kebab-case-title.md`, where NNNN continues after the
  highest existing ADR number in the target directory (start at `0001`).

## Format

    # N. <Title>

    Date: <YYYY-MM-DD>
    Status: <proposed | accepted | superseded by N.N>

    ## Context

    < forces at play, constraints, requirements >

    ## Decision

    < what we decided >

    ## Consequences

    < positive, negative, and follow-up effects >

## Rules

- One decision per ADR; supersede, never edit history.
- The title states the decision, not the topic.
