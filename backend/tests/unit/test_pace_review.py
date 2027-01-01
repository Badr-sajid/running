"""Story 8.5: new paces on a new best effort or at the periodic review (FR23)."""

import uuid
from datetime import date, timedelta

from support.fakes import ATHLETE, Clock, FakeFacts, FakeStore

from running.application import pace_review, proposals
from running.application.ports.facts import BestEffort, RunDay
from running.domain.pace_threshold import Origin, ThresholdStatus, ThresholdVersion
from running.domain.proposal import ProposalKind

TODAY = date(2026, 12, 27)


def store_with(s_per_km: int, since: date, origin=Origin.INITIAL) -> FakeStore:
    store = FakeStore()
    with store.transaction() as tx:
        version = ThresholdVersion(
            uuid.uuid7(),
            s_per_km,
            origin,
            ThresholdStatus.CONFIRMED,
            "raison",
            since,
            since,
            None,
        )
        parameters = tx.add_parameters(ATHLETE, 1, _params(), Clock().now())
        tx.add_threshold(ATHLETE, version, parameters, Clock().now())
    return store


def _params():
    from running.domain.parameters import Parameters

    return Parameters()


def efforts(newest_5k_s: int = 1200, on: date = date(2026, 12, 20)) -> FakeFacts:
    """3 distances giving about 4:28 /km; a 5 km on `on` after an older one."""
    facts = FakeFacts()
    facts.efforts = [
        BestEffort("i1", date(2026, 10, 8), 10000, 2560, "gap"),
        BestEffort("i2", date(2026, 11, 1), 5000, 1230, "gap"),
        BestEffort("i3", date(2026, 12, 7), 3000, 690, "gap"),
        BestEffort("i4", on, 5000, newest_5k_s, "gap"),
    ]
    return facts


def opened(store: FakeStore):
    with store.transaction() as tx:
        return [
            p for p in tx.proposals(ATHLETE) if p.kind is ProposalKind.PACE_THRESHOLD
        ]


def estimates(store: FakeStore, status: ThresholdStatus):
    return [v for v in store.memory.thresholds[ATHLETE] if v.status is status]


def test_a_new_best_effort_reestimates_and_proposes():
    store, clock = store_with(280, date(2026, 12, 10)), Clock()
    assert pace_review.review(store, efforts(), clock, ATHLETE)
    [p] = opened(store)
    [estimated] = estimates(store, ThresholdStatus.ESTIMATED)
    assert estimated.origin is Origin.BEST_EFFORT
    assert estimated.reason.startswith("Nouveau meilleur effort. Vitesse critique")
    effect = proposals.pending(store, efforts(), clock, ATHLETE)[0].effect
    assert effect.threshold == (280, estimated.s_per_km)
    assert "accélèrent pour les Séances à partir de demain" in effect.why


def test_without_a_new_best_nothing_before_the_review_period():
    store, clock = store_with(280, date(2026, 12, 10)), Clock()
    slower = efforts(newest_5k_s=1260)
    assert not pace_review.review(store, slower, clock, ATHLETE)
    assert opened(store) == []


def test_the_periodic_review_goes_down_as_well_as_up():
    store, clock = store_with(250, TODAY - timedelta(days=35)), Clock()
    facts = efforts(newest_5k_s=1260)  # no new best: the review is due
    assert pace_review.review(store, facts, clock, ATHLETE)
    [estimated] = estimates(store, ThresholdStatus.ESTIMATED)
    assert estimated.origin is Origin.PERIODIC and estimated.s_per_km > 250
    effect = proposals.pending(store, facts, clock, ATHLETE)[0].effect
    assert "ralentissent" in effect.why


def test_under_the_minimum_nothing_is_proposed_and_the_next_waits():
    store, clock, facts = FakeStore(), Clock(), efforts()
    found = pace_review.estimate(
        pace_review._efforts(facts, TODAY, _params()), TODAY, _params(), 112
    )
    store = store_with(found.s_per_km + 2, date(2026, 12, 10))
    assert not pace_review.review(store, facts, clock, ATHLETE)
    assert opened(store) == []
    [kept] = estimates(store, ThresholdStatus.REJECTED)
    assert "sous le minimum" in kept.reason and kept.estimated_on == TODAY
    # The same efforts again: nothing new, nothing done.
    assert not pace_review.review(store, facts, clock, ATHLETE)
    assert len(estimates(store, ThresholdStatus.REJECTED)) == 1


def test_after_a_refusal_the_next_waits_for_a_new_best_effort():
    store, clock, facts = store_with(280, date(2026, 12, 10)), Clock(), efforts()
    pace_review.review(store, facts, clock, ATHLETE)
    [p] = opened(store)
    proposals.refuse(store, facts, clock, ATHLETE, p.id)
    assert not pace_review.review(store, facts, clock, ATHLETE)
    clock.instant += timedelta(days=2)
    facts.efforts.append(BestEffort("i5", TODAY + timedelta(days=1), 3000, 680, "gap"))
    assert pace_review.review(store, facts, clock, ATHLETE)


def test_a_recent_manual_correction_makes_older_efforts_trigger_nothing():
    store, clock = store_with(280, date(2026, 12, 22), Origin.MANUAL), Clock()
    assert not pace_review.review(store, efforts(), clock, ATHLETE)
    assert opened(store) == []


def test_no_review_in_mode_reprise_or_with_a_reprise_waiting(monkeypatch):
    from types import SimpleNamespace

    from support.fakes import FakeTx

    from running.domain.recovery import Marks

    store, clock = store_with(250, TODAY - timedelta(days=60)), Clock()
    marks = Marks(TODAY, TODAY - timedelta(days=20), TODAY - timedelta(days=28), 1, 1)
    seen = []

    def plans(self, athlete_id, statuses, *, for_update=False):
        seen.append(statuses)
        return [SimpleNamespace(recovery=marks)]

    monkeypatch.setattr(FakeTx, "plans", plans)
    assert not pace_review.review(store, efforts(), clock, ATHLETE)
    assert opened(store) == []
    # A reprise waiting for its acceptance is a proposed Plan.
    assert all("proposed" in {s.value for s in statuses} for statuses in seen)


def test_confirmed_the_new_threshold_is_in_force_with_its_reason():
    from support.fakes import FakeJobs

    from running.application.threshold import threshold_view

    store, clock, facts = store_with(280, date(2026, 12, 10)), Clock(), efforts()
    pace_review.review(store, facts, clock, ATHLETE)
    [shown] = proposals.pending(store, facts, clock, ATHLETE)
    proposals.confirm(
        store, facts, FakeJobs(), clock, ATHLETE, shown.proposal.id, shown.effect.digest
    )
    view = threshold_view(store, clock, ATHLETE)
    assert view.in_force.origin is Origin.BEST_EFFORT
    assert view.in_force.effective_from == TODAY
    assert view.history[0].reason.startswith("Nouveau meilleur effort.")


def test_after_a_mode_reprise_the_efforts_from_before_the_break_are_left_out():
    """Else the next review gives back the paces of before the break (AR58)."""
    back = TODAY - timedelta(days=12)
    store = store_with(300, back, Origin.RECOVERY)
    facts = efforts()  # only the last one since the comeback
    facts.run_days = [
        RunDay(back - timedelta(days=20), 10000),
        RunDay(back, 5000),
        RunDay(TODAY - timedelta(days=7), 5000),
    ]
    assert not pace_review.review(store, facts, Clock(), ATHLETE)
    normal = store_with(300, back)  # no Mode Reprise: the whole window
    assert pace_review.review(normal, facts, Clock(), ATHLETE)
