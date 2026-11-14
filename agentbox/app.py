"""Composition root: one App per process, stores built from Paths.

Env vars are read exactly once, here — nothing below a handler ever touches
os.environ (handlers receive App; AGENTBOX_IMAGE arrives as a field).
"""

import os
from dataclasses import dataclass

from agentbox.config import Paths
from agentbox.docker import Docker
from agentbox.instances import InstanceStore
from agentbox.registry import Registry


@dataclass
class App:
    """The service bundle every command handler operates on."""

    paths: Paths
    registry: Registry
    docker: Docker
    instances: InstanceStore
    image_env: str | None = None


def build_app(paths: Paths | None = None, docker: Docker | None = None) -> App:
    """Wire the stores; Paths.from_env is the fallback, docker is injectable."""
    paths = paths or Paths.from_env()
    return App(
        paths=paths,
        registry=Registry(paths.registry),
        docker=docker or Docker(),
        instances=InstanceStore(paths),
        image_env=os.environ.get("AGENTBOX_IMAGE") or None,
    )
