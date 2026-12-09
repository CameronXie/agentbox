"""Domain value objects — the vocabulary every layer shares.

InstanceSpec defines an instance; Rule and DenyRule define the policy
matrix items. Living here (layer 0) lets both the permissions engine and
the harness profiles import them without cycles.
"""

from dataclasses import dataclass
from typing import NamedTuple

BASE_IMAGE = "agentbox:latest"
OVERRIDE_FILE = "compose.override.yaml"


@dataclass(frozen=True)
class InstanceSpec:
    """The recorded shape of one instance: identity, projects, and run flags."""

    instance: str
    projects: list[str]
    targets: dict[str, str]
    dev: bool = False
    offline: bool = False
    strict: bool = False
    image: str | None = None
    port: int | None = None

    @property
    def image_ref(self) -> str:
        """Effective image to run; a None image means the base tag."""
        return self.image or BASE_IMAGE


class Rule(NamedTuple):
    """One posture rule: what effect a tool has on a matching pattern."""

    tool: str
    effect: str
    pattern: str


class DenyRule(NamedTuple):
    """One hard-deny: unoverridable regardless of any other rule."""

    tool: str
    pattern: str
