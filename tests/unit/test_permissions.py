import json
from pathlib import Path

import pytest

from agentbox.config import Paths
from agentbox.errors import AgentBoxError
from agentbox.harness.opencode import emit_floor, emit_global
from agentbox.permissions import (
    harness_in_sync,
    parse_policy,
    write_configs,
)
from agentbox.spec import DenyRule, Rule

MATRIX = """rules:
  - {tool: read,     effect: allow, pattern: "*"}
  - {tool: shell,    effect: ask,   pattern: "*"}
  - {tool: shell,    effect: allow, pattern: "ls *"}
  - {tool: webfetch, effect: ask,   pattern: "*"}

deny:
  - {tool: shell, pattern: "rm -rf *"}
  - {tool: shell, pattern: "sudo *"}
"""


def make_paths(tmp_path):
    repo = tmp_path / "repo"
    (repo / "harness/opencode").mkdir(parents=True)
    (repo / "permissions.yaml").write_text(MATRIX)
    return Paths(
        repo=repo,
        config_home=tmp_path / "config",
        data_home=tmp_path / "data",
        state_home=tmp_path / "state",
        cache_home=tmp_path / "cache",
    )


def test_parse_policy_extracts_rules_and_denies():
    rules, denies = parse_policy(MATRIX)
    assert rules[0] == Rule(tool="read", effect="allow", pattern="*")
    assert rules[2] == Rule(tool="shell", effect="allow", pattern="ls *")
    assert denies == [
        DenyRule(tool="shell", pattern="rm -rf *"),
        DenyRule(tool="shell", pattern="sudo *"),
    ]


def test_parse_policy_skips_comments_and_blank_lines():
    text = (
        '# comment\n\nrules:\n  - {tool: read, effect: allow, pattern: "*"}\n'
        '\ndeny:\n  - {tool: edit, pattern: "*"}\n'
    )
    rules, denies = parse_policy(text)
    assert rules == [Rule(tool="read", effect="allow", pattern="*")]
    assert denies == [DenyRule(tool="edit", pattern="*")]


def test_parse_policy_real_matrix():
    text = Path(__file__).resolve().parents[2].joinpath("permissions.yaml").read_text()
    rules, denies = parse_policy(text)
    assert rules and denies
    assert rules[0].tool == "read"
    assert denies[0].tool == "shell"
    assert all(rule.effect in ("allow", "ask", "deny") for rule in rules)
    assert len({(rule.tool, rule.pattern) for rule in rules}) == len(rules)
    assert len({(deny.tool, deny.pattern) for deny in denies}) == len(denies)


def test_parse_policy_rejects_missing_fields():
    with pytest.raises(AgentBoxError, match="missing field"):
        parse_policy('rules:\n  - {tool: shell, pattern: "ls *"}\n')


def test_parse_policy_rejects_unknown_effect():
    with pytest.raises(AgentBoxError, match="effect must be one of"):
        parse_policy('rules:\n  - {tool: shell, effect: maybe, pattern: "ls *"}\n')


def test_parse_policy_rejects_comma_in_pattern():
    with pytest.raises(AgentBoxError, match="malformed item fields"):
        parse_policy('deny:\n  - {tool: shell, pattern: "a, b"}\n')


def test_parse_policy_rejects_stray_line():
    with pytest.raises(AgentBoxError, match="not a section or item"):
        parse_policy("rules:\nwhat is this line\n")


def test_parse_policy_rejects_item_before_section():
    with pytest.raises(AgentBoxError, match="item before a rules: or deny: section"):
        parse_policy('  - {tool: shell, effect: allow, pattern: "ls *"}\n')


def test_emit_floor_holds_only_policies():
    """The floor is the one thing projects cannot reach, so it holds the one
    thing that must hold: nothing else lives there."""
    floor = json.loads(emit_floor([DenyRule(tool="shell", pattern="rm -rf *")]))
    assert floor == {
        "$schema": "https://opencode.ai/config.json",
        "policies": [{"action": "tool.use", "resource": "shell:rm -rf *", "effect": "deny"}],
    }


def test_emit_global_turns_update_checks_off():
    """opencode reads `autoupdate` from the global config only: at system
    level the TUI still shows its update notice."""
    config = json.loads(emit_global([Rule(tool="read", effect="allow", pattern="*")]))
    assert config["autoupdate"] is False


def test_emit_global_maps_tool_to_action():
    rules = [
        Rule(tool="read", effect="allow", pattern="*"),
        Rule(tool="shell", effect="ask", pattern="*"),
        Rule(tool="shell", effect="allow", pattern="ls *"),
    ]
    config = json.loads(emit_global(rules))
    assert config["permissions"] == [
        {"action": "read", "resource": "*", "effect": "allow"},
        {"action": "shell", "resource": "*", "effect": "ask"},
        {"action": "shell", "resource": "ls *", "effect": "allow"},
    ]


def test_emit_global_merges_servers():
    servers = {"context7": {"type": "remote", "url": "https://mcp.context7.com/mcp"}}
    config = json.loads(emit_global([Rule(tool="read", effect="allow", pattern="*")], servers))
    assert config["mcp"] == {"servers": servers}


def test_emit_global_without_servers_omits_mcp_key():
    config = json.loads(emit_global([Rule(tool="read", effect="allow", pattern="*")]))
    assert "mcp" not in config


def test_harness_in_sync(tmp_path):
    paths = make_paths(tmp_path)
    assert harness_in_sync(paths.repo) is False
    write_configs(paths)
    assert harness_in_sync(paths.repo) is True


def test_write_configs_roundtrip(tmp_path):
    paths = make_paths(tmp_path)
    written = write_configs(paths)
    assert [p.name for p in written] == ["floor.json", "global.json"]
    floor = json.loads(written[0].read_text())
    assert floor["policies"] == [
        {"action": "tool.use", "resource": "shell:rm -rf *", "effect": "deny"},
        {"action": "tool.use", "resource": "shell:sudo *", "effect": "deny"},
    ]
    permissions = json.loads(written[1].read_text())["permissions"]
    assert permissions[0] == {"action": "read", "resource": "*", "effect": "allow"}
    assert {"action": "shell", "resource": "ls *", "effect": "allow"} in permissions


def test_write_configs_requires_rules(tmp_path):
    paths = make_paths(tmp_path)
    (paths.repo / "permissions.yaml").write_text("rules:\ndeny:\n  - {tool: shell, pattern: \"x\"}\n")
    with pytest.raises(AgentBoxError, match="no rules"):
        write_configs(paths)


def test_write_configs_requires_denies(tmp_path):
    """An empty floor protects nothing — the generator must refuse to emit one."""
    paths = make_paths(tmp_path)
    (paths.repo / "permissions.yaml").write_text(
        'rules:\n  - {tool: read, effect: allow, pattern: "*"}\ndeny:\n'
    )
    with pytest.raises(AgentBoxError, match="no deny rules"):
        write_configs(paths)


def test_write_configs_requires_matrix(tmp_path):
    paths = make_paths(tmp_path)
    (paths.repo / "permissions.yaml").unlink()
    with pytest.raises(AgentBoxError, match="permissions matrix not found"):
        write_configs(paths)


def test_write_configs_merges_servers(tmp_path):
    paths = make_paths(tmp_path)
    (paths.repo / "mcp").mkdir()
    (paths.repo / "mcp" / "x.json").write_text('{"type": "local", "command": ["npx", "-y", "x"], "enabled": true}')
    write_configs(paths)
    generated = json.loads((paths.repo / "harness/opencode/global.json").read_text())
    assert generated["mcp"]["servers"]["x"]["command"] == ["npx", "-y", "x"]


def test_cmd_permissions_handler_reports_written_files(tmp_path, capsys):
    from helpers import FakeDocker, ns

    from agentbox.app import build_app
    from agentbox.commands.image import cmd_permissions

    cmd_permissions(build_app(paths=make_paths(tmp_path), docker=FakeDocker()), ns())
    out = capsys.readouterr().out
    assert "regenerated harness/opencode/floor.json, harness/opencode/global.json" in out


def test_root_opencode_json_is_v2():
    """The repo's own harness config uses the v2 schema — no v1 keys, no dead weight."""
    config = json.loads(Path(__file__).resolve().parents[2].joinpath("opencode.json").read_text())
    assert "permissions" in config
    assert "permission" not in config
    assert "mcp" not in config
    actions = {rule["action"] for rule in config["permissions"]}
    assert actions <= {"read", "edit", "shell", "glob", "grep", "skill", "webfetch"}
    for rule in config["permissions"]:
        assert set(rule) == {"action", "resource", "effect"}
        assert rule["effect"] in ("allow", "ask", "deny")
