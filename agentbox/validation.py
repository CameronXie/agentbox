"""Name and path validation — the single source of every input rule.

Every string that becomes a file name, mount, or compose scalar passes
through here first; nothing downstream re-validates.
"""

import re

from agentbox.errors import AgentBoxError

NAME_PATTERN = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")
MAX_NAME_LENGTH = 63
BAD_PATH_CHARS = {"\n": "newline", "\r": "carriage return", '"': "double quote", ":": "colon"}


def valid_name(name: str) -> bool:
    """Container-name/hostname-safe: lowercase, digits, inner hyphens, <=63 chars."""
    return bool(NAME_PATTERN.match(name)) and len(name) <= MAX_NAME_LENGTH


def check_name(name: str, kind: str) -> None:
    """Raise AgentBoxError unless valid_name holds."""
    if not valid_name(name):
        raise AgentBoxError(
            f"invalid {kind} name '{name}': must match ^[a-z0-9]([a-z0-9-]*[a-z0-9])?$ and be 1-63 chars"
        )


def check_path(path: str) -> bool:
    """Reject path characters that corrupt the line formats or compose volumes.

    Raises AgentBoxError on newline, CR, double quote, or colon. Returns
    whether the path contains spaces (warned by the caller, not rejected).
    """
    for char, label in BAD_PATH_CHARS.items():
        if char in path:
            raise AgentBoxError(f"invalid path '{path}': {label} not allowed")
    return " " in path
