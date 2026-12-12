# AgentBox

[![ci](https://github.com/CameronXie/agentbox/actions/workflows/ci.yml/badge.svg)](https://github.com/CameronXie/agentbox/actions/workflows/ci.yml)

**Isolated Docker workspaces for AI coding agents.**

AgentBox runs your AI coding harness (opencode) inside a locked-down container.
Projects stay where they live on the host and mount in at `/work/<name>`; every
instance is a fresh sandbox with its own session data; a permission floor keeps
destructive commands out no matter what a project asks for.

## Requirements

- Linux or macOS host
- Docker with compose v2
- Python >= 3.10 on PATH (stdlib only — nothing to pip install)

## Install

    git clone https://github.com/CameronXie/agentbox && cd agentbox
    make install        # symlinks cli/agentbox into ~/.local/bin and seeds
                        # ~/.config/agentbox/env from env.example (kept if present)
    $EDITOR ~/.config/agentbox/env   # add your API keys
    agentbox doctor

Alternatively, install as a package with `uv tool install .` from the clone —
the env file then seeds on your first command. A package install cannot find
the repo on its own, so point it at your clone first (`agentbox config set repo ~/code/agentbox`, or export
`AGENTBOX_REPO`); without that, `up`, `update`, `permissions` and `doctor` fail on missing repo files.

## Quickstart

Daily loop: **add → up → in → down**. Exits: `destroy` (instance), `rm` (project).

    agentbox add ~/code/myproject
    agentbox up myproject
    agentbox in myproject
    agentbox down myproject

The first `up` builds the image, which takes a few minutes; later starts take seconds.

## Commands

| Command                                                                                                                                                   | Scope    | What it does                                                                                                                                   |
|-----------------------------------------------------------------------------------------------------------------------------------------------------------|----------|------------------------------------------------------------------------------------------------------------------------------------------------|
| `add <path> [--name n]`                                                                                                                                   | project  | Register a project path (name defaults to folder basename)                                                                                     |
| `rm <name> [--artifacts] [--project]`                                                                                                                     | project  | Unregister; artifacts are kept and `rm` says where — `--artifacts` also deletes them (prompts)                                                 |
| `rename <old> <new>`                                                                                                                                      | project  | Rename a project alias; its artifacts folder follows (instances keep the old name; warned)                                                   |
| `up <project>... [--name x] [--dev\|--no-dev] [--offline\|--no-offline] [--strict\|--no-strict] [--image <tag>] [--port N] [--dry-run] [--print-compose]` | instance | Start (or resume) an instance; `--port` exposes the box's opencode server on localhost for browser access (`0` unpublishes)                    |
| `in <instance> [-- <cmd>...]`                                                                                                                             | instance | Shell into a running instance (alias: `exec`); with `-- <cmd>...` runs that command instead, non-interactively                                 |
| `down <instance>`                                                                                                                                         | instance | Stop it — container removed, data/override/artifacts persist; last logs captured                                                               |
| `destroy <instance> [--force]`                                                                                                                            | instance | Delete the instance and its data (artifacts untouched)                                                                                         |
| `ls [--projects]`                                                                                                                                         | both     | List instances (projects, **image**, status) or registered projects                                                                            |
| `show <instance>`                                                                                                                                         | instance | Print the recorded spec and network posture — projects, image, flags, status, paths                                                            |
| `logs <instance> [-f] [--last]`                                                                                                                           | instance | Show (or follow) container logs; `--last` prints the logs captured at down/destroy                                                             |
| `path artifacts\|instance\|logs\|project [name]`                                                                                                          | host     | Print host paths — `name` required for `instance` and `project`                                                                                |
| `config get [key]` / `config set <key> <value>`                                                                                                           | host     | Show effective paths / persist overrides to `config.yaml`                                                                                      |
| `permissions`                                                                                                                                             | repo     | Regenerate `harness/opencode/*.json` from `permissions.yaml`                                                                                   |
| `doctor`                                                                                                                                                  | all      | Environment health check (docker, compose, repo, registry, sync)                                                                               |
| `clean [--force]`                                                                                                                                         | host     | Remove orphaned instance dirs, orphaned artifacts, empty log dirs, caches (prompts)                                                            |
| `purge [--force] [--image]`                                                                                                                               | host     | Remove every box and **all** host state — registry, artifacts, sessions, config, caches (prompts; `--image` also drops `agentbox:latest`) |
| `update [--all]`                                                                                                                                          | image    | Rebuild the image; `--all` also recreates running instances (preserves recorded flags)                                                         |
| `help` / `version`                                                                                                                                        | —        | Usage / version (`agentbox --version` also works)                                                                                              |

Resuming: re-running `up` on an existing instance keeps its recorded flags.
A plain `up` never drops `--dev`, `--offline`, `--port`, `--strict` or a custom
image; clear them explicitly with `--no-dev`, `--no-offline`, `--port 0`,
`--no-strict` or `--image agentbox:latest`. Re-using an existing instance name
with different projects warns and overwrites the recorded spec.

Two plan views: `up --print-compose` prints the override a start would use and
writes nothing; `up --dry-run` records the instance exactly like a start
would, then stops before docker. A custom `--image` that is not present
locally is pulled, never built; `--strict` refuses to start an image that
fails the repo policy check instead of warning. The base image is never
checked at `up` — `doctor` checks it — and a start checks the image before
it records anything, so a refused `up` leaves the instance as it was.

What each removal keeps:

| Command                    | Removes                                                                      | Keeps                         |
|----------------------------|------------------------------------------------------------------------------|-------------------------------|
| `down <instance>`          | The container                                                                | Sessions, override, artifacts |
| `destroy <instance>`       | The instance and its sessions                                                | Artifacts                     |
| `rm <project>`             | The registration                                                             | Artifacts (and says so)       |
| `rm <project> --artifacts` | The registration and that project's artifacts (prompts)                      | Everything else               |
| `clean`                    | Orphaned instance dirs, orphaned artifacts, empty log dirs, caches (prompts) | Everything registered         |
| `purge`                    | Every box, and all host state                                                | Projects on disk              |

`clean` leaves artifact folders alone while the registry is empty: with no
project registered, every folder would look orphaned, and artifacts are the
one thing agentbox cannot rebuild.

`destroy` and `purge` take the daemon's word for it before deleting what
describes a box: a box that survives its removal stops them, and without a
reachable docker they name the boxes they could not remove — with the command
that removes them — and go on. `clean` does the same for the instances it
sweeps.

## Inside the box

| Path                           | Contents                                                                                              |
|--------------------------------|-------------------------------------------------------------------------------------------------------|
| `/work/<name>`                 | Your registered projects, mounted read-write                                                          |
| `/agentbox/artifacts`          | AI-generated SDLC artifacts (ADRs, plans, reviews)                                                    |
| `~/.config/opencode/`          | Global defaults: skills, agents, commands, permissions — root-owned, so the agent cannot rewrite them |
| `~/.config/opencode/AGENTS.md` | The kit's bootstrap: which skill to load when (root-owned)                                            |
| `~/.config/opencode/opencode.jsonc`, `plugins/` | The other two places opencode reads beside its defaults — a config it merges and code it runs. Both ship sealed: root-owned and empty |
| `/etc/opencode/opencode.json`  | Managed deny floor — projects cannot loosen it                                                        |

Run `opencode` from `/work/<project>` inside the box.

**The shipped kit (agentic SDLC):** one skill per lifecycle stage; durable
output lands in the artifacts area, host-owned actions stay on the host:

| Stage     | Skill       | Produces                                                         |
|-----------|-------------|------------------------------------------------------------------|
| Orient    | `onboard`   | `briefs/` — evidence-cited codebase brief with a fast check      |
| Design    | `design`    | `designs/` — approved designs with acceptance criteria           |
| Plan      | `plan`      | `plans/` — steps, each tied to a criterion and a proof command   |
| Implement | `implement` | commits — one step at a time, test first                         |
| Debug     | `debug`     | `postmortems/` — root causes worth remembering                   |
| Verify    | `verify`    | every completion claim backed by fresh evidence in the reply     |
| Review    | `review`    | `reviews/` — severity-ranked findings and a verdict              |
| Decide    | `adr`       | `adrs/` — architecture decision records                          |
| Handoff   | `handoff`   | `handoffs/` — cold-resume summaries and a reviewer's walkthrough |

The kit is wired in by a root-owned bootstrap file (`harness/opencode/AGENTS.md`)
that opencode loads as global instructions in every session. It maps each
moment to a skill and tells the agent to load that skill with the `skill` tool
before it acts. That is guidance, not enforcement: the box does not check that
the agent followed it. You can also trigger one by name ("use the review skill
on this branch"). The skill it names for arrival is `onboard`: read the brief,
the newest handoff and the active plan, run the brief's fast check, and report
the open work before anything starts. Ceremony scales to the work: a trivial
fix needs no design, plan or review. Every skill has the same shape —
Purpose, When, Rule, Method, Writes, Format, Example, Red flags, Rules — so
writing your own is mostly filling it in.

**You stay accountable.** The kit never approves its own work. Designs and
plans carry an `Approved by:` line and reviews and handoffs a `Reviewed by:`
line, each left empty for a person to fill in. Commits end with two trailers:
`Co-authored-by`, naming the model, which the agent writes, and
`Signed-off-by`, which the person who accepts the work adds. Each plan
declares a risk tier (`docs`, `logic`, `sensitive`) that says how much of the
change to read, and the `verify` skill has the agent name every file it
touched that will run later on your host (git hooks, CI config, scripts).
For an independent pass, a `reviewer` subagent with every write tool denied
reviews a diff without having seen it written. Its shell rules cannot tell
`git diff` not to write a file (`--output=<file>`), which its instructions
forbid — a guardrail, like every prompt.

No commands ship; projects add their own under `.opencode/commands/`.
Releases and publishing are host actions — the kit ends at handoff, and the
kit is original to AgentBox.

**Browser access (no exec needed):** start with `agentbox up proj --port 8080`,
then open `http://localhost:8080`. `opencode serve` runs headlessly inside the
box (cloud `serve` mode starts `opencode --standalone` instead — the same
server behind the TUI), and the port is published on localhost only. For
authenticated access, add `OPENCODE_SERVER_PASSWORD=your-secret` to the global
env (`~/.config/agentbox/env`) or the instance env (`~/.local/share/agentbox/instances/<name>/.env`). Both are
`chmod 600` and
injected via compose `env_file`, so the secret never appears in the compose
override or in `up --print-compose` output. It is still part of the container's
environment, though: `docker inspect <container>` and
`docker exec <container> env` both show it, so treat that output accordingly.

## Host paths (all overridable via `AGENTBOX_*_HOME` env vars)

| Default path                             | Contents                                          |
|------------------------------------------|---------------------------------------------------|
| `~/.config/agentbox/projects.yaml`       | Project registry                                  |
| `~/.config/agentbox/env`                 | Global env vars (compose `env_file`)              |
| `~/.local/share/agentbox/artifacts/`     | Artifacts per project/kind                        |
| `~/.local/share/agentbox/instances/<n>/` | Override compose file, `.env`, `data/` (sessions) |
| `~/.local/state/agentbox/logs/`          | Instance logs                                     |

## Environment

Precedence: image defaults < global (`~/.config/agentbox/env`) < instance (`instances/<n>/.env`) < project
(`<project>/.agentbox/.env`, merged into login
shells by `/etc/profile.d/agentbox-env.sh`; a bare `.env` is NOT merged — it
belongs to the project's own tooling). Secrets live in env files outside the
repo — never baked into the image.

- **Global and instance files** are unrestricted and form the container's own
  environment (visible to `agentbox in`, `agentbox in -- <cmd>`, and `--port`).
  A change applies once `agentbox up` has recreated the box (a plain `up` is
  enough).
- **The project file** (`<project>/.agentbox/.env`) is allow-listed to model
  keys, API tokens, and `OPENCODE_CONFIG_CONTENT` (single-line `KEY=VALUE`;
  matching outer quotes are stripped). Keys outside the allow list — such as
  `OPENCODE_SERVER_PASSWORD`, `HTTP_PROXY`, `PATH`, or `BASH_ENV` — and
  malformed lines are skipped and named in a warning at `agentbox up` and when
  a login shell starts; put other variables in the global or instance env file.
- **Login shells vs `-- <cmd>`**: the project file is read by every new login
  shell (`agentbox in <n>` and `up --port`), whereas `agentbox in <n> -- <cmd>`
  execs `<cmd>` directly without a login shell. In an already-open shell, run
  `source /etc/profile.d/agentbox-env.sh` to refresh it — a true refresh: a
  key removed from the file is unset again, and a key of yours that a project
  overrode returns once the override is gone.
- **A session that is already running** keeps the environment it started
  with. Run `opencode service restart` from a new shell to pick a change up.

Add a `dev` mount set with `up --dev` (read-only: the box sees live edits from
the clone but cannot write back into it), cut networking with `up --offline`,
or preview the compose output with `up --print-compose`. Then `agentbox update`
to rebuild the image. Host paths can be overridden via `AGENTBOX_*` env vars or
persisted with `agentbox config set <key> <value>` (env vars win).

## Security

**Default posture of a fresh box:**

| Area                 | By default                                                                                            |
|----------------------|-------------------------------------------------------------------------------------------------------|
| Host filesystem      | Only the project tree (read-write), the artifacts folder and the instance's `data/` are mounted       |
| In-box defaults      | The generated global config and the shipped kit are root-owned; the agent cannot edit or replace them, nor add a config or plugin beside them |
| Network              | Full outbound access; `up --offline` removes it entirely                                              |
| Published ports      | None; `--port` publishes the opencode server on `127.0.0.1` only                                      |
| Secrets              | API keys from the env files are inside the box, where the agent can read them                         |
| Destructive commands | A deny floor blocks the obvious ones; reads and listed read-only commands run, everything else asks   |
| Docker               | No socket, non-root user, `cap_drop: ALL`, `no-new-privileges`                                        |

- The box is a container boundary, not a virtual machine: it protects the host
  from the agent, and it does not make the agent trustworthy inside the box
- Non-root user, `cap_drop: ALL`, `no-new-privileges`, no docker socket
- Secret-bearing env files (global and per-instance) are created `0600`
- Deny floor (rm -rf, sudo, docker, pipe-to-shell, ...) baked into managed config
  at `/etc/opencode/` — highest precedence, unoverridable by projects
- **Prompts are a guardrail, not a boundary.** The "ask" layer matches command
  text and can be routed around, and a project's own config is applied after
  the global rules, so the repository decides what asks (see Project
  overrides). The container is what protects the host
- The agent cannot rewrite its own defaults: the generated global config, the
  bootstrap file and the shipped skills/agents/commands are root-owned in the
  image, and so is every directory on the way to them — `~`, `~/.config` and
  the kit directories are root-owned with the sticky bit, so nothing on the
  way can be moved aside and replaced. The two slots opencode reads beside
  them are sealed the same way:
  `opencode.jsonc`, which it merges over the global config, ships as a
  root-owned empty placeholder, and `plugins/`, whose code it runs, as a
  root-owned empty directory. `--dev` mounts the clone's kit read-only: a box
  can neither grant itself permissions nor write instructions into a later
  image. A guardrail, not a boundary: a project's own config and plugins
  have the last word on what asks and what runs, and the agent chooses the
  `HOME` opencode starts with. Images that hand the kit, or a directory on
  the way to it, back to the agent are warned about at `up` (refused with
  `--strict`) and by `agentbox doctor`
- **The image is the trust boundary**: the floor travels with images derived
  `FROM agentbox:latest`. Instances started from any other image are probed
  for the floor and warned about when it is absent — the operator's choice is
  respected (you can always `docker run` anything yourself), but agentbox
  never lets it pass silently. `up --strict` turns those warnings into a
  refusal
- Unattended runs fail closed: `agentbox-run` refuses to start when the deny
  floor is missing or empty, because nobody is watching to read a warning
- What the box edits, you run later. The project tree is your real working
  tree, so the agent can change files that execute implicitly — git hooks, CI
  config, `Makefile` and `package.json` scripts, `.agentbox/.env`. Some of
  them do not show in `git diff` (hooks live under `.git/`). The `verify`
  skill has the agent name each one it touched; check them before running
  anything on the host
- On the host, `artifacts/` and each instance's `data/` are world-writable: the
  box's `dev` user (uid 1001) must be able to write them whatever your own uid
  is, which means any local user can write there too
- Honest boundary: writes outside mounted paths are ephemeral and vanish when the
  container is recreated; pattern-based deny lists are a guardrail, not a sandbox
  guarantee
- opencode's update notice is switched off in the generated global config
  (`autoupdate: false`), and the binary lives under a root-owned directory,
  so `/update` cannot replace it from inside the box. opencode's own
  telemetry is upstream behaviour that this project does not audit

**If artifacts matter to you, back up `$AGENTBOX_DATA_HOME/artifacts` — nothing
else does.**

## Troubleshooting

`agentbox doctor` exits 1 and names the failing check. This is what each one
means and how to fix it:

| Check                             | It fails when                                                                            | Fix                                                                                           |
|-----------------------------------|------------------------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------|
| `docker binary`                   | `docker` is not on `PATH`                                                                | Install Docker                                                                                |
| `docker daemon`                   | The daemon is not running                                                                | Start Docker                                                                                  |
| `docker compose v2`               | The compose plugin is missing                                                            | Install the compose plugin                                                                    |
| `repo files`                      | A file agentbox needs is missing from the clone                                          | Restore it in the clone                                                                       |
| `compose isolation settings`      | `compose.yaml` lost `cap_drop` or `no-new-privileges`                                    | Restore them                                                                                  |
| `dockerfile security lines`       | The `Dockerfile` lost a security line — the floor, bootstrap or sibling-config copy, the `dev` ownership, the root-owned home, config or plugins dir, the sticky bit, or `USER dev` | Restore them                                                                                  |
| `permissions <-> harness in sync` | `harness/opencode/*.json` differ from `permissions.yaml`                                 | `agentbox permissions`                                                                        |
| `base image floor in sync`        | The built image disagrees with the repo policy, lets the agent write or move aside its own defaults, leaves the sibling-config or plugins slot open, or could not be probed | `agentbox update`, then `up` again; an image without `sh` or `mv` cannot be probed, give it one      |
| `base image env script in sync`   | `/etc/profile.d/agentbox-env.sh` in the built image is missing or differs from `scripts/agentbox-env.sh` | `agentbox update`, then `up` again                                                            |
| `registry parseable`              | A line of `projects.yaml` is not `name: /abs/path`                                       | Fix the line the check names                                                                  |
| `registered paths`                | A registered project folder no longer exists                                             | Move it back, or `agentbox rm <name>`                                                         |
| `instance overrides`              | An instance folder lost its `projects` file or its override                              | `agentbox clean` removes half-created instances; `agentbox up <name>` regenerates an override |
| `config.yaml`                     | `config.yaml` holds an unknown key                                                       | Remove the key (`config_home` is env-only: `AGENTBOX_CONFIG_HOME`)                            |
| `env file permissions`            | An env file is not `0600`                                                                | `chmod 600 <file>`                                                                            |

Other messages you may meet:

| Message                                                        | Meaning                                                                         |
|----------------------------------------------------------------|---------------------------------------------------------------------------------|
| `docker not found — this command requires Docker`              | Install Docker, or use a dockerless view (`up --dry-run`, `up --print-compose`) |
| `project '<name>' is not registered`                           | `agentbox add <path>` first                                                     |
| `path no longer exists`                                        | The registered folder moved; re-add it                                          |
| `invalid project name ... pick one with: --name <name>`        | The folder name cannot be a project name; choose one                            |
| `image '<tag>' is not present locally and could not be pulled` | Build or pull the image first; it is never built under that name                |
| `image does not meet the repo policy (strict mode)`            | `up --strict` refused the image; rebuild it from the current base               |
| `registry is empty — not removing them by guesswork`           | `clean` will not sweep artifacts while no project is registered                 |
| `artifacts moved to <path>`                                     | `rename` carried the project's artifacts to the new name                         |
| `docker is unreachable — the boxes of N instance(s) were not removed` | `purge` ran without docker; if those boxes exist, remove them with the command it prints |
| `could not remove agentbox-<name> — no host state was deleted`  | A container survived `purge`; remove it by hand and run `purge` again            |
| `could not be probed for agent-writable defaults`               | The image has no `sh` for the probe, or docker failed; `--strict` refuses it     |
| `<path> is not UTF-8 text`                                      | A state file cannot be read; fix or remove it                                    |
| `could not move artifacts from <a> to <b> — nothing renamed (<reason>)` | `rename` refused: the artifacts folder and the registry stay as they were     |
| `could not remove agentbox-<name> — instance not destroyed`     | A container survived `destroy`; remove it by hand and run `destroy` again       |
| `could not remove agentbox-<name> — orphaned instance dir ... kept` | A container survived `clean`; remove it by hand and run `clean` again       |
| `docker is unreachable — the box of instance '<name>' was not removed` | `destroy` or `clean` ran without docker; if that box exists, remove it with the command it prints |
| `docker is unreachable — image agentbox:latest was not removed` | `purge --image` ran without docker; remove the image with the command it prints |
| `skipped key(s) outside the allow list: ...`                   | `<project>/.agentbox/.env` contains keys outside the allow list; move them to `~/.config/agentbox/env` or the instance `.env` |
| `ignored malformed line(s): ... (expected KEY=VALUE)`          | `<project>/.agentbox/.env` has lines that are not single-line `KEY=VALUE` (e.g. `export ...` or multiline JSON); fix them |

## Known limitations

- Same project mounted in two running instances = two agents editing one working
  tree; artifacts folders are shared the same way (append-style docs cope fine).
  To run two agents on one repo, give each its own copy: `git clone` the
  project into a second folder and `agentbox add` that folder. Use `git clone`,
  not `git worktree` — a worktree's `.git` points back at the main checkout by
  host path, which does not exist inside the box, so git reports "not a git
  repository"
- The box user is `dev`, uid 1001 (the base image's `node` user holds 1000). On
  a native Linux Docker host where your account has a different uid, the box
  cannot write your project files and git reports "dubious ownership"
- All instances share the mutable `agentbox:latest` image; running containers
  keep the old image until recreated (`update --all` does it for you)
- The `agentbox` image tag may collide with unrelated same-named tools if you
  use them too; rename via `image:` in `compose.yaml` if that bites
- Linux/macOS hosts only (paths with `:` are rejected at `add`)
- On macOS, edits made on the host do not wake watchers inside the box;
  edits made inside the box work normally

## Cloud (ECS/EKS)

The image is self-configuring — a task or service needs only a command and env
vars (no CLI, no bind mounts, no host state). Override the default command with
`agentbox-run`:

    # task mode: clone a repo, run the agent, exit when done
    docker run --rm \
      -e OPENCODE_CONFIG_CONTENT=... \
      -e AGENTBOX_PROJECT_URL=git@github.com:you/repo \
      -e AGENTBOX_TASK="fix the failing tests" \
      agentbox agentbox-run

    # serve mode: start the background service + TUI (v2 central process; pair from inside for web access)
    docker run -it \
      -e OPENAI_API_KEY=... \
      -e AGENTBOX_PROJECT_URL=git@github.com:you/repo \
      -e AGENTBOX_MODE=serve \
      agentbox agentbox-run

| Env var                 | Meaning                                                                                 |
|-------------------------|-----------------------------------------------------------------------------------------|
| `AGENTBOX_MODE`         | `task` (default) \| `serve` \| `shell`                                                  |
| `AGENTBOX_PROJECT_URL`  | git URL cloned into `/work/<name>` (skipped if unset — use a mounted workspace instead) |
| `AGENTBOX_PROJECT_REF`  | Optional branch/tag to clone                                                            |
| `AGENTBOX_PROJECT_NAME` | Optional workspace name (defaults to repo basename)                                     |
| `AGENTBOX_TASK`         | The prompt for `opencode run` (required in task mode)                                   |
| `AGENTBOX_FLOOR_FILE`   | Where the entrypoint looks for the deny floor (default `/etc/opencode/opencode.json`)   |

Model keys and git credentials flow through env as usual; the permission deny
floor is baked into the image and travels with it. `agentbox-run` fails closed:
an unknown `AGENTBOX_MODE` is rejected before anything is cloned, and a missing
or empty deny floor refuses to start, because nobody is watching an unattended
run to read a warning. These commands run **identically on your machine** —
local docker fully validates the cloud contract (`tests/acceptance/acceptance-docker.sh` includes the cloud-shaped
checks);
ECS/EKS only wrap it in scheduling and networking. Local interactive use is
unchanged — the default CMD stays `sleep infinity`.

## Project overrides

Everything the harness reads can be overridden per project — same names shadow
the box defaults (the baked deny floor always wins):

| What           | Where in the project               | Notes                                                                                                                                                                                                                                                                                                                            |
|----------------|------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Skills         | `.opencode/skills/<name>/SKILL.md` | shadows global skills                                                                                                                                                                                                                                                                                                            |
| Commands       | `.opencode/commands/<name>.md`     | `/name` in the TUI; can even override built-ins                                                                                                                                                                                                                                                                                  |
| Agents         | `.opencode/agents/<name>.md`       | `@name` subagents, `Tab` primaries; their permission rules are applied after the global ones, like any project rule                                                                                                                                                                                                              |
| Harness config | `opencode.json`                    | models, `"mcp": {...}`, permissions — **a project rule has the last word**: it can loosen what asks as well as tighten it. Only the deny floor holds                                                                                                                                                                             |
| Env vars       | `.agentbox/.env`                   | merged into login shells (single-line `KEY=VALUE`, matching outer quotes stripped). Model keys, API tokens, and `OPENCODE_CONFIG_CONTENT` are taken: `OPENCODE_CONFIG_CONTENT`, names under a provider prefix (`OPENAI_`, `ANTHROPIC_`, `AWS_`, ...), or names ending in `_API_KEY`, `_TOKEN`, `_SECRET`. Everything else, including `PATH` and `BASH_ENV`, is skipped and named in a warning at `agentbox up` and when a login shell starts — the list lives in `scripts/agentbox-env.sh`. Note that `OPENCODE_CONFIG_CONTENT` replaces (does not merge with) any value set in global/instance env. A bare `.env` is never merged |
| Artifacts      | `.agentbox/` directory             | artifact skills write in-project instead of the host artifacts root                                                                                                                                                                                                                                                              |

Opening a repository is therefore an act of trust in its config: a project
can switch off its own prompts. For a repository you do not control, read
its `opencode.json`, `.opencode/` directory and `.agentbox/.env` before the
first session; `opencode debug config` inside the box lists every config
source that was loaded.

Verify inside a box: `opencode debug agents` lists loaded agents,
`opencode mcp list` shows MCP servers, and typing `/` in the TUI lists
commands.

## MCP servers

Two layers, both v2-native (every MCP tool asks by default — no rule
matches → ask):

- **Project** — define servers in the project's `opencode.json` under
  `"mcp.servers"` (local: `command`; remote: `url` + headers). Applies only
  in that project's boxes; versioned with the project code. Verify with
  `opencode mcp list` inside a box.
- **Box-global** — drop one `<name>.json` per server into the repo's `mcp/`
  dir, then `agentbox permissions && agentbox update`. The generator bakes
  them into `global.json` under `mcp.servers`; every box gets them.
- **Coexistence**: both layers merge; a project definition overrides a
  same-named global server

`harness/opencode/floor.json` and `global.json` are **generated** from
`permissions.yaml` (plus `mcp/*.json`) by `agentbox permissions` — never
hand-edit them; the sync test and `agentbox doctor` flag any drift. The
`AGENTS.md` beside them is hand-written: the kit's bootstrap. So is
`sibling.jsonc`: the empty placeholder baked as `~/.config/opencode/opencode.jsonc`.

## Extending the image

Two supported paths (instances always consume **built images** — there is
deliberately no `up --dockerfile`: cloud orchestrators can't build from
recipes, and building stays owned by `update`):

1. **Edit your clone** (bakes into the image): add skills/agents/commands,
   adjust `permissions.yaml` (then run `agentbox permissions`), add packages
   to the `Dockerfile` — then `agentbox update` rebuilds.
2. **Derive a custom image** without touching the repo:

       FROM agentbox:latest
       USER root
       RUN apt-get update && apt-get install -y ffmpeg
       USER dev

       docker build -t mybox . && agentbox up proj --image mybox

   The base ends as `USER dev` — run install steps as `root`, then return to
   `dev`, and hand anything `root` wrote under `/home/dev` back to it (`chown dev:dev` on those specific paths) or the
   box's agent hits
   permission walls at runtime. Never blanket `chown -R dev:dev /home/dev`,
   and do not chown these even one by one: `~` and `~/.config`, and
   `~/.config/opencode`, `~/.claude` and `~/.agents` are root-owned on
   purpose (the agent must not move its own defaults aside, nor rewrite
   them), as are `~/.config/opencode/plugins` and the `opencode.jsonc`
   beside the global config. Dotfiles need none of that: `~` and `~/.config`
   are world-writable, so a permission wall there is not fixed by a chown.
   An image that hands any of them back to the agent is warned about at `up`
   and refused with `--strict`.

   The image choice is recorded per instance (resume and `update --all` keep
   it; pass `--image agentbox:latest` to reset). The `AGENTBOX_IMAGE` env var
   is the creation-time default when the flag is omitted. An image that is
   not present locally is pulled, never built — compose would otherwise build
   the repo's own image and tag it with the requested name. `COPY` into the
   skills/agents/commands dirs merges with the baked set; the deny floor and
   generated configs travel with the base. Do not overwrite
   `~/.config/opencode/opencode.json` (it is generated — extend through
   `permissions.yaml` and `mcp/` instead). `update` always rebuilds and tags
   the base `agentbox:latest` — after an `update`, re-run your `docker build`
   to pick up the new base. To refuse a derived image that drifted from the
   repo policy instead of merely warning, start it with `up --strict`.

The opencode version is pinned in three places — `compose.yaml` (the build
argument's default), the `Dockerfile` and `docker/dev/Dockerfile` — and a unit
test keeps them equal, so CI tests the binary the image ships. To try another
version: `OPENCODE_VERSION=2.x.y agentbox update`.

## Development

Development happens in a bootstrap dev container, deliberately outside the
product — agentbox cannot host its own development (its deny floor blocks
`docker`, and a bootstrap must not depend on the thing it builds):

- `docker/dev/` + `docker-compose.yml` — the dev workstation: python 3.14,
  uv, opencode, and a nested docker daemon, so the full docker acceptance
  loop runs inside it (`make up`, then `make shell`). It runs `privileged`
  because the nested daemon needs it — use it only on a machine you trust
- `compose.yaml` — the product's build config, consumed only by
  `agentbox update` and instance compose projects; it never describes the
  dev container

The dev CLI is a stdlib-only Python package (`agentbox/`) behind a thin
executable shim (`cli/agentbox`). Dev tooling lives in `pyproject.toml`
(uv-native):

    uv sync                             # editable install + dev tools
    make test                           # ruff + pytest + all acceptance (docker loop included)
    make lint test-unit                 # fast loop, no docker needed
    make test-acceptance-core           # dockerless core lifecycle
    make test-acceptance-utilities      # dockerless utility commands
    make test-acceptance-docker         # full docker loop (in-dev or on a docker host)

CI (`.github/workflows/ci.yml`) runs the same gates on every PR and push to
main — the fast job covers lint/unit/dockerless acceptance on Python 3.10 (the
supported floor) and 3.14 (the dev container's version), the docker job
runs the full loop and rebuilds the image from the tree first; together they
are exactly `make test`, so CI and the local gate cannot drift apart.

The nested daemon stores images in the `dind-storage` volume (survives
`make down`); its log is at `/var/log/dockerd.log` inside the container.

## Removing everything

`make uninstall` removes only the CLI symlink. `agentbox purge` removes
every box — a box that survives its removal stops the purge, and without a
reachable docker it names the ones it left — then removes all
host state (`~/.config/agentbox`, `~/.local/share/agentbox`,
`~/.local/state/agentbox`, `~/.cache/agentbox` — registry, artifacts,
sessions, config) after listing what it found and prompting; `--image` also
removes the `agentbox:latest` docker image. It refuses paths it considers
unsafe to delete (home, `/`, top-level dirs). Projects on disk are never
touched.
