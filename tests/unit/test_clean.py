from helpers import add_project, ns

from agentbox.commands.host import cmd_clean


def test_clean_removes_orphans_with_confirmation(app, monkeypatch, capsys):
    orphan = app.paths.instances / "orphan"
    orphan.mkdir()
    keep = app.paths.instances / "keep"
    keep.mkdir()
    (keep / "projects").write_text("a\n")
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    cmd_clean(app, ns(force=False))
    assert not orphan.exists()
    assert keep.exists()
    assert "removed orphaned instance 'orphan'" in capsys.readouterr().out


def test_clean_abort_keeps_orphan(app, monkeypatch):
    orphan = app.paths.instances / "orphan"
    orphan.mkdir()
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    cmd_clean(app, ns(force=False))
    assert orphan.exists()


def test_clean_force_skips_prompt(app):
    orphan = app.paths.instances / "orphan"
    orphan.mkdir()
    cmd_clean(app, ns(force=True))
    assert not orphan.exists()


def test_clean_reports_no_orphans(app, capsys):
    cmd_clean(app, ns(force=True))
    assert "no orphaned instances" in capsys.readouterr().out


def test_clean_clears_cache_and_empty_log_dirs(app, capsys):
    (app.paths.cache_home / "junk").mkdir(parents=True)
    (app.paths.cache_home / "file").write_text("x")
    (app.paths.logs / "empty").mkdir(parents=True)
    (app.paths.logs / "full" / "x").mkdir(parents=True)
    cmd_clean(app, ns(force=True))
    assert not (app.paths.cache_home / "junk").exists()
    assert not (app.paths.cache_home / "file").exists()
    assert not (app.paths.logs / "empty").exists()
    assert (app.paths.logs / "full").exists()
    assert "cleared 2 cache entries" in capsys.readouterr().out


def test_clean_removes_orphaned_artifacts_with_confirmation(app, tmp_path, monkeypatch, capsys):
    add_project(app, tmp_path, name="kept")
    (app.paths.artifacts / "kept").mkdir()
    (app.paths.artifacts / "gone").mkdir()
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    cmd_clean(app, ns(force=False))
    assert (app.paths.artifacts / "kept").is_dir()
    assert not (app.paths.artifacts / "gone").exists()
    assert "removed orphaned artifacts 'gone'" in capsys.readouterr().out


def test_clean_abort_keeps_orphaned_artifacts(app, tmp_path, monkeypatch):
    add_project(app, tmp_path)
    (app.paths.artifacts / "gone").mkdir()
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    cmd_clean(app, ns(force=False))
    assert (app.paths.artifacts / "gone").exists()


def test_clean_refuses_artifact_sweep_while_registry_is_empty(app, capsys):
    """With no registrations every folder looks orphaned, and artifacts are
    the one thing agentbox cannot rebuild."""
    (app.paths.artifacts / "precious").mkdir()
    cmd_clean(app, ns(force=True))
    captured = capsys.readouterr()
    assert (app.paths.artifacts / "precious").is_dir()
    assert "registry is empty" in captured.err


def test_clean_reports_no_orphaned_artifacts(app, capsys):
    cmd_clean(app, ns(force=True))
    assert "no orphaned artifacts" in capsys.readouterr().out


def test_clean_skips_a_symlinked_artifact_entry(app, tmp_path):
    """A link is not a folder agentbox created. rmtree refuses it, and the
    sweeps after the artifact one must still run."""
    add_project(app, tmp_path, name="kept")
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (app.paths.artifacts / "link").symlink_to(elsewhere)
    (app.paths.cache_home / "stale").mkdir(parents=True)
    cmd_clean(app, ns(force=True))
    assert (app.paths.artifacts / "link").is_symlink() and elsewhere.is_dir()
    assert not (app.paths.cache_home / "stale").exists()


def test_clean_keeps_an_orphan_whose_container_survives(app, capsys):
    """The dir describes the box: without it the box would run on, invisible to every
    later command. The rest of the sweep still runs."""
    (app.paths.instances / "orphan").mkdir()
    (app.paths.instances / "easy").mkdir()
    app.docker.containers.add("orphan")
    app.docker.rm_fails_for.add("orphan")
    cmd_clean(app, ns(force=True))
    captured = capsys.readouterr()
    assert (app.paths.instances / "orphan").is_dir()
    assert not (app.paths.instances / "easy").exists()
    assert "could not remove agentbox-orphan" in captured.err and "run clean again" in captured.err
    assert "removed orphaned instance 'easy'" in captured.out


def test_clean_names_a_box_it_cannot_remove_without_docker(app, capsys):
    (app.paths.instances / "orphan").mkdir()
    app.docker.healthy = False
    cmd_clean(app, ns(force=True))
    captured = capsys.readouterr()
    assert not (app.paths.instances / "orphan").exists()
    assert "docker rm -f agentbox-orphan" in captured.err


