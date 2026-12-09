"""The shipped kit is checked like code: every skill follows the Agent
Skills spec and the same section skeleton, and what one skill expects to
find in another's artifact (a kind, a status, a heading) is really there.
OpenCode validates none of this, so this file is the only guard.
"""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SKILLS = ROOT / "skills"
BOOTSTRAP = ROOT / "harness" / "opencode" / "AGENTS.md"

STAGES = ("onboard", "design", "plan", "implement", "debug", "verify", "review", "adr", "handoff")
# the reading order is part of the contract
SECTIONS = ("Purpose", "When", "Rule", "Method", "Writes", "Format", "Example", "Red flags", "Rules")
# skill -> the artifact kind its Writes section names; a skill missing
# here writes nothing
ARTIFACT_KINDS = {
    "onboard": "briefs",
    "design": "designs",
    "plan": "plans",
    "debug": "postmortems",
    "review": "reviews",
    "adr": "adrs",
    "handoff": "handoffs",
}
# artifact template -> the line a person fills in to accept the work
SIGN_OFFS = {
    "design": "Approved by:",
    "plan": "Approved by:",
    "review": "Reviewed by:",
    "handoff": "Reviewed by:",
}


def skill_paths():
    return sorted(path for path in SKILLS.iterdir() if path.is_dir())


def text(name):
    return (SKILLS / name / "SKILL.md").read_text()


def frontmatter(name):
    """Single-line frontmatter fields as {key: value}."""
    block = text(name).split("---", 2)[1]
    return dict(line.split(": ", 1) for line in block.strip().splitlines() if ": " in line)


def section(name, title):
    """The text of one `## title` section, up to the next `## ` heading."""
    match = re.search(rf"^## {re.escape(title)}\n(.*?)(?=^## |\Z)", text(name), re.MULTILINE | re.DOTALL)
    assert match, f"'{name}' has no '{title}' section"
    return match.group(1)


def headings(name):
    return re.findall(r"^## (.+)$", text(name), re.MULTILINE)


def test_kit_is_exactly_one_skill_per_stage():
    assert [path.name for path in skill_paths()] == sorted(STAGES)


@pytest.mark.parametrize("skill", STAGES)
def test_skill_follows_the_agent_skills_spec(skill):
    meta = frontmatter(skill)
    assert meta["name"] == skill, "the directory name is the skill ID"
    assert re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", meta["name"]) and len(meta["name"]) <= 64
    assert meta["description"].startswith("Use "), "a description says when to use the skill"
    assert 0 < len(meta["description"]) <= 1024
    assert len(meta["compatibility"]) <= 500
    assert len(text(skill).splitlines()) <= 500, "progressive disclosure: the body stays small"


@pytest.mark.parametrize("skill", STAGES)
def test_skill_has_the_kit_skeleton(skill):
    """The required sections, in order; a skill may add its own beside them."""
    assert [heading for heading in headings(skill) if heading in SECTIONS] == list(SECTIONS)


@pytest.mark.parametrize("skill", STAGES)
def test_description_is_a_trigger_not_a_workflow_summary(skill):
    """An agent that reads a workflow summary follows it instead of the skill."""
    assert len(frontmatter(skill)["description"].split()) <= 30


@pytest.mark.parametrize("skill", sorted(ARTIFACT_KINDS))
def test_writes_names_the_artifact_kind(skill):
    writes = section(skill, "Writes")
    assert f"/{ARTIFACT_KINDS[skill]}/" in writes
    assert "${AGENTBOX_ARTIFACTS:-/agentbox/artifacts}/" in writes, "the artifacts root stays addressable from anywhere"


@pytest.mark.parametrize("skill", ("implement", "verify"))
def test_skills_that_write_nothing_say_so(skill):
    assert "Nothing" in section(skill, "Writes")


def test_bootstrap_routes_every_stage_and_nothing_else():
    routed = re.findall(r"^\|.*`([a-z-]+)`\s*\|\s*$", BOOTSTRAP.read_text(), re.MULTILINE)
    assert sorted(routed) == sorted(STAGES)


@pytest.mark.parametrize(("skill", "line"), sorted(SIGN_OFFS.items()))
def test_sign_off_lines_exist_and_are_left_for_a_person(skill, line):
    template = section(skill, "Format")
    assert line in template
    assert "left empty until a person fills it in" in template


def test_cross_skill_references_resolve():
    """What one skill expects to find in another's artifact is there."""
    assert "## Next steps" in section("handoff", "Format")
    assert "Next steps" in section("onboard", "Method")
    assert "Status: <draft | active | done | abandoned>" in section("plan", "Format")
    assert "`active`" in section("onboard", "Method")
    assert "`done`" in section("handoff", "Method") and "`abandoned`" in section("handoff", "Method")
    assert "Status: <draft | approved | superseded by <file>>" in section("design", "Format")
    assert "approved design" in section("plan", "Method")
    assert "## Acceptance criteria" in section("design", "Format")
    assert "acceptance criterion" in section("verify", "Method")
    assert "## Risk" in section("design", "Format")
    assert "Rollback:" in section("plan", "Format")
    assert "## Walkthrough" in section("handoff", "Format")
    assert "walkthrough" in section("implement", "Rules")


def test_risk_tiers_mean_the_same_thing_wherever_they_appear():
    tiers = re.findall(r"^\| `([a-z]+)`", section("review", "Method"), re.MULTILINE)
    assert sorted(tiers) == ["docs", "logic", "sensitive"]
    for skill in ("plan", "review"):
        assert "<docs | logic | sensitive>" in section(skill, "Format")


def test_sensitive_covers_the_same_things_in_plan_and_review():
    """A plan over agent config must get the second read the review tier promises."""
    review_row = next(line for line in section("review", "Method").splitlines() if line.startswith("| `sensitive`"))
    covers_review = review_row.split("|")[2].strip()
    listed = re.search(r"— (.+?) — asks for a second reviewer", section("plan", "Rules"), re.DOTALL)
    assert listed, "plan names what `sensitive` covers"
    assert " ".join(listed.group(1).split()) == covers_review


def test_review_severities_agree_between_template_and_list():
    """The four Format bullets are the four the verdict rule defines, each with a real verdict."""
    template = section("review", "Format")
    bullets = set(re.findall(r"^    - \*\*(\w+)\*\*: < ID", template, re.MULTILINE))
    verdicts = dict(re.findall(r"^- \*\*(\w+)\*\*: (approve-with-changes|approve|reject) —", template, re.MULTILINE))
    assert bullets == set(verdicts) == {"blocker", "major", "minor", "nit"}
    assert "< approve | approve-with-changes | reject" in template


def test_review_example_carries_what_the_format_always_asks_for():
    example = section("review", "Example")
    for line in ("Date:", "Scope:", "Risk tier:", "Second reviewer:", "## Findings", "## Verdict"):
        assert line in example, line
    findings = re.findall(r"^    - \*\*(\w+)\*\*: (\S+) —", example, re.MULTILINE)
    assert findings and all(re.fullmatch(r"F\d+", finding_id) for _, finding_id in findings)


def test_reviewer_subagent_is_told_not_to_write_through_git():
    """Its shell rules allow `git diff *`, which admits `--output=<file>`; only its instructions stand against it."""
    agent = (ROOT / "agents" / "reviewer.md").read_text()
    assert "never pass `--output` to git" in agent
