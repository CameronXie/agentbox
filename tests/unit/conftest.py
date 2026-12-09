import subprocess

import pytest
from helpers import FakeDocker

from agentbox.app import build_app
from agentbox.config import Paths


@pytest.fixture(autouse=True)
def no_real_docker(monkeypatch):
    """Unit tests never reach a docker daemon. A test that gets past its
    FakeDocker and calls the real client fails here, on every machine —
    instead of passing or failing by whether a box happens to be running."""
    real_run = subprocess.run

    def guarded(args, *more, **kwargs):
        if args and str(args[0]).endswith("docker"):
            raise AssertionError("unit test reached the real docker client — inject FakeDocker (tests/unit/helpers.py)")
        return real_run(args, *more, **kwargs)

    monkeypatch.setattr(subprocess, "run", guarded)


@pytest.fixture
def app(tmp_path):
    # agentbox-* names mirror the real dedicated roots — purge refuses to
    # delete state living in directories that are not agentbox-dedicated
    paths = Paths(
        repo=tmp_path / "repo",
        config_home=tmp_path / "agentbox-config",
        data_home=tmp_path / "agentbox-data",
        state_home=tmp_path / "agentbox-state",
        cache_home=tmp_path / "agentbox-cache",
    )
    paths.ensure()
    return build_app(paths=paths, docker=FakeDocker())
