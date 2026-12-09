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
    assert "instance 'box' still references 'a'" in capsys.readouterr().err


def test_rename_carries_artifacts(app, tmp_path, capsys):
    """The kit writes under artifacts/<project>/, so the folder follows the name."""
    add_project(app, tmp_path, name="a")
    (app.paths.artifacts / "a").mkdir()
    (app.paths.artifacts / "a" / "design.md").write_text("approved")
    cmd_rename(app, ns(old="a", new="c"))
    assert not (app.paths.artifacts / "a").exists()
    assert (app.paths.artifacts / "c" / "design.md").is_file()
    assert "artifacts moved to" in capsys.readouterr().out


def test_rename_leaves_artifacts_when_the_new_folder_exists(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    (app.paths.artifacts / "a").mkdir()
    (app.paths.artifacts / "c").mkdir()
    cmd_rename(app, ns(old="a", new="c"))
    assert (app.paths.artifacts / "a").is_dir() and (app.paths.artifacts / "c").is_dir()
    assert "agentbox clean will offer to delete" in capsys.readouterr().err


def test_rename_refuses_when_artifacts_cannot_move(app, tmp_path, monkeypatch):
    """The move runs first: a failure leaves the registry and the folder as they were, and says so."""
    add_project(app, tmp_path, name="a")
    (app.paths.artifacts / "a").mkdir()

    def refuse(*args):
        raise OSError(13, "Permission denied")

    monkeypatch.setattr("agentbox.commands.project.shutil.move", refuse)
    with pytest.raises(AgentBoxError, match=r"nothing renamed \(Permission denied\)"):
        cmd_rename(app, ns(old="a", new="c"))
    assert app.registry.get("a") is not None and app.registry.get("c") is None
    assert (app.paths.artifacts / "a").is_dir() and not (app.paths.artifacts / "c").exists()


def test_rename_puts_artifacts_back_when_the_registry_cannot_be_written(app, tmp_path, monkeypatch):
    """The registry is the record: a failed write must not leave the folder where the record cannot find it."""
    add_project(app, tmp_path, name="a")
    (app.paths.artifacts / "a").mkdir()
    (app.paths.artifacts / "a" / "design.md").write_text("approved")

    def full_disk(*args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr("agentbox.registry.write_text_atomic", full_disk)
    with pytest.raises(OSError, match="No space left"):
        cmd_rename(app, ns(old="a", new="c"))
    assert app.registry.get("a") is not None and app.registry.get("c") is None
    assert (app.paths.artifacts / "a" / "design.md").is_file() and not (app.paths.artifacts / "c").exists()


