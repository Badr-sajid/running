"""SqlAthletes against a real Postgres (see conftest.py)."""

from uuid import UUID

import pytest
from sqlalchemy import insert
from support.fake_athletes import NOW

from running.adapters.persistence.athletes import (
    SeveralAthletes,
    SqlAthletes,
    UnknownAthlete,
)
from running.adapters.persistence.tables import athlete

pytestmark = pytest.mark.integration


@pytest.fixture
def athletes(empty_app):
    return SqlAthletes(empty_app), empty_app


def test_the_only_athlete_is_created_once_then_found_again(athletes) -> None:
    repository, _ = athletes

    first = repository.the_only_one(NOW)

    assert repository.the_only_one(NOW) == first
    assert first.version == 7
    assert repository.get(first).first_name is None


def test_the_first_name_survives_a_new_repository(athletes) -> None:
    repository, engine = athletes
    athlete_id = repository.the_only_one(NOW)

    repository.set_first_name(athlete_id, "Badr", NOW)

    assert SqlAthletes(engine).get(athlete_id).first_name == "Badr"


def test_two_athletes_are_refused_in_v1(athletes) -> None:
    repository, engine = athletes
    repository.the_only_one(NOW)
    with engine.begin() as connection:
        connection.execute(
            insert(athlete).values(
                id="01940000-0000-7000-8000-0000000000ff",
                created_at=NOW,
                updated_at=NOW,
            )
        )

    with pytest.raises(SeveralAthletes):
        repository.the_only_one(NOW)


def test_an_unknown_athlete_is_an_error(athletes) -> None:
    repository, _ = athletes

    with pytest.raises(UnknownAthlete):
        repository.get(UUID(int=1))
