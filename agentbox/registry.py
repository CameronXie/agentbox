"""The projects.yaml file store: constrained 'name: /abs/path' lines, insertion
order preserved. Safety comes from validation.check_path at registration time,
never from parsing here.
"""

from pathlib import Path

from agentbox.config import read_text, write_text_atomic
from agentbox.errors import ProjectNotRegistered


class Registry:
    """Registered projects in insertion order, persisted to projects.yaml."""

    def __init__(self, path: Path):
        self.path = path

    def entries(self) -> dict[str, str]:
        """All registrations as {name: path}; unparseable lines are skipped."""
        entries: dict[str, str] = {}
        if self.path.exists():
            for line in read_text(self.path).splitlines():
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
        """Rewrite the file in one step: entries go out in registry order at
        the position of the first entry line, so a rename keeps its place;
        every line that is not an entry (comment, blank, malformed) is kept
        verbatim rather than silently dropped.
        """
        old = self.entries()
        lines: list[str] = []
        emitted = False
        for line in self._text().splitlines():
            name, sep, _ = line.partition(": ")
            if sep and name in old:
                if not emitted:
                    lines.extend(f"{key}: {target}\n" for key, target in entries.items())
                    emitted = True
            else:
                lines.append(line + "\n")
        if not emitted:
            lines.extend(f"{key}: {target}\n" for key, target in entries.items())
        write_text_atomic(self.path, "".join(lines))

    def _text(self) -> str:
        return read_text(self.path) if self.path.exists() else ""
