"""Erasing the trial state (AR73, precise AR51 and AR60), before story 4.2 ships.

Without it, every run done since the trial validation of the Profil would ask
for a Ressenti. Story 4.16 reuses it."""

from uuid import UUID

from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts
from running.application.ports.store import Store
from running.application.threshold import bootstrap_threshold


class TrialResetRefused(Exception):
    """Publication is on: the calendar of intervals.icu holds real Séances."""

    code = "PUBLICATION_ENABLED"


def reset_trial_state(
    store: Store,
    facts: DecisionFacts,
    clock: Clock,
    athlete_id: UUID,
    publication_enabled: bool,
) -> None:
    if publication_enabled:
        raise TrialResetRefused("publication activée : effacement refusé")
    with store.transaction() as tx:
        tx.erase_trial_state(athlete_id)
    # A new estimate from the history kept, offered again at the next validation.
    bootstrap_threshold(store, facts, clock, athlete_id)
