import sys
from types import SimpleNamespace

import pytest
from helpers import make_instance, ns

from agentbox.commands.instance import cmd_destroy, cmd_down, cmd_in
from agentbox.compose import ComposeProject
from agentbox.docker import Docker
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


def test_down_failure_reports_compose_error(app, capsys):
    (app.paths.instances / "a").mkdir()
    app.docker.fail_on.append("down")
    assert cmd_down(app, ns(instance="a")) == 1
    captured = capsys.readouterr()
    assert "docker compose down failed" in captured.err
    assert "is down" not in captured.out


def noisy_stand_in(tmp_path):
    """A docker stand-in that records every call and prints output outside UTF-8
    for `logs`. Its name must not end in "docker" — conftest stops those."""
    calls = tmp_path / "calls"
    stand_in = tmp_path / "standin"
    stand_in.write_text(
        f'#!/bin/sh\necho "$*" >> "{calls}"\n[ "$1" = logs ] && printf "out \\377\\376 end\\n"\nexit 0\n'
    )
    stand_in.chmod(0o755)
    return stand_in


def test_down_captures_output_that_is_not_utf8_and_still_stops_the_box(app, tmp_path):
    """A stray byte in a box's output must not leave the box running: the capture is not what `down` is for."""
    (app.paths.instances / "a").mkdir()
    app.docker = Docker(str(noisy_stand_in(tmp_path)))
    assert cmd_down(app, ns(instance="a")) == 0
    captured = (app.paths.logs / "a" / "last-down.log").read_text(encoding="utf-8")
    assert captured == "out \ufffd\ufffd end\n"
    assert "down --remove-orphans" in (tmp_path / "calls").read_text()


def test_destroy_without_override_skips_compose_down(app):
    (app.paths.instances / "gone").mkdir()
    cmd_destroy(app, ns(instance="gone", force=True))
    assert app.docker.last("down") is None
    assert app.docker.last("rm") == ["rm", "-f", "agentbox-gone"]


def test_destroy_captures_last_logs(app):
    (app.paths.instances / "gone").mkdir()
    cmd_destroy(app, ns(instance="gone", force=True))
    assert (app.paths.logs / "gone" / "last.log").read_text() == "container-log-output"


def test_destroy_refuses_when_the_container_survives(app, capsys):
    """A box that outlives its removal keeps the instance dir: without it the box
    would run on, invisible to every later command."""
    make_instance(app, "a", ["a"])
    app.docker.rm_fails_for.add("a")
    with pytest.raises(AgentBoxError, match="could not remove agentbox-a — instance not destroyed"):
        cmd_destroy(app, ns(instance="a", force=True))
    assert (app.paths.instances / "a").is_dir()
    assert "destroyed instance" not in capsys.readouterr().out


def test_destroy_names_a_box_it_cannot_remove_without_docker(app, capsys):
    """A dockerless host still clears an instance that was never started; the box is named, not guessed about."""
    make_instance(app, "a", ["a"])
    app.docker.healthy = False
    cmd_destroy(app, ns(instance="a", force=True))
    captured = capsys.readouterr()
    assert not (app.paths.instances / "a").exists()
    assert "docker rm -f agentbox-a" in captured.err
    assert "destroyed instance 'a'" in captured.out


