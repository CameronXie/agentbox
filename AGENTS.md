# AGENTS.md

Guidance for AI coding agents (and humans) working in this repo.

## What this is

AgentBox — a host-side CLI that orchestrates Docker sandboxes for AI coding
agents. The product is the `agentbox/` Python package behind a thin `cli/agentbox`
shim, plus the Docker/compose/harness files. The CLI runs **on the host**, never
inside the box, and must stay stdlib-only.

## Commands

- `uv sync` — dev environment (editable install + pytest, ruff, pytest-cov)
- `make test` — lint + unit tests (with coverage) + all acceptance (docker loop
  included — run in the dev container or on a docker host)
- `make lint test-unit` — fast loop without docker
- `uv run pytest tests/unit -q` — unit tests only
- `bash tests/acceptance/acceptance.sh` — dockerless acceptance (core lifecycle)
- `bash tests/acceptance/acceptance-utilities.sh` — dockerless acceptance (utility commands)
- `bash tests/acceptance/acceptance-docker.sh` — full docker loop (host only)
- `uv run ruff check agentbox tests` and `uv run mypy` — lint and strict
  type check; fix both before committing (`make lint` runs them)
- `make up` / `make shell` — bootstrap dev container (nested docker daemon
  inside; the docker acceptance loop runs in it)

## Code style

- Runtime dependencies in the `agentbox` package are **forbidden** (stdlib only);
  dev-only tooling belongs in pyproject `[dependency-groups]`
- Python >= 3.10 — no 3.11+ syntax (ruff `target-version` enforces)
- Every module gets a short docstring (at most a few lines) stating its role
  in the layering; public and non-obvious functions get one stating the *contract*
  (guarantees, None semantics, why the rule exists) — never a retelling of
  the code. Inline comments cover non-obvious invariants or workarounds
  only, explain **why**, and link the reason (issue, doc). No
  commented-out code, no TODO/FIXME noise, no phase or plan references
- Structure for readability: guard clauses and early returns over nesting,
  comprehensions when a loop only builds a collection, one purpose per
  function, extract a helper when a block needs naming. Mechanical style
  lives in ruff, not prose: `SIM`/`C901`/`RET`/`C4`/`PERF`; `make lint` is
  the arbiter
- Module layout, top to bottom: docstring → imports → module constants →
  classes → functions (leaf helpers before the functions that compose
  them) → private helpers. Constants first because extend-by-data makes
  them the API surface; classes before functions because types precede
  the operations on them
- All parameters carry type hints, generics included — including stdlib
  private-named types when they are the real type, referenced once behind a
  clean alias (the string alias `SubParsers` in `commands/__init__`: its
  runtime class is not subscriptable); `cls` is the one exception (type
  checkers infer it). mypy in strict mode holds the line
- Extend by adding data, not branches: a command registers in its domain
  module, an up-flag is an InstanceSpec field, a doctor check appends to
  its data-source group, a harness is a profile module
- Handlers are thin: pure helpers resolve what to print, the handler
  prints at the edge. Raw data output (path/config/ls/show) is unprefixed
  for scripts; `info`/`warn` are the prefixed message contracts
- A discriminator branch selects either responsibilities or variants —
  never re-derives what argparse already decided. Responsibilities
  (different side effects) split into handlers dispatched per sub-action
  (`config get`/`set` via `set_defaults`); variants (same verb, different
  data) stay one function, and where variants appear in the grammar the
  dispatch table is the single source (`PATH_TARGETS` →
  `choices=sorted(PATH_TARGETS)`)
- Output is print — no logging framework, no levels. The level separation
  is the four presentation contracts (`info`, `warn`, stderr errors,
  unprefixed data), each with a fixed destination. Debug detail is opt-in
  views (`--dry-run`, `--print-compose`, `logs --last`), not a logger
- Env vars are read once at the composition root: `Paths.from_env` for
  paths, `build_app` for `AGENTBOX_IMAGE`. Nothing below reads
  `os.environ`
- Docker acts on `ComposeProject` objects — never loose `(paths,
  instance)` pairs. Error translation stays in the adapter: the subprocess
  boundary owns FileNotFoundError → AgentBoxError
- Below `commands/`, parameters stay narrow (docker, repo) — never App
- No Protocol/ABC until a second implementation exists (rule of three);
  documented conventions are the interfaces until then
- Checks detect; docs remediate. A check verifies the real thing (not a
  proxy), reports the requirement and the observed fact, and nothing more.
  Remediation and platform guidance belong in the README. Comments hold
  the same boundary: their subject, nothing beyond it
- Errors: logic raises `AgentBoxError` (or a subclass); only `main()`
  prints and returns an exit code — never `sys.exit` deep in logic
- Three entry points own execution: `cli/agentbox` (executable shim),
  `agentbox/__main__.py` (module form), and the installed
  `[project.scripts]` wrapper. `cli.py` is a library module — imported,
  never executed; no `__main__` guards below the two entry-point files
- Layering, machine-checked by `tests/unit/test_layering.py` (imports
  point down, docker is the only subprocess module, env reads only at the
  composition root): `errors`/`spec`/`config` → `validation`/`registry`/
  `mcp`/`compose` → `instances`/`docker` → `harness/` → `permissions` →
  `app` → `doctor` → `commands/` (handlers + grammar per domain) → `cli`
  (dispatch only)
- User-facing messages print as `agentbox: <message>`; acceptance scripts
  assert them — grep `tests/acceptance/` before changing one

## Test style

- Unit tests (`tests/unit`): pytest, fast, hermetic — no docker (a test that
  reaches the real client fails — `conftest.py`), no network, no real HOME;
  inject `Paths` built from `tmp_path` and `FakeDocker` (`build_app(docker=…)`,
  or `main(docker=…)` on the dispatch path)
- Prefer table-driven tests: `@pytest.mark.parametrize` over near-duplicate test
  functions
- Acceptance (`tests/acceptance/*.sh`) stays bash on purpose: it exercises the
  real executable as a black box (exit codes, stdin, `--` passthrough)
- `harness/opencode/floor.json` and `global.json` are generated outputs of `permissions.yaml`
  (plus `mcp/*.json`) — never hand-edit them; regenerate with
  `agentbox permissions`. Sync is enforced by `test_harness_sync.py` and
  checked by `agentbox doctor`

## Commit messages

Conventional Commits: `type(scope): summary` — types `feat fix docs refactor
test chore build`, scope optional (`cli`, `docker`, `tests`, `docs`).
Examples: `feat(cli): add doctor command`, `fix(update): preserve --dev on recreate`.

## Versioning

The version lives in two places — `pyproject.toml` (static, for build and
release tooling) and `agentbox/__init__.py` (`__version__`, the runtime
source) — and a unit test guards their drift via installed package metadata.
Never read the version at runtime from pyproject or package metadata: the
clone-and-symlink install path has neither. Release automation
(release-please, once the repo is on GitHub) keeps both files in sync
automatically — its python strategy rewrites pyproject and the package
`__init__.py` — plus CHANGELOG.md from conventional commits.

## Constraints

- This file states rules and decisions, declaratively — an entry never
  answers a question or explains how something came to be; a reason
  appears only as a brief clause when the rule is otherwise arbitrary
- Never commit `.env` or secrets; it is gitignored — keep it that way
- The shipped kit is one skill per SDLC stage (`onboard`, `design`, `plan`,
  `implement`, `debug`, `verify`, `review`, `adr`, `handoff`) plus two
  companions — the bootstrap `harness/opencode/AGENTS.md`, which names the
  skill for each moment, and the read-only `reviewer` subagent in `agents/`
  — and no shipped commands (never shadow harness built-ins): durable output
  goes to an artifacts kind, host-side actions (releases, publishing) get
  no skill, approval and sign-off lines are a person's to fill — never add
  a skill without a stage, and keep the section skeleton
  `tests/unit/test_skills.py` enforces
- The bootstrap dev container (`docker/dev` + `docker-compose.yml`) is
  deliberately outside the product — agentbox cannot host its own development
  (the deny floor blocks docker; a bootstrap must not depend on the thing it
  builds). dockerd runs inside it (`--storage-driver=vfs`, images in the
  `dind-storage` volume), so `acceptance-docker.sh` runs in the dev
  environment; `compose.yaml` belongs to the product, never the dev container
- The registry and `config.yaml` are constrained line formats (`name: /abs/path`,
  `key: value`) — do not introduce a YAML parser
- Roadmap discipline: don't build ahead of the roadmap below

## Roadmap

- Second harness side-by-side (swap proof; skills already synced to
  `.claude`/`.agents` dirs) — proves the harness profile abstraction
- `agentbox add skill|mcp|agent <src>` helpers
- Versioned image tags (replace the mutable `agentbox:latest`);
  `update --push` to a registry
- `agentbox cull` — stop boxes idle beyond a threshold
- Optional read-only rootfs hardening (`read_only: true` + tmpfs)
- Optional: managed instances on ECS/EKS (adapter behind the `Docker`
  boundary; the image is already cloud-runnable via `agentbox-run`)
- Optional: Slack bridge (`ask` permissions → interactive buttons;
  the deny floor stays baked into the image, not the gateway)
