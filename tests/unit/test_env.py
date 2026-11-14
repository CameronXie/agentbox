import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "agentbox-env.sh"


def run_env_shell(work, snippet):
    """Source the env script in a fresh bash and return (rc, stdout)."""
    return subprocess.run(
        ["bash", "-c", f"source {SCRIPT}; {snippet}"],
        capture_output=True,
        text=True,
        env={**os.environ, "AGENTBOX_WORK_ROOT": str(work)},
    )


def test_env_script_merges_agentbox_env(tmp_path):
    work = tmp_path / "work"
    (work / "a").mkdir(parents=True)
    (work / "b").mkdir(parents=True)
    (work / "a" / ".agentbox").mkdir()
    (work / "a" / ".agentbox" / ".env").write_text(
        "# comment\n\nALPHA=from-a\nSHARED=from-a\nBAD KEY=x\nEQUALS=a=b\n"
    )
    (work / "b" / ".agentbox").mkdir()
    (work / "b" / ".agentbox" / ".env").write_text("BETA=from-b\nSHARED=from-b\n")
    result = subprocess.run(
        ["bash", "-c", f"source {SCRIPT}; printf '%s' \"$ALPHA|$BETA|$SHARED|$EQUALS\""],
        capture_output=True,
        text=True,
        env={**os.environ, "AGENTBOX_WORK_ROOT": str(work), "SHARED": "from-instance"},
    )
    assert result.returncode == 0
    assert result.stdout == "from-a|from-b|from-b|a=b"


def test_env_script_ignores_bare_project_env(tmp_path):
    work = tmp_path / "work"
    (work / "a").mkdir(parents=True)
    (work / "a" / ".env").write_text("SECRET=should-not-merge\n")
    result = subprocess.run(
        ["bash", "-c", f"source {SCRIPT}; printf '%s' \"${{SECRET:-unset}}\""],
        capture_output=True,
        text=True,
        env={**os.environ, "AGENTBOX_WORK_ROOT": str(work)},
    )
    assert result.returncode == 0
    assert result.stdout == "unset"


def test_env_script_skips_reserved_keys(tmp_path):
    """A project env must not hijack PATH/LD_PRELOAD/PYTHONHOME — the shell's
    integrity is not part of the merge contract."""
    work = tmp_path / "work"
    (work / "a" / ".agentbox").mkdir(parents=True)
    (work / "a" / ".agentbox" / ".env").write_text(
        "PATH=/hijacked\nLD_PRELOAD=/evil.so\nPYTHONHOME=/evil\nGOOD=1\n"
    )
    passed_path = os.environ.get("PATH", "")
    result = run_env_shell(work, 'printf \'%s\' "$PATH|${LD_PRELOAD:-}|${PYTHONHOME:-}|$GOOD"')
    assert result.returncode == 0
    assert result.stdout == f"{passed_path}|||1"


def test_env_script_no_work_root(tmp_path):
    result = subprocess.run(
        ["bash", "-c", f"source {SCRIPT}; echo ok"],
        capture_output=True,
        text=True,
        env={**os.environ, "AGENTBOX_WORK_ROOT": str(tmp_path / "missing")},
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "ok"


