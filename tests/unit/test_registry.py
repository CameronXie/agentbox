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
