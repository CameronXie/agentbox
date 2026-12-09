from pathlib import Path

import pytest
from helpers import ns

from agentbox.app import build_app
from agentbox.commands.host import cmd_purge
from agentbox.config import Paths
from agentbox.errors import AgentBoxError


def test_purge_force_removes_all_roots(app):
    roots = (app.paths.config_home, app.paths.data_home, app.paths.state_home, app.paths.cache_home)
    for root in roots:
        marker = root / "sentinel"
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("x")
    cmd_purge(app, ns(force=True, image=False))
    for root in roots:
        assert not root.exists()


def test_purge_prompt_aborts_and_keeps_state(app, monkeypatch, capsys):
    marker = app.paths.data_home / "artifacts" / "keep"
    marker.mkdir(parents=True, exist_ok=True)
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    cmd_purge(app, ns(force=False, image=False))
    assert marker.exists()
    assert "aborted" in capsys.readouterr().out


def test_purge_prompt_lists_roots(app, monkeypatch):
    prompts = []
    monkeypatch.setattr("builtins.input", lambda prompt: prompts.append(prompt) or "y")
    cmd_purge(app, ns(force=False, image=False))
    assert str(app.paths.data_home) in prompts[0]
    assert str(app.paths.config_home) in prompts[0]


def test_purge_reports_when_clean(tmp_path, capsys):
    from helpers import FakeDocker

    paths = Paths(
        repo=tmp_path / "repo",
        config_home=tmp_path / "nowhere-c",
        data_home=tmp_path / "nowhere-d",
        state_home=tmp_path / "nowhere-s",
        cache_home=tmp_path / "nowhere-x",
    )
    pristine = build_app(paths=paths, docker=FakeDocker())
    cmd_purge(pristine, ns(force=False, image=False))
    assert "nothing to purge" in capsys.readouterr().out


def test_purge_refuses_unsafe_roots(tmp_path, capsys):
    from helpers import FakeDocker

    paths = Paths(
        repo=tmp_path / "repo",
        config_home=tmp_path / "agentbox-config",
        data_home=Path("/usr"),
        state_home=tmp_path / "agentbox-state",
        cache_home=tmp_path / "agentbox-cache",
    )
    for root in (paths.config_home, paths.state_home, paths.cache_home):
        root.mkdir(parents=True)
    guarded = build_app(paths=paths, docker=FakeDocker())
    cmd_purge(guarded, ns(force=True, image=False))
    captured = capsys.readouterr()
    assert "refusing to remove /usr" in captured.err
    assert not paths.config_home.exists()
    assert Path("/usr").is_dir()


def test_purge_refuses_non_agentbox_named_root(tmp_path, capsys):
    """A deep-but-wrong AGENTBOX_DATA_HOME (e.g. ~/.local/share) must never be rmtree'd."""
    from helpers import FakeDocker

    wrong_root = tmp_path / "share"
    (wrong_root / "precious").mkdir(parents=True)
    paths = Paths(
        repo=tmp_path / "repo",
        config_home=tmp_path / "agentbox-config",
        data_home=wrong_root,
        state_home=tmp_path / "agentbox-state",
        cache_home=tmp_path / "agentbox-cache",
    )
    for root in (paths.config_home, paths.state_home, paths.cache_home):
        root.mkdir(parents=True)
    guarded = build_app(paths=paths, docker=FakeDocker())
    cmd_purge(guarded, ns(force=True, image=False))
    assert f"refusing to remove {wrong_root}" in capsys.readouterr().err
    assert (wrong_root / "precious").is_dir()


def test_purge_image_flag_invokes_rmi(app, capsys):
    cmd_purge(app, ns(force=True, image=True))
    assert app.docker.last("rmi") == ["rmi", "agentbox:latest"]
    assert "removed image agentbox:latest" in capsys.readouterr().out


def test_purge_image_flag_names_an_unreachable_daemon(app, capsys):
    """Without a daemon nothing is known about the image — neither that it is missing nor that it is in use."""
    app.docker.healthy = False
    cmd_purge(app, ns(force=True, image=True))
    captured = capsys.readouterr()
    assert app.docker.last("rmi") is None
    assert "image agentbox:latest was not removed" in captured.err
    assert "docker rmi agentbox:latest" in captured.err
    assert "missing or in use" not in captured.out


def test_purge_removes_containers_before_state(app, capsys):
    """A box left running would be bound to directories that no longer
    exist, invisible to every later command."""
    state = (app.paths.config_home, app.paths.data_home, app.paths.state_home)
    for root in state:
        (root / "sentinel").write_text("x")
    (app.paths.instances / "box").mkdir()
    app.docker.containers.add("box")
    real_rm = app.docker.rm_force_quiet

    def rm_while_the_state_still_exists(project):
        assert all((root / "sentinel").exists() for root in state), "the box went only after its state"
        real_rm(project)

    app.docker.rm_force_quiet = rm_while_the_state_still_exists
    cmd_purge(app, ns(force=True, image=False))
    removals = [call for call in app.docker.calls if call[:2] == ["rm", "-f"]]
    assert removals == [["rm", "-f", "agentbox-box"]]
    assert "removed the containers of 1 instance(s)" in capsys.readouterr().out


def test_purge_refuses_when_a_container_survives(app, capsys):
    """A box that outlives its removal must not be left bound to directories that are gone."""
    state = (app.paths.config_home, app.paths.data_home, app.paths.state_home)
    for root in state:
        (root / "sentinel").write_text("x")
    (app.paths.instances / "box").mkdir()
    app.docker.containers.add("box")
    app.docker.rm_fails_for.add("box")
    with pytest.raises(AgentBoxError, match="could not remove agentbox-box"):
        cmd_purge(app, ns(force=True, image=False))
    assert all((root / "sentinel").exists() for root in state)
    assert "removed the containers" not in capsys.readouterr().out


def test_purge_names_boxes_it_cannot_stop(app, capsys):
    """With docker unreachable nothing is claimed removed; purge still clears a dockerless host."""
    app.docker.healthy = False
    (app.paths.instances / "box").mkdir()
    cmd_purge(app, ns(force=True, image=False))
    captured = capsys.readouterr()
    assert "removed the containers" not in captured.out
    assert "docker is unreachable" in captured.err and "docker rm -f agentbox-box" in captured.err
    assert not app.paths.data_home.exists()
