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


def set_history_guards(store: Store, clock: Clock, athlete_id: UUID, on: bool) -> int:
    """Turn the two history guards on or off: a new parameter_set version, kept like
    any other (AD-11); the same setting again changes nothing."""
    with store.transaction() as tx:
        _, parameters = current_parameters(tx, athlete_id, clock.now())
        if parameters.history_guards == on:
            return tx.parameters_version(athlete_id)
        version = tx.parameters_version(athlete_id) + 1
        tx.add_parameters(
            athlete_id, version, replace(parameters, history_guards=on), clock.now()
        )
    return version
