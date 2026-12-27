import pytest

from running.domain.athlete import InvalidFirstName, clean_first_name


def test_first_name_is_trimmed_and_inner_spaces_made_single() -> None:
    assert clean_first_name("  Jean   Pierre \n") == "Jean Pierre"


@pytest.mark.parametrize(
    ("raw", "code"),
    [
        ("", "FIRST_NAME_EMPTY"),
        ("   ", "FIRST_NAME_EMPTY"),
        ("x" * 41, "FIRST_NAME_TOO_LONG"),
    ],
)
def test_first_name_refused(raw: str, code: str) -> None:
    with pytest.raises(InvalidFirstName) as refused:
        clean_first_name(raw)

    assert refused.value.code == code
