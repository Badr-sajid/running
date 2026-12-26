import pytest
from calendar_contract import CalendarContract
from fake_calendar import InMemoryCalendar


class TestInMemoryCalendar(CalendarContract):
    @pytest.fixture
    def calendar(self) -> InMemoryCalendar:
        return InMemoryCalendar()
