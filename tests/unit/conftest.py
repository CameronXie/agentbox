import pytest
from helpers import FakeDocker

from agentbox.app import build_app
from agentbox.config import Paths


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
