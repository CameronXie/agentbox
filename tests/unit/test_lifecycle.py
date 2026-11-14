import sys
from types import SimpleNamespace

import pytest
from helpers import ns

from agentbox.commands.instance import cmd_destroy, cmd_down, cmd_in
from agentbox.compose import ComposeProject
from agentbox.errors import AgentBoxError


def test_destroy_prompt_abort(app, monkeypatch, capsys):
    target = app.paths.instances / "keep"
    target.mkdir()
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    cmd_destroy(app, ns(instance="keep", force=False))
    assert target.is_dir()
    assert "aborted" in capsys.readouterr().out


def test_destroy_force_removes_and_cleans_docker(app):
    target = app.paths.instances / "gone"
    target.mkdir()
    app.docker.compose_down_quiet(ComposeProject.for_instance(app.paths, "gone"))
    cmd_destroy(app, ns(instance="gone", force=True))
    assert not target.exists()
    assert app.docker.last("rm") == ["rm", "-f", "agentbox-gone"]


def test_in_requires_known_instance(app):
    with pytest.raises(AgentBoxError, match="unknown instance"):
        cmd_in(app, ns(instance="ghost", cmd=["true"]))


def test_in_requires_running(app):
    (app.paths.instances / "a").mkdir()
    with pytest.raises(AgentBoxError, match="not running"):
        cmd_in(app, ns(instance="a", cmd=["true"]))


@pytest.mark.parametrize(
    ("stdin_tty", "stdout_tty", "tty"),
    [(True, True, True), (True, False, False), (False, True, False), (False, False, False)],
)
def test_in_allocates_tty_only_when_fully_interactive(app, monkeypatch, stdin_tty, stdout_tty, tty):
    (app.paths.instances / "a").mkdir()
    app.docker.running.add("a")
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: stdin_tty))
    monkeypatch.setattr(sys, "stdout", SimpleNamespace(isatty=lambda: stdout_tty))
    assert cmd_in(app, ns(instance="a", cmd=["true"])) == 0
    expected = ["exec", "-i", *(["-t"] if tty else []), "agentbox-a", "true"]
    assert app.docker.last("exec") == expected


def test_in_defaults_to_login_bash_without_command(app, monkeypatch):
    (app.paths.instances / "a").mkdir()
    app.docker.running.add("a")
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(sys, "stdout", SimpleNamespace(isatty=lambda: True))
    assert cmd_in(app, ns(instance="a", cmd=[])) == 0
    call = app.docker.last("exec")
    assert call == ["exec", "-i", "-t", "agentbox-a", "bash", "-l"]


def test_in_propagates_exec_exit_code(app):
    (app.paths.instances / "a").mkdir()
    app.docker.running.add("a")
    app.docker.fail_on.append("exec")
    assert cmd_in(app, ns(instance="a", cmd=["false"])) == 1


def test_down_missing_instance(app):
    with pytest.raises(AgentBoxError, match="unknown instance"):
        cmd_down(app, ns(instance="ghost"))


def test_down_invokes_compose_and_reports(app, capsys):
    (app.paths.instances / "a").mkdir()
    assert cmd_down(app, ns(instance="a")) == 0
    assert app.docker.last("down") is not None
    assert "data, override and artifacts persist" in capsys.readouterr().out


def test_down_captures_last_logs(app, capsys):
    (app.paths.instances / "a").mkdir()
    assert cmd_down(app, ns(instance="a")) == 0
    captured = (app.paths.logs / "a" / "last-down.log").read_text()
    assert captured == "container-log-output"
    capsys.readouterr()


def test_destroy_captures_last_logs(app):
    (app.paths.instances / "gone").mkdir()
    cmd_destroy(app, ns(instance="gone", force=True))
    assert (app.paths.logs / "gone" / "last.log").read_text() == "container-log-output"


