from pathlib import PurePosixPath

import pytest
from helpers import FakeDocker

from agentbox.harness import opencode

# file beside the profile in the repo -> the fake docker attribute that
# stands in for its copy inside an image
IMAGE_COPIES = {
    "floor.json": "policy_content",
    "global.json": "global_content",
    "sibling.jsonc": "sibling_content",
    "AGENTS.md": "bootstrap_content",
}


def matching_image(tmp_path):
    """A repo and a fake docker whose image matches it on every baked config."""
    texts = {
        "floor.json": '{"policies": []}\n',
        "global.json": "{}\n",
        "sibling.jsonc": "{}\n",
        "AGENTS.md": "# kit\n",
    }
    harness = tmp_path / "repo" / "harness" / "opencode"
    harness.mkdir(parents=True)
    for name, text in texts.items():
        (harness / name).write_text(text)
    docker = FakeDocker()
    docker.existing_images.add("mybox")
    for name, attribute in IMAGE_COPIES.items():
        setattr(docker, attribute, texts[name])
    return harness.parents[1], docker


def test_no_warnings_when_image_matches_policy(tmp_path):
    repo, docker = matching_image(tmp_path)
    assert opencode.policy_warnings(docker, repo, "mybox") == []


@pytest.mark.parametrize(
    ("name", "path", "absent"),
    [
        ("floor.json", opencode.FLOOR_PATH, "the deny floor is absent"),
        ("global.json", opencode.GLOBAL_PATH, "global defaults are absent"),
        ("sibling.jsonc", opencode.SIBLING_PATH, "the agent can add a global config of its own beside it"),
        ("AGENTS.md", opencode.BOOTSTRAP_PATH, "the kit bootstrap is absent"),
    ],
)
def test_each_baked_config_is_reported_when_absent(tmp_path, name, path, absent):
    repo, docker = matching_image(tmp_path)
    setattr(docker, IMAGE_COPIES[name], None)
    assert opencode.policy_warnings(docker, repo, "mybox") == [f"image 'mybox' has no {path} — {absent}"]


@pytest.mark.parametrize(
    ("name", "differs"),
    [
        ("floor.json", "deny floor differs from the repo policy (permissions.yaml)"),
        ("global.json", "global config differs from the repo policy (permissions.yaml)"),
        ("sibling.jsonc", "sibling config is not the repo's empty placeholder (harness/opencode/sibling.jsonc)"),
        ("AGENTS.md", "kit bootstrap differs from the repo's (harness/opencode/AGENTS.md)"),
    ],
)
def test_each_baked_config_is_reported_when_drifted(tmp_path, name, differs):
    repo, docker = matching_image(tmp_path)
    setattr(docker, IMAGE_COPIES[name], "an older copy\n")
    assert opencode.policy_warnings(docker, repo, "mybox") == [f"image 'mybox' {differs}"]


def test_drift_is_not_reported_against_a_repo_without_the_file(tmp_path):
    repo, docker = matching_image(tmp_path)
    (repo / "harness" / "opencode" / "AGENTS.md").unlink()
    assert "kit bootstrap" not in " ".join(opencode.policy_warnings(docker, repo, "mybox"))


def test_agent_writable_defaults_reported(tmp_path):
    repo, docker = matching_image(tmp_path)
    docker.writable_paths.update(opencode.PROTECTED_PATHS)
    expected = f"image 'mybox' lets the agent rewrite its own defaults: {', '.join(opencode.PROTECTED_PATHS)}"
    assert opencode.policy_warnings(docker, repo, "mybox") == [expected]


def test_missing_image_returns_no_warnings(tmp_path):
    assert opencode.policy_warnings(FakeDocker(), tmp_path, "not-local") == []


def test_every_baked_config_under_home_is_a_protected_path():
    """What is compared is also what the agent must not be able to write."""
    under_home = [path for path, *_ in opencode.BAKED_CONFIGS if path != opencode.FLOOR_PATH]
    assert under_home == list(opencode.PROTECTED_PATHS[:3])


def test_every_directory_on_the_way_to_the_kit_is_sealed():
    """A parent the agent owns lets it move a protected entry aside, however well the entry is protected."""
    on_the_way = {str(PurePosixPath(path).parent) for path in opencode.PROTECTED_PATHS}
    assert on_the_way <= set(opencode.SEALED_DIRS)


def test_an_absent_baked_config_is_named_once(tmp_path):
    """The probe counts a missing path as one the agent may create; the content check already said it."""
    repo, docker = matching_image(tmp_path)
    docker.sibling_content = None
    docker.writable_paths.update((opencode.SIBLING_PATH, "/home/dev/.config/opencode/plugins"))
    expected = [
        f"image 'mybox' has no {opencode.SIBLING_PATH} — the agent can add a global config of its own beside it",
        "image 'mybox' lets the agent rewrite its own defaults: /home/dev/.config/opencode/plugins",
    ]
    assert opencode.policy_warnings(docker, repo, "mybox") == expected


def test_a_directory_handed_back_to_the_agent_is_reported(tmp_path):
    """Nothing inside the kit turns writable when only a parent is re-owned — the move is what gives it away."""
    repo, docker = matching_image(tmp_path)
    docker.writable_paths.add(opencode.SEALED_DIRS[1])
    expected = f"image 'mybox' lets the agent rewrite its own defaults: {opencode.SEALED_DIRS[1]}"
    assert opencode.policy_warnings(docker, repo, "mybox") == [expected]


def test_the_probe_is_asked_about_the_kit_and_the_way_to_it(tmp_path):
    repo, docker = matching_image(tmp_path)
    asked = {}

    def record(image, protected, parents):
        asked.update(protected=protected, parents=parents)
        return []

    docker.agent_writable = record
    opencode.policy_warnings(docker, repo, "mybox")
    assert asked == {"protected": list(opencode.PROTECTED_PATHS), "parents": list(opencode.SEALED_DIRS)}
