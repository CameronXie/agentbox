# AgentBox kit

This box ships a kit of skills, one per stage of the work. At each moment
below, load the skill with the `skill` tool before you act, then follow it.
The user's instructions come first: when they say to skip a stage, skip it.

| The moment                                                   | Skill       |
|--------------------------------------------------------------|-------------|
| You have just arrived in this project                        | `onboard`   |
| About to build anything that is not trivial                  | `design`    |
| An approved design exists, or the work has more than one step | `plan`      |
| A plan is active and it is time to write code                | `implement` |
| A bug, a failing test, or anything surprising                | `debug`     |
| About to say something is done, fixed or passing             | `verify`    |
| Asked to review a diff, a branch or a design                 | `review`    |
| A decision with lasting consequences was made                | `adr`       |
| Work pauses, a box is about to go down, a session ends       | `handoff`   |

Scale the ceremony to the work. A trivial fix with one obvious shape needs
no design, no plan and no review: do it, prove it with `verify`, and say
what was done. An arrival that skips `onboard` starts work it cannot see.

Artifacts live under `${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/<project>/`,
or in the project's own `.agentbox/artifacts/` when that directory exists.
Releases, pushes and publishing are the user's to run; the kit ends at
handoff.
