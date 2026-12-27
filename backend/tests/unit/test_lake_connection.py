import pytest

from running.adapters.lake.connection import (
    LakeSettings,
    _conninfo,
    _literal,
    open_lake,
)


def test_conninfo_quotes_every_password_character() -> None:
    quoted = _conninfo(user="u", password="a b'c\\d")

    assert quoted == "user='u' password='a b\\'c\\\\d'"


def test_sql_literal_doubles_single_quotes() -> None:
    assert _literal("it's") == "'it''s'"


def test_reader_cannot_choose_the_data_path() -> None:
    settings = LakeSettings(host="h", user="u", password="p")

    with pytest.raises(ValueError):
        open_lake(settings, data_path="/data/lake/", read_only=True)
