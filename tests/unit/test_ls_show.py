"""Instance listing and `show`, including the network posture it reports."""

import pytest
from helpers import add_project, ns, up_ns

from agentbox.commands.instance import cmd_ls, cmd_show, cmd_up, show_lines
from agentbox.errors import AgentBoxError


def test_ls_projects_marks_missing(app, tmp_path, capsys):
    project = add_project(app, tmp_path)
    project.rmdir()
    cmd_ls(app, ns(projects=True))
    out = capsys.readouterr().out
    assert "NAME" in out and "PATH" in out
    assert "[missing]" in out


def test_ls_instances_lists_meta(app, capsys):
    inst = app.paths.instances / "combo"
    inst.mkdir()
    (inst / "projects").write_text("a\nb\n")
    cmd_ls(app, ns(projects=False))
    out = capsys.readouterr().out
    assert "NAME" in out and "PROJECTS" in out and "IMAGE" in out and "STATUS" in out
    assert "combo" in out and "a,b" in out


def test_ls_shows_image_per_instance(app, tmp_path, capsys):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(image="mybox"))
    cmd_up(app, up_ns(projects=["a"], name="plain"))
    capsys.readouterr()
    cmd_ls(app, ns(projects=False))
    out = capsys.readouterr().out
    a_line = next(line for line in out.splitlines() if line.startswith("a "))
    plain_line = next(line for line in out.splitlines() if line.startswith("plain"))
    assert "mybox" in a_line
    assert "agentbox:latest" in plain_line


def test_ls_projects_lists_each_project_once_regardless_of_mounts(app, tmp_path, capsys):
    add_project(app, tmp_path)
    cmd_up(app, up_ns())
    cmd_up(app, up_ns(name="second"))
    cmd_up(app, up_ns(name="third"))
    capsys.readouterr()
    cmd_ls(app, ns(projects=True))
    out = capsys.readouterr().out
    assert len([line for line in out.splitlines() if line.startswith("a ")]) == 1


def test_ls_projects_empty_hint(app, capsys):
    cmd_ls(app, ns(projects=True))
    assert "no projects" in capsys.readouterr().out


def test_ls_instances_empty_hint(app, capsys):
    cmd_ls(app, ns(projects=False))
    assert "no instances" in capsys.readouterr().out


def test_show_unknown_instance(app):
    with pytest.raises(AgentBoxError, match="unknown instance"):
        cmd_show(app, ns(instance="ghost"))


def test_show_prints_recorded_spec(app, tmp_path, capsys):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(image="mybox", dev=True, offline=True))
    cmd_show(app, ns(instance="a"))
    out = capsys.readouterr().out
    assert "instance:  a" in out
    assert "projects:  a" in out
    assert "image:     mybox" in out
    assert "dev:       yes" in out
    assert "offline:   yes" in out
    assert "status:    not created" in out
    assert "network:   none" in out
    assert "published: nothing" in out
    assert "override:" in out and "data:" in out


def test_show_defaults_to_base_image(app, tmp_path, capsys):
    add_project(app, tmp_path)
    cmd_up(app, up_ns())
    cmd_show(app, ns(instance="a"))
    assert "image:     agentbox:latest" in capsys.readouterr().out


def test_show_reports_network_posture(app, tmp_path):
    add_project(app, tmp_path)
    cmd_up(app, up_ns(port=8080, strict=True))
    out = "\n".join(show_lines(app, "a"))
    assert "network:   full outbound" in out
    assert "published: 127.0.0.1:8080 -> opencode server" in out
    assert "strict:    yes" in out
    cmd_up(app, up_ns(port=0, offline=True, strict=False))
    out = "\n".join(show_lines(app, "a"))
    assert "network:   none" in out
    assert "published: nothing" in out
    assert "strict:    no" in out


