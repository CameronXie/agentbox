
import pytest
from helpers import add_project, make_instance, ns, up_ns

from agentbox.commands.image import cmd_update
from agentbox.commands.instance import cmd_ls, cmd_up
from agentbox.commands.project import cmd_add, cmd_rm
from agentbox.errors import AgentBoxError


def test_add_and_ls_projects(app, tmp_path, capsys):
    project = add_project(app, tmp_path)
    assert "registered 'a' ->" in capsys.readouterr().out
    cmd_ls(app, ns(projects=True))
    out = capsys.readouterr().out
    assert any(line.startswith("a ") for line in out.splitlines())
    assert str(project.resolve()) in out


def test_add_duplicate_fails(app, tmp_path, capsys):
    add_project(app, tmp_path)
    capsys.readouterr()
    project = tmp_path / "pa"
    with pytest.raises(AgentBoxError, match="already registered"):
        cmd_add(app, ns(path=str(project), name="a"))


def test_add_missing_path_fails(app, tmp_path):
    with pytest.raises(AgentBoxError, match="does not exist"):
        cmd_add(app, ns(path=str(tmp_path / "nope"), name="a"))


def test_up_writes_files_and_invokes_compose(app, tmp_path):
    add_project(app, tmp_path)
    code = cmd_up(app, up_ns())
    assert code == 0
    assert app.docker.env_overrides == {"AGENTBOX_IMAGE": "agentbox:latest"}
    assert not (app.paths.instances / "a" / "image").exists()
    env_mode = (app.paths.instances / "a" / ".env").stat().st_mode & 0o777
    assert env_mode == 0o600
    # session data and artifacts must be writable by the box's dev user
    # (uid 1000), which never matches the host uid that created them
    assert (app.paths.instances / "a" / "data").stat().st_mode & 0o777 == 0o777
    assert app.paths.artifacts.stat().st_mode & 0o777 == 0o777
    root = app.paths.instances / "a"
    assert (root / "compose.override.yaml").is_file()
    assert (root / ".env").is_file()
    assert (root / "projects").read_text().strip() == "a"
    assert (root / "data").is_dir()
    override = (root / "compose.override.yaml").read_text()
    assert 'container_name: "agentbox-a"' in override
    compose_call = app.docker.last("up")
    assert compose_call[:3] == ["compose", "-p", "agentbox-a"]
    assert compose_call[-2:] == ["up", "-d"]


def test_up_dedupes_projects(app, tmp_path):
    add_project(app, tmp_path)
    code = cmd_up(app, up_ns(projects=["a", "a"]))
    assert code == 0
    assert (app.paths.instances / "a-a").is_dir() is False
    assert (app.paths.instances / "a").is_dir()


def test_up_unknown_project_hint(app):
    with pytest.raises(AgentBoxError, match="agentbox add"):
        cmd_up(app, up_ns(projects=["ghost"]))


def test_up_missing_path_hint(app, tmp_path):
    project = add_project(app, tmp_path)
    project.rmdir()
    with pytest.raises(AgentBoxError, match="path no longer exists"):
        cmd_up(app, up_ns())


@pytest.mark.parametrize(
    ("registered", "instance_dir", "project_flag", "expected"),
    [
        (True, True, False, "ambiguous"),
        (False, True, False, "not a project"),
        (False, False, False, "unknown project"),
    ],
)
def test_rm_rejects(app, tmp_path, registered, instance_dir, project_flag, expected):
    if registered:
        add_project(app, tmp_path, name="x")
    if instance_dir:
        (app.paths.instances / "x").mkdir()
    with pytest.raises(AgentBoxError, match=expected):
        cmd_rm(app, ns(name="x", artifacts=False, project=project_flag))


def test_rm_project_flag_resolves_ambiguity(app, tmp_path, capsys):
    add_project(app, tmp_path, name="x")
    (app.paths.instances / "x").mkdir()
    cmd_rm(app, ns(name="x", artifacts=False, project=True))
    assert app.registry.get("x") is None
    assert "unregistered" in capsys.readouterr().out


def test_rm_artifacts_prompt_deletes(app, tmp_path, monkeypatch):
    add_project(app, tmp_path)
    artifacts = app.paths.artifacts / "a"
    artifacts.mkdir()
    monkeypatch.setattr("builtins.input", lambda prompt: "y")
    cmd_rm(app, ns(name="a", artifacts=True, project=False))
    assert not artifacts.exists()


def test_rm_artifacts_abort_keeps(app, tmp_path, monkeypatch):
    add_project(app, tmp_path)
    artifacts = app.paths.artifacts / "a"
    artifacts.mkdir()
    monkeypatch.setattr("builtins.input", lambda prompt: "n")
    cmd_rm(app, ns(name="a", artifacts=True, project=False))
    assert artifacts.exists()


def test_space_path_warns_and_registers(app, tmp_path, capsys):
    project = tmp_path / "with space"
    project.mkdir()
    cmd_add(app, ns(path=str(project), name="sp"))
    out = capsys.readouterr().out
    assert "warning: path contains spaces" in out
    assert "registered 'sp' ->" in out


def test_duplicate_identical_path_warns(app, tmp_path, capsys):
    project = add_project(app, tmp_path)
    cmd_add(app, ns(path=str(project), name="alias"))
    assert "already registered" in capsys.readouterr().out


def test_nested_path_warns_overlap(app, tmp_path, capsys):
    outer = tmp_path / "outer"
    outer.mkdir()
    cmd_add(app, ns(path=str(outer), name="outer"))
    capsys.readouterr()
    inner = outer / "inner"
    inner.mkdir()
    cmd_add(app, ns(path=str(inner), name="inner"))
    assert "overlaps" in capsys.readouterr().out


def test_update_hints_without_all(app, capsys):
    assert cmd_update(app, ns(all=False)) == 0
    out = capsys.readouterr().out
    assert "image rebuilt" in out
    assert "next 'up'" in out
    assert app.docker.last("build") is not None


def test_update_build_failure_raises(app):
    app.docker.fail_on.append("build")
    with pytest.raises(AgentBoxError, match="image build failed"):
        cmd_update(app, ns(all=False))


def test_update_build_pins_base_image_tag(app):
    cmd_update(app, ns(all=False))
    assert app.docker.env_overrides == {"AGENTBOX_IMAGE": "agentbox:latest"}
    build_call = app.docker.last("build")
    assert build_call[:3] == ["compose", "-f", str(app.paths.compose_base)]


def test_update_all_recreates_running_instance_with_dev(app, tmp_path):
    project = tmp_path / "pa"
    project.mkdir()
    cmd_add(app, ns(path=str(project), name="a"))
    make_instance(app, "combo", ["a"], running=True, dev=True)
    app.docker.calls.clear()
    assert cmd_update(app, ns(all=True)) == 0
    assert app.docker.last("rm") == ["rm", "-f", "agentbox-combo"]
    assert app.docker.last("up") is not None
    override = (app.paths.instances / "combo" / "compose.override.yaml").read_text()
    assert "/home/dev/.config/opencode/skills" in override
    assert (app.paths.instances / "combo" / "dev").exists()


def test_update_all_skips_stopped_instances(app, tmp_path):
    project = tmp_path / "pa"
    project.mkdir()
    cmd_add(app, ns(path=str(project), name="a"))
    make_instance(app, "idle", ["a"], running=False)
    app.docker.calls.clear()
    assert cmd_update(app, ns(all=True)) == 0
    assert app.docker.last("up") is None


def test_update_all_skips_unresolvable_project(app, tmp_path, capsys):
    project = tmp_path / "pa"
    project.mkdir()
    cmd_add(app, ns(path=str(project), name="a"))
    project.rmdir()
    make_instance(app, "combo", ["a"], running=True)
    assert cmd_update(app, ns(all=True)) == 0
    assert "skipping 'combo'" in capsys.readouterr().out
    assert app.docker.last("up") is None


def test_update_all_skips_instances_without_meta(app, capsys):
    make_instance(app, "bare", [])
    assert cmd_update(app, ns(all=True)) == 0
    assert "no projects meta" in capsys.readouterr().out


def test_up_offline_sets_network_mode(app, tmp_path):
    add_project(app, tmp_path, name="a")
    assert cmd_up(app, up_ns(offline=True)) == 0
    override = (app.paths.instances / "a" / "compose.override.yaml").read_text()
    assert 'network_mode: "none"' in override
    assert (app.paths.instances / "a" / "offline").exists()


def test_up_online_omits_network_mode(app, tmp_path):
    add_project(app, tmp_path, name="a")
    cmd_up(app, up_ns())
    override = (app.paths.instances / "a" / "compose.override.yaml").read_text()
    assert "network_mode" not in override
    assert not (app.paths.instances / "a" / "offline").exists()


def test_up_print_compose_outputs_override_without_starting(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    app.docker.calls.clear()
    assert cmd_up(app, up_ns(print_compose=True)) == 0
    out = capsys.readouterr().out
    assert 'container_name: "agentbox-a"' in out
    assert app.docker.last("up") is None


def test_up_dry_run_prepares_without_starting(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    app.docker.calls.clear()
    assert cmd_up(app, up_ns(dry_run=True)) == 0
    assert "dry run" in capsys.readouterr().out
    assert (app.paths.instances / "a" / "compose.override.yaml").is_file()
    assert app.docker.last("up") is None


def test_update_all_preserves_offline(app, tmp_path):
    add_project(app, tmp_path, name="a")
    make_instance(app, "iso", ["a"], running=True, dev=False, override=False)
    (app.paths.instances / "iso" / "offline").touch()
    (app.paths.instances / "iso" / "compose.override.yaml").touch()
    cmd_up(app, up_ns(name="iso", offline=True))
    assert cmd_update(app, ns(all=True)) == 0
    override = (app.paths.instances / "iso" / "compose.override.yaml").read_text()
    assert 'network_mode: "none"' in override
    assert (app.paths.instances / "iso" / "offline").exists()


def test_up_image_flag_records_and_uses_image(app, tmp_path):
    add_project(app, tmp_path)
    code = cmd_up(app, up_ns(image="mybox"))
    assert code == 0
    assert app.docker.env_overrides == {"AGENTBOX_IMAGE": "mybox"}
    assert (app.paths.instances / "a" / "image").read_text().strip() == "mybox"


def test_up_image_is_sticky(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(image="mybox"))
    cmd_up(app, up_ns())
    assert app.docker.env_overrides == {"AGENTBOX_IMAGE": "mybox"}


def test_up_env_var_captured_for_new_instance(app, tmp_path):
    add_project(app, tmp_path)
    app.image_env = "envbox"
    cmd_up(app, up_ns())
    assert app.docker.env_overrides == {"AGENTBOX_IMAGE": "envbox"}
    assert (app.paths.instances / "a" / "image").read_text().strip() == "envbox"


def test_up_recorded_image_beats_env_var(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(image="mybox"))
    app.image_env = "envbox"
    cmd_up(app, up_ns())
    assert app.docker.env_overrides == {"AGENTBOX_IMAGE": "mybox"}


def test_up_flag_resets_to_base(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(image="mybox"))
    cmd_up(app, up_ns(image="agentbox:latest"))
    assert app.docker.env_overrides == {"AGENTBOX_IMAGE": "agentbox:latest"}
    assert not (app.paths.instances / "a" / "image").exists()


def test_up_rejects_whitespace_image(app, tmp_path):
    add_project(app, tmp_path)
    with pytest.raises(AgentBoxError, match="invalid image reference"):
        cmd_up(app, up_ns(image="my box"))


def test_update_all_restores_image(app, tmp_path):
    add_project(app, tmp_path)
    app.docker.running.add("iso")
    cmd_up(app, up_ns(name="iso", image="mybox"))
    assert cmd_update(app, ns(all=True)) == 0
    assert app.docker.env_overrides == {"AGENTBOX_IMAGE": "mybox"}
    assert (app.paths.instances / "iso" / "image").read_text().strip() == "mybox"


def test_up_warns_when_image_lacks_policy(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    app.docker.policy_content = None
    cmd_up(app, up_ns(image="mybox"))
    out = capsys.readouterr().out
    assert "deny floor is absent" in out


def test_up_warns_when_image_policy_differs(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    floor = app.paths.repo / "harness/opencode/floor.json"
    floor.parent.mkdir(parents=True)
    floor.write_text('{"permission": {"bash": {"sudo *": "deny"}}}\n')
    app.docker.policy_content = '{"permission": {"bash": {}}}'
    cmd_up(app, up_ns(image="mybox"))
    assert "differs from the repo policy" in capsys.readouterr().out


def test_up_silent_when_policy_matches(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    harness = app.paths.repo / "harness/opencode"
    harness.mkdir(parents=True)
    (harness / "floor.json").write_text('{"permission": {"bash": {"sudo *": "deny"}}}\n')
    (harness / "global.json").write_text("{}\n")
    app.docker.policy_content = (harness / "floor.json").read_text()
    app.docker.global_content = "{}\n"
    cmd_up(app, up_ns(image="mybox"))
    out = capsys.readouterr().out
    assert "deny floor" not in out
    assert "global config" not in out
    assert "global defaults" not in out


def test_up_silent_without_repo_policy(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    app.docker.global_content = "{}\n"
    cmd_up(app, up_ns(image="mybox"))
    out = capsys.readouterr().out
    assert "deny floor" not in out
    assert "global" not in out


def test_up_silent_when_image_not_local_and_up_fails(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.fail_on.append("up")
    cmd_up(app, up_ns(image="ghost-image"))
    out = capsys.readouterr().out
    assert "deny floor" not in out


def test_up_verifies_policy_after_pull(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.policy_content = None
    cmd_up(app, up_ns(image="pulled-image"))
    out = capsys.readouterr().out
    assert "deny floor is absent" in out


def test_up_warns_when_global_differs(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    harness = app.paths.repo / "harness/opencode"
    harness.mkdir(parents=True)
    (harness / "global.json").write_text('{"permission": {"bash": {"*": "ask"}}}\n')
    app.docker.global_content = '{"permission": {"bash": {"*": "allow"}}}'
    cmd_up(app, up_ns(image="mybox"))
    assert "global config differs" in capsys.readouterr().out


def test_up_silent_when_global_matches(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    harness = app.paths.repo / "harness/opencode"
    harness.mkdir(parents=True)
    (harness / "global.json").write_text('{"permission": {"bash": {"*": "ask"}}}\n')
    app.docker.global_content = (harness / "global.json").read_text()
    cmd_up(app, up_ns(image="mybox"))
    out = capsys.readouterr().out
    assert "global config" not in out


def test_up_skips_policy_probe_for_base_image(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns())
    assert not any("cat" in call for call in app.docker.calls)


def test_update_all_probes_derived_image(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.running.add("iso")
    cmd_up(app, up_ns(name="iso", image="mybox"))
    app.docker.policy_content = None
    cmd_update(app, ns(all=True))
    assert "deny floor is absent" in capsys.readouterr().out


def test_up_port_publishes_and_records(app, tmp_path):
    add_project(app, tmp_path)
    assert cmd_up(app, up_ns(port=8080)) == 0
    override = (app.paths.instances / "a" / "compose.override.yaml").read_text()
    assert '"8080:49374"' in override
    assert "opencode serve" in override
    assert (app.paths.instances / "a" / "port").read_text().strip() == "8080"


def test_up_resume_keeps_recorded_port(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(port=8080))
    cmd_up(app, up_ns())
    assert (app.paths.instances / "a" / "port").read_text().strip() == "8080"
    assert '"8080:49374"' in (app.paths.instances / "a" / "compose.override.yaml").read_text()


def test_up_port_zero_unpublishes_on_resume(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(port=8080))
    cmd_up(app, up_ns(port=0))
    assert not (app.paths.instances / "a" / "port").exists()
    assert "ports:" not in (app.paths.instances / "a" / "compose.override.yaml").read_text()


def test_up_resume_keeps_recorded_dev_and_offline(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(dev=True, offline=True))
    cmd_up(app, up_ns())
    root = app.paths.instances / "a"
    assert (root / "dev").exists() and (root / "offline").exists()
    assert 'network_mode: "none"' in (root / "compose.override.yaml").read_text()


def test_up_no_flags_clear_recorded_dev_and_offline(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(dev=True, offline=True))
    cmd_up(app, up_ns(dev=False, offline=False))
    root = app.paths.instances / "a"
    assert not (root / "dev").exists() and not (root / "offline").exists()
    assert "network_mode" not in (root / "compose.override.yaml").read_text()


def test_up_rejects_port_with_offline(app, tmp_path):
    add_project(app, tmp_path)
    with pytest.raises(AgentBoxError, match="--port cannot be combined with --offline"):
        cmd_up(app, up_ns(port=8080, offline=True))


def test_up_rejects_port_when_resuming_offline_instance(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(offline=True))
    with pytest.raises(AgentBoxError, match="--port cannot be combined with --offline"):
        cmd_up(app, up_ns(port=8080))


def test_up_warns_on_port_conflict_with_other_instance(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    add_project(app, tmp_path, name="b")
    cmd_up(app, up_ns(projects=["a"], port=8080))
    capsys.readouterr()
    cmd_up(app, up_ns(projects=["b"], port=8080))
    assert "port 8080 is also recorded by instance 'a'" in capsys.readouterr().out


def test_up_no_port_warning_for_same_instance_resume(app, tmp_path, capsys):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(port=8080))
    capsys.readouterr()
    cmd_up(app, up_ns(port=8080))
    assert "also recorded" not in capsys.readouterr().out


def test_up_warns_when_reusing_name_with_different_projects(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    add_project(app, tmp_path, name="b")
    cmd_up(app, up_ns(projects=["a", "b"], name="combo"))
    capsys.readouterr()
    cmd_up(app, up_ns(projects=["a"], name="combo"))
    out = capsys.readouterr().out
    assert "instance 'combo' already exists with projects: a, b" in out


def test_up_silent_when_resuming_same_projects(app, tmp_path, capsys):
    add_project(app, tmp_path)
    cmd_up(app, up_ns())
    capsys.readouterr()
    cmd_up(app, up_ns())
    assert "already exists" not in capsys.readouterr().out


def test_rm_warns_when_instances_still_reference_project(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    make_instance(app, "box", ["a"])
    cmd_rm(app, ns(name="a", artifacts=False, project=False))
    assert "instance 'box' still references 'a'" in capsys.readouterr().out
