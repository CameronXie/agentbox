"""AgentBox — a host-side CLI that orchestrates Docker sandboxes for AI
coding agents. Runs on the host only; the package stays stdlib-only."""

import sys
from collections.abc import Sequence

__version__ = "0.1.0"

MINIMUM_PYTHON = (3, 10)


def python_supported(version_info: Sequence[int]) -> bool:
    """True when version_info meets the 3.10 floor."""
    return tuple(version_info[:2]) >= MINIMUM_PYTHON


if not python_supported(sys.version_info[:2]):
    raise SystemExit(
        "agentbox: python "
        + ".".join(str(part) for part in MINIMUM_PYTHON)
        + "+ required, found "
        + ".".join(str(part) for part in sys.version_info[:3])
        + " — install python 3.10 or newer and ensure it is first on PATH"
    )
