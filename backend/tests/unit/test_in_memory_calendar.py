import pytest
from support.calendar_contract import CalendarContract
from support.fake_calendar import InMemoryCalendar


class TestInMemoryCalendar(CalendarContract):
    @pytest.fixture
    def calendar(self) -> InMemoryCalendar:
        return InMemoryCalendar()
