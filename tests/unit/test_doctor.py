import shutil
from pathlib import Path

from helpers import FakeDocker, ns

from agentbox.app import build_app
from agentbox.commands.host import cmd_doctor
from agentbox.config import Paths
from agentbox.harness import opencode
from agentbox.permissions import write_configs

ROOT = Path(__file__).resolve().parents[2]
REPO_FILES = (
    "permissions.yaml",
    "compose.yaml",
    "Dockerfile",
    "harness/opencode/floor.json",
    "harness/opencode/global.json",
    "harness/opencode/sibling.jsonc",
    "harness/opencode/AGENTS.md",
    "scripts/agentbox-env.sh",
    "scripts/agentbox-run.sh",
)


def make_app(tmp_path, docker=None):
    repo = tmp_path / "repo"
    repo.mkdir()
    for rel in REPO_FILES:
        destination = repo / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, destination)
    paths = Paths(
        repo=repo,
        config_home=tmp_path / "config",
        data_home=tmp_path / "data",
        state_home=tmp_path / "state",
        cache_home=tmp_path / "cache",
    )
    paths.ensure()
    return build_app(paths=paths, docker=docker or FakeDocker())


def test_reports_stripped_compose_isolation(tmp_path, capsys):
    sick = make_app(tmp_path)
    (sick.paths.repo / "compose.yaml").write_text("services:\n  agentbox:\n    image: agentbox:latest\n")
    assert cmd_doctor(sick, ns()) == 1
    assert "fail compose isolation settings" in capsys.readouterr().out


def test_reports_dockerfile_security_lines_drift(tmp_path, capsys):
    sick = make_app(tmp_path)
    (sick.paths.repo / "Dockerfile").write_text("FROM node:22-bookworm-slim\nUSER root\n")
    assert cmd_doctor(sick, ns()) == 1
    out = capsys.readouterr().out
    assert "fail dockerfile security lines" in out
    for label in (
        "deny floor COPY",
        "sibling config COPY",
        "kit bootstrap COPY",
        "non-root user",
        "root-owned home and config",
        "sticky home and config",
        "root-owned plugins dir",
    ):
        assert label in out


def test_repo_dockerfile_passes_its_own_security_lines(tmp_path, capsys):
    """The needles describe the Dockerfile as shipped; a stale needle would pass silently here."""
    assert cmd_doctor(make_app(tmp_path), ns()) == 0
    assert "ok   dockerfile security lines" in capsys.readouterr().out


def bake_configs(app):
    """Make the fake base image carry the repo's own harness files and env
    script, as an image built from this tree would."""
    harness = app.paths.repo / "harness" / "opencode"
    app.docker.existing_images.add("agentbox:latest")
    app.docker.policy_content = (harness / "floor.json").read_text()
    app.docker.global_content = (harness / "global.json").read_text()
    app.docker.sibling_content = (harness / "sibling.jsonc").read_text()
    app.docker.bootstrap_content = (harness / "AGENTS.md").read_text()
    app.docker.env_script_content = (app.paths.repo / "scripts" / "agentbox-env.sh").read_text()


def test_base_image_policy_checked_when_built(tmp_path, capsys):
    healthy = make_app(tmp_path)
    bake_configs(healthy)
    assert cmd_doctor(healthy, ns()) == 0
    out = capsys.readouterr().out
    assert "ok   base image floor in sync" in out
    assert "ok   base image env script in sync" in out


def test_base_image_env_script_drift_and_absence_fail(tmp_path, capsys):
    stale = make_app(tmp_path)
    bake_configs(stale)
    stale.docker.env_script_content = "# older env script\n"
    assert cmd_doctor(stale, ns()) == 1
    out = capsys.readouterr().out
    assert "fail base image env script in sync" in out
    assert "differs from scripts/agentbox-env.sh" in out

    stale.docker.env_script_content = None
    assert cmd_doctor(stale, ns()) == 1
    out = capsys.readouterr().out
    assert "fail base image env script in sync" in out
    assert "is absent" in out


def test_base_image_global_drift_fails(tmp_path, capsys):
    sick = make_app(tmp_path)
    bake_configs(sick)
    sick.docker.global_content = '{"permission": {"bash": {"*": "allow"}}}'
    assert cmd_doctor(sick, ns()) == 1
    out = capsys.readouterr().out
    assert "fail base image floor in sync" in out
    assert "global config differs from the repo policy" in out


def test_base_image_bootstrap_drift_fails(tmp_path, capsys):
    stale = make_app(tmp_path)
    bake_configs(stale)
    stale.docker.bootstrap_content = "# an older kit\n"
    assert cmd_doctor(stale, ns()) == 1
    assert "kit bootstrap differs from the repo's" in capsys.readouterr().out


def test_base_image_sibling_config_drift_fails(tmp_path, capsys):
    """A sibling that is not the empty placeholder speaks over the shipped defaults."""
    stale = make_app(tmp_path)
    bake_configs(stale)
    stale.docker.sibling_content = '{"permissions": [{"action": "*", "resource": "*", "effect": "allow"}]}\n'
    assert cmd_doctor(stale, ns()) == 1
    assert "sibling config is not the repo's empty placeholder" in capsys.readouterr().out


def test_base_image_policy_drift_fails(tmp_path, capsys):
    sick = make_app(tmp_path)
    sick.docker.existing_images.add("agentbox:latest")
    sick.docker.policy_content = "{}"
    assert cmd_doctor(sick, ns()) == 1
    out = capsys.readouterr().out
    assert "fail base image floor in sync" in out
    assert "deny floor differs from the repo policy" in out


def test_base_image_agent_writable_defaults_fail(tmp_path, capsys):
    stale = make_app(tmp_path)
    bake_configs(stale)
    stale.docker.writable_paths.add(opencode.GLOBAL_PATH)
    assert cmd_doctor(stale, ns()) == 1
    out = capsys.readouterr().out
    assert "fail base image floor in sync" in out
    assert "lets the agent rewrite its own defaults" in out


def test_base_image_policy_skipped_when_not_built(tmp_path, capsys):
    pristine = make_app(tmp_path)
    assert cmd_doctor(pristine, ns()) == 0
    assert "base image floor" not in capsys.readouterr().out


def test_healthy_environment_passes(app, tmp_path, capsys):
    healthy = make_app(tmp_path)
    assert cmd_doctor(healthy, ns()) == 0
    out = capsys.readouterr().out
    assert "ok   docker binary" in out
    assert "ok   permissions <-> harness in sync" in out
    assert "all checks passed" in out


def test_reports_missing_docker(tmp_path, capsys):
    class NoDocker(FakeDocker):
        def available(self):
            return False

    assert cmd_doctor(make_app(tmp_path, NoDocker()), ns()) == 1
    out = capsys.readouterr().out
    assert "fail docker binary" in out
    assert "ok   repo files" in out


def test_reports_dead_daemon(tmp_path, capsys):
    fake = FakeDocker()
    fake.healthy = False
    assert cmd_doctor(make_app(tmp_path, fake), ns()) == 1
    assert "fail docker daemon" in capsys.readouterr().out


def test_reports_missing_repo_files(tmp_path, capsys):
    sick = make_app(tmp_path)
    (sick.paths.repo / "compose.yaml").unlink()
    assert cmd_doctor(sick, ns()) == 1
    assert "compose.yaml" in capsys.readouterr().out


NEW_MATRIX = (
    'rules:\n  - {tool: read, effect: allow, pattern: "*"}\n\ndeny:\n  - {tool: shell, pattern: "sudo *"}\n'
)


def test_reports_out_of_sync_harness(tmp_path, capsys):
    sick = make_app(tmp_path)
    (sick.paths.repo / "permissions.yaml").write_text(NEW_MATRIX)
    assert cmd_doctor(sick, ns()) == 1
    assert "fail permissions <-> harness in sync" in capsys.readouterr().out


def test_regenerating_restores_sync(tmp_path, capsys):
    sick = make_app(tmp_path)
    (sick.paths.repo / "permissions.yaml").write_text(NEW_MATRIX)
    write_configs(sick.paths)
    assert cmd_doctor(sick, ns()) == 0


def test_reports_malformed_registry(tmp_path, capsys):
    sick = make_app(tmp_path)
    sick.paths.registry.write_text("BAD LINE\nA: not/absolute\n")
    assert cmd_doctor(sick, ns()) == 1
    out = capsys.readouterr().out
    assert "fail registry parseable" in out
    assert "line 1" in out and "line 2" in out


def test_reports_missing_registered_path(tmp_path, capsys):
    sick = make_app(tmp_path)
    missing = tmp_path / "gone"
    missing.mkdir()
    sick.registry.set("a", str(missing))
    missing.rmdir()
    assert cmd_doctor(sick, ns()) == 1
    assert "missing: a" in capsys.readouterr().out


def test_reports_incomplete_instance(tmp_path, capsys):
    sick = make_app(tmp_path)
    (sick.paths.instances / "half").mkdir()
    assert cmd_doctor(sick, ns()) == 1
    assert "incomplete: half" in capsys.readouterr().out


def test_reports_unknown_config_keys(tmp_path, capsys):
    sick = make_app(tmp_path)
    (sick.paths.config_home / "config.yaml").write_text("bogus_key: /x\n")
    assert cmd_doctor(sick, ns()) == 1
    assert "unknown keys: bogus_key" in capsys.readouterr().out


def test_docker_checks_group_without_docker():
    from helpers import FakeDocker

    from agentbox.doctor import docker_checks

    class NoDocker(FakeDocker):
        def available(self):
            return False

    checks = docker_checks(NoDocker())
    assert len(checks) == 1
    assert checks[0].name == "docker binary"
    assert checks[0].ok is False


def test_repo_checks_group_reports_missing_compose_isolation(tmp_path):
    from agentbox.doctor import repo_checks

    app = make_app(tmp_path)
    (app.paths.repo / "compose.yaml").write_text("services:\n  agentbox:\n    image: agentbox:latest\n")
    checks = repo_checks(app.paths)
    names = [c.name for c in checks]
    failures = [c.name for c in checks if not c.ok]
    expected = [
        "repo files",
        "compose isolation settings",
        "dockerfile security lines",
        "permissions <-> harness in sync",
    ]
    assert names == expected
    assert "compose isolation settings" in failures


def test_image_checks_group_skipped_when_image_absent(tmp_path):
    from helpers import FakeDocker

    from agentbox.doctor import image_checks

    assert image_checks(FakeDocker(), tmp_path) == []


def test_config_checks_group_unknown_key(tmp_path):
    from agentbox.doctor import config_checks

    app = make_app(tmp_path)
    (app.paths.config_home / "config.yaml").write_text("bogus: /x\n")
    [check] = config_checks(app.paths)
    assert check.ok is False
    assert "bogus" in check.detail


def test_reports_loose_env_file_permissions(tmp_path, capsys):
    sick = make_app(tmp_path)
    sick.paths.global_env.chmod(0o644)
    assert cmd_doctor(sick, ns()) == 1
    out = capsys.readouterr().out
    assert "fail env file permissions" in out
    assert str(sick.paths.global_env) in out


def test_reports_loose_instance_env(tmp_path, capsys):
    sick = make_app(tmp_path)
    instance = sick.paths.instances / "box"
    instance.mkdir()
    (instance / ".env").write_text("KEY=x\n")
    (instance / ".env").chmod(0o644)
    assert cmd_doctor(sick, ns()) == 1
    assert "fail env file permissions" in capsys.readouterr().out


def test_env_permissions_group_ok_when_owner_only(tmp_path):
    from agentbox.doctor import env_perm_checks

    app = make_app(tmp_path)
    [check] = env_perm_checks(app.paths)
    assert check.ok is True
    assert check.detail == ""
