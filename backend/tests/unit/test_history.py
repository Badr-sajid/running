from datetime import date

from running.domain.history import (
    Batch,
    BatchStatus,
    first_unfinished,
    history_ready,
    months_back,
    plan_batches,
)


def test_batches_go_from_today_back_to_the_first_activity() -> None:
    batches = plan_batches(date(2026, 10, 1), date(2026, 12, 27), 30)

    assert [(b.oldest, b.newest) for b in batches] == [
        (date(2026, 11, 28), date(2026, 12, 27)),
        (date(2026, 10, 29), date(2026, 11, 27)),
        (date(2026, 10, 1), date(2026, 10, 28)),
    ]
    assert [b.seq for b in batches] == [0, 1, 2]


def test_ready_once_the_last_twelve_months_are_done() -> None:
    today = date(2026, 12, 27)
    batches = plan_batches(date(2024, 1, 1), today, 30)
    recent = [b.seq for b in batches if b.newest >= months_back(today, 12)]
    done = [
        Batch(
            b.seq, b.oldest, b.newest, BatchStatus.DONE if b.seq in recent else b.status
        )
        for b in batches
    ]

    assert not history_ready(batches, today, 12)
    assert history_ready(done, today, 12)
    assert first_unfinished(done).seq == max(recent) + 1


def test_a_shorter_history_is_ready_when_all_of_it_is_done() -> None:
    today = date(2026, 12, 27)
    batches = [
        Batch(b.seq, b.oldest, b.newest, BatchStatus.DONE)
        for b in plan_batches(date(2026, 11, 1), today, 30)
    ]

    assert history_ready(batches, today, 12)
    assert first_unfinished(batches) is None


def test_months_back_keeps_the_end_of_a_short_month() -> None:
    assert months_back(date(2026, 3, 31), 1) == date(2026, 2, 28)
    assert months_back(date(2026, 1, 15), 12) == date(2025, 1, 15)
