"""The opencode profile: config paths, emission format (v2 schema), and
policy verification.

v2 split our single "permission floor" concept into its two native layers:
`policies` (hard-deny, survives approvals, lives in the managed/system config
at /etc/opencode) and `permissions` (ordered rules, last-match-wins, lives in
the user global config). The shell scanner enforces both against subcommands.

Translation from the harness-neutral matrix: rule.tool maps 1:1 to v2's
action names (shell, edit, read, glob, grep, skill, webfetch); deny rules
become `tool.use` policies with `{tool}:{pattern}` resource prefix.
"""

import json
from pathlib import Path

from agentbox.docker import Docker
from agentbox.spec import DenyRule, Rule

NAME = "opencode"
FLOOR_PATH = "/etc/opencode/opencode.json"
GLOBAL_PATH = "/home/dev/.config/opencode/opencode.json"


def floor_file(repo: Path) -> Path:
    """Repo-side generated deny floor (v2: policies)."""
    return repo / "harness" / NAME / "floor.json"


def global_file(repo: Path) -> Path:
    """Repo-side generated global defaults (v2: permissions)."""
    return repo / "harness" / NAME / "global.json"


def emit_floor(denies: list[DenyRule]) -> str:
    """Render the managed config: v2 hard-deny policies plus the update
    off-switch — both system-level, so projects cannot override them."""
    policies = [
        {"action": "tool.use", "resource": f"{deny.tool}:{deny.pattern}", "effect": "deny"}
        for deny in denies
    ]
    config = {
        "$schema": "https://opencode.ai/config.json",
        "update": "disable",
        "policies": policies,
    }
    return json.dumps(config, indent=2) + "\n"


def emit_global(rules: list[Rule], servers: dict[str, dict] | None = None) -> str:
    """Render global defaults as ordered v2 permission rules — generic tool
    names map 1:1 to v2 actions; MCP servers nest under mcp.servers and are
    gated ask by v2's default (no rule matches → ask)."""
    permissions = [
        {"action": rule.tool, "resource": rule.pattern, "effect": rule.effect}
        for rule in rules
    ]
    config: dict[str, object] = {
        "$schema": "https://opencode.ai/config.json",
        "permissions": permissions,
    }
    if servers:
        config["mcp"] = {"servers": servers}
    return json.dumps(config, indent=2) + "\n"


def policy_warnings(docker: Docker, repo: Path, image: str) -> list[str]:
    """Facts about how an image's baked configs differ from repo policy.

    Empty when the image matches policy. Probes run only for locally
    present images (None/absent floor is reported; a missing image is not —
    the caller decides to pull and re-verify).
    """
    if not docker.image_exists(image):
        return []
    warnings: list[str] = []
    floor = docker.image_file(image, FLOOR_PATH)
    if floor is None:
        warnings.append(f"image '{image}' has no {FLOOR_PATH} — the deny floor is absent")
    else:
        expected = floor_file(repo)
        if expected.is_file() and floor.strip() != expected.read_text().strip():
            warnings.append(f"image '{image}' deny floor differs from the repo policy (permissions.yaml)")
    actual_global = docker.image_file(image, GLOBAL_PATH)
    expected_global = global_file(repo)
    if actual_global is None:
        warnings.append(f"image '{image}' has no {GLOBAL_PATH} — global defaults are absent")
    elif expected_global.is_file() and actual_global.strip() != expected_global.read_text().strip():
        warnings.append(f"image '{image}' global config differs from the repo policy (permissions.yaml)")
    return warnings
