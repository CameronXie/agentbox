"""InstanceStore: persistence for InstanceSpec — markers, .env, override.

The marker files (`projects`, `dev`, `offline`, `image`) are this module's
private storage format; read()/write() are the only door. The override is
regenerated inside write() so spec and override can never disagree.
(Consolidation into one manifest file remains a roadmap option — it would
change nothing above this module.)
"""

import shutil
from pathlib import Path

from agentbox.compose import override_yaml
from agentbox.config import Paths
from agentbox.spec import BASE_IMAGE, OVERRIDE_FILE, InstanceSpec


class InstanceStore:
    """One instance's persisted spec: markers, .env, and the generated override."""

    def __init__(self, paths: Paths):
        self.paths = paths

    def root(self, instance: str) -> Path:
        return self.paths.instances / instance

    def exists(self, instance: str) -> bool:
        return self.root(instance).is_dir()

    def read(self, instance: str) -> InstanceSpec:
        """Spec reconstructed from markers; targets empty (write-time data)."""
        return InstanceSpec(
            instance=instance,
            projects=self._projects(instance),
            targets={},
            dev=self._marker(instance, "dev"),
            offline=self._marker(instance, "offline"),
            image=self._image(instance),
            port=self._port(instance),
        )

    def has_override(self, instance: str) -> bool:
        return (self.root(instance) / OVERRIDE_FILE).exists()

    def write(self, spec: InstanceSpec) -> None:
        """Persist the spec (markers, .env) and regenerate the override.

        The image marker is dropped when it equals the base tag so absent
        always means base. data/ is world-writable because the box's dev
        user (uid 1000) is never the same uid as whoever runs agentbox on
        the host — the mount must be writable by both.
        """
        root = self.root(spec.instance)
        data = root / "data"
        data.mkdir(parents=True, exist_ok=True)
        data.chmod(0o777)
        env_file = root / ".env"
        env_file.touch(exist_ok=True)
        env_file.chmod(0o600)
        (root / "projects").write_text("\n".join(spec.projects) + "\n")
        for marker, present in (("dev", spec.dev), ("offline", spec.offline)):
            path = root / marker
            if present:
                path.touch(exist_ok=True)
            else:
                path.unlink(missing_ok=True)
        image_marker = root / "image"
        if spec.image and spec.image != BASE_IMAGE:
            image_marker.write_text(spec.image + "\n")
        else:
            image_marker.unlink(missing_ok=True)
        port_marker = root / "port"
        if spec.port:
            port_marker.write_text(str(spec.port) + "\n")
        else:
            port_marker.unlink(missing_ok=True)
        (root / OVERRIDE_FILE).write_text(override_yaml(self.paths, spec))

    def destroy(self, instance: str) -> None:
        shutil.rmtree(self.root(instance), ignore_errors=True)
        shutil.rmtree(self.paths.logs / instance, ignore_errors=True)

    def _projects(self, instance: str) -> list[str]:
        meta = self.root(instance) / "projects"
        if not meta.exists():
            return []
        return [line for line in meta.read_text().splitlines() if line.strip()]

    def _marker(self, instance: str, name: str) -> bool:
        return (self.root(instance) / name).exists()

    def _image(self, instance: str) -> str | None:
        marker = self.root(instance) / "image"
        if not marker.exists():
            return None
        return marker.read_text().strip() or None

    def _port(self, instance: str) -> int | None:
        marker = self.root(instance) / "port"
        if not marker.exists():
            return None
        text = marker.read_text().strip()
        return int(text) if text.isdigit() else None
