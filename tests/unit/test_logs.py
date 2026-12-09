import pytest
from helpers import ns

from agentbox.commands.instance import cmd_logs
from agentbox.errors import AgentBoxError


def test_logs_unknown_instance(app):
    with pytest.raises(AgentBoxError, match="unknown instance"):
        cmd_logs(app, ns(instance="ghost", follow=False, last=False))


def test_logs_invokes_docker(app):
    (app.paths.instances / "a").mkdir()
    assert cmd_logs(app, ns(instance="a", follow=False, last=False)) == 0
    assert app.docker.last("logs") == ["logs", "agentbox-a"]


def test_logs_follow_flag(app):
    (app.paths.instances / "a").mkdir()
    assert cmd_logs(app, ns(instance="a", follow=True, last=False)) == 0
    assert app.docker.last("logs") == ["logs", "-f", "agentbox-a"]


def test_logs_last_prints_captured_log(app, capsys):
    (app.paths.instances / "a").mkdir()
    (app.paths.logs / "a").mkdir(parents=True)
    (app.paths.logs / "a" / "last-down.log").write_text("captured-output")
    assert cmd_logs(app, ns(instance="a", follow=False, last=True)) == 0
    assert capsys.readouterr().out == "captured-output"
    assert app.docker.last("logs") is None


def test_logs_last_shows_bytes_outside_utf8_replaced(app, capsys):
    """A captured log is data: what a box printed outside UTF-8 is shown, not raised."""
    (app.paths.instances / "a").mkdir()
    (app.paths.logs / "a").mkdir(parents=True)
    (app.paths.logs / "a" / "last.log").write_bytes(b"progress \xff\xfe 100%\n")
    assert cmd_logs(app, ns(instance="a", follow=False, last=True)) == 0
    assert capsys.readouterr().out == "progress \ufffd\ufffd 100%\n"


def test_logs_last_prefers_most_recent_capture(app, capsys):
    (app.paths.instances / "a").mkdir()
    log_dir = app.paths.logs / "a"
    log_dir.mkdir(parents=True)
    (log_dir / "last-down.log").write_text("older")
    (log_dir / "last.log").write_text("newer")
    assert cmd_logs(app, ns(instance="a", follow=False, last=True)) == 0
    assert capsys.readouterr().out == "newer"


def test_logs_last_without_captures_reports(app, capsys):
    (app.paths.instances / "a").mkdir()
    assert cmd_logs(app, ns(instance="a", follow=False, last=True)) == 0
    assert "no captured logs" in capsys.readouterr().out
