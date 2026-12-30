"""The history guards, turned off and on again by tools/guards.py (AD-11)."""

from support.fakes import ATHLETE, Clock, FakeStore

from running.application.parameters import current_parameters, set_history_guards


def setting(store, clock) -> tuple[int, bool]:
    with store.transaction() as tx:
        _, p = current_parameters(tx, ATHLETE, clock.now())
        return tx.parameters_version(ATHLETE), p.history_guards


def test_the_history_guards_are_on_by_default_and_each_change_is_a_version() -> None:
    store, clock = FakeStore(), Clock()
    assert setting(store, clock) == (1, True)
    assert set_history_guards(store, clock, ATHLETE, on=False) == 2
    assert setting(store, clock) == (2, False)
    assert set_history_guards(store, clock, ATHLETE, on=False) == 2  # unchanged
    assert set_history_guards(store, clock, ATHLETE, on=True) == 3
    assert setting(store, clock) == (3, True)
