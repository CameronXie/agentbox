import json
from pathlib import Path

from helpers import FakeDocker

from agentbox.harness import opencode

ROOT = Path(__file__).resolve().parents[2]


def make_repo(tmp_path, floor_patterns=("sudo *",), global_text=None):
    """Minimal repo with generated harness configs for comparison."""
    repo = tmp_path / "repo"
    harness = repo / "harness" / "opencode"
    harness.mkdir(parents=True)
    bash = dict.fromkeys(floor_patterns, "deny")
    floor = {"$schema": "https://opencode.ai/config.json", "permission": {"bash": bash}}
    (harness / "floor.json").write_text(json.dumps(floor, indent=2) + "\n")
    (harness / "global.json").write_text(global_text or "{}\n")
    return repo


def fake_docker(floor_text=None, global_text=None):
    docker = FakeDocker()
    docker.existing_images.add("mybox")
    docker.policy_content = floor_text
    docker.global_content = global_text
    return docker


def test_no_warnings_when_image_matches_policy(tmp_path):
    repo = make_repo(tmp_path, floor_patterns=("sudo *", "rm -rf *"))
    expected = (repo / "harness/opencode/floor.json").read_text()
    docker = fake_docker(floor_text=expected, global_text="{}\n")
    assert opencode.policy_warnings(docker, repo, "mybox") == []


def test_floor_absent_reported(tmp_path):
    repo = make_repo(tmp_path)
    warnings = opencode.policy_warnings(fake_docker(floor_text=None), repo, "mybox")
    assert any("deny floor is absent" in w for w in warnings)


def test_global_absent_reported(tmp_path):
    repo = make_repo(tmp_path)
    docker = fake_docker(floor_text=(repo / "harness/opencode/floor.json").read_text(), global_text=None)
    warnings = opencode.policy_warnings(docker, repo, "mybox")
    assert any("global defaults are absent" in w for w in warnings)


def test_floor_drift_reported(tmp_path):
    repo = make_repo(tmp_path, floor_patterns=("sudo *",))
    docker = fake_docker(floor_text='{"permission": {"bash": {}}}\n')
    warnings = opencode.policy_warnings(docker, repo, "mybox")
    assert any("deny floor differs from the repo policy" in w for w in warnings)


def test_global_drift_reported(tmp_path):
    repo = make_repo(tmp_path)
    docker = fake_docker(floor_text=(repo / "harness/opencode/floor.json").read_text(), global_text='{"x": 1}\n')
    warnings = opencode.policy_warnings(docker, repo, "mybox")
    assert any("global config differs from the repo policy" in w for w in warnings)


def test_missing_image_returns_no_warnings(tmp_path):
    assert opencode.policy_warnings(FakeDocker(), tmp_path, "not-local") == []
