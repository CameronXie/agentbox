"""Environment diagnostics. Checks observe and report — doctor never mutates
anything beyond the ensure() skeleton that any command creates.

Check functions group by data source (docker / repo / image / registry /
instances / config); each takes the narrow parameters it needs. A new check
appends to its group's list.
"""

from dataclasses import dataclass
from pathlib import Path

from agentbox.app import App
from agentbox.config import CONFIG_KEYS, Paths, load_config_file
from agentbox.docker import Docker
from agentbox.harness import opencode
from agentbox.instances import InstanceStore
from agentbox.permissions import harness_in_sync
from agentbox.spec import BASE_IMAGE
from agentbox.validation import valid_name

ENV_SCRIPT_PATH = "/etc/profile.d/agentbox-env.sh"

REQUIRED_REPO_FILES = (
    "permissions.yaml",
    "compose.yaml",
    "Dockerfile",
    "harness/opencode/floor.json",
    "harness/opencode/global.json",
    "harness/opencode/sibling.jsonc",
    "harness/opencode/AGENTS.md",
    "scripts/agentbox-env.sh",
    "scripts/agentbox-run.sh",
)

DOCKERFILE_REQUIRED_LINES = (
    ("floor.json /etc/opencode/opencode.json", "deny floor COPY"),
    ("sibling.jsonc /home/dev/.config/opencode/opencode.jsonc", "sibling config COPY"),
    ("AGENTS.md /home/dev/.config/opencode/AGENTS.md", "kit bootstrap COPY"),
    ("chown -R dev:dev /work /home/dev/.local", "dev ownership of /work and .local"),
    ("chown root:root /home/dev /home/dev/.config", "root-owned home and config"),
    ("chmod 1777 /home/dev /home/dev/.config", "sticky home and config"),
    ("mkdir -p /home/dev/.config/opencode/plugins", "root-owned plugins dir"),
    ("USER dev", "non-root user"),
)


@dataclass
class Check:
    """One observed fact: ok/not plus optional detail. No fixes, no mutations."""

    name: str
    ok: bool
    detail: str = ""


def registry_problems(path: Path) -> list[str]:
    """Malformed registry lines reported as line-numbered facts; empty when parseable."""
    problems: list[str] = []
    if not path.exists():
        return problems
    for number, line in enumerate(path.read_text().splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        name, sep, target = stripped.partition(": ")
        if not sep or not valid_name(name) or not target.startswith("/"):
            problems.append(f"line {number}: {stripped}")
    return problems


def docker_checks(docker: Docker) -> list[Check]:
    """Docker binary, daemon, and compose-v2 reachability."""
    if not docker.available():
        return [Check("docker binary", False, "not found on PATH")]
    checks = [Check("docker binary", True)]
    daemon = docker.daemon_ok()
    checks.append(Check("docker daemon", daemon, "" if daemon else "unreachable — is Docker running?"))
    compose = docker.compose_version()
    detail = (compose or "").strip() if compose else "compose plugin unavailable"
    checks.append(Check("docker compose v2", compose is not None, detail))
    return checks


def repo_checks(paths: Paths) -> list[Check]:
    """Repo construction: required files, compose isolation, dockerfile
    security lines, and permissions↔harness sync."""
    checks: list[Check] = []
    missing_files = [rel for rel in REQUIRED_REPO_FILES if not (paths.repo / rel).is_file()]
    detail = ", ".join(missing_files) if missing_files else str(paths.repo)
    checks.append(Check("repo files", not missing_files, detail))
    if paths.compose_base.is_file():
        compose_text = paths.compose_base.read_text()
        isolation_ok = "cap_drop" in compose_text and "no-new-privileges" in compose_text
        detail = "" if isolation_ok else "cap_drop / no-new-privileges missing from compose.yaml"
        checks.append(Check("compose isolation settings", isolation_ok, detail))
    dockerfile = paths.repo / "Dockerfile"
    if dockerfile.is_file():
        text = dockerfile.read_text()
        missing = [label for needle, label in DOCKERFILE_REQUIRED_LINES if needle not in text]
        detail = ", ".join(missing) if missing else ""
        checks.append(Check("dockerfile security lines", not missing, detail))
    checks.append(Check("permissions <-> harness in sync", harness_in_sync(paths.repo), "run: agentbox permissions"))
    return checks


def image_checks(docker: Docker, repo: Path) -> list[Check]:
    """The built base image vs repo policy and env script (only when the image exists)."""
    if not (docker.available() and docker.image_exists(BASE_IMAGE)):
        return []
    warnings = opencode.policy_warnings(docker, repo, BASE_IMAGE)
    checks = [Check("base image floor in sync", not warnings, "; ".join(warnings))]
    repo_script = repo / "scripts" / "agentbox-env.sh"
    if repo_script.is_file():
        actual = docker.image_file(BASE_IMAGE, ENV_SCRIPT_PATH)
        if actual is None:
            detail = f"{ENV_SCRIPT_PATH} is absent"
        elif actual.strip() != repo_script.read_text().strip():
            detail = f"{ENV_SCRIPT_PATH} differs from scripts/agentbox-env.sh"
        else:
            detail = ""
        checks.append(Check("base image env script in sync", not detail, detail))
    return checks


def registry_checks(paths: Paths, registry_entries: dict[str, str]) -> list[Check]:
    """Registry parseability and registered path existence."""
    checks: list[Check] = []
    problems = registry_problems(paths.registry)
    checks.append(Check("registry parseable", not problems, "; ".join(problems)))
    missing_paths = [name for name, target in registry_entries.items() if not Path(target).is_dir()]
    detail = f"missing: {', '.join(missing_paths)}" if missing_paths else f"{len(registry_entries)} registered"
    checks.append(Check("registered paths", not missing_paths, detail))
    return checks


def instance_checks(instances: InstanceStore) -> list[Check]:
    """Instance spec completeness (projects meta + override present)."""
    rows = [
        (entry.name, bool(instances.read(entry.name).projects), instances.has_override(entry.name))
        for entry in sorted(instances.paths.instances.iterdir())
        if entry.is_dir()
    ]
    incomplete = [name for name, has_meta, has_override in rows if not (has_meta and has_override)]
    detail = f"incomplete: {', '.join(incomplete)}" if incomplete else f"{len(rows)} instance(s)"
    return [Check("instance overrides", not incomplete, detail)]


def config_checks(paths: Paths) -> list[Check]:
    """config.yaml key validity."""
    settings = load_config_file(paths.config_home)
    unknown_keys = [key for key in settings if key not in CONFIG_KEYS]
    detail = f"unknown keys: {', '.join(unknown_keys)}" if unknown_keys else ""
    return [Check("config.yaml", not unknown_keys, detail)]


def env_perm_checks(paths: Paths) -> list[Check]:
    """Secret-bearing env files (global + per-instance) stay owner-only (0600)."""
    candidates = [paths.global_env]
    if paths.instances.is_dir():
        candidates += sorted(entry / ".env" for entry in paths.instances.iterdir() if entry.is_dir())
    loose = [str(path) for path in candidates if path.is_file() and path.stat().st_mode & 0o777 != 0o600]
    detail = f"not 0600: {', '.join(loose)}" if loose else ""
    return [Check("env file permissions", not loose, detail)]


def run_checks(app: App) -> list[Check]:
    """Every environment check, grouped by data source."""
    return [
        *docker_checks(app.docker),
        *repo_checks(app.paths),
        *image_checks(app.docker, app.paths.repo),
        *registry_checks(app.paths, app.registry.entries()),
        *instance_checks(app.instances),
        *config_checks(app.paths),
        *env_perm_checks(app.paths),
    ]
