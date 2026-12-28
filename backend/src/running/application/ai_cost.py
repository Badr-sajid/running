"""What the LLM costs this month, in the athlete's time zone (NFR4, story 3.17).

Every call counts, failed attempts included; the history stays when a month starts.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, time
from uuid import UUID
from zoneinfo import ZoneInfo

from running.application.calendar_day import DEFAULT_TIMEZONE, today
from running.application.parameters import current_parameters
from running.application.ports.clock import Clock
from running.application.ports.store import Store


@dataclass(frozen=True)
class AiCost:
    month_eur: float
    budget_eur: float
    alert: bool  # above the alert share of the budget: a warning, nothing blocked
    calls: int


def ai_cost(store: Store, clock: Clock, athlete_id: UUID) -> AiCost:
    with store.transaction() as tx:
        _, p = current_parameters(tx, athlete_id, clock.now())
        day = today(tx, clock, athlete_id)
        profile = tx.profile(athlete_id)
        zone = ZoneInfo(profile.timezone if profile else DEFAULT_TIMEZONE)
        start = datetime.combine(day.replace(day=1), time(), zone).astimezone(UTC)
        calls = tx.llm_calls_since(athlete_id, start)
    total = round(sum(c.cost_eur for c in calls), 2)
    return AiCost(
        month_eur=total,
        budget_eur=p.llm_budget_eur,
        alert=total > p.llm_budget_eur * p.llm_budget_alert_pct / 100,
        calls=len(calls),
    )
