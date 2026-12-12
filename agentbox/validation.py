"""Name, path, and project-env validation — the single source of every input rule.

Every string that becomes a file name, mount, or compose scalar passes
through here first; nothing downstream re-validates. Project .agentbox/.env
filtering mirrors scripts/agentbox-env.sh (pinned by unit test) so `up`
warns on the host before a box ever opens a shell.
"""

import fnmatch
import re
from pathlib import Path

from agentbox.config import read_text
from agentbox.errors import AgentBoxError

NAME_PATTERN = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")
MAX_NAME_LENGTH = 63
BAD_PATH_CHARS = {"\n": "newline", "\r": "carriage return", '"': "double quote", ":": "colon"}
ENV_KEY_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
PROJECT_ENV_ALLOW_PATTERNS = (
    "OPENCODE_CONFIG_CONTENT",
    "OPENAI_*",
    "ANTHROPIC_*",
    "GOOGLE_*",
    "GEMINI_*",
    "AWS_*",
    "AZURE_*",
    "GROQ_*",
    "DEEPSEEK_*",
    "MISTRAL_*",
    "OPENROUTER_*",
    "COHERE_*",
    "TOGETHER_*",
    "XAI_*",
    "CEREBRAS_*",
    "PERPLEXITY_*",
    "FIREWORKS_*",
    "REPLICATE_*",
    "HUGGINGFACE_*",
    "VOYAGE_*",
    "*_API_KEY",
    "*_TOKEN",
    "*_SECRET",
)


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


def allowed_project_env_key(key: str) -> bool:
    """Whether a project .agentbox/.env key passes the shell merge allow list."""
    return any(fnmatch.fnmatchcase(key, pattern) for pattern in PROJECT_ENV_ALLOW_PATTERNS)


def inspect_project_env(env_file: Path) -> tuple[list[str], list[int]]:
    """(skipped_keys, malformed_line_numbers) for one project .agentbox/.env.

    Missing file returns ([], []). Mirrors scripts/agentbox-env.sh so the
    host CLI warns on the exact keys and lines the in-box login shell drops.
    """
    if not env_file.is_file():
        return [], []
    skipped: list[str] = []
    malformed: list[int] = []
    for lineno, line in enumerate(read_text(env_file).splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if "=" not in line:
            malformed.append(lineno)
            continue
        key = line.partition("=")[0]
        if not ENV_KEY_PATTERN.match(key):
            malformed.append(lineno)
            continue
        if not allowed_project_env_key(key) and key not in skipped:
            skipped.append(key)
    return skipped, malformed
