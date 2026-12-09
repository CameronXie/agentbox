"""The opencode profile: config paths, emission format (v2 schema), and
policy verification.

v2 splits our single "permission floor" concept into its two native layers:
`policies` (hard-deny, survives approvals, lives in the managed/system
config at /etc/opencode) and `permissions` (ordered rules, last-match-wins).
The global file holds the ask posture, but it is not the last word: project
`opencode.json` and project agent files are applied after it, so a project
can loosen what asks. Only `policies` hold — prompts are a guardrail.
The shell scanner enforces both against subcommands.

Translation from the harness-neutral matrix: rule.tool maps 1:1 to v2's
action names (shell, edit, read, glob, grep, skill, webfetch); deny rules
become `tool.use` policies with `{tool}:{pattern}` resource prefix.
"""

import json
from pathlib import Path
from typing import Any

from agentbox.docker import Docker
from agentbox.spec import DenyRule, Rule

NAME = "opencode"
FLOOR_PATH = "/etc/opencode/opencode.json"
GLOBAL_PATH = "/home/dev/.config/opencode/opencode.json"
# opencode merges this one over GLOBAL_PATH: it ships as a root-owned empty
# placeholder, so nobody else can fill the slot
SIBLING_PATH = "/home/dev/.config/opencode/opencode.jsonc"
# Hand-written, unlike the generated JSON beside it: the instructions every
# session starts with, naming the kit skill for each moment
BOOTSTRAP_PATH = "/home/dev/.config/opencode/AGENTS.md"
# Root-owned by the Dockerfile: a dev-writable copy lets the agent grant
# itself permissions or rewrite the instructions it later loads. The plugins
# directory is root-owned and empty for the same reason — a plugin is code
# that runs as the agent, with no prompt in the way — and so are the copies
# opencode reads from the other harness directories
PROTECTED_PATHS = (
    GLOBAL_PATH,
    SIBLING_PATH,
    BOOTSTRAP_PATH,
    "/home/dev/.config/opencode/skills",
    "/home/dev/.config/opencode/agents",
    "/home/dev/.config/opencode/commands",
    "/home/dev/.config/opencode/plugins",
    "/home/dev/.claude/skills",
    "/home/dev/.agents/skills",
)
# The directories on the way to them. Writable on purpose — opencode writes
# service.json beside its config — and sticky, which keeps a root-owned
# entry in place only while root owns the directory itself
SEALED_DIRS = (
    "/home/dev/.config",
    "/home/dev/.config/opencode",
    "/home/dev/.claude",
    "/home/dev/.agents",
)


# (in-image path, file beside this profile in the repo, what its absence
# means, how drift is reported) — what `up`, `update` and doctor compare
BAKED_CONFIGS = (
    (
        FLOOR_PATH,
        "floor.json",
        "the deny floor is absent",
        "deny floor differs from the repo policy (permissions.yaml)",
    ),
    (
        GLOBAL_PATH,
        "global.json",
        "global defaults are absent",
        "global config differs from the repo policy (permissions.yaml)",
    ),
    (
        SIBLING_PATH,
        "sibling.jsonc",
        "the agent can add a global config of its own beside it",
        "sibling config is not the repo's empty placeholder (harness/opencode/sibling.jsonc)",
    ),
    (
        BOOTSTRAP_PATH,
        "AGENTS.md",
        "the kit bootstrap is absent",
        "kit bootstrap differs from the repo's (harness/opencode/AGENTS.md)",
    ),
)


def profile_file(repo: Path, name: str) -> Path:
    """One of this profile's files as it lives in the repo."""
    return repo / "harness" / NAME / name


def floor_file(repo: Path) -> Path:
    """Repo-side generated deny floor (v2: policies)."""
    return profile_file(repo, "floor.json")


def global_file(repo: Path) -> Path:
    """Repo-side generated global defaults (v2: permissions)."""
    return profile_file(repo, "global.json")


def emit_floor(denies: list[DenyRule]) -> str:
    """Render the managed config: the v2 hard-deny policies, at system level
    where no project config can reach them."""
    policies = [
        {"action": "tool.use", "resource": f"{deny.tool}:{deny.pattern}", "effect": "deny"}
        for deny in denies
    ]
    config = {"$schema": "https://opencode.ai/config.json", "policies": policies}
    return json.dumps(config, indent=2) + "\n"


def emit_global(rules: list[Rule], servers: dict[str, Any] | None = None) -> str:
    """Render global defaults: ordered v2 permission rules, update checks
    off, and MCP servers nested under mcp.servers.

    `autoupdate` sits here rather than in the floor because opencode reads
    it from the global config only: at system level the TUI still shows its
    update notice.
    """
    permissions = [
        {"action": rule.tool, "resource": rule.pattern, "effect": rule.effect}
        for rule in rules
    ]
    config: dict[str, object] = {
        "$schema": "https://opencode.ai/config.json",
        "autoupdate": False,
        "permissions": permissions,
    }
    if servers:
        config["mcp"] = {"servers": servers}
    return json.dumps(config, indent=2) + "\n"


def policy_warnings(docker: Docker, repo: Path, image: str) -> list[str]:
    """Facts about how an image's baked configs differ from repo policy.

    Empty when the image matches policy. Probes run only for locally
    present images — the caller makes an image local before asking. Reports
    each baked config that is absent or differs from the repo's, and each
    protected path the agent can write, move aside or create because it is
    absent — an absent baked config is already named, so it is not named
    twice. A probe that could not run is reported too: an image nobody
    looked at is never a clean one.
    """
    if not docker.image_exists(image):
        return []
    warnings: list[str] = []
    absent: set[str] = set()
    for container_path, name, gone, differs in BAKED_CONFIGS:
        actual = docker.image_file(image, container_path)
        expected = profile_file(repo, name)
        if actual is None:
            absent.add(container_path)
            warnings.append(f"image '{image}' has no {container_path} — {gone}")
        elif expected.is_file() and actual.strip() != expected.read_text().strip():
            warnings.append(f"image '{image}' {differs}")
    unsealed = docker.agent_writable(image, list(PROTECTED_PATHS), list(SEALED_DIRS))
    if unsealed is None:
        warnings.append(f"image '{image}' could not be probed for agent-writable defaults")
        return warnings
    loose = [path for path in unsealed if path not in absent]
    if loose:
        warnings.append(f"image '{image}' lets the agent rewrite its own defaults: {', '.join(loose)}")
    return warnings
