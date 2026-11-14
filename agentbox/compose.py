"""Pure compose domain: the override renderer and the ComposeProject
invocation object.

Inputs are pre-validated (no ':', quotes, newlines) so the f-string template
is safe by construction — byte-exact tests pin the output format.
"""

from dataclasses import dataclass
from pathlib import Path

from agentbox.config import Paths
from agentbox.spec import OVERRIDE_FILE, InstanceSpec

DEV_KINDS = ("skills", "agents", "commands")
CONTAINER_PORT = 49374

OVERRIDE_TEMPLATE = """services:
  agentbox:
    container_name: "agentbox-{instance}"
    hostname: "{instance}"
{offline}    environment:
      AGENTBOX_INSTANCE: "{instance}"
      AGENTBOX_ARTIFACTS: "/agentbox/artifacts"
    env_file:
      - "{global_env}"
      - "{instance_env}"
{ports}    volumes:
{mounts}
"""


@dataclass(frozen=True)
class ComposeProject:
    """One instance's compose invocation: identity, files, arg assembly.

    The single source of the '-p agentbox-<n>' project name and the derived
    container name — Docker methods act on this object, never on loose
    (paths, instance) pairs.
    """

    name: str
    base_file: Path
    override_file: Path

    @classmethod
    def for_instance(cls, paths: Paths, instance: str) -> "ComposeProject":
        """Build the project identity for one instance from Paths."""
        return cls(
            name=instance,
            base_file=paths.compose_base,
            override_file=paths.instances / instance / OVERRIDE_FILE,
        )

    @property
    def project_name(self) -> str:
        return f"agentbox-{self.name}"

    @property
    def container(self) -> str:
        return self.project_name

    def args(self, *tail: str) -> list[str]:
        return ["compose", "-p", self.project_name, "-f", str(self.base_file), "-f", str(self.override_file), *tail]


def mount_pairs(paths: Paths, spec: InstanceSpec) -> list[tuple[Path | str, str]]:
    """(host, container) mount pairs for one instance — data only, no formatting.

    Order is the mount order: projects, artifacts, session data, then the
    live dev mounts when spec.dev.
    """
    instance_dir = paths.instances / spec.instance
    pairs: list[tuple[Path | str, str]] = [
        (spec.targets[project], f"/work/{project}") for project in spec.projects
    ]
    pairs.append((paths.artifacts, "/agentbox/artifacts"))
    pairs.append((instance_dir / "data", "/home/dev/.local/share"))
    if spec.dev:
        pairs.extend((paths.repo / kind, f"/home/dev/.config/opencode/{kind}") for kind in DEV_KINDS)
    return pairs


def override_yaml(paths: Paths, spec: InstanceSpec) -> str:
    """Render the per-instance override: skeleton template plus pre-rendered
    variable chunks; all scalars double-quoted by template. Secrets never
    appear here — they flow through the env_file mechanism (0600 files)."""
    instance_dir = paths.instances / spec.instance
    mounts = "\n".join(f'      - "{host}:{container}"' for host, container in mount_pairs(paths, spec))
    return OVERRIDE_TEMPLATE.format(
        instance=spec.instance,
        offline='    network_mode: "none"\n' if spec.offline else "",
        global_env=paths.global_env,
        instance_env=instance_dir / ".env",
        ports=_ports_section(spec),
        mounts=mounts,
    )


def _ports_section(spec: InstanceSpec) -> str:
    """Port mapping + headless serve through a login shell so the project
    .env files (merged by /etc/profile.d/agentbox-env.sh) reach the server."""
    if not spec.port:
        return ""
    return (
        f'    ports:\n      - "{spec.port}:{CONTAINER_PORT}"\n'
        f'    command: ["bash", "-l", "-c", "opencode serve --hostname 0.0.0.0 --port {CONTAINER_PORT}"]\n'
    )
