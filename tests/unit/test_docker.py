import os
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from agentbox.compose import ComposeProject
from agentbox.config import Paths
from agentbox.docker import WRITABLE_PROBE, Docker
from agentbox.errors import AgentBoxError


class CaptureStub(Docker):
    def __init__(self, output):
        super().__init__()
        self.output = output

    def _capture(self, args):
        self.args = args
        return self.output


@pytest.mark.parametrize(
    ("output", "expected"),
    [("agentbox-a\n", True), ("agentbox-ab\n", False), ("", False), (None, False)],
)
def test_is_running(output, expected, tmp_path):
    assert CaptureStub(output).is_running(make_project(tmp_path)) is expected


@pytest.mark.parametrize(("output", "expected"), [("agentbox-a\n", True), ("agentbox-ab\n", False), (None, False)])
def test_container_exists_counts_stopped_containers(output, expected, tmp_path):
    stub = CaptureStub(output)
    assert stub.container_exists(make_project(tmp_path)) is expected
    assert stub.args == ["ps", "-a", "--filter", "name=^agentbox-a$", "--format", "{{.Names}}"]


@pytest.mark.parametrize(
    ("output", "expected"),
    [("", "not created"), (None, "unknown (docker unavailable)"), ("Up 2 hours", "Up 2 hours")],
)
def test_status(output, expected, tmp_path):
    assert CaptureStub(output).status(make_project(tmp_path)) == expected


def test_run_raises_clean_error_without_docker(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    with pytest.raises(AgentBoxError, match="docker not found"):
        Docker().run(["ps"])


def test_run_quiet_swallows_missing_docker(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    Docker().run_quiet(["ps"])


def test_run_with_merges_env_over_process_environment(monkeypatch):
    recorded = {}

    def fake_run(args, env):
        recorded["args"], recorded["env"] = args, env
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setenv("AGENTBOX_IMAGE", "stale")
    monkeypatch.setattr(subprocess, "run", fake_run)
    result = Docker().run_with(["compose", "build"], {"AGENTBOX_IMAGE": "agentbox:latest"})
    assert result.returncode == 0
    assert recorded["args"][0] == "docker"
    assert recorded["env"]["AGENTBOX_IMAGE"] == "agentbox:latest"
    assert "PATH" in recorded["env"]


def test_run_with_raises_clean_error_without_docker(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    with pytest.raises(AgentBoxError, match="docker not found"):
        Docker().run_with(["ps"], {})


def test_pull_streams_and_returns_registry_exit_code(monkeypatch):
    calls = []

    def fake_run(args):
        calls.append(args)
        return subprocess.CompletedProcess(args, 1 if args[2].endswith(":2") else 0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert Docker().pull("ghcr.io/x/y:1") == 0
    assert Docker().pull("ghcr.io/x/y:2") == 1
    assert calls == [["docker", "pull", "ghcr.io/x/y:1"], ["docker", "pull", "ghcr.io/x/y:2"]]


def test_capture_returns_stdout_on_success(monkeypatch):
    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 0, stdout="out")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert Docker()._capture(["ps"]) == "out"


def test_capture_returns_none_on_failure(monkeypatch):
    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, stdout="ignored")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert Docker()._capture(["ps"]) is None


def test_capture_returns_none_when_docker_missing(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    assert Docker()._capture(["ps"]) is None


def test_capture_shows_bytes_outside_utf8_replaced(tmp_path):
    """Container output is data: a stray byte is shown, never raised. The stand-in's
    name must not end in "docker" — conftest stops anything that reaches the real client."""
    stand_in = tmp_path / "standin"
    stand_in.write_text("#!/bin/sh\nprintf 'out \\377\\376 end\\n'\n")
    stand_in.chmod(0o755)
    assert Docker(str(stand_in)).logs_text(make_project(tmp_path)) == "out \ufffd\ufffd end\n"


def make_project(tmp_path):
    paths = Paths(repo=tmp_path / "r", config_home=tmp_path / "c", data_home=tmp_path / "d",
                  state_home=tmp_path / "s", cache_home=tmp_path / "x")
    return ComposeProject.for_instance(paths, "a")


def test_exec_composes_args_with_tty(monkeypatch, tmp_path):
    recorded = {}

    def fake_run(args):
        recorded["args"] = args
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert Docker().exec(make_project(tmp_path), ["bash", "-l"], tty=True) == 0
    assert recorded["args"] == ["docker", "exec", "-i", "-t", "agentbox-a", "bash", "-l"]


def test_health_probes_use_capture(tmp_path):
    assert CaptureStub("Docker version 24.0.0").daemon_ok() is True
    assert CaptureStub(None).daemon_ok() is False
    assert CaptureStub("Docker Compose version v2.35.0").compose_version() is not None
    assert CaptureStub(None).compose_version() is None
    assert CaptureStub("log text").logs_text(make_project(tmp_path)) == "log text"



@pytest.mark.parametrize(
    ("inspect_rc", "cat_result", "expected"),
    [
        (0, subprocess.CompletedProcess([], 0, stdout='{"floor": true}\n'), '{"floor": true}\n'),
        (0, subprocess.CompletedProcess([], 1, stdout=""), None),
        (1, None, None),
    ],
)
def test_image_file(monkeypatch, inspect_rc, cat_result, expected):
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        if args[1] == "image":
            return subprocess.CompletedProcess(args, inspect_rc)
        return cat_result

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert Docker().image_file("mybox", "/etc/opencode/opencode.json") == expected
    if inspect_rc == 0:
        assert any("cat" in call for call in calls)


def test_image_file_without_docker(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    assert Docker().image_file("mybox", "/etc/opencode/opencode.json") is None


def run_probe(kit, parents, **kwargs):
    """WRITABLE_PROBE as the adapter runs it: the kit paths, then the directories on the way to them."""
    args = [shutil.which("sh"), "-c", WRITABLE_PROBE, "probe", *map(str, kit), "--", *map(str, parents)]
    return subprocess.run(args, capture_output=True, text=True, **kwargs)


def test_writable_probe_names_what_the_agent_may_write_create_or_move(tmp_path):
    """Absent, writable, or movable — a file its owner cannot write still moves. Root,
    who bypasses the permission bits, only meets the first two cases; a developer meets all three."""
    missing, locked, way, gone = (tmp_path / name for name in ("missing", "locked", "way", "gone"))
    locked.write_text("x")
    locked.chmod(0o444)
    way.mkdir()
    result = run_probe([missing, locked], [way, gone])
    lines = "".join(f"{path}\n" for path in (missing, locked, way, gone))
    assert (result.returncode, result.stdout) == (0, lines)


def test_writable_probe_fails_without_mv(tmp_path):
    """A probe that cannot try the move must fail, never pass: the adapter reads a
    non-zero exit as "could not be probed"."""
    empty = tmp_path / "empty"
    empty.mkdir()
    result = run_probe([tmp_path], [], env={"PATH": str(empty)})
    assert result.returncode == 3


needs_another_user = pytest.mark.skipif(
    os.geteuid() != 0,
    reason="only root can own a file on behalf of another user; the probe must run as that user",
)


@needs_another_user
def test_writable_probe_sees_a_sticky_directory_handed_back():
    """The image's layout: root-owned entries under a root-owned sticky directory are
    sealed, though the directory is writable; the moment the agent owns that
    directory, the same entries move aside — nothing inside them changed."""
    # tmp_path is private to its owner, so the layout lives where the other user can reach it
    layout = Path(tempfile.mkdtemp(prefix="agentbox-seal-"))
    layout.chmod(0o755)
    try:
        config, kit = layout / ".config", layout / ".config" / "opencode"
        (kit / "skills").mkdir(parents=True)
        (kit / "opencode.json").write_text("{}")
        for path in (config, kit, kit / "skills", kit / "opencode.json"):
            os.chown(path, 0, 0)
        config.chmod(0o1777)
        kit.chmod(0o1777)
        (kit / "skills").chmod(0o755)
        (kit / "opencode.json").chmod(0o644)
        sealed = (kit / "opencode.json", kit / "skills")

        def as_agent():
            return run_probe(sealed, (config, kit), user=65534, group=65534, extra_groups=[])

        assert (as_agent().returncode, as_agent().stdout) == (0, "")
        os.chown(config, 65534, 65534)
        assert as_agent().stdout == f"{kit}\n"
    finally:
        shutil.rmtree(layout, ignore_errors=True)


@pytest.mark.parametrize(
    ("inspect_rc", "probe_result", "expected"),
    [
        (0, subprocess.CompletedProcess([], 0, stdout="/etc/a\n/etc/b\n"), ["/etc/a", "/etc/b"]),
        (0, subprocess.CompletedProcess([], 0, stdout=""), []),
        (0, subprocess.CompletedProcess([], 125, stdout="/etc/a"), None),
        (1, None, None),
    ],
)
def test_agent_writable(monkeypatch, inspect_rc, probe_result, expected):
    calls = []

    def fake_run(args, **kwargs):
        calls.append(args)
        if args[1] == "image":
            return subprocess.CompletedProcess(args, inspect_rc)
        return probe_result

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert Docker().agent_writable("mybox", ["/etc/a", "/etc/b"], ["/home/x"]) == expected
    if inspect_rc == 0:
        # no --user flag: the image's own default user is the one probed
        assert calls[1][5:] == ["mybox", "-c", WRITABLE_PROBE, "probe", "/etc/a", "/etc/b", "--", "/home/x"]
