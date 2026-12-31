from dataclasses import replace
from datetime import datetime
from uuid import UUID

from running.application.ports.clock import Clock
from running.application.ports.store import Store, Tx
from running.domain.parameters import Parameters


def current_parameters(
    tx: Tx, athlete_id: UUID, at: datetime
) -> tuple[UUID, Parameters]:
    """The current parameter_set, or version 1 from the code defaults (AD-11)."""
    found = tx.current_parameters(athlete_id)
    if found is not None:
        return found
    parameters = Parameters()
    return tx.add_parameters(athlete_id, 1, parameters, at), parameters


RUN_CAP_RANGE = (100, 130)  # beyond, the per-run cap no longer protects


def _change(store: Store, clock: Clock, athlete_id: UUID, **changes: object) -> int:
    """A new parameter_set version, kept like any other (AD-11); the same values
    again change nothing."""
    with store.transaction() as tx:
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        changed = replace(parameters, **changes)  # type: ignore[arg-type]
        if changed == parameters:
            return tx.parameters_version(athlete_id)
        version = tx.parameters_version(athlete_id) + 1
        tx.add_parameters(athlete_id, version, changed, clock.now())
    return version


def set_history_guards(store: Store, clock: Clock, athlete_id: UUID, on: bool) -> int:
    """Turn the protections that read the history on or off together: the two
    history guards, Mode Reprise and the stop refusal (Badr, 2026-12-31)."""
    return _change(store, clock, athlete_id, history_guards=on, comeback_rules=on)


def set_run_cap(store: Store, clock: Clock, athlete_id: UUID, pct: int) -> int:
    """The per-run cap, in % of the longest run of the window (story 3.3, AR11)."""
    low, high = RUN_CAP_RANGE
    if not low <= pct <= high:
        raise ValueError(f"plafond de sortie entre {low} et {high} %, pas {pct} %")
    return _change(store, clock, athlete_id, run_cap_pct=pct)
