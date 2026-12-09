import json
import re
from pathlib import Path

from agentbox.harness import opencode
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


def test_sibling_config_is_an_empty_placeholder():
    """opencode merges it over the global config, so it must carry no setting at all — comments only."""
    text = (ROOT / "harness/opencode/sibling.jsonc").read_text()
    document = "".join(line for line in text.splitlines() if not line.startswith("//"))
    assert json.loads(document) == {}


def test_dockerfile_bakes_every_baked_config_from_its_repo_file():
    """The profile compares each baked config with a repo file: the image must get it from exactly that file."""
    dockerfile = (ROOT / "Dockerfile").read_text()
    for container_path, name, *_ in opencode.BAKED_CONFIGS:
        assert f"COPY harness/opencode/{name} {container_path}" in dockerfile, name


def test_opencode_version_pinned_in_every_place():
    """CI tests the dev container's opencode; users get the image's. The
    Dockerfile default, the compose build argument that overrides it, and the
    dev container must agree, or CI validates a different binary than ships."""
    compose = (ROOT / "compose.yaml").read_text()
    compose_pin = re.search(r"OPENCODE_VERSION:-([^}]+)\}", compose).group(1)
    for dockerfile in (ROOT / "Dockerfile", ROOT / "docker/dev/Dockerfile"):
        pin = re.search(r"^ARG OPENCODE_VERSION=(.+)$", dockerfile.read_text(), re.MULTILINE).group(1)
        assert pin == compose_pin, dockerfile
