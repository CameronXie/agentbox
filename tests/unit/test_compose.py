from dataclasses import replace

from agentbox.compose import ComposeProject, mount_pairs, override_yaml
from agentbox.config import Paths
from agentbox.spec import InstanceSpec


def make_paths(tmp_path):
    return Paths(
        repo=tmp_path / "repo",
        config_home=tmp_path / "config",
        data_home=tmp_path / "data",
        state_home=tmp_path / "state",
        cache_home=tmp_path / "cache",
    )


def make_spec(instance="a-b", projects=("a", "b"), targets=None, dev=False, offline=False):
    return InstanceSpec(
        instance=instance,
        projects=list(projects),
        targets=targets or {"a": "/tmp/pa", "b": "/tmp/pb"},
        dev=dev,
        offline=offline,
    )


def test_override_basic(tmp_path):
    paths = make_paths(tmp_path)
    out = override_yaml(paths, make_spec())
    expected = (
        "services:\n"
        "  agentbox:\n"
        '    container_name: "agentbox-a-b"\n'
        '    hostname: "a-b"\n'
        "    environment:\n"
        '      AGENTBOX_INSTANCE: "a-b"\n'
        '      AGENTBOX_ARTIFACTS: "/agentbox/artifacts"\n'
        "    env_file:\n"
        f'      - "{paths.global_env}"\n'
        f'      - "{paths.instances / "a-b" / ".env"}"\n'
        "    volumes:\n"
        '      - "/tmp/pa:/work/a"\n'
        '      - "/tmp/pb:/work/b"\n'
        f'      - "{paths.artifacts}:/agentbox/artifacts"\n'
        f'      - "{paths.instances / "a-b" / "data"}:/home/dev/.local/share"\n'
    )
    assert out == expected


def test_override_dev_mounts(tmp_path):
    paths = make_paths(tmp_path)
    spec = make_spec(instance="a", projects=("a",), targets={"a": "/tmp/pa"}, dev=True)
    out = override_yaml(paths, spec)
    assert f'"{paths.repo / "skills"}:/home/dev/.config/opencode/skills:ro"' in out
    assert f'"{paths.repo / "agents"}:/home/dev/.config/opencode/agents:ro"' in out
    assert f'"{paths.repo / "commands"}:/home/dev/.config/opencode/commands:ro"' in out
    bootstrap = f'"{paths.repo / "harness/opencode/AGENTS.md"}:/home/dev/.config/opencode/AGENTS.md:ro"'
    assert bootstrap in out
    plain = override_yaml(paths, replace(spec, dev=False))
    assert "/home/dev/.config/opencode/skills" not in plain
    assert "AGENTS.md" not in plain


def test_override_offline_network_mode(tmp_path):
    paths = make_paths(tmp_path)
    assert '    network_mode: "none"' in override_yaml(paths, make_spec(offline=True))
    assert '    network_mode: "none"' not in override_yaml(paths, make_spec())


def test_override_mount_scalars_double_quoted(tmp_path):
    paths = make_paths(tmp_path)
    for line in override_yaml(paths, make_spec()).splitlines():
        if line.startswith("      - "):
            body = line.split("- ", 1)[1]
            assert body.startswith('"') and body.endswith('"')


def test_mount_pairs_order_and_dev(tmp_path):
    paths = make_paths(tmp_path)
    spec = make_spec(dev=True)
    pairs = mount_pairs(paths, spec)
    assert pairs[0] == ("/tmp/pa", "/work/a")
    assert pairs[1] == ("/tmp/pb", "/work/b")
    assert pairs[2] == (paths.artifacts, "/agentbox/artifacts")
    assert pairs[3] == (paths.instances / "a-b" / "data", "/home/dev/.local/share")
    assert pairs[4:] == [
        *[(paths.repo / k, f"/home/dev/.config/opencode/{k}:ro") for k in ("skills", "agents", "commands")],
        (paths.repo / "harness/opencode/AGENTS.md", "/home/dev/.config/opencode/AGENTS.md:ro"),
    ]
    plain = mount_pairs(paths, make_spec())
    assert len(plain) == 4


def test_compose_project_args(tmp_path):
    paths = make_paths(tmp_path)
    project = ComposeProject.for_instance(paths, "x")
    assert project.project_name == "agentbox-x"
    assert project.container == "agentbox-x"
    assert project.args("up", "-d") == [
        "compose",
        "-p",
        "agentbox-x",
        "-f",
        str(paths.compose_base),
        "-f",
        str(paths.instances / "x" / "compose.override.yaml"),
        "up",
        "-d",
    ]
