---
name: adr
description: Use when a decision with lasting consequences has been made — record it as a numbered ADR
license: MIT
compatibility: Designed for an AgentBox instance (writes under $AGENTBOX_ARTIFACTS or the project's .agentbox/)
---

# ADR

## Purpose

Record a decision with lasting consequences — the context, the options
weighed, the choice, and what it costs — as a numbered ADR.

## When

A significant decision is made or firmly proposed: an architectural
choice, a dependency, a trade-off the code will not explain on its own.

Not while the choice is still open — the design skill explores open
choices; this skill records closed ones. Design first, ADR after.

## Rule

One decision per ADR; supersede, never edit history.

## Method

1. State the decision as the title — a sentence, not a topic.
2. Record the forces that were at play when it was made: constraints,
   requirements, what made it hard.
3. Name the options that were weighed and why this one was taken.
4. Write what it costs as plainly as what it buys; a follow-up is a
   consequence too.
5. Number it after the last ADR in the directory.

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

## Example

    # 7. Expire idle sessions in the store, not in the client

    Date: 2026-11-21
    Status: accepted

    ## Context

    Sessions must time out after 30 idle minutes. Clients already track
    activity for UI hints; the server trusts the token for seven days.

    ## Decision

    The server records each session's last activity and rejects on expiry.

    ## Consequences

    + Holds for every client, scripts included.
    − One write per request, and a migration.
    → Follow-up: a sweep for sessions that never return.

## Red flags

- An ADR that records a topic ("Session handling") instead of a decision
- Context that explains the technology instead of the forces at play
- Consequences with nothing negative — every decision costs something
- Editing an accepted ADR to match a later change; write the one that
  supersedes it instead
- Numbering by guess — read the directory first

## Rules

- The title states the decision, not the topic.
- A later decision that replaces this one names it: the old Status becomes
  `superseded by N.N`.
