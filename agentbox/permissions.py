"""The policy engine: permissions.yaml → harness configs.

The input grammar is deliberately constrained (flat list sections, one item
shape) so no YAML parser is needed; emission format and file locations
belong to the harness profile (agentbox.harness). The emitted files are
byte-compared by tests and doctor to keep repo configs honest.
"""

from pathlib import Path

from agentbox.config import Paths
from agentbox.errors import AgentBoxError
from agentbox.harness import opencode
from agentbox.mcp import load_mcp_servers
from agentbox.spec import DenyRule, Rule

RULES_FIELDS = frozenset({"tool", "effect", "pattern"})
DENY_FIELDS = frozenset({"tool", "pattern"})
EFFECTS = ("allow", "ask", "deny")


def parse_policy(text: str) -> tuple[list[Rule], list[DenyRule]]:
    """(rules, denies) from the constrained grammar — two list sections,
    items shaped '{tool: T, effect: E, pattern: P}' (deny omits effect).

    Malformed input raises instead of being skipped: a silently dropped
    deny line would silently weaken the floor.
    """
    rules: list[Rule] = []
    denies: list[DenyRule] = []
    section = None
    for number, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.endswith(":") and " " not in stripped and "{" not in stripped:
            section = stripped[:-1]
            continue
        if not stripped.startswith("- "):
            raise AgentBoxError(f"permissions.yaml line {number}: not a section or item: {stripped}")
        fields = _parse_item(stripped[2:].strip(), number)
        if section == "rules":
            _require(fields, RULES_FIELDS, number)
            if fields["effect"] not in EFFECTS:
                raise AgentBoxError(f"permissions.yaml line {number}: effect must be one of {', '.join(EFFECTS)}")
            rules.append(Rule(tool=fields["tool"], effect=fields["effect"], pattern=fields["pattern"]))
        elif section == "deny":
            _require(fields, DENY_FIELDS, number)
            denies.append(DenyRule(tool=fields["tool"], pattern=fields["pattern"]))
        else:
            raise AgentBoxError(f"permissions.yaml line {number}: item before a rules: or deny: section")
    return rules, denies


def _parse_item(item: str, number: int) -> dict[str, str]:
    """Fields from a flow-mapping item '{tool: T, ...}' (braces/quotes stripped).

    A part without ': ' means a value contained a comma — commas separate
    fields in this grammar and cannot appear inside patterns.
    """
    if item.startswith("{") and item.endswith("}"):
        item = item[1:-1]
    fields: dict[str, str] = {}
    for part in item.split(","):
        key, sep, value = part.partition(": ")
        if not sep or not key.strip() or not value.strip():
            raise AgentBoxError(f"permissions.yaml line {number}: malformed item fields: {item.strip()}")
        fields[key.strip()] = value.strip().strip('"')
    return fields


def _require(fields: dict[str, str], required: frozenset[str], number: int) -> None:
    missing = required - fields.keys()
    if missing:
        raise AgentBoxError(f"permissions.yaml line {number}: missing field(s): {', '.join(sorted(missing))}")


def harness_in_sync(repo: Path) -> bool:
    """Whether the committed harness configs equal what the profile would emit."""
    matrix = repo / "permissions.yaml"
    floor = opencode.floor_file(repo)
    global_config = opencode.global_file(repo)
    if not (matrix.is_file() and floor.is_file() and global_config.is_file()):
        return False
    rules, denies = parse_policy(matrix.read_text())
    servers = load_mcp_servers(repo)
    return (
        opencode.emit_floor(denies) == floor.read_text()
        and opencode.emit_global(rules, servers) == global_config.read_text()
    )


def write_configs(paths: Paths) -> list[Path]:
    """Regenerate both harness configs from permissions.yaml + mcp/*.json."""
    matrix = paths.repo / "permissions.yaml"
    if not matrix.is_file():
        raise AgentBoxError(f"permissions matrix not found: {matrix}")
    rules, denies = parse_policy(matrix.read_text())
    if not rules:
        raise AgentBoxError("permissions matrix has no rules")
    if not denies:
        raise AgentBoxError("permissions matrix has no deny rules — an empty floor protects nothing")
    servers = load_mcp_servers(paths.repo)
    floor = opencode.floor_file(paths.repo)
    global_config = opencode.global_file(paths.repo)
    floor.write_text(opencode.emit_floor(denies))
    global_config.write_text(opencode.emit_global(rules, servers))
    return [floor, global_config]
