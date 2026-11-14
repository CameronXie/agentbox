---
name: design
description: Use before any non-trivial build — surface the real intent, present the candidate approaches with a recommendation, and secure an approved design before code exists
license: MIT
---

## Purpose

Turn a request into an approved design: what is wanted and why, the real
candidate approaches, the choice made, and the how-choices deliberately
left open.

## When

Before any non-trivial creative work — feature, component, behavior
change. A trivial fix with one obvious shape skips this; say what was
done instead.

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
    Status: <draft | approved | superseded>

    ## Intent

    < what and why, in the user's words where possible >

    ## Goals / Non-goals

    < include the outcomes that would count as failure even on a green build >

    ## Constraints

    < what the project and the environment impose >

    ## Approaches

    < the real candidates, what each gives up, the pick, the reason >

    ## Left to the builder

    < the how-choices this document deliberately does not make >

## Rules

- Code waits for approval; reading code is not building.
- A throwaway spike the user agreed to stays throwaway — keeping any
  of it re-enters this skill.
- The approved document goes to the plan skill next; decisions with
  lasting consequences go on to the adr skill.
