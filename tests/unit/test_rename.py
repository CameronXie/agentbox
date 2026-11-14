import pytest
from helpers import add_project, ns

from agentbox.commands.project import cmd_rename
from agentbox.errors import AgentBoxError


def test_rename_rewrites_registry(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    app.registry.set("b", "/tmp/b")
    cmd_rename(app, ns(old="a", new="c"))
    assert app.registry.get("a") is None
    assert app.registry.get("c") == str((tmp_path / "pa").resolve())
    assert list(app.registry.entries()) == ["c", "b"]
    assert "renamed 'a' -> 'c'" in capsys.readouterr().out


def test_rename_rejects_invalid_new_name(app, tmp_path):
    add_project(app, tmp_path, name="a")
    with pytest.raises(AgentBoxError, match="invalid project name"):
        cmd_rename(app, ns(old="a", new="A"))


def test_rename_rejects_taken_new_name(app, tmp_path):
    add_project(app, tmp_path, name="a")
    app.registry.set("c", "/tmp/c")
    with pytest.raises(AgentBoxError, match="already registered"):
        cmd_rename(app, ns(old="a", new="c"))


def test_rename_warns_about_instances_and_artifacts(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    instance = app.paths.instances / "box"
    instance.mkdir()
    (instance / "projects").write_text("a\n")
    (app.paths.artifacts / "a").mkdir(parents=True)
    cmd_rename(app, ns(old="a", new="c"))
    out = capsys.readouterr().out
    assert "instance 'box' still references 'a'" in out
    assert f"artifacts remain at {app.paths.artifacts / 'a'}" in out


