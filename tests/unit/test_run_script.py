import os
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "agentbox-run.sh"


def make_repo(path, branch="main", filename="README.md", content="hello"):
    path.mkdir(parents=True)
    subprocess.run(["git", "init", "-q", "-b", branch, str(path)], check=True)
    (path / filename).write_text(content)
    subprocess.run(["git", "-C", str(path), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(path), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init"],
        check=True,
    )


def make_fake_opencode(bin_dir):
    bin_dir.mkdir(parents=True, exist_ok=True)
    opencode = bin_dir / "opencode"
    opencode.write_text(
        '#!/usr/bin/env bash\npwd >> "$FAKE_OPENCODE_OUT"\nprintf "%s\\n" "$@" >> "$FAKE_OPENCODE_OUT"\n'
    )
    opencode.chmod(0o755)


def run_script(tmp_path, cwd, env_extra, floor="{}"):
    """Run the entrypoint with a fake opencode on PATH.

    `floor` is the content of the deny floor file the script finds; None
    leaves the file absent, as in an image built without one.
    """
    bin_dir = tmp_path / "bin"
    make_fake_opencode(bin_dir)
    record = tmp_path / "record.txt"
    floor_file = tmp_path / "floor.json"
    if floor is not None:
        floor_file.write_text(floor)
    env = {
        **os.environ,
        "AGENTBOX_WORK_ROOT": str(tmp_path / "work"),
        "AGENTBOX_FLOOR_FILE": str(floor_file),
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "FAKE_OPENCODE_OUT": str(record),
        **env_extra,
    }
    result = subprocess.run(["bash", str(SCRIPT)], capture_output=True, text=True, env=env, cwd=str(cwd))
    return result, record


def test_task_mode_clones_and_runs(tmp_path):
    repo = tmp_path / "src-repo"
    make_repo(repo)
    (tmp_path / "work").mkdir()
    result, record = run_script(
        tmp_path, tmp_path, {"AGENTBOX_PROJECT_URL": str(repo), "AGENTBOX_TASK": "fix the tests"}
    )
    assert result.returncode == 0, result.stderr
    lines = record.read_text().splitlines()
    assert lines[0] == str(tmp_path / "work" / "src-repo")
    assert lines[1] == "run"
    assert lines[2] == "fix the tests"


def test_task_mode_clones_ref(tmp_path):
    repo = tmp_path / "src-repo"
    make_repo(repo)
    subprocess.run(["git", "-C", str(repo), "checkout", "-qb", "feature"], check=True)
    (repo / "feature.txt").write_text("on branch")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "feature"],
        check=True,
    )
    (tmp_path / "work").mkdir()
    result, _ = run_script(
        tmp_path,
        tmp_path,
        {"AGENTBOX_PROJECT_URL": str(repo), "AGENTBOX_PROJECT_REF": "feature", "AGENTBOX_TASK": "x"},
    )
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "work" / "src-repo" / "feature.txt").is_file()


def test_project_name_override(tmp_path):
    repo = tmp_path / "src-repo"
    make_repo(repo)
    (tmp_path / "work").mkdir()
    result, record = run_script(
        tmp_path, tmp_path, {"AGENTBOX_PROJECT_URL": str(repo), "AGENTBOX_PROJECT_NAME": "custom", "AGENTBOX_TASK": "x"}
    )
    assert result.returncode == 0, result.stderr
    assert record.read_text().splitlines()[0] == str(tmp_path / "work" / "custom")


def test_task_mode_requires_task(tmp_path):
    result, _ = run_script(tmp_path, tmp_path, {"AGENTBOX_MODE": "task"})
    assert result.returncode != 0
    assert "AGENTBOX_TASK is required" in result.stderr


def test_serve_mode_binds_all_interfaces(tmp_path):
    result, record = run_script(tmp_path, tmp_path, {"AGENTBOX_MODE": "serve"})
    assert result.returncode == 0, result.stderr
    assert record.read_text().splitlines()[1:] == ["--standalone"]


def test_unknown_mode_fails_before_cloning(tmp_path):
    """Validation comes first: an unknown mode must not cost a clone."""
    repo = tmp_path / "src-repo"
    make_repo(repo)
    (tmp_path / "work").mkdir()
    result, _ = run_script(
        tmp_path, tmp_path, {"AGENTBOX_MODE": "bogus", "AGENTBOX_TASK": "x", "AGENTBOX_PROJECT_URL": str(repo)}
    )
    assert result.returncode == 1
    assert "unknown AGENTBOX_MODE 'bogus'" in result.stderr
    assert not (tmp_path / "work" / "src-repo").exists()


@pytest.mark.parametrize("mode", ["task", "serve", "shell"])
@pytest.mark.parametrize("floor", [None, "", "\n"])
def test_unattended_run_refuses_without_a_deny_floor(tmp_path, mode, floor):
    """Nobody reads a warning in an unattended run: no floor, no start."""
    result, record = run_script(tmp_path, tmp_path, {"AGENTBOX_MODE": mode, "AGENTBOX_TASK": "x"}, floor=floor)
    assert result.returncode == 1
    assert "deny floor missing or empty" in result.stderr
    assert not record.exists()


def test_without_url_runs_in_cwd(tmp_path):
    cwd = tmp_path / "cwd"
    cwd.mkdir()
    result, record = run_script(tmp_path, cwd, {"AGENTBOX_TASK": "x"})
    assert result.returncode == 0, result.stderr
    assert record.read_text().splitlines()[0] == str(cwd)


def test_shell_mode_exits_cleanly(tmp_path):
    result, record = run_script(tmp_path, tmp_path, {"AGENTBOX_MODE": "shell"})
    assert result.returncode == 0, result.stderr
    assert not record.exists()
