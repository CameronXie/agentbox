"""Host paths and the flat config.yaml store — the only layer that knows where
state lives. Precedence everywhere: defaults < config.yaml < AGENTBOX_* env.
"""

import os
import shutil
import stat
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from agentbox.errors import AgentBoxError

CONFIG_KEYS = ("repo", "data_home", "state_home", "cache_home")


@dataclass(frozen=True)
class Paths:
    """Every host location the tool touches, resolved once at startup."""

    repo: Path
    config_home: Path
    data_home: Path
    state_home: Path
    cache_home: Path

    @classmethod
    def from_env(cls, env: Mapping[str, str] | None = None) -> "Paths":
        """Resolve precedence: AGENTBOX_* env vars beat config.yaml beats defaults."""
        if env is None:
            env = os.environ
        home = Path.home()
        config_home = Path(env.get("AGENTBOX_CONFIG_HOME") or home / ".config" / "agentbox")
        settings = load_config_file(config_home)
        default_repo = Path(__file__).resolve().parent.parent
        return cls(
            repo=Path(env.get("AGENTBOX_REPO") or settings.get("repo") or default_repo),
            config_home=config_home,
            data_home=Path(
                env.get("AGENTBOX_DATA_HOME") or settings.get("data_home") or home / ".local" / "share" / "agentbox"
            ),
            state_home=Path(
                env.get("AGENTBOX_STATE_HOME") or settings.get("state_home") or home / ".local" / "state" / "agentbox"
            ),
            cache_home=Path(
                env.get("AGENTBOX_CACHE_HOME") or settings.get("cache_home") or home / ".cache" / "agentbox"
            ),
        )

    @property
    def registry(self) -> Path:
        return self.config_home / "projects.yaml"

    @property
    def global_env(self) -> Path:
        return self.config_home / "env"

    @property
    def artifacts(self) -> Path:
        return self.data_home / "artifacts"

    @property
    def instances(self) -> Path:
        return self.data_home / "instances"

    @property
    def logs(self) -> Path:
        return self.state_home / "logs"

    @property
    def compose_base(self) -> Path:
        return self.repo / "compose.yaml"

    def ensure(self) -> None:
        """Create the state skeleton; seed env from the repo template (0600).

        artifacts/ is world-writable: skills inside a box write ADRs and
        plans there as the box's dev user, whose uid never matches the
        host user that created the directory.
        """
        for directory in (self.config_home, self.data_home, self.artifacts, self.instances, self.logs):
            directory.mkdir(parents=True, exist_ok=True)
        self.artifacts.chmod(0o777)
        self._ensure_file(self.registry)
        self._ensure_file(self.global_env, template=self.repo / "env.example", private=True)

    def _ensure_file(self, path: Path, template: Path | None = None, private: bool = False) -> None:
        """Create path if missing; existing files are never touched or overwritten."""
        if path.exists():
            return
        if template is not None and template.is_file():
            shutil.copyfile(template, path)
        else:
            path.touch()
        if private:
            os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def read_text(path: Path) -> str:
    """A state file's text; one that is not UTF-8 fails naming the file, not the codec."""
    try:
        return path.read_text()
    except UnicodeDecodeError as error:
        raise AgentBoxError(f"{path} is not UTF-8 text — fix or remove the file") from error


def load_config_file(config_home: Path) -> dict[str, str]:
    """Parse flat 'key: value' lines (comments/blank lines skipped); missing file → {}."""
    settings: dict[str, str] = {}
    path = config_home / "config.yaml"
    if not path.exists():
        return settings
    for line in read_text(path).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, sep, value = stripped.partition(": ")
        if sep and key.strip():
            settings[key.strip()] = value.strip()
    return settings


def write_text_atomic(path: Path, content: str) -> None:
    """Replace path's content in one step: a crash mid-write leaves the old file."""
    temp = path.with_name(f".{path.name}.tmp")
    temp.write_text(content)
    os.replace(temp, path)


def write_config_file(config_home: Path, settings: dict[str, str]) -> None:
    content = "".join(f"{key}: {value}\n" for key, value in settings.items())
    write_text_atomic(config_home / "config.yaml", content)
