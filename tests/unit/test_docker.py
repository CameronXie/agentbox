import subprocess

import pytest

from agentbox.compose import ComposeProject
from agentbox.config import Paths
from agentbox.docker import Docker
from agentbox.errors import AgentBoxError


class CaptureStub(Docker):
    def __init__(self, output):
        super().__init__()
        self.output = output

    def _capture(self, args):
        return self.output


@pytest.mark.parametrize(
    ("output", "expected"),
    [("agentbox-a\n", True), ("agentbox-ab\n", False), ("", False), (None, False)],
)
def test_is_running(output, expected, tmp_path):
    assert CaptureStub(output).is_running(make_project(tmp_path)) is expected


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


def test_capture_returns_stdout_on_success(monkeypatch):
    def fake_run(args, capture_output=True, text=True):
        return subprocess.CompletedProcess(args, 0, stdout="out")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert Docker()._capture(["ps"]) == "out"


def test_capture_returns_none_on_failure(monkeypatch):
    def fake_run(args, capture_output=True, text=True):
        return subprocess.CompletedProcess(args, 1, stdout="ignored")

    monkeypatch.setattr(subprocess, "run", fake_run)
    assert Docker()._capture(["ps"]) is None


def test_capture_returns_none_when_docker_missing(monkeypatch):
    def missing(*args, **kwargs):
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", missing)
    assert Docker()._capture(["ps"]) is None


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

    def fake_run(args, capture_output=False, text=False):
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
