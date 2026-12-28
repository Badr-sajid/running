"""AR74: the synthetic history has no 14-day stop; ids are stable between runs."""

import sys
from datetime import date
from pathlib import Path

from running.domain.parameters import Parameters
from running.domain.stop import check_stop

sys.path.insert(0, str(Path(__file__).parents[2] / "tools"))
from load_synthetic_history import PREFIX, activities  # noqa: E402


def test_dated_from_today_without_a_stop_and_with_stable_ids() -> None:
    today = date(2026, 12, 28)
    runs = activities(today)
    days = [date.fromisoformat(r["start_date_local"][:10]) for r in runs]
    assert max(days) < today and (today - max(days)).days <= 3
    assert check_stop(days, today, Parameters()).allowed
    assert all(r["id"].startswith(PREFIX) for r in runs)
    assert len({r["id"] for r in runs}) == len(runs)
    assert [r["id"] for r in activities(today)] == [r["id"] for r in runs]
