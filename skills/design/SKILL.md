---
name: design
description: Use before any non-trivial build, to turn a request into an approved design
license: MIT
compatibility: Designed for an AgentBox instance (writes under $AGENTBOX_ARTIFACTS or the project's .agentbox/)
---

# Design

## Purpose

Turn a request into an approved design: what is wanted and why, the real
candidate approaches, the choice made, and the how-choices deliberately
left open.

## When

Before any non-trivial creative work — feature, component, behavior
change. A trivial fix with one obvious shape skips this; say what was
done instead.

## Rule

Code waits for approval; reading code is not building.

## Method

1. **Read first.** Work through the code the request touches until you
   can describe, from the source, how it behaves today and what this
   change would reach. Questions are for what the repo cannot answer.
2. **Reflect it back.** State your understanding in your own words and
   let the user correct it before anything moves.
3. **Interrogate the intent.** One question at a time, and only when
   the answer would change what gets built. When the user has not said
   why they want it, that question comes first.
4. **Present the approaches** as a standalone message: the real
   candidates, what each gives up, which one you would take and why —
   then let the user decide. Record the pick and the reason.
5. **Scale the record to the work.** A small change: agree the design
   in chat and proceed. A project: write the full document below.
6. **Accept the opt-out.** If the user says just build it, name the
   significant how-choices in one line each and proceed.

## Writes

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/designs/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/designs/`.
- `<project>` is the mounted directory name under `/work/`.
- Filename: `YYYY-MM-DD-kebab-case-title.md`.

## Format

    # Design: <Title>

    Date: <YYYY-MM-DD>
    Status: <draft | approved | superseded by <file>>
    Supersedes: <the design this one replaces, if any>

    ## Intent

    < what and why, in the user's words where possible >

    ## Goals / Non-goals

    < include the outcomes that would count as failure even on a green build >

    ## Constraints

    < what the project and the environment impose >

    ## Acceptance criteria

    < each one checkable by a person or a command — GIVEN … WHEN … THEN …,
      or WHEN … THE SYSTEM SHALL …; two or three are plenty for a small
      change >

    ## Approaches

    < the real candidates, what each gives up, the pick, the reason >

    ## Risk

    < what a mistake here costs, and how the change is undone: the branch,
      the migration's down step, the flag that turns it off >

    ## Left to the builder

    < the how-choices this document deliberately does not make >

    ## Approval

    Approved by: <name>, <date>   — left empty until a person fills it in

## Example

    # Design: Expire idle sessions server-side

    Date: 2026-11-20
    Status: approved

    ## Intent

    Users expect to be signed out after 30 idle minutes; today a session
    lives until its token expires, seven days later.

    ## Acceptance criteria

    - GIVEN a session idle for 30 minutes, WHEN any request arrives,
      THEN the server answers 401 and the session row is gone
    - GIVEN activity every 10 minutes, WHEN 29 minutes pass,
      THEN the session stays valid

    ## Approaches

    1. Sliding expiry on every request — one column, one index; chosen.
    2. A scheduled sweep of idle rows — adds a scheduler for one query.

    ## Risk

    Low: one migration with a working down step; no flag needed.

## Red flags

- A criterion that cannot fail
- "Approaches" with one real option and two strawmen
- A Non-goals section that quietly holds the hard part
- Recording the pick without the reason
- Filling in the Approval line yourself

## Rules

- A throwaway spike the user agreed to stays throwaway — keeping any
  of it re-enters this skill.
- The approved document goes to the plan skill next; decisions with
  lasting consequences go on to the adr skill.
- When this design replaces an earlier one, set that document's Status to
  `superseded by <this file>` — history is marked, never rewritten.
