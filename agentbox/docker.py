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


class Docker:
    """The docker CLI boundary; each method maps to one docker invocation."""

    def __init__(self, executable: str = "docker"):
        self.executable = executable

    def run(self, args: list[str]) -> subprocess.CompletedProcess:
        """Stream to the terminal; raises AgentBoxError when docker is absent."""
        try:
            return subprocess.run([self.executable, *args])
        except FileNotFoundError:
            raise AgentBoxError("docker not found — this command requires Docker") from None

    def run_with(self, args: list[str], env: dict[str, str]) -> subprocess.CompletedProcess:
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

    def _capture(self, args: list[str]) -> str | None:
        try:
            result = subprocess.run([self.executable, *args], capture_output=True, text=True)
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

    def status(self, project: ComposeProject) -> str:
        output = self._capture(
            ["ps", "-a", "--filter", f"name=^{project.container}$", "--format", "{{.Status}}"]
        )
        if output is None:
            return "unknown (docker unavailable)"
        return output.strip() or "not created"
