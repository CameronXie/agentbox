import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
INSTALL = ROOT / "scripts" / "install.sh"
UNINSTALL = ROOT / "scripts" / "uninstall.sh"


def run_script(script, home, bin_dir, config_home, extra_env=None):
    env = {
        **os.environ,
        "HOME": str(home),
        "AGENTBOX_BIN_DIR": str(bin_dir),
        "AGENTBOX_CONFIG_HOME": str(config_home),
        **(extra_env or {}),
    }
    return subprocess.run(["bash", str(script)], capture_output=True, text=True, env=env)


def setup(tmp_path):
    return tmp_path / "home", tmp_path / "bin", tmp_path / "cfg"


def test_install_creates_symlink_and_seeds_env(tmp_path):
    home, bin_dir, cfg = setup(tmp_path)
    result = run_script(INSTALL, home, bin_dir, cfg)
    assert result.returncode == 0, result.stderr
    link = bin_dir / "agentbox"
    assert link.is_symlink()
    assert os.path.realpath(link) == str(ROOT / "cli" / "agentbox")
    assert (cfg / "env").read_text() == (ROOT / "env.example").read_text()
    assert (cfg / "env").stat().st_mode & 0o777 == 0o600
    assert "seeded" in result.stdout
    assert "smoke-tested" in result.stdout
    assert "not on your PATH" in result.stdout


def test_install_never_overwrites_existing_env(tmp_path):
    home, bin_dir, cfg = setup(tmp_path)
    cfg.mkdir(parents=True)
    (cfg / "env").write_text("OPENAI_API_KEY=real\n")
    result = run_script(INSTALL, home, bin_dir, cfg)
    assert result.returncode == 0, result.stderr
    assert "kept existing" in result.stdout
    assert (cfg / "env").read_text() == "OPENAI_API_KEY=real\n"


def test_install_silent_when_bin_dir_on_path(tmp_path):
    home, bin_dir, cfg = setup(tmp_path)
    result = run_script(INSTALL, home, bin_dir, cfg, extra_env={"PATH": f"{bin_dir}:{os.environ['PATH']}"})
    assert result.returncode == 0, result.stderr
    assert "not on your PATH" not in result.stdout


def test_install_rejects_old_python(tmp_path):
    fake_bin = tmp_path / "fakebin"
    fake_bin.mkdir()
    fake = fake_bin / "python3"
    fake.write_text('#!/usr/bin/env bash\necho "agentbox: python 3.10+ required, found 3.9.6" >&2\nexit 1\n')
    fake.chmod(0o755)
    home, bin_dir, cfg = setup(tmp_path)
    result = run_script(INSTALL, home, bin_dir, cfg, extra_env={"PATH": f"{fake_bin}:{os.environ['PATH']}"})
    assert result.returncode == 1
    assert "could not start" in result.stderr
    assert "3.9.6" in result.stderr
    assert not (bin_dir / "agentbox").exists()


def test_install_rejects_missing_python(tmp_path):
    # a tool-only PATH: every command install.sh names resolves, python3
    # does not exist anywhere on it — independent of the host layout
    tools = tmp_path / "toolbin"
    tools.mkdir()
    for name in ("bash", "dirname", "chmod", "mkdir", "ln", "cp"):
        (tools / name).symlink_to(shutil.which(name))
    home, bin_dir, cfg = setup(tmp_path)
    result = run_script(INSTALL, home, bin_dir, cfg, extra_env={"PATH": str(tools)})
    assert result.returncode == 1
    assert "could not start" in result.stderr
    assert "python3" in result.stderr
    assert not (bin_dir / "agentbox").exists()


def test_uninstall_removes_symlink_keeps_state(tmp_path):
    home, bin_dir, cfg = setup(tmp_path)
    run_script(INSTALL, home, bin_dir, cfg)
    (cfg / "env").write_text("KEY=x\n")
    result = run_script(UNINSTALL, home, bin_dir, cfg)
    assert result.returncode == 0, result.stderr
    assert not (bin_dir / "agentbox").exists()
    assert (cfg / "env").read_text() == "KEY=x\n"
    assert "host state untouched" in result.stdout


def test_uninstall_idempotent(tmp_path):
    home, bin_dir, cfg = setup(tmp_path)
    result = run_script(UNINSTALL, home, bin_dir, cfg)
    assert result.returncode == 0, result.stderr
