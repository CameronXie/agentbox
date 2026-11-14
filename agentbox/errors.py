"""Error types. Logic raises these; only main() prints and exits."""


class AgentBoxError(Exception):
    """Any user-facing failure; main() renders it as 'agentbox: <message>'."""

    def __init__(self, message: str) -> None:
        super().__init__(message)


class ProjectNotRegistered(AgentBoxError):
    """Name is absent from the registry — callers append the 'agentbox add' hint."""


class ProjectPathMissing(AgentBoxError):
    """Registered path no longer exists on disk — callers append the re-add hint."""
