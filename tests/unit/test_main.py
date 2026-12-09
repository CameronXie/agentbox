import runpy
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers import FakeDocker

from agentbox import __version__, python_supported
from agentbox.cli import main
from agentbox.commands import confirm
from agentbox.config import Paths

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def env(tmp_path, monkeypatch):
    for var, value in (
        ("AGENTBOX_CONFIG_HOME", str(tmp_path / "config")),
        ("AGENTBOX_DATA_HOME", str(tmp_path / "data")),
        ("AGENTBOX_STATE_HOME", str(tmp_path / "state")),
    ):
        monkeypatch.setenv(var, value)


def test_version(env, capsys):
    assert main(["version"]) == 0
    assert capsys.readouterr().out.strip() == __version__


def test_version_flag(env, capsys):
    with pytest.raises(SystemExit) as exc:
        main(["--version"])
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == __version__


def test_version_flag_matches_subcommand(env):
    flag = subprocess.run(
        [sys.executable, str(ROOT / "cli" / "agentbox"), "--version"],
        capture_output=True,
        text=True,
    )
    subcommand = subprocess.run(
        [sys.executable, str(ROOT / "cli" / "agentbox"), "version"],
        capture_output=True,
        text=True,
    )
    assert flag.returncode == 0 and subcommand.returncode == 0
    assert flag.stdout == subcommand.stdout


def test_version_single_sourced_with_package_metadata():
    from importlib.metadata import version

    assert version("agentbox") == __version__


def test_help(env, capsys):
    assert main(["help"]) == 0
    assert "usage:" in capsys.readouterr().out


def test_no_command_prints_help_and_fails(env, capsys):
    assert main([]) == 1
    assert "usage:" in capsys.readouterr().err


def test_error_boundary_prefixes_and_exits_1(env, tmp_path, capsys):
    assert main(["add", str(tmp_path / "nope")]) == 1
    assert capsys.readouterr().err.startswith("agentbox:")


def test_os_error_is_reported_not_a_traceback(env, capsys):
    """An unreadable state file is a user-facing failure."""
    Paths.from_env().config_home.mkdir(parents=True, exist_ok=True)
    Paths.from_env().registry.mkdir()  # a directory where the file should be
    assert main(["ls", "--projects"]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("agentbox:")
    assert "Traceback" not in captured.err


def test_os_error_before_any_handler_is_reported_not_a_traceback(env, capsys):
    """The boundary starts at the first state read, not inside a handler."""
    (Paths.from_env().config_home / "config.yaml").mkdir(parents=True)  # a directory where the file should be
    assert main(["ls", "--projects"]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("agentbox:")
    assert "Traceback" not in captured.err


def test_non_utf8_state_file_is_reported_not_a_traceback(env, capsys):
    registry = Paths.from_env().registry
    registry.parent.mkdir(parents=True)
    registry.write_bytes(b"a: /tmp/caf\xe9\n")
    assert main(["ls", "--projects"]) == 1
    captured = capsys.readouterr()
    assert captured.err.startswith("agentbox:")
    assert "not UTF-8" in captured.err


def test_interrupt_exits_quietly(env, monkeypatch, capsys):
    def interrupted(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr("agentbox.commands.instance.cmd_ls", interrupted)
    assert main(["ls"]) == 130
    assert capsys.readouterr().err == ""


@pytest.fixture
def no_tty(monkeypatch):
    """Neither stream is a terminal, whatever machine runs pytest: `in`
    allocates a pty only when both are."""
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(isatty=lambda: False))
    monkeypatch.setattr(sys, "stdout", SimpleNamespace(isatty=lambda: False))


@pytest.mark.parametrize("command", ["in", "exec"])
def test_everything_after_dash_dash_reaches_docker_exec_literally(env, no_tty, command):
    (Paths.from_env().instances / "a").mkdir(parents=True)
    docker = FakeDocker()
    docker.running.add("a")
    argv = [command, "a", "--", "echo", "--not-a-flag", "two words"]
    assert main(argv, docker=docker) == 0
    assert docker.last("exec") == ["exec", "-i", "agentbox-a", "echo", "--not-a-flag", "two words"]


def test_in_refuses_a_box_that_is_not_running(env, no_tty, capsys):
    (Paths.from_env().instances / "a").mkdir(parents=True)
    assert main(["in", "a", "--", "echo", "ok"], docker=FakeDocker()) == 1
    assert "not running" in capsys.readouterr().err


def test_main_ensures_state_dirs(env, tmp_path):
    main(["add", str(tmp_path / "nope")])
    assert Paths.from_env().config_home.is_dir()


def test_run_module_entry(monkeypatch, env, capsys):
    monkeypatch.setattr(sys, "argv", ["agentbox", "version"])
    with pytest.raises(SystemExit) as exc:
        runpy.run_module("agentbox", run_name="__main__")
    assert exc.value.code == 0
    assert capsys.readouterr().out.strip() == __version__


def test_shim_executable(env):
    result = subprocess.run(
        [sys.executable, str(ROOT / "cli" / "agentbox"), "version"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    assert result.stdout.strip() == __version__


def test_confirm_eof_is_false(monkeypatch):
    def eof(prompt):
        raise EOFError

    monkeypatch.setattr("builtins.input", eof)
    assert confirm("Proceed? [y/N] ") is False


@pytest.mark.parametrize(
    ("version_info", "expected"),
    [((3, 9, 6), False), ((3, 10, 0), True), ((3, 14, 7), True), ((3, 11,), True)],
)
def test_python_supported(version_info, expected):
    assert python_supported(version_info) is expected
