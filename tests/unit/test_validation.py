import pytest

from agentbox.errors import AgentBoxError
from agentbox.validation import check_name, check_path, valid_name


@pytest.mark.parametrize("name", ["a", "ab", "a-b", "a1", "a-1-b", "0", "x" * 63])
def test_valid_names(name):
    assert valid_name(name)


@pytest.mark.parametrize("name", ["A", "-x", "a-", "a_b", "a b", "a--", "", "aB", "x" * 64, "a.b"])
def test_invalid_names(name):
    assert not valid_name(name)


def test_check_name_rejects_invalid():
    with pytest.raises(AgentBoxError, match="invalid project name"):
        check_name("A", "project")


@pytest.mark.parametrize(
    ("path", "label"),
    [("a:b", "colon"), ('a"b', "double quote"), ("a\nb", "newline"), ("a\rb", "carriage return")],
)
def test_path_rejects_bad_chars(path, label):
    with pytest.raises(AgentBoxError, match=label):
        check_path(path)


@pytest.mark.parametrize(
    ("path", "expected"),
    [("/tmp/some dir", True), ("/tmp/plain", False), ("/tmp/plain/sub dir/x", True)],
)
def test_path_spaces_reported_not_rejected(path, expected):
    assert check_path(path) is expected
