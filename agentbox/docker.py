"""Subprocess adapter — the only module that invokes docker.

Convention: strict methods raise AgentBoxError (e.g. when docker is missing);
quiet/capture methods never raise and use None to mean 'unavailable'.
Acts on ComposeProject objects; the profile owns any in-image path.
"""

import os
import shutil
import subprocess
from contextlib import suppress
from pathlib import Path

from agentbox.compose import ComposeProject
from agentbox.errors import AgentBoxError

# Runs as the image's default user and names every path the agent can get
# control of: one it may write, one that is absent (free to be created), or
# one it can move aside. The arguments come in two groups, split by `--`.
# Before it, a path must not be writable: `test -w` reads permission bits
# only, so it says nothing about read-only mounts. After it, a directory on
# the way to those paths: writable on purpose, so only the move is tried —
# a sticky directory keeps a root-owned entry only while someone else owns
# the directory itself. A missing `mv` fails the probe, never passes it.
WRITABLE_PROBE = """command -v mv >/dev/null 2>&1 || exit 3
movable() { mv "$1" "$1.agentbox-probe" 2>/dev/null && mv "$1.agentbox-probe" "$1"; }
for path in "$@"; do
  [ "$path" = -- ] && break
  { [ ! -e "$path" ] || [ -w "$path" ] || movable "$path"; } && echo "$path"
done
while [ $# -gt 0 ] && [ "$1" != -- ]; do shift; done
[ $# -gt 0 ] && shift
for path in "$@"; do
  { [ ! -e "$path" ] || movable "$path"; } && echo "$path"
done
true"""


class Docker:
    """The docker CLI boundary; each method maps to one docker invocation."""

    def __init__(self, executable: str = "docker"):
        self.executable = executable

    def run(self, args: list[str]) -> subprocess.CompletedProcess[bytes]:
        """Stream to the terminal; raises AgentBoxError when docker is absent."""
        try:
            return subprocess.run([self.executable, *args])
        except FileNotFoundError:
            raise AgentBoxError("docker not found — this command requires Docker") from None

    def run_with(self, args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess[bytes]:
        """run() with environment overrides merged over os.environ."""
        try:
            return subprocess.run([self.executable, *args], env={**os.environ, **env})
        except FileNotFoundError:
            raise AgentBoxError("docker not found — this command requires Docker") from None

    def run_quiet(self, args: list[str]) -> None:
        with suppress(FileNotFoundError):
            subprocess.run([self.executable, *args], capture_output=True)

    def run_quiet_rc(self, args: list[str]) -> int | None:
        try:
            result = subprocess.run([self.executable, *args], capture_output=True)
        except FileNotFoundError:
            return None
        return result.returncode

    def image_exists(self, image: str) -> bool:
        return self.run_quiet_rc(["image", "inspect", image]) == 0

    def image_file(self, image: str, container_path: str) -> str | None:
        """Read one file's content out of a built image via a throwaway container.

        None means file absent, image missing, or docker unavailable — callers
        treat it as 'cannot vouch for this image'. Harness-agnostic: the
        caller (harness profile) owns the path.
        """
        if not self.image_exists(image):
            return None
        return self._capture(["run", "--rm", "--entrypoint", "cat", image, container_path])

    def agent_writable(self, image: str, protected: list[str], parents: list[str]) -> list[str] | None:
        """Container paths the image's default user may write, replace or
        create, probed in a throwaway container: `protected` must not be
        writable, `parents` only resists a move.

        None means image missing or docker unavailable — callers treat it as
        'cannot vouch for this image'. Harness-agnostic: the caller (harness
        profile) owns the paths.
        """
        if not self.image_exists(image):
            return None
        output = self._capture(
            ["run", "--rm", "--entrypoint", "sh", image, "-c", WRITABLE_PROBE, "probe", *protected, "--", *parents]
        )
        return None if output is None else output.split()

    def _capture(self, args: list[str]) -> str | None:
        # container output is data: a byte outside UTF-8 must never turn a
        # command into a traceback, whatever the host's locale
        try:
            result = subprocess.run(
                [self.executable, *args], capture_output=True, text=True, encoding="utf-8", errors="replace"
            )
        except FileNotFoundError:
            return None
        return result.stdout if result.returncode == 0 else None

    def available(self) -> bool:
        return shutil.which(self.executable) is not None

    def daemon_ok(self) -> bool:
        return self._capture(["version"]) is not None

    def compose_version(self) -> str | None:
        return self._capture(["compose", "version"])

    def build(self, base_file: Path, tag: str) -> int:
        """Build the base image, always under the given tag (never a derived one)."""
        return self.run_with(["compose", "-f", str(base_file), "build"], {"AGENTBOX_IMAGE": tag}).returncode

    def pull(self, image: str) -> int:
        """Fetch an image from its registry; progress streams to the terminal."""
        return self.run(["pull", image]).returncode

    def compose_up(self, project: ComposeProject, image: str) -> int:
        return self.run_with(project.args("up", "-d"), {"AGENTBOX_IMAGE": image}).returncode

    def compose_down(self, project: ComposeProject) -> int:
        return self.run(project.args("down", "--remove-orphans")).returncode

    def compose_down_quiet(self, project: ComposeProject) -> None:
        self.run_quiet(project.args("down", "--remove-orphans"))

    def rm_force_quiet(self, project: ComposeProject) -> None:
        self.run_quiet(["rm", "-f", project.container])

    def exec(self, project: ComposeProject, command: list[str], tty: bool) -> int:
        args = ["exec", "-i", *(["-t"] if tty else []), project.container, *command]
        return self.run(args).returncode

    def logs_text(self, project: ComposeProject) -> str | None:
        return self._capture(["logs", project.container])

    def is_running(self, project: ComposeProject) -> bool:
        output = self._capture(["ps", "--filter", f"name=^{project.container}$", "--format", "{{.Names}}"])
        return output is not None and output.strip() == project.container

    def container_exists(self, project: ComposeProject) -> bool:
        """Whether the container is on the daemon, running or not.

        False when docker is unavailable: a caller that must not mistake
        an unreachable daemon for an absent container asks daemon_ok first.
        """
        output = self._capture(["ps", "-a", "--filter", f"name=^{project.container}$", "--format", "{{.Names}}"])
        return output is not None and output.strip() == project.container

    def status(self, project: ComposeProject) -> str:
        output = self._capture(
            ["ps", "-a", "--filter", f"name=^{project.container}$", "--format", "{{.Status}}"]
        )
        if output is None:
            return "unknown (docker unavailable)"
        return output.strip() or "not created"
