"""A proposal (AD-4): an intention in references, confirmed, refused or put off.

A deterministic proposal is recomputed on the current state at confirmation, never
replayed: the front sends the digest of the effect it showed, and a different
effect applies nothing. One function computes the effect and its digest, for the
display as for the confirmation.
"""

import hashlib
import json
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID


class ProposalKind(StrEnum):
    DISRUPTION = "disruption"  # Imprévu: « Dernière minute », « Malade »
    CAP_BREACH = "cap_breach"  # plafond dépassé (story 6.6)
    OVERLOAD = "overload"  # surmenage (epic 8)
    AI_EDIT = "ai_edit"  # « Demander un changement à l'IA » (story 6.7)
    PACE_THRESHOLD = "pace_threshold"
    PLAN_REVISION = "plan_revision"


class ProposalStatus(StrEnum):
    OPEN = "open"
    CONFIRMED = "confirmed"
    REFUSED = "refused"
    EXPIRED = "expired"
    REPLACED = "replaced"  # a newer one of the same kind
    OBSOLETE = "obsolete"  # its Plan stopped or ended


# The order of the sheets (AD-18): one at a time, the first one first.
PRIORITY = (
    ProposalKind.DISRUPTION,
    ProposalKind.CAP_BREACH,
    ProposalKind.PLAN_REVISION,
    ProposalKind.OVERLOAD,
    ProposalKind.PACE_THRESHOLD,
    ProposalKind.AI_EDIT,
)
# Asked by the athlete: they expire at the end of the local day (FR19).
DAILY = frozenset({ProposalKind.DISRUPTION, ProposalKind.AI_EDIT})


@dataclass(frozen=True)
class Proposal:
    id: UUID
    kind: ProposalKind
    status: ProposalStatus
    plan_id: UUID | None
    payload: dict[str, Any]
    proposed_on: date  # the athlete's local day
    created_at: datetime
    base_plan_version: int | None = None
    dismissed_at: datetime | None = None  # « Décider plus tard »
    decided_at: datetime | None = None

    def expired(self, today: date) -> bool:
        return self.kind in DAILY and today > self.proposed_on

    @property
    def expires_on(self) -> date | None:
        return self.proposed_on if self.kind in DAILY else None


@dataclass(frozen=True)
class Change:
    """One Séance touched, before and after: after is None when it is cancelled."""

    workout_id: UUID
    name: str
    day: date
    distance_m: int
    after_name: str | None = None
    after_day: date | None = None
    after_distance_m: int | None = None
    cancel_reason: str | None = None  # the reason kept with a cancelled Séance
    after_kind: str | None = None  # a new type: its Blocs are rebuilt
    shrink_to_m: int | None = None  # brought to the cap: its volume lowered

    @property
    def cancelled(self) -> bool:
        return self.after_day is None


@dataclass(frozen=True)
class Effect:
    subject: str  # « Footing 8 km du mardi 29 »
    why: str
    changes: tuple[Change, ...] = field(default=())
    ends_on: date | None = None  # a protocol's end, shown (story 6.5)
    # New paces (stories 7.8, 8.5): the threshold in force, then the one proposed.
    threshold: tuple[int, int] | None = None
    threshold_id: UUID | None = None  # the estimated version it would confirm

    @property
    def digest(self) -> str:
        body = [
            [
                str(c.workout_id),
                c.day.isoformat(),
                c.distance_m,
                c.after_name,
                c.after_day.isoformat() if c.after_day else None,
                c.after_distance_m,
                c.after_kind,
                c.shrink_to_m,
            ]
            for c in self.changes
        ]
        text = json.dumps([body, self.threshold], sort_keys=True)
        return hashlib.sha256(text.encode()).hexdigest()[:16]


def ordered(proposals: list[Proposal]) -> list[Proposal]:
    return sorted(proposals, key=lambda p: (PRIORITY.index(p.kind), p.created_at))
