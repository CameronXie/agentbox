"""The projects.yaml file store: constrained 'name: /abs/path' lines, insertion
order preserved. Safety comes from validation.check_path at registration time,
never from parsing here.
"""

from pathlib import Path

from agentbox.errors import ProjectNotRegistered


class Registry:
    """Registered projects in insertion order, persisted to projects.yaml."""

    def __init__(self, path: Path):
        self.path = path

    def entries(self) -> dict[str, str]:
        """All registrations as {name: path}; unparseable lines are skipped."""
        entries: dict[str, str] = {}
        if self.path.exists():
            for line in self.path.read_text().splitlines():
                if not line.strip():
                    continue
                name, sep, target = line.partition(": ")
                if sep:
                    entries[name] = target
        return entries

    def get(self, name: str) -> str | None:
        return self.entries().get(name)

    def require(self, name: str) -> str:
        """Path or ProjectNotRegistered (callers turn it into the add hint)."""
        path = self.get(name)
        if path is None:
            raise ProjectNotRegistered(f"project '{name}' is not registered")
        return path

    def set(self, name: str, target: str) -> None:
        entries = self.entries()
        entries[name] = target
        self._write(entries)

    def delete(self, name: str) -> None:
        entries = self.entries()
        entries.pop(name, None)
        self._write(entries)

    def rename(self, old: str, new: str) -> None:
        entries = self.entries()
        if old not in entries:
            raise ProjectNotRegistered(f"project '{old}' is not registered")
        rewritten = {(new if key == old else key): value for key, value in entries.items()}
        self._write(rewritten)

    def _write(self, entries: dict[str, str]) -> None:
        self.path.write_text("".join(f"{name}: {target}\n" for name, target in entries.items()))
