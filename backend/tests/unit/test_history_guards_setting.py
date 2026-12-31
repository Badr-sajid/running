"""The history guards, turned off and on again by tools/guards.py (AD-11)."""

import pytest
from support.fakes import ATHLETE, Clock, FakeStore

from running.application.parameters import (
    current_parameters,
    set_history_guards,
    set_run_cap,
)


def setting(store, clock) -> tuple[int, bool]:
    with store.transaction() as tx:
        _, p = current_parameters(tx, ATHLETE, clock.now())
        assert p.comeback_rules == p.history_guards  # turned off and on together
        return tx.parameters_version(ATHLETE), p.history_guards


def test_the_history_guards_are_on_by_default_and_each_change_is_a_version() -> None:
    store, clock = FakeStore(), Clock()
    assert setting(store, clock) == (1, True)
    assert set_history_guards(store, clock, ATHLETE, on=False) == 2
    assert setting(store, clock) == (2, False)
    assert set_history_guards(store, clock, ATHLETE, on=False) == 2  # unchanged
    assert set_history_guards(store, clock, ATHLETE, on=True) == 3
    assert setting(store, clock) == (3, True)


def test_the_run_cap_is_a_new_version_within_its_range() -> None:
    store, clock = FakeStore(), Clock()
    assert set_run_cap(store, clock, ATHLETE, 110) == 2
    with store.transaction() as tx:
        _, p = current_parameters(tx, ATHLETE, clock.now())
    assert p.run_cap_pct == 110
    assert set_run_cap(store, clock, ATHLETE, 110) == 2  # unchanged
    for wrong in (99, 131):
        with pytest.raises(ValueError):
            set_run_cap(store, clock, ATHLETE, wrong)
