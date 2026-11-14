from pathlib import Path

import pytest
from helpers import FakeDocker, ns

from agentbox.app import build_app
from agentbox.commands.host import config_get, config_set
from agentbox.config import Paths, load_config_file, write_config_file
from agentbox.errors import AgentBoxError


def test_load_config_file_parses_flat_lines(tmp_path):
    config_home = tmp_path / "config"
    config_home.mkdir()
    (config_home / "config.yaml").write_text("# comment\n\ndata_home: /from-file\nrepo: /repo-file\n")
    assert load_config_file(config_home) == {"data_home": "/from-file", "repo": "/repo-file"}


def test_load_config_file_missing(tmp_path):
    assert load_config_file(tmp_path) == {}


def test_write_then_load_roundtrip_preserves_unknown_keys(tmp_path):
    write_config_file(tmp_path, {"data_home": "/d", "future_key": "/f"})
    assert load_config_file(tmp_path) == {"data_home": "/d", "future_key": "/f"}


def make_paths(tmp_path, with_template):
    repo = tmp_path / "repo"
    repo.mkdir()
    if with_template:
        (repo / "env.example").write_text("OPENAI_API_KEY=\n")
    return Paths(
        repo=repo,
        config_home=tmp_path / "config",
        data_home=tmp_path / "data",
        state_home=tmp_path / "state",
        cache_home=tmp_path / "cache",
    )


def test_ensure_seeds_env_from_repo_template(tmp_path):
    paths = make_paths(tmp_path, with_template=True)
    paths.ensure()
    assert (tmp_path / "config" / "env").read_text() == "OPENAI_API_KEY=\n"


def test_ensure_falls_back_to_touch_without_template(tmp_path):
    paths = make_paths(tmp_path, with_template=False)
    paths.ensure()
    assert (tmp_path / "config" / "env").read_text() == ""


def test_ensure_never_overwrites_existing_env(tmp_path):
    paths = make_paths(tmp_path, with_template=True)
    paths.ensure()
    (tmp_path / "config" / "env").write_text("OPENAI_API_KEY=real\n")
    paths.ensure()
    assert (tmp_path / "config" / "env").read_text() == "OPENAI_API_KEY=real\n"


def test_config_set_rejects_unsafe_value(app):
    with pytest.raises(AgentBoxError, match="colon not allowed"):
        config_set(app, ns(key="data_home", value="/tmp/ev:il"))


def test_config_set_warns_on_spaces(app, capsys):
    config_set(app, ns(key="data_home", value="/tmp/with space"))
    assert "warning" in capsys.readouterr().out


def test_ensure_seeds_env_private(tmp_path):
    paths = make_paths(tmp_path, with_template=True)
    paths.ensure()
    env_mode = (tmp_path / "config" / "env").stat().st_mode & 0o777
    registry_mode = (tmp_path / "config" / "projects.yaml").stat().st_mode & 0o777
    assert env_mode == 0o600
    assert registry_mode != 0o600


def test_from_env_file_overrides_defaults(tmp_path):
    config_home = tmp_path / "config"
    config_home.mkdir()
    (config_home / "config.yaml").write_text("data_home: /from-file\nrepo: /repo-file\n")
    paths = Paths.from_env({"AGENTBOX_CONFIG_HOME": str(config_home)})
    assert str(paths.data_home) == "/from-file"
    assert str(paths.repo) == "/repo-file"
    assert paths.state_home == Path.home() / ".local" / "state" / "agentbox"


def test_from_env_env_vars_beat_file(tmp_path):
    config_home = tmp_path / "config"
    config_home.mkdir()
    (config_home / "config.yaml").write_text("data_home: /from-file\n")
    paths = Paths.from_env({"AGENTBOX_CONFIG_HOME": str(config_home), "AGENTBOX_DATA_HOME": "/from-env"})
    assert str(paths.data_home) == "/from-env"


def test_from_env_defaults_without_config(tmp_path):
    paths = Paths.from_env({"AGENTBOX_CONFIG_HOME": str(tmp_path)})
    home = Path.home()
    assert paths.config_home == tmp_path
    assert paths.data_home == home / ".local" / "share" / "agentbox"
    assert paths.cache_home == home / ".cache" / "agentbox"
    assert paths.repo == Path(__file__).resolve().parents[2]


def test_config_get_lists_effective(app, capsys):
    config_get(app, ns(key=None))
    out = capsys.readouterr().out
    for key in ("repo", "config_home", "data_home", "state_home", "cache_home"):
        assert f"{key}: " in out


def test_config_get_single_key(app, capsys):
    assert config_get(app, ns(key="data_home")) is None
    assert capsys.readouterr().out.strip() == str(app.paths.data_home)


def test_config_get_unknown_key(app):
    with pytest.raises(AgentBoxError, match="unknown config key 'nope'"):
        config_get(app, ns(key="nope"))


def test_config_set_persists_and_takes_effect(app, tmp_path, capsys):
    target = tmp_path / "alt-data"
    config_set(app, ns(key="data_home", value=str(target)))
    assert "set data_home" in capsys.readouterr().out
    assert load_config_file(app.paths.config_home) == {"data_home": str(target)}


def test_config_set_rejects_config_home(app):
    with pytest.raises(AgentBoxError, match="env-only"):
        config_set(app, ns(key="config_home", value="/x"))


def test_config_set_rejects_unknown_key(app):
    with pytest.raises(AgentBoxError, match="cannot be set"):
        config_set(app, ns(key="bogus", value="/x"))


def test_config_file_drives_effective_paths(tmp_path):
    config_home = tmp_path / "config"
    config_home.mkdir()
    write_config_file(config_home, {"state_home": str(tmp_path / "st"), "cache_home": str(tmp_path / "ca")})
    paths = Paths.from_env({"AGENTBOX_CONFIG_HOME": str(config_home)})
    app = build_app(paths=paths, docker=FakeDocker())
    config_get(app, ns(key="state_home"))
    assert app.paths.state_home == tmp_path / "st"
