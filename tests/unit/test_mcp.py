import pytest

from agentbox.errors import AgentBoxError
from agentbox.mcp import load_mcp_servers


def test_reads_json_files_sorted_by_name(tmp_path):
    mcp_dir = tmp_path / "mcp"
    mcp_dir.mkdir()
    (mcp_dir / "b.json").write_text('{"type": "local", "command": ["npx", "-y", "b"]}')
    (mcp_dir / "a.json").write_text('{"type": "remote", "url": "https://a.example.com/mcp"}')
    (mcp_dir / ".gitkeep").write_text("")
    assert load_mcp_servers(tmp_path) == {
        "a": {"type": "remote", "url": "https://a.example.com/mcp"},
        "b": {"type": "local", "command": ["npx", "-y", "b"]},
    }


def test_missing_dir_is_empty(tmp_path):
    assert load_mcp_servers(tmp_path) == {}


def test_invalid_json_fails_loudly(tmp_path):
    (tmp_path / "mcp").mkdir()
    (tmp_path / "mcp" / "broken.json").write_text("{nope")
    with pytest.raises(AgentBoxError, match="invalid mcp definition"):
        load_mcp_servers(tmp_path)
