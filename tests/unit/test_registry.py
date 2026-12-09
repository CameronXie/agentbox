import pytest

from agentbox.errors import AgentBoxError
from agentbox.registry import Registry


def test_roundtrip(tmp_path):
    registry = Registry(tmp_path / "projects.yaml")
    registry.set("a", "/tmp/a")
    registry.set("b", "/tmp/b")
    assert registry.get("a") == "/tmp/a"
    assert registry.get("b") == "/tmp/b"
    assert registry.get("c") is None


def test_order_preserved_on_replace(tmp_path):
    registry = Registry(tmp_path / "projects.yaml")
    registry.set("a", "/tmp/a")
    registry.set("b", "/tmp/b")
    registry.set("a", "/tmp/new")
    assert list(registry.entries()) == ["a", "b"]
    assert registry.get("a") == "/tmp/new"


def test_require_raises_for_unknown(tmp_path):
    registry = Registry(tmp_path / "projects.yaml")
    with pytest.raises(AgentBoxError, match="not registered"):
        registry.require("ghost")


def test_delete(tmp_path):
    registry = Registry(tmp_path / "projects.yaml")
    registry.set("a", "/tmp/a")
    registry.delete("a")
    assert registry.get("a") is None
    registry.delete("never-registered")


def test_file_format(tmp_path):
    registry = Registry(tmp_path / "projects.yaml")
    registry.set("a", "/tmp/a")
    assert registry.path.read_text() == "a: /tmp/a\n"


def test_blank_lines_ignored(tmp_path):
    registry = Registry(tmp_path / "projects.yaml")
    registry.path.write_text("\na: /tmp/a\n\nb: /tmp/b\n")
    assert registry.entries() == {"a": "/tmp/a", "b": "/tmp/b"}


def test_rewrite_keeps_comments_and_malformed_lines(tmp_path):
    """Lines that are not an entry survive a rewrite instead of being dropped."""
    path = tmp_path / "projects.yaml"
    path.write_text("# team projects\nbroken line without separator\na: /tmp/a\n\n")
    registry = Registry(path)
    registry.set("b", "/tmp/b")
    assert path.read_text() == "# team projects\nbroken line without separator\na: /tmp/a\nb: /tmp/b\n\n"
    registry.delete("a")
    assert path.read_text() == "# team projects\nbroken line without separator\nb: /tmp/b\n\n"


def test_replace_keeps_entry_on_its_line(tmp_path):
    path = tmp_path / "projects.yaml"
    path.write_text("a: /tmp/a\nb: /tmp/b\n")
    registry = Registry(path)
    registry.set("a", "/tmp/new")
    assert path.read_text() == "a: /tmp/new\nb: /tmp/b\n"


def test_rename_keeps_position_among_comments(tmp_path):
    path = tmp_path / "projects.yaml"
    path.write_text("# first\na: /tmp/a\nb: /tmp/b\n")
    registry = Registry(path)
    registry.rename("a", "c")
    assert path.read_text() == "# first\nc: /tmp/a\nb: /tmp/b\n"


def test_write_leaves_no_temp_file(tmp_path):
    registry = Registry(tmp_path / "projects.yaml")
    registry.set("a", "/tmp/a")
    assert [entry.name for entry in tmp_path.iterdir()] == ["projects.yaml"]
