"""The athletes of the app database (AD-16)."""

import uuid
from datetime import datetime
from uuid import UUID

from sqlalchemy import Engine, func, insert, select, text, update

from running.adapters.persistence.tables import athlete
from running.domain.athlete import Athlete


class UnknownAthlete(LookupError):
    pass


class SeveralAthletes(RuntimeError):
    pass


class SqlAthletes:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    def get(self, athlete_id: UUID) -> Athlete:
        with self._engine.connect() as connection:
            row = connection.execute(
                select(athlete.c.id, athlete.c.first_name).where(
                    athlete.c.id == athlete_id
                )
            ).one_or_none()
        if row is None:
            raise UnknownAthlete(str(athlete_id))
        return Athlete(id=row.id, first_name=row.first_name)

    def set_first_name(self, athlete_id: UUID, first_name: str, at: datetime) -> None:
        with self._engine.begin() as connection:
            changed = connection.execute(
                update(athlete)
                .where(athlete.c.id == athlete_id)
                .values(first_name=first_name, updated_at=at)
            ).rowcount
        if changed != 1:
            raise UnknownAthlete(str(athlete_id))

    def the_only_one(self, at: datetime) -> UUID:
        """The single athlete of v1, created on the first start (no id in the code).

        A transaction-level advisory lock keeps two starting processes from creating
        two athletes.
        """
        with self._engine.begin() as connection:
            connection.execute(
                text("select pg_advisory_xact_lock(hashtext('athlete'))")
            )
            count = connection.execute(select(func.count()).select_from(athlete))
            if count.scalar_one() > 1:
                raise SeveralAthletes("v1 serves a single athlete")
            found = connection.execute(select(athlete.c.id)).scalar_one_or_none()
            if found is not None:
                return found
            new_id = uuid.uuid7()
            connection.execute(
                insert(athlete).values(id=new_id, created_at=at, updated_at=at)
            )
            return new_id
