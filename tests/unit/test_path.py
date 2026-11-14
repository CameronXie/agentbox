import pytest
from helpers import add_project, ns

from agentbox.commands.host import cmd_path
from agentbox.errors import AgentBoxError


def test_path_artifacts(app, capsys):
    cmd_path(app, ns(what="artifacts", name=None))
    assert capsys.readouterr().out.strip() == str(app.paths.artifacts)


def test_path_artifacts_with_project(app, capsys):
    cmd_path(app, ns(what="artifacts", name="a"))
    assert capsys.readouterr().out.strip() == str(app.paths.artifacts / "a")


def test_path_instance(app, capsys):
    cmd_path(app, ns(what="instance", name="a"))
    assert capsys.readouterr().out.strip() == str(app.paths.instances / "a")


def test_path_logs(app, capsys):
    cmd_path(app, ns(what="logs", name=None))
    assert capsys.readouterr().out.strip() == str(app.paths.logs)


def test_path_logs_with_instance(app, capsys):
    cmd_path(app, ns(what="logs", name="a"))
    assert capsys.readouterr().out.strip() == str(app.paths.logs / "a")


def test_path_project_requires_registration(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    capsys.readouterr()
    cmd_path(app, ns(what="project", name="a"))
    assert capsys.readouterr().out.strip() == str((tmp_path / "pa").resolve())


def test_path_project_unknown(app):
    with pytest.raises(AgentBoxError, match="not registered"):
        cmd_path(app, ns(what="project", name="ghost"))


def test_path_requires_name_for_instance_and_project(app):
    with pytest.raises(AgentBoxError, match="requires a name"):
        cmd_path(app, ns(what="instance", name=None))
    with pytest.raises(AgentBoxError, match="requires a name"):
        cmd_path(app, ns(what="project", name=None))
