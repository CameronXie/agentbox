---
name: plan
description: Write an implementation plan from an approved design — small ordered steps, exact paths, and a verification command per step, followable by a builder who has never seen this repo
license: MIT
---

## Purpose

Break approved work into an ordered list of small steps, each one
self-verifying, so the building needs no further decisions from the
planner.

## When

Before implementation begins, whenever the work has more than one step.

## Method

1. Start from the approved design document when one exists in the
   artifacts area; its Approaches and Non-goals bound the plan.
2. Order the steps so each leaves the tree working on its own. A step
   that needs an "and then" is two steps.
3. Give every step its verification command up front; a step without
   one is an opinion.
4. Cut what the goal does not require; record the cuts in Non-goals.

## Writes

- Project has `.agentbox/`: `<project>/.agentbox/artifacts/plans/`.
- Otherwise: `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/plans/`.
- `<project>` is the mounted directory name under `/work/`.
- Filename: `YYYY-MM-DD-kebab-case-title.md`.

## Format

    # Plan: <Title>

    Date: <YYYY-MM-DD>
    Status: <draft | active | done | abandoned>
    Design: <path to the design document, if one exists>

    ## Goal

    < one paragraph: the outcome, not the activity >

    ## Non-goals

    < what this work deliberately does not attempt >

    ## Steps

    1. < the exact files to touch, the change to make, and the command
       that proves it >

    ## Open questions

    < unresolved items, each with what it blocks >

## Rules

- Steps stay honest while work runs: mark them done as they complete,
  add the ones the work reveals.
- The handoff skill reports progress against this plan; keep it current
  enough to be reported from.
