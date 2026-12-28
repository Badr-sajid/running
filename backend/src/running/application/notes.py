"""« Mes notes » (FR14, story 4.19): a personal note carried by the run.

Never in a prompt (AD-7), never in a log (AR32): only the run screen reads it."""

from uuid import UUID

from running.application.ports.clock import Clock
from running.application.ports.store import Store

MAX_NOTE_LENGTH = 2000


class NoteError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def read_note(store: Store, athlete_id: UUID, icu_activity_id: str) -> str:
    with store.transaction() as tx:
        _require_run(tx, athlete_id, icu_activity_id)
        return tx.note(athlete_id, icu_activity_id) or ""


def save_note(
    store: Store, clock: Clock, athlete_id: UUID, icu_activity_id: str, text: str
) -> str:
    kept = text.strip()
    if len(kept) > MAX_NOTE_LENGTH:
        raise NoteError("NOTE_TOO_LONG", f"{MAX_NOTE_LENGTH} caractères au plus.")
    with store.transaction() as tx:
        _require_run(tx, athlete_id, icu_activity_id)
        tx.save_note(athlete_id, icu_activity_id, kept, clock.now())
    return kept


def _require_run(tx, athlete_id: UUID, icu_activity_id: str) -> None:
    if not any(
        a.icu_activity_id == icu_activity_id for a in tx.attachments(athlete_id)
    ):
        raise NoteError("RUN_NOT_FOUND", "Course introuvable.")
