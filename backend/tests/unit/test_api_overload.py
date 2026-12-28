"""Story 8.4: a lightening proposed when fatigue sets in (FR16, FR19, FR22)."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta

from support.fake_athletes import ATHLETE_ID, FixedClock
from unit.test_api_attachment_answer import active
from unit.test_api_edit_workout import edit
from unit.test_api_sick import J0, by_day, day, ran_before

from running.application import overload
from running.application.ports.facts import RestDay
from running.domain.attachment import Attachment, AttachmentStatus
from running.domain.feeling import Feeling, GivenFeeling
from running.domain.parameters import Parameters
from running.domain.proposal import ProposalStatus

CLOCK = FixedClock()


def rest(hr: int = 56, sleep: int = 27000) -> list[RestDay]:
    """28 days at 50/54 bpm and 7 h/8 h, then the last 7 days."""
    start = J0 - timedelta(days=6 + 28)
    days = [
        RestDay(start + timedelta(days=i), (50, 54)[i % 2], (25200, 28800)[i % 2])
        for i in range(28)
    ]
    return days + [RestDay(J0 - timedelta(days=6 - i), hr, sleep) for i in range(7)]


def hard_runs(api, names=("a", "b", "c"), days_ago=(5, 3, 1)) -> None:
    for rid, ago in zip(names, days_ago, strict=True):
        at = datetime(2026, 12, 27, 8, tzinfo=UTC) - timedelta(days=ago)
        api.store.memory.attachments[(ATHLETE_ID, rid)] = Attachment(
            rid, at, at.date(), 8000, None, AttachmentStatus.UNPLANNED, None
        )
        api.store.memory.feelings[(ATHLETE_ID, rid)] = GivenFeeling(
            rid, Feeling.HARD, at
        )


def calibrated(api, observation_only: bool = False) -> None:
    with api.store.transaction() as tx:
        _, current = tx.current_parameters(ATHLETE_ID)
        tx.add_parameters(
            ATHLETE_ID,
            tx.parameters_version(ATHLETE_ID) + 1,
            replace(
                current,
                overload_calibrated=True,
                overload_observation_only=observation_only,
            ),
            CLOCK.now(),
        )


def tired(hr: int = 56, sleep: int = 27000, observation_only: bool = False):
    api = active()
    ran_before(api)
    calibrated(api, observation_only)
    api.facts.rest = rest(hr, sleep)
    hard_runs(api)
    return api


def proposals(api) -> list[dict]:
    return api.http.get("/pending-actions").json()["proposals"]


def confirm(api, proposal: dict) -> None:
    done = api.http.post(
        f"/proposals/{proposal['id']}/confirmation",
        json={"digest": proposal["digest"]},
    )
    assert done.status_code == 204, done.json()


def test_observation_only_records_the_episode_without_a_proposal() -> None:
    api = tired(observation_only=True)
    episode = overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    assert episode is not None and episode.proposal_id is None
    assert proposals(api) == []


def test_one_signal_lightens_by_20_percent_as_endurance_for_7_days() -> None:
    api = tired()
    episode = overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    assert episode is not None and episode.proposal_id is not None
    (shown,) = proposals(api)
    assert shown["kind"] == "overload"
    assert shown["ends_on"] == day(6) and shown["expires_on"] is None
    why = shown["why"]
    assert "56 bpm sur 7 jours, contre 52 d'habitude" in why
    assert "alléger de 20 %" in why and "jusqu'au samedi 2" in why
    for word in ("surentraînement", "maladie", "diagnostic", "seuil"):
        assert word not in why.lower()
    changes = by_day(shown)
    assert changes[day(2)]["after_distance_m"] == 6400  # Tuesday 8 km
    assert all(c["after_name"].startswith("Footing") for c in changes.values())
    assert day(7) not in changes


def test_both_signals_lighten_by_40_percent() -> None:
    api = tired(sleep=21600)
    overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    (shown,) = proposals(api)
    assert "alléger de 40 %" in shown["why"]
    assert "ton sommeil est de 6 h 00 sur 7 jours, contre 7 h 30" in shown["why"]
    assert by_day(shown)[day(2)]["after_distance_m"] == 4800


def test_the_plan_changes_only_after_confirmation() -> None:
    api = tired()
    overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    (shown,) = proposals(api)
    tuesday = next(
        w for w in api.store.memory.workouts.values() if w.day.isoformat() == day(2)
    )
    assert tuesday.distance_m == 8000
    confirm(api, shown)
    lighter = api.store.memory.workouts[tuesday.id]
    assert lighter.distance_m < 8000 and lighter.snapshot["adjusted"] == "overload"
    # The episode ends with its decided proposal at the next evaluation.
    overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    (episode,) = [e for _, e in api.store.memory.episodes.values()]
    assert episode.ended_on is not None


def test_the_proposal_goes_when_the_signals_are_back() -> None:
    api = tired()
    overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    api.facts.rest = rest(52)
    overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    assert proposals(api) == []
    (p,) = [p for _, p in api.store.memory.proposals.values()]
    assert p.status is ProposalStatus.OBSOLETE


def test_a_lightened_seance_cannot_be_made_heavier_before_7_days() -> None:
    api = tired()
    overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    (shown,) = proposals(api)
    confirm(api, shown)
    tuesday = next(
        w for w in api.store.memory.workouts.values() if w.day.isoformat() == day(2)
    )
    refused = api.http.post(
        f"/workouts/{tuesday.id}/edit", json=edit("easy", "Z2", 8000)
    )
    assert (refused.status_code, refused.json()["code"]) == (409, "EDIT_REFUSED")
    assert "à partir du 03/01" in refused.json()["detail"]
    shorter = api.http.post(
        f"/workouts/{tuesday.id}/edit", json=edit("easy", "Z2", 4000)
    )
    assert shorter.status_code == 200, shorter.json()


def test_no_new_proposal_within_7_days_of_a_lightening() -> None:
    api = tired()
    overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    confirm(api, proposals(api)[0])
    overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)  # ends the episode
    hard_runs(api, ("d",), (0,))  # a new 🥵: a new episode
    episode = overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    assert episode is not None and episode.proposal_id is None
    assert proposals(api) == []


def test_a_proposal_left_waiting_does_not_expire_at_midnight() -> None:
    api = tired()
    overload.evaluate(api.store, api.facts, CLOCK, ATHLETE_ID)
    (shown,) = proposals(api)
    later = api.http.post(f"/proposals/{shown['id']}/later")
    assert later.status_code == 204
    assert Parameters().overload_light_days == 7
    (p,) = [p for _, p in api.store.memory.proposals.values()]
    assert not p.expired(J0 + timedelta(days=3))
