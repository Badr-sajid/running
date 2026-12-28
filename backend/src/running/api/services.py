"""The ports running.bootstrap gives the API (ADR 0002), as a FastAPI dependency."""

from collections.abc import Callable
from dataclasses import dataclass
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request

from running.application.ports.athletes import Athletes
from running.application.ports.clock import Clock
from running.application.ports.facts import DecisionFacts, DescriptiveFacts
from running.application.ports.jobs import Jobs
from running.application.ports.source import Source
from running.application.ports.store import Store


@dataclass(frozen=True)
class Services:
    athletes: Athletes
    clock: Clock
    # The single athlete of v1 (AD-16), resolved on first use, never written in code.
    current_athlete: Callable[[], UUID]
    store: Store
    jobs: Callable[[], Jobs]
    source: Callable[[], Source]
    decision_facts: DecisionFacts
    descriptive_facts: DescriptiveFacts


def _services(request: Request) -> Services:
    return request.app.state.services


S = Annotated[Services, Depends(_services)]
