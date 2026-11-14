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

    git clone <this-repo> && cd agentbox
    make install        # symlinks cli/agentbox into ~/.local/bin and seeds
                        # ~/.config/agentbox/env from env.example (kept if present)
    $EDITOR ~/.config/agentbox/env   # add your API keys
    agentbox doctor

Alternatively, install as a package with `uv tool install .` from the clone —
the env file then seeds on your first command.

## Quickstart

Daily loop: **add → up → in → down**. Exits: `destroy` (instance), `rm` (project).

    agentbox add ~/code/myproject
    agentbox up myproject
    agentbox in myproject
    agentbox down myproject

## Commands

| Command                                                                                                                           | Scope    | What it does                                                                                                                |
|-----------------------------------------------------------------------------------------------------------------------------------|----------|-----------------------------------------------------------------------------------------------------------------------------|
| `add <path> [--name n]`                                                                                                           | project  | Register a project path (name defaults to folder basename)                                                                  |
| `rm <name> [--artifacts] [--project]`                                                                                             | project  | Unregister; `--artifacts` also deletes its artifacts (prompts)                                                              |
| `rename <old> <new>`                                                                                                              | project  | Rename a project alias (instances/artifacts keep old names; warned)                                                         |
| `up <project>... [--name x] [--dev\|--no-dev] [--offline\|--no-offline] [--image <tag>] [--port N] [--dry-run] [--print-compose]` | instance | Start (or resume) an instance; `--port` exposes the box's opencode server for browser access (`0` unpublishes)              |
| `in <instance> [-- <cmd>...]`                                                                                                      | instance | Shell into a running instance (alias: `exec`); with `-- <cmd>...` runs that command instead, non-interactively                |
| `down <instance>`                                                                                                                 | instance | Stop it — container removed, data/override/artifacts persist; last logs captured                                            |
| `destroy <instance> [--force]`                                                                                                    | instance | Delete the instance and its data (artifacts untouched)                                                                      |
| `ls [--projects]`                                                                                                                 | both     | List instances (projects, **image**, status) or registered projects                                                         |
| `show <instance>`                                                                                                                 | instance | Print the recorded spec — projects, image, dev/offline flags, status, paths                                                 |
| `logs <instance> [-f] [--last]`                                                                                                   | instance | Show (or follow) container logs; `--last` prints the logs captured at down/destroy                                          |
| `path artifacts\|instance\|logs\|project [name]`                                                                                  | host     | Print host paths — `name` required for `instance` and `project`                                                             |
| `config get [key]` / `config set <key> <value>`                                                                                   | host     | Show effective paths / persist overrides to `config.yaml`                                                                   |
| `permissions`                                                                                                                     | repo     | Regenerate `harness/opencode/*.json` from `permissions.yaml`                                                                |
| `doctor`                                                                                                                          | all      | Environment health check (docker, compose, repo, registry, sync)                                                            |
| `clean [--force]`                                                                                                                 | host     | Remove orphaned instance dirs, empty log dirs, caches                                                                       |
| `purge [--force] [--image]`                                                                                                       | host     | Remove **all** host state — registry, artifacts, sessions, config, caches (prompts; `--image` also drops `agentbox:latest`) |
| `update [--all]`                                                                                                                  | image    | Rebuild the image; `--all` also recreates running instances (preserves recorded flags)                                      |
| `help` / `version`                                                                                                                | —        | Usage / version (`agentbox --version` also works)                                                                           |

Resuming: re-running `up` on an existing instance keeps its recorded flags —
`--dev`, `--offline`, `--port` and the image persist exactly like the spec.
Clear them explicitly with `--no-dev`, `--no-offline`, `--port 0`, or
`--image agentbox:latest`. Re-using an existing instance name with different
projects warns and overwrites the recorded spec.

## Inside the box

| Path                          | Contents                                               |
|-------------------------------|--------------------------------------------------------|
| `/work/<name>`                | Your registered projects, mounted read-write           |
| `/agentbox/artifacts`         | AI-generated SDLC artifacts (ADRs, plans, reviews)     |
| `~/.config/opencode/`         | Global defaults: skills, agents, commands, permissions |
| `/etc/opencode/opencode.json` | Managed deny floor — projects cannot loosen it         |

Run `opencode` from `/work/<project>` inside the box.

**The shipped kit (agentic SDLC):** one skill per lifecycle stage; durable
output lands in the artifacts area, host-owned actions stay on the host:

| Stage   | Skill     | Produces                                                     |
|---------|-----------|--------------------------------------------------------------|
| Orient  | `onboard` | `briefs/` — evidence-cited codebase brief                    |
| Design  | `design`  | `designs/` — approved design docs (approaches + trade-offs)  |
| Plan    | `plan`    | `plans/` — steps, each with a verification command           |
| Debug   | `debug`   | `postmortems/` — root causes worth remembering               |
| Verify  | `verify`  | every completion claim backed by fresh evidence in the reply |
| Review  | `review`  | `reviews/` — severity-ranked findings                        |
| Decide  | `adr`     | `adrs/` — architecture decision records                      |
| Handoff | `handoff` | `handoffs/` — cold-resume session summaries                  |

Skills fire on their own when the moment matches — the agent sees each
skill's description and loads it — or trigger one by name ("use the review
skill on this branch"). `onboard` runs on every arrival: it reads the brief,
the newest handoff, and the active plan, and reports the open work before
anything starts. No commands ship; projects add their own under
`.opencode/commands/`. Releases and publishing are host actions — the kit
ends at handoff, and the kit is original to AgentBox.

**Browser access (no exec needed):** start with `agentbox up proj --port 8080`,
then open `http://localhost:8080` — `opencode serve` runs headlessly inside the
box (cloud `serve` mode starts `opencode --standalone` instead — the same
server behind the TUI). For authenticated access, add `OPENCODE_SERVER_PASSWORD=your-secret` to
the global env (`~/.config/agentbox/env`) or the instance env (`~/.local/share/agentbox/instances/<name>/.env`) — both
are `chmod 600` and
injected via compose `env_file`, so the secret never appears in the compose
override or `docker inspect` output.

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
(`<project>/.agentbox/.env`, merged into
login shells by `/etc/profile.d/agentbox-env.sh`; a bare `.env` is NOT
merged — it belongs to the project's own tooling). Secrets live in env files outside the repo — never baked into the
image.
Add a `dev` mount set with `up --dev`, cut networking with `up --offline`, or
preview the compose output with `up --print-compose`. Then `agentbox update` to
rebuild the image. Host paths can be overridden via `AGENTBOX_*` env vars or
persisted with `agentbox config set <key> <value>` (env vars win).

## Security

- Non-root user, `cap_drop: ALL`, `no-new-privileges`, no docker socket
- opencode's update checks are off in the managed config
  (`"update": "disable"` at `/etc/opencode/` — system level, projects cannot
  override); the shipped binary carries no telemetry endpoints
- Secret-bearing env files (global and per-instance) are created `0600`
- Deny floor (rm -rf, sudo, docker, pipe-to-shell, ...) baked into managed config
  at `/etc/opencode/` — highest precedence, unoverridable by projects
- **The image is the trust boundary**: the floor travels with images derived
  `FROM agentbox:latest`. Instances started from any other image are probed
  for the floor and warned about when it is absent — the operator's choice is
  respected (you can always `docker run` anything yourself), but agentbox
  never lets it pass silently
- Honest boundary: writes outside mounted paths are ephemeral and vanish when the
  container is recreated; pattern-based deny lists are a guardrail, not a sandbox
  guarantee

**If artifacts matter to you, back up `$AGENTBOX_DATA_HOME/artifacts` — nothing
else does.**

## Known limitations

- Same project mounted in two running instances = two agents editing one working
  tree; artifacts folders are shared the same way (append-style docs cope fine)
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

Model keys and git credentials flow through env as usual; the permission deny
floor is baked into the image and travels with it. These commands run **identically on your machine** — local docker
fully validates the cloud
contract (`tests/acceptance/acceptance-docker.sh` includes the cloud-shaped
checks); ECS/EKS only wrap it in scheduling and networking. Local interactive
use is unchanged — the default CMD stays `sleep infinity`.

## Project overrides

Everything the harness reads can be overridden per project — same names shadow
the box defaults (the baked deny floor always wins):

| What           | Where in the project               | Notes                                                                                                                                    |
|----------------|------------------------------------|------------------------------------------------------------------------------------------------------------------------------------------|
| Skills         | `.opencode/skills/<name>/SKILL.md` | shadows global skills                                                                                                                    |
| Commands       | `.opencode/commands/<name>.md`     | `/name` in the TUI; can even override built-ins                                                                                          |
| Agents         | `.opencode/agents/<name>.md`       | `@name` subagents, `Tab` primaries                                                                                                       |
| Harness config | `opencode.json`                    | permissions (tighten only), models, `"mcp": {...}`                                                                                       |
| Env vars       | `.agentbox/.env`                   | merged into login shells (explicit opt-in; bare `.env` is not merged; reserved keys like `PATH`, `LD_PRELOAD`, `PYTHONHOME` are skipped) |
| Artifacts      | `.agentbox/` directory             | artifact skills write in-project instead of the host artifacts root                                                                      |

Verify inside a box: `opencode agent list` shows loaded agents; typing `/` in
the TUI lists commands.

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
hand-edit them; the sync test and `agentbox doctor` flag any drift.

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
   `dev`, and hand anything `root` wrote under `/home/dev` back to it
   (`chown -R dev:dev /home/dev`) or the box's agent hits permission walls
   at runtime.

   The image choice is recorded per instance (resume and `update --all` keep
   it; pass `--image agentbox:latest` to reset). The `AGENTBOX_IMAGE` env var
   is the creation-time default when the flag is omitted. `COPY` into the
   skills/agents/commands dirs merges with the baked set; the deny floor and
   generated configs travel with the base. Do not overwrite
   `~/.config/opencode/opencode.json` (it is generated — extend through
   `permissions.yaml` and `mcp/` instead). `update` always rebuilds and tags
   the base `agentbox:latest` — after an `update`, re-run your `docker build`
   to pick up the new base.

## Development

Development happens in a bootstrap dev container, deliberately outside the
product — agentbox cannot host its own development (its deny floor blocks
`docker`, and a bootstrap must not depend on the thing it builds):

- `docker/dev/` + `docker-compose.yml` — the dev workstation: python 3.14,
  uv, opencode, and a nested docker daemon, so the full docker acceptance
  loop runs inside it (`make up`, then `make shell`)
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
main — the fast job covers lint/unit/dockerless acceptance, the docker job
runs the full loop; together they are exactly `make test`, so CI and the
local gate cannot drift apart.

The nested daemon stores images in the `dind-storage` volume (survives
`make down`); its log is at `/var/log/dockerd.log` inside the container.

## Removing everything

`make uninstall` removes only the CLI symlink. `agentbox purge` removes all
host state (`~/.config/agentbox`, `~/.local/share/agentbox`,
`~/.local/state/agentbox`, `~/.cache/agentbox` — registry, artifacts,
sessions, config) after listing what it found and prompting; `--image` also
removes the `agentbox:latest` docker image. It refuses paths it considers
unsafe to delete (home, `/`, top-level dirs). Projects on disk are never
touched.
