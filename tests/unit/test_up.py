
import pytest
from helpers import add_project, make_instance, ns, up_ns

from agentbox.commands.image import cmd_update
from agentbox.commands.instance import cmd_ls, cmd_up
from agentbox.commands.project import cmd_add, cmd_rm
from agentbox.errors import AgentBoxError
from agentbox.harness import opencode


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
    # (uid 1001), which need not match the host uid that created them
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


def test_up_port_binds_loopback_only(app, tmp_path):
    add_project(app, tmp_path)
    assert cmd_up(app, up_ns(port=8080)) == 0
    override = (app.paths.instances / "a" / "compose.override.yaml").read_text()
    assert '"127.0.0.1:8080:49374"' in override


@pytest.mark.parametrize("port", [-1, 65536])
def test_up_rejects_port_out_of_range(app, tmp_path, port):
    add_project(app, tmp_path)
    with pytest.raises(AgentBoxError, match="1-65535"):
        cmd_up(app, up_ns(port=port))
    assert not app.instances.exists("a")


def test_up_strict_refuses_image_that_fails_policy(app, tmp_path):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    app.docker.policy_content = None
    with pytest.raises(AgentBoxError, match="strict mode"):
        cmd_up(app, up_ns(image="mybox", strict=True))
    assert app.docker.last("up") is None


def test_up_strict_refuses_an_image_that_could_not_be_probed(app, tmp_path):
    """A probe that could not run is never a clean result (verify_image_policy's contract)."""
    add_project(app, tmp_path)
    matching_image(app)
    app.docker.agent_writable = lambda image, protected, parents: None
    with pytest.raises(AgentBoxError, match="could not be probed"):
        cmd_up(app, up_ns(image="mybox", strict=True))
    assert app.docker.last("up") is None


def test_up_refused_by_strict_leaves_the_recorded_spec_untouched(app, tmp_path):
    """A refused start records nothing: the spec still describes the box that runs."""
    add_project(app, tmp_path)
    cmd_up(app, up_ns())
    app.docker.existing_images.add("mybox")
    app.docker.policy_content = None
    with pytest.raises(AgentBoxError, match="strict mode"):
        cmd_up(app, up_ns(image="mybox", strict=True))
    spec = app.instances.read("a")
    assert spec.image is None and spec.strict is False
    assert not (app.paths.instances / "a" / "image").exists()


def test_up_strict_starts_image_that_meets_policy(app, tmp_path):
    add_project(app, tmp_path)
    matching_image(app)
    assert cmd_up(app, up_ns(image="mybox", strict=True)) == 0


def test_up_strict_is_recorded_and_cleared_by_flag(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(strict=True))
    cmd_up(app, up_ns())
    assert (app.paths.instances / "a" / "strict").exists()
    cmd_up(app, up_ns(strict=False))
    assert not (app.paths.instances / "a" / "strict").exists()


def test_up_print_compose_for_new_instance_writes_nothing(app, tmp_path, capsys):
    add_project(app, tmp_path)
    assert cmd_up(app, up_ns(print_compose=True)) == 0
    assert 'container_name: "agentbox-a"' in capsys.readouterr().out
    assert not app.instances.exists("a")


def test_up_print_compose_leaves_recorded_spec_untouched(app, tmp_path, capsys):
    """A preview is a preview: it must not re-point an existing instance."""
    add_project(app, tmp_path)
    cmd_up(app, up_ns(dev=True))
    capsys.readouterr()
    assert cmd_up(app, up_ns(dev=False, image="mybox", port=8080, print_compose=True)) == 0
    assert '"127.0.0.1:8080:49374"' in capsys.readouterr().out
    root = app.paths.instances / "a"
    assert (root / "dev").exists()
    assert not (root / "image").exists() and not (root / "port").exists()


def test_update_all_keeps_box_running_when_image_cannot_be_pulled(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.running.add("iso")
    cmd_up(app, up_ns(name="iso", image="mybox"))
    app.docker.pull_fails = True
    app.docker.existing_images.discard("mybox")
    app.docker.calls.clear()
    assert cmd_update(app, ns(all=True)) == 0
    assert "could not be pulled" in capsys.readouterr().out
    assert app.docker.last("rm") is None and app.docker.last("up") is None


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
    captured = capsys.readouterr()
    assert "warning: path contains spaces" in captured.err
    assert "registered 'sp' ->" in captured.out


def test_duplicate_identical_path_warns(app, tmp_path, capsys):
    project = add_project(app, tmp_path)
    cmd_add(app, ns(path=str(project), name="alias"))
    assert "already registered" in capsys.readouterr().err


def test_nested_path_warns_overlap(app, tmp_path, capsys):
    outer = tmp_path / "outer"
    outer.mkdir()
    cmd_add(app, ns(path=str(outer), name="outer"))
    capsys.readouterr()
    inner = outer / "inner"
    inner.mkdir()
    cmd_add(app, ns(path=str(inner), name="inner"))
    assert "overlaps" in capsys.readouterr().err


def test_add_invalid_folder_name_suggests_explicit_name(app, tmp_path):
    project = tmp_path / "my_app"
    project.mkdir()
    with pytest.raises(AgentBoxError, match=r"pick one with: --name <name>"):
        cmd_add(app, ns(path=str(project), name=None))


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
    assert "deny floor is absent" in capsys.readouterr().err


def test_up_warns_when_image_policy_differs(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    floor = app.paths.repo / "harness/opencode/floor.json"
    floor.parent.mkdir(parents=True)
    floor.write_text('{"permission": {"bash": {"sudo *": "deny"}}}\n')
    app.docker.policy_content = '{"permission": {"bash": {}}}'
    cmd_up(app, up_ns(image="mybox"))
    assert "differs from the repo policy" in capsys.readouterr().err


def matching_image(app):
    """An image whose baked configs equal the repo's policy."""
    texts = {
        "floor.json": '{"policies": []}\n',
        "global.json": "{}\n",
        "sibling.jsonc": "{}\n",
        "AGENTS.md": "# kit\n",
    }
    harness = app.paths.repo / "harness/opencode"
    harness.mkdir(parents=True, exist_ok=True)
    for name, text in texts.items():
        (harness / name).write_text(text)
    app.docker.existing_images.add("mybox")
    app.docker.policy_content = texts["floor.json"]
    app.docker.global_content = texts["global.json"]
    app.docker.sibling_content = texts["sibling.jsonc"]
    app.docker.bootstrap_content = texts["AGENTS.md"]


def matching_image_without(app, name):
    """matching_image with one baked config removed from the image."""
    matching_image(app)
    copies = {
        "floor.json": "policy_content",
        "global.json": "global_content",
        "sibling.jsonc": "sibling_content",
        "AGENTS.md": "bootstrap_content",
    }
    setattr(app.docker, copies[name], None)


def test_up_silent_when_policy_matches(app, tmp_path, capsys):
    add_project(app, tmp_path)
    matching_image(app)
    cmd_up(app, up_ns(image="mybox"))
    err = capsys.readouterr().err
    assert "deny floor" not in err
    assert "global config" not in err
    assert "global defaults" not in err


def test_up_silent_without_repo_policy(app, tmp_path, capsys):
    add_project(app, tmp_path)
    matching_image(app)
    (app.paths.repo / "harness/opencode/floor.json").unlink()
    app.docker.policy_content = '{"policies": [{"action": "tool.use", "resource": "shell:sudo *", "effect": "deny"}]}'
    cmd_up(app, up_ns(image="mybox"))
    assert capsys.readouterr().err == ""


def test_up_fails_when_image_cannot_be_pulled(app, tmp_path):
    """A missing non-base image is pulled, never built: left to compose, the
    repo's own image would come out tagged with the requested name."""
    add_project(app, tmp_path)
    app.docker.pull_fails = True
    with pytest.raises(AgentBoxError, match="could not be pulled"):
        cmd_up(app, up_ns(image="ghost-image"))
    assert app.docker.pulls == ["ghost-image"]
    assert app.docker.last("up") is None


def test_up_pulls_missing_image_then_verifies_policy(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.policy_content = None
    cmd_up(app, up_ns(image="pulled-image"))
    assert app.docker.pulls == ["pulled-image"]
    assert app.docker.env_overrides == {"AGENTBOX_IMAGE": "pulled-image"}
    assert "deny floor is absent" in capsys.readouterr().err


def test_up_never_pulls_or_probes_the_base_image(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns())
    assert app.docker.pulls == []
    assert not any("cat" in call for call in app.docker.calls)


def test_up_warns_when_global_differs(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    harness = app.paths.repo / "harness/opencode"
    harness.mkdir(parents=True)
    (harness / "global.json").write_text('{"permission": {"bash": {"*": "ask"}}}\n')
    app.docker.global_content = '{"permission": {"bash": {"*": "allow"}}}'
    cmd_up(app, up_ns(image="mybox"))
    assert "global config differs" in capsys.readouterr().err


def test_up_warns_when_image_defaults_agent_writable(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.existing_images.add("mybox")
    app.docker.global_content = "{}\n"  # present, so it is not reported as absent instead
    app.docker.writable_paths.add(opencode.GLOBAL_PATH)
    cmd_up(app, up_ns(image="mybox"))
    assert f"lets the agent rewrite its own defaults: {opencode.GLOBAL_PATH}" in capsys.readouterr().err


def test_up_silent_when_global_matches(app, tmp_path, capsys):
    add_project(app, tmp_path)
    matching_image(app)
    cmd_up(app, up_ns(image="mybox"))
    assert capsys.readouterr().err == ""


def test_up_strict_refuses_every_baked_config_problem(app, tmp_path):
    add_project(app, tmp_path)
    for name in ("floor.json", "global.json", "sibling.jsonc", "AGENTS.md"):
        matching_image_without(app, name)
        app.docker.calls.clear()
        with pytest.raises(AgentBoxError, match="strict mode"):
            cmd_up(app, up_ns(image="mybox", strict=True))
        assert app.docker.last("up") is None


def test_up_warns_when_the_sibling_config_slot_is_open(app, tmp_path, capsys):
    """Without the placeholder, the agent could add a global config beside the shipped one."""
    add_project(app, tmp_path)
    matching_image(app)
    app.docker.sibling_content = None
    cmd_up(app, up_ns(image="mybox"))
    assert "the agent can add a global config of its own beside it" in capsys.readouterr().err


def test_up_warns_when_a_directory_on_the_way_is_handed_back(app, tmp_path, capsys):
    """Nothing in the kit is writable there, yet its parent can be moved aside: strict refuses it."""
    add_project(app, tmp_path)
    matching_image(app)
    app.docker.writable_paths.add(opencode.SEALED_DIRS[1])
    cmd_up(app, up_ns(image="mybox"))
    assert f"lets the agent rewrite its own defaults: {opencode.SEALED_DIRS[1]}" in capsys.readouterr().err
    with pytest.raises(AgentBoxError, match="strict mode"):
        cmd_up(app, up_ns(image="mybox", strict=True))


def test_update_all_probes_derived_image(app, tmp_path, capsys):
    add_project(app, tmp_path)
    app.docker.running.add("iso")
    cmd_up(app, up_ns(name="iso", image="mybox"))
    app.docker.policy_content = None
    cmd_update(app, ns(all=True))
    assert "deny floor is absent" in capsys.readouterr().err


def test_up_port_publishes_and_records(app, tmp_path):
    add_project(app, tmp_path)
    assert cmd_up(app, up_ns(port=8080)) == 0
    override = (app.paths.instances / "a" / "compose.override.yaml").read_text()
    assert '"127.0.0.1:8080:49374"' in override
    assert "opencode serve" in override
    assert (app.paths.instances / "a" / "port").read_text().strip() == "8080"


def test_up_resume_keeps_recorded_port(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(port=8080))
    cmd_up(app, up_ns())
    assert (app.paths.instances / "a" / "port").read_text().strip() == "8080"
    assert '"127.0.0.1:8080:49374"' in (app.paths.instances / "a" / "compose.override.yaml").read_text()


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
    assert "port 8080 is also recorded by instance 'a'" in capsys.readouterr().err


def test_up_no_port_warning_for_same_instance_resume(app, tmp_path, capsys):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(port=8080))
    capsys.readouterr()
    cmd_up(app, up_ns(port=8080))
    assert "also recorded" not in capsys.readouterr().err


def test_up_warns_when_reusing_name_with_different_projects(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    add_project(app, tmp_path, name="b")
    cmd_up(app, up_ns(projects=["a", "b"], name="combo"))
    capsys.readouterr()
    cmd_up(app, up_ns(projects=["a"], name="combo"))
    assert "instance 'combo' already exists with projects: a, b" in capsys.readouterr().err


def test_up_silent_when_resuming_same_projects(app, tmp_path, capsys):
    add_project(app, tmp_path)
    cmd_up(app, up_ns())
    capsys.readouterr()
    cmd_up(app, up_ns())
    assert "already exists" not in capsys.readouterr().err


def test_rm_warns_when_instances_still_reference_project(app, tmp_path, capsys):
    add_project(app, tmp_path, name="a")
    make_instance(app, "box", ["a"])
    cmd_rm(app, ns(name="a", artifacts=False, project=False))
    assert "instance 'box' still references 'a'" in capsys.readouterr().err


def test_rm_says_when_artifacts_are_kept(app, tmp_path, capsys):
    add_project(app, tmp_path)
    add_project(app, tmp_path, name="b")  # clean sweeps artifacts only while a project is registered
    (app.paths.artifacts / "a").mkdir()
    cmd_rm(app, ns(name="a", artifacts=False, project=False))
    assert f"artifacts kept at {app.paths.artifacts / 'a'} — remove with: agentbox clean" in capsys.readouterr().out


def test_rm_sends_the_last_project_elsewhere(app, tmp_path, capsys):
    """With nothing registered clean refuses the sweep, so the hint must not promise it."""
    add_project(app, tmp_path)
    (app.paths.artifacts / "a").mkdir()
    cmd_rm(app, ns(name="a", artifacts=False, project=False))
    out = capsys.readouterr().out
    assert f"artifacts kept at {app.paths.artifacts / 'a'} — delete it by hand" in out
    assert "agentbox clean" not in out


def test_rm_is_quiet_when_nothing_is_left_behind(app, tmp_path, capsys):
    add_project(app, tmp_path)
    cmd_rm(app, ns(name="a", artifacts=False, project=False))
    assert "artifacts kept" not in capsys.readouterr().out


def test_up_warns_on_filtered_and_malformed_project_env(app, tmp_path, capsys):
    project = add_project(app, tmp_path)
    env_file = project / ".agentbox" / ".env"
    env_file.parent.mkdir()
    env_file.write_text(
        'OPENCODE_CONFIG_CONTENT={"model":"a/b"}\nHTTP_PROXY=http://proxy\nexport OPENAI_API_KEY=sk\n'
    )
    capsys.readouterr()
    assert cmd_up(app, up_ns()) == 0
    err = capsys.readouterr().err
    assert "skipped key(s) outside the allow list: HTTP_PROXY" in err
    assert "ignored malformed line(s): line 3" in err
    assert "OPENCODE_CONFIG_CONTENT" not in err


def test_up_dry_run_warns_on_project_env_and_print_compose_stays_quiet(app, tmp_path, capsys):
    project = add_project(app, tmp_path)
    env_file = project / ".agentbox" / ".env"
    env_file.parent.mkdir()
    env_file.write_text("UNLISTED=1\n")
    capsys.readouterr()
    assert cmd_up(app, up_ns(print_compose=True)) == 0
    assert capsys.readouterr().err == ""
    assert cmd_up(app, up_ns(dry_run=True)) == 0
    assert "skipped key(s) outside the allow list: UNLISTED" in capsys.readouterr().err


def test_up_silent_when_project_env_has_only_allowed_keys(app, tmp_path, capsys):
    project = add_project(app, tmp_path)
    env_file = project / ".agentbox" / ".env"
    env_file.parent.mkdir()
    env_file.write_text('OPENCODE_CONFIG_CONTENT={"model":"a/b"}\nOPENAI_API_KEY=sk\n')
    capsys.readouterr()
    assert cmd_up(app, up_ns()) == 0
    assert capsys.readouterr().err == ""
