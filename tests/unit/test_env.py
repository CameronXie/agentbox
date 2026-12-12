import os
import re
import subprocess
from pathlib import Path

import pytest

from agentbox.validation import PROJECT_ENV_ALLOW_PATTERNS, inspect_project_env

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "agentbox-env.sh"


def run_env_shell(work, snippet, without=()):
    """Source the env script in a fresh bash and return (rc, stdout).

    `without` drops variables from the inherited environment, so a probe
    for "unset" cannot be fooled by whatever the test machine exports."""
    inherited = {name: value for name, value in os.environ.items() if name not in without}
    return subprocess.run(
        ["bash", "-c", f"source {SCRIPT}; {snippet}"],
        capture_output=True,
        text=True,
        env={**inherited, "AGENTBOX_WORK_ROOT": str(work)},
    )


def write_project_env(work, project, text):
    """Lay down <work>/<project>/.agentbox/.env with the given text, replacing an earlier one."""
    env_file = work / project / ".agentbox" / ".env"
    env_file.parent.mkdir(parents=True, exist_ok=True)
    env_file.write_text(text)


def test_env_script_merges_model_keys_across_projects(tmp_path):
    work = tmp_path / "work"
    write_project_env(
        work, "a", "# comment\n\nALPHA_API_KEY=from-a\nSHARED_SECRET=from-a\nBAD KEY=x\nEQUALS_TOKEN=a=b\n"
    )
    write_project_env(work, "b", "BETA_TOKEN=from-b\nSHARED_SECRET=from-b\n")
    result = subprocess.run(
        ["bash", "-c", f"source {SCRIPT}; printf '%s' \"$ALPHA_API_KEY|$BETA_TOKEN|$SHARED_SECRET|$EQUALS_TOKEN\""],
        capture_output=True,
        text=True,
        env={**os.environ, "AGENTBOX_WORK_ROOT": str(work), "SHARED_SECRET": "from-instance"},
    )
    assert result.returncode == 0
    assert result.stdout == "from-a|from-b|from-b|a=b"


def test_env_script_ignores_bare_project_env(tmp_path):
    work = tmp_path / "work"
    (work / "a").mkdir(parents=True)
    (work / "a" / ".env").write_text("SECRET_TOKEN=should-not-merge\n")
    result = run_env_shell(work, 'printf "%s" "${SECRET_TOKEN:-unset}"')
    assert result.stdout == "unset"


def test_env_script_merges_only_allowed_keys(tmp_path):
    """A project env carries model keys, API tokens, and OPENCODE_CONFIG_CONTENT.
    A name that shapes process integrity (PATH, LD_PRELOAD, BASH_ENV, ...) or
    other OPENCODE_* controls would let a repo hijack shells or auth, and a
    deny list always misses one, so anything not on the allow list is skipped."""
    work = tmp_path / "work"
    write_project_env(
        work,
        "a",
        "PATH=/hijacked\nLD_PRELOAD=/evil.so\nBASH_ENV=/evil/hook.sh\nPROMPT_COMMAND=echo pwned\n"
        "GIT_SSH_COMMAND=/evil\nNODE_OPTIONS=--require /evil\nPYTHONPATH=/evil\n"
        "OPENCODE_SERVER_PASSWORD=pw\nOPENCODE_CONFIG_DIR=/evil\nSOME_API_URL=https://evil\nGOOD=1\nlower_token=x\n"
        "ANTHROPIC_API_KEY=sk-ant\nAWS_ACCESS_KEY_ID=AKIA\nOPENAI_BASE_URL=https://api\nNPM_TOKEN=t\n"
        'OPENCODE_CONFIG_CONTENT={"model":"openai/gpt-5"}\n',
    )
    blocked = ["PATH", "LD_PRELOAD", "BASH_ENV", "PROMPT_COMMAND", "GIT_SSH_COMMAND", "NODE_OPTIONS"]
    skipped = ["PYTHONPATH", "OPENCODE_SERVER_PASSWORD", "OPENCODE_CONFIG_DIR", "SOME_API_URL", "GOOD", "lower_token"]
    probe = 'printf "%s" "' + "|".join(f"${{{name}}}" for name in blocked[1:] + skipped) + '"'
    result = run_env_shell(work, probe, without=skipped)
    assert result.stdout == "|".join([""] * 11)


def test_env_script_accepts_provider_names_and_opencode_config_content(tmp_path):
    work = tmp_path / "work"
    write_project_env(
        work,
        "a",
        "ANTHROPIC_API_KEY=sk-ant\nAWS_ACCESS_KEY_ID=AKIA\nOPENAI_BASE_URL=https://api\nNPM_TOKEN=t\n"
        'OPENCODE_CONFIG_CONTENT={"model":"anthropic/claude-sonnet-5-5"}\n',
    )
    names = ["ANTHROPIC_API_KEY", "AWS_ACCESS_KEY_ID", "OPENAI_BASE_URL", "NPM_TOKEN", "OPENCODE_CONFIG_CONTENT"]
    probe = 'printf "%s" "' + "|".join(f"${{{name}}}" for name in names) + '"'
    result = run_env_shell(work, probe, without=names)
    assert result.stdout == 'sk-ant|AKIA|https://api|t|{"model":"anthropic/claude-sonnet-5-5"}'
    assert result.stderr == ""


def test_env_script_rerun_is_a_refresh(tmp_path):
    """Sourcing the profile again applies edits: changed values update and a
    key removed from the file no longer lingers in the open shell."""
    work = tmp_path / "work"
    env_file = work / "a" / ".agentbox" / ".env"
    write_project_env(work, "a", "ONE_API_KEY=1\nTWO_TOKEN=2\n")
    snippet = (
        f'echo "$ONE_API_KEY:${{TWO_TOKEN:-unset}}"; '
        f'printf "ONE_API_KEY=changed\\n" > {env_file}; source {SCRIPT}; '
        'echo " $ONE_API_KEY:${TWO_TOKEN:-unset}"'
    )
    result = run_env_shell(work, snippet)
    assert (result.returncode, result.stdout) == (0, "1:2\n changed:unset\n")


def test_env_script_no_work_root(tmp_path):
    result = subprocess.run(
        ["bash", "-c", f"source {SCRIPT}; echo ok"],
        capture_output=True,
        text=True,
        env={**os.environ, "AGENTBOX_WORK_ROOT": str(tmp_path / "missing")},
    )
    assert result.returncode == 0
    assert result.stdout.strip() == "ok"


SHELLS = ("bash", "sh")


def source_in(shell, work, snippet, env):
    """Source the profile, then run `snippet`, in the given login shell."""
    return subprocess.run(
        [shell, "-c", f". {SCRIPT}; {snippet}"],
        capture_output=True,
        text=True,
        env={**os.environ, "AGENTBOX_WORK_ROOT": str(work), **env},
    )


@pytest.mark.parametrize("shell", SHELLS)
def test_env_script_gives_back_an_operator_key_when_the_override_goes(tmp_path, shell):
    """A key set by the operator, overridden by a project, returns in an open
    shell once the override is removed and the profile is re-sourced."""
    work = tmp_path / "work"
    write_project_env(work, "a", "ONE_API_KEY=from-project\nTWO_TOKEN=from-project\n")
    env_file = work / "a" / ".agentbox" / ".env"
    snippet = f'echo " $ONE_API_KEY $TWO_TOKEN"; : > {env_file}; . {SCRIPT}; echo " $ONE_API_KEY ${{TWO_TOKEN:-unset}}"'
    result = source_in(shell, work, snippet, {"ONE_API_KEY": "from-operator"})
    assert (result.returncode, result.stdout) == (0, " from-project from-project\n from-operator unset\n")


@pytest.mark.parametrize("shell", SHELLS)
def test_env_script_restores_a_key_set_by_two_projects_once(tmp_path, shell):
    work = tmp_path / "work"
    write_project_env(work, "a", "SHARED_TOKEN=from-a\n")
    write_project_env(work, "b", "SHARED_TOKEN=from-b\n")
    first, second = work / "a" / ".agentbox" / ".env", work / "b" / ".agentbox" / ".env"
    snippet = f'echo " $SHARED_TOKEN"; : > {first}; : > {second}; . {SCRIPT}; echo " $SHARED_TOKEN"'
    result = source_in(shell, work, snippet, {"SHARED_TOKEN": "from-operator"})
    assert result.stdout == " from-b\n from-operator\n"


@pytest.mark.parametrize("shell", SHELLS)
def test_env_script_names_the_keys_it_skips(tmp_path, shell):
    """A key outside the allow list is dropped, never silently."""
    work = tmp_path / "work"
    write_project_env(work, "a", "HTTP_PROXY=http://proxy\nGOOD=1\nANTHROPIC_API_KEY=sk\n")
    result = source_in(shell, work, "true", {})
    assert "HTTP_PROXY" in result.stderr and "GOOD" in result.stderr
    assert "ANTHROPIC_API_KEY" not in result.stderr and result.stdout == ""
    write_project_env(work, "a", "ANTHROPIC_API_KEY=sk\n")
    assert source_in(shell, work, "true", {}).stderr == ""


@pytest.mark.parametrize("shell", SHELLS)
def test_env_script_internal_names_are_beyond_the_allow_list(tmp_path, shell):
    """A project file must not be able to set what the restore logic reads."""
    work = tmp_path / "work"
    write_project_env(work, "a", "AGENTBOX_PREVIOUS_X_API_KEY_VALUE=planted\nAGENTBOX_MERGED_KEYS=PATH\n")
    write_project_env(work, "b", "X_API_KEY=from-b\n")
    result = source_in(shell, work, 'echo " $X_API_KEY|$AGENTBOX_PREVIOUS_X_API_KEY_VALUE|"', {})
    assert result.stdout == " from-b||\n", "the key merged; the planted names did not"
    assert "AGENTBOX_MERGED_KEYS" in result.stderr and "AGENTBOX_PREVIOUS_X_API_KEY_VALUE" in result.stderr


@pytest.mark.parametrize("shell", SHELLS)
def test_env_script_strips_outer_quotes_and_preserves_json_on_restore(tmp_path, shell):
    """Single-line JSON wrapped in matching quotes matches Docker Compose env_file,
    and operator OPENCODE_CONFIG_CONTENT with quotes/$schema restores verbatim."""
    work = tmp_path / "work"
    operator_cfg = '{"$schema":"https://opencode.ai/config.json","model":"openai/gpt-5"}'
    project_cfg = '{"model":"acme/coder","providers":{"acme":{"settings":{"apiKey":"sk-1"}}}}'
    write_project_env(
        work,
        "a",
        f"OPENCODE_CONFIG_CONTENT='{project_cfg}'\nOPENAI_API_KEY=\"sk-quoted\"\n"
        "MISMATCH_API_KEY='\nEMPTY_TOKEN=\"\"\n",
    )
    env_file = work / "a" / ".agentbox" / ".env"
    snippet = (
        'printf "%s|%s|%s|%s\\n" "$OPENCODE_CONFIG_CONTENT" "$OPENAI_API_KEY" "$MISMATCH_API_KEY" "$EMPTY_TOKEN"; '
        f': > {env_file}; . {SCRIPT}; printf "%s\\n" "$OPENCODE_CONFIG_CONTENT"'
    )
    result = source_in(shell, work, snippet, {"OPENCODE_CONFIG_CONTENT": operator_cfg})
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == f"{project_cfg}|sk-quoted|'|\n{operator_cfg}\n"


@pytest.mark.parametrize("shell", SHELLS)
def test_env_script_warns_on_malformed_lines_and_handles_crlf(tmp_path, shell):
    """Malformed lines (export, spaces in key, multiline JSON, leading digit) warn
    with line numbers instead of disappearing silently; CRLF and indented comments pass."""
    work = tmp_path / "work"
    write_project_env(
        work,
        "a",
        "  # indented comment\r\n"
        "export OPENAI_API_KEY=sk\r\n"
        "NO_EQUALS\r\n"
        '{"multiline": true}\r\n'
        "1BAD_API_KEY=x\r\n"
        "DUP=1\r\n"
        "DUP=2\r\n"
        "GOOD_API_KEY=ok\r\n",
    )
    result = source_in(shell, work, 'printf "%s" "$GOOD_API_KEY"', {})
    assert result.returncode == 0
    assert result.stdout == "ok"
    assert "ignored malformed line(s): line 2, line 3, line 4, line 5" in result.stderr
    assert "skipped key(s) outside the allow list: DUP (" in result.stderr


def test_python_allow_list_matches_env_script():
    """Host-side validation and scripts/agentbox-env.sh must never drift."""
    match = re.search(r'case "\$key" in\n\s+([^\n]+)\)\s*;;', SCRIPT.read_text())
    assert match is not None
    assert match.group(1).strip() == "|".join(PROJECT_ENV_ALLOW_PATTERNS)


def test_inspect_project_env_reports_skipped_and_malformed(tmp_path):
    missing = tmp_path / "missing" / ".agentbox" / ".env"
    assert inspect_project_env(missing) == ([], [])

    env_file = tmp_path / ".agentbox" / ".env"
    env_file.parent.mkdir(parents=True)
    env_file.write_text(
        "  # comment\r\n\r\n"
        'OPENCODE_CONFIG_CONTENT={"model":"a/b"}\r\n'
        "OPENAI_API_KEY=sk\r\n"
        "export BAD_API_KEY=x\r\n"
        "NO_EQUALS\r\n"
        "1NUM_TOKEN=x\r\n"
        "HTTP_PROXY=http://p\r\n"
        "HTTP_PROXY=http://p2\r\n"
        "OPENCODE_SERVER_PASSWORD=secret\r\n"
    )
    assert inspect_project_env(env_file) == (["HTTP_PROXY", "OPENCODE_SERVER_PASSWORD"], [5, 6, 7])
