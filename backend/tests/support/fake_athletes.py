from datetime import UTC, datetime
from uuid import UUID

from support.fakes import FakeFacts, FakeJobs, FakeSource, FakeStore

from running.api.app import Services
from running.domain.athlete import Athlete

ATHLETE_ID = UUID("01940000-0000-7000-8000-000000000001")
NOW = datetime(2026, 12, 27, 18, 0, tzinfo=UTC)


class FakeAthletes:
    def __init__(self) -> None:
        self.rows: dict[UUID, Athlete] = {ATHLETE_ID: Athlete(ATHLETE_ID, None)}
        self.updated_at: datetime | None = None

    def get(self, athlete_id: UUID) -> Athlete:
        return self.rows[athlete_id]

    def set_first_name(self, athlete_id: UUID, first_name: str, at: datetime) -> None:
        self.rows[athlete_id] = Athlete(athlete_id, first_name)
        self.updated_at = at


class FixedClock:
    def now(self) -> datetime:
        return NOW


def fake_services(
    athletes: FakeAthletes | None = None,
    *,
    store: FakeStore | None = None,
    jobs: FakeJobs | None = None,
    source: FakeSource | None = None,
    facts: FakeFacts | None = None,
) -> Services:
    jobs, source, facts = (
        jobs or FakeJobs(),
        source or FakeSource(),
        facts or FakeFacts(),
    )
    return Services(
        athletes=athletes or FakeAthletes(),
        clock=FixedClock(),
        current_athlete=lambda: ATHLETE_ID,
        store=store or FakeStore(),
        jobs=lambda: jobs,
        source=lambda: source,
        decision_facts=facts,
        descriptive_facts=facts,
    )
