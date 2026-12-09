"""Box-global MCP server definitions — the mcp/*.json source.

Loading is harness-neutral: callers decide where the definitions land
(permissions bakes them into the opencode global config).
"""

import json
from pathlib import Path
from typing import Any

from agentbox.errors import AgentBoxError


def load_mcp_servers(repo: Path) -> dict[str, Any]:
    """{name: definition} from mcp/*.json sorted by name; invalid JSON fails loudly."""
    servers: dict[str, Any] = {}
    mcp_dir = repo / "mcp"
    if not mcp_dir.is_dir():
        return servers
    for path in sorted(mcp_dir.glob("*.json")):
        servers[path.stem] = _load_mcp_definition(path)
    return servers


def _load_mcp_definition(path: Path) -> Any:
    """Parsed JSON, raising AgentBoxError naming the file when invalid."""
    try:
        return json.loads(path.read_text())
    except (json.JSONDecodeError, OSError) as error:
        raise AgentBoxError(f"invalid mcp definition {path}: {error}") from None
