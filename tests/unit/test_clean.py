from helpers import ns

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


