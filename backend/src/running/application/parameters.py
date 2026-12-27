from datetime import datetime
from uuid import UUID

from running.application.ports.store import Tx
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
