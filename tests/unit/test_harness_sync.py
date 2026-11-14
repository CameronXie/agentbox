import json
from pathlib import Path

from agentbox.permissions import harness_in_sync, parse_policy

ROOT = Path(__file__).resolve().parents[2]


def parse_list_section(text, header):
    section = text.split(header, 1)[1]
    items = []
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if not stripped.startswith("- "):
            break
        items.append(stripped[2:].strip())
    return items


def test_floor_json_matches_deny_rules():
    permissions = (ROOT / "permissions.yaml").read_text()
    _, denies = parse_policy(permissions)
    floor = json.loads((ROOT / "harness/opencode/floor.json").read_text())
    expected = [
        {"action": "tool.use", "resource": f"{d.tool}:{d.pattern}", "effect": "deny"} for d in denies
    ]
    assert floor["policies"] == expected


def test_global_json_matches_rules():
    permissions = (ROOT / "permissions.yaml").read_text()
    rules, _ = parse_policy(permissions)
    global_config = json.loads((ROOT / "harness/opencode/global.json").read_text())
    expected = [
        {"action": r.tool, "resource": r.pattern, "effect": r.effect} for r in rules
    ]
    assert global_config["permissions"] == expected


def test_committed_configs_in_sync():
    assert harness_in_sync(ROOT) is True
