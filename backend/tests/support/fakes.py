"""In-memory stand-ins for the ports, for the use case and API tests."""

import uuid
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field, replace
from datetime import UTC, date, datetime
from uuid import UUID

from running.application.ports.facts import (
    BestEffort,
    LoadDay,
    ReceivedRun,
    RestDay,
    RunDay,
    RunSummary,
)
from running.application.ports.jobs import JobState
from running.application.ports.source import Raw, SourceFailure
from running.application.ports.store import SyncStatus
from running.domain.attachment import Attachment
from running.domain.compliance import RunLap, StoredCompliance
from running.domain.feedback import Feedback, FeedbackStatus
from running.domain.feeling import GivenFeeling
from running.domain.history import Batch, BatchStatus, HistoryImport
from running.domain.pace_threshold import ThresholdStatus, ThresholdVersion
from running.domain.parameters import Parameters
from running.domain.plan import (
    GoalRecord,
    LlmCallRecord,
    PlanRecord,
    Publication,
    PublicationStatus,
    StoredWorkout,
)
from running.domain.run_chart import RunSeries
from running.domain.runner_profile import RunnerProfile

ATHLETE = UUID("01940000-0000-7000-8000-000000000001")


class Clock:
    def __init__(
        self, now: datetime = datetime(2026, 12, 27, 18, 0, tzinfo=UTC)
    ) -> None:
        self.instant = now

    def now(self) -> datetime:
        return self.instant


@dataclass
class Memory:
    parameters: list[tuple[UUID, UUID, int, Parameters]] = field(default_factory=list)
    history: dict[UUID, HistoryImport] = field(default_factory=dict)
    thresholds: dict[UUID, list[ThresholdVersion]] = field(default_factory=dict)
    profiles: dict[UUID, RunnerProfile] = field(default_factory=dict)
    sync: dict[UUID, SyncStatus] = field(default_factory=dict)
    progress: dict[int, tuple] = field(default_factory=dict)
    goals: dict[UUID, tuple[UUID, GoalRecord]] = field(default_factory=dict)
    plans: dict[UUID, tuple[UUID, PlanRecord]] = field(default_factory=dict)
    workouts: dict[UUID, StoredWorkout] = field(default_factory=dict)
    outbox: list[dict] = field(default_factory=list)
    publication: dict[UUID, PublicationStatus] = field(default_factory=dict)
    llm_calls: list[tuple[UUID, LlmCallRecord]] = field(default_factory=list)
    attachments: dict[tuple[UUID, str], Attachment] = field(default_factory=dict)
    feelings: dict[tuple[UUID, str], GivenFeeling] = field(default_factory=dict)
    compliances: dict[tuple[UUID, str], StoredCompliance] = field(default_factory=dict)
    feedbacks: dict[tuple[UUID, str], Feedback] = field(default_factory=dict)
    notes: dict[tuple[UUID, str], str] = field(default_factory=dict)
    chores: list = field(default_factory=list)
    reviews: dict = field(default_factory=dict)
    proposals: dict = field(default_factory=dict)  # id -> (athlete, Proposal)
    episodes: dict = field(default_factory=dict)  # id -> (athlete, Episode)
    calibration: dict = field(default_factory=dict)  # id -> (athlete, Dated)


class FakeTx:
    def __init__(self, memory: Memory) -> None:
        self.m = memory

    def current_parameters(self, athlete_id):
        found = [p for p in self.m.parameters if p[1] == athlete_id]
        return (found[-1][0], found[-1][3]) if found else None

    def parameters_version(self, athlete_id):
        return max((p[2] for p in self.m.parameters if p[1] == athlete_id), default=0)

    def add_parameters(self, athlete_id, version, parameters, at):
        new_id = uuid.uuid7()
        self.m.parameters.append((new_id, athlete_id, version, parameters))
        return new_id

    def parameters(self, parameter_set_id):
        found = [p for p in self.m.parameters if p[0] == parameter_set_id]
        return found[0][3] if found else None

    def history(self, athlete_id, *, for_update=False):
        return self.m.history.get(athlete_id)

    def create_history(
        self, athlete_id, started_at, first_activity_on, parameter_set_id, batches
    ):
        import_id = uuid.uuid7()
        self.m.history[athlete_id] = HistoryImport(
            import_id, started_at, first_activity_on, parameter_set_id, tuple(batches)
        )
        return import_id

    def set_batch(self, import_id, seq, status, error_code, at):
        for athlete_id, history in self.m.history.items():
            if history.id == import_id:
                batches = tuple(
                    replace(b, status=status, error_code=error_code)
                    if b.seq == seq
                    else b
                    for b in history.batches
                )
                self.m.history[athlete_id] = replace(history, batches=batches)

    def thresholds(self, athlete_id):
        return list(self.m.thresholds.get(athlete_id, []))

    def add_threshold(self, athlete_id, version, parameter_set_id, at):
        self.m.thresholds.setdefault(athlete_id, []).append(version)

    def set_threshold_status(
        self, threshold_id, status, effective_from=None, confirmed_at=None
    ):
        for versions in self.m.thresholds.values():
            for i, v in enumerate(versions):
                if v.id == threshold_id:
                    versions[i] = replace(
                        v,
                        status=status,
                        effective_from=effective_from,
                        confirmed_at=confirmed_at,
                    )

    def profile(self, athlete_id):
        return self.m.profiles.get(athlete_id)

    def save_profile(self, athlete_id, profile, at):
        self.m.profiles[athlete_id] = profile

    def sync_status(self, athlete_id):
        return self.m.sync.get(athlete_id)

    def save_sync_status(self, athlete_id, status, at):
        self.m.sync[athlete_id] = status

    def save_progress(
        self, job_id, athlete_id, kind, steps_done, steps_total, step, error_code, at
    ):
        self.m.progress[job_id] = (kind, steps_done, steps_total, step, error_code)

    def add_goal(self, athlete_id, goal):
        self.m.goals[goal.id] = (athlete_id, goal)

    def goal(self, goal_id):
        found = self.m.goals.get(goal_id)
        return found[1] if found else None

    def latest_goal(self, athlete_id):
        mine = [g for a, g in self.m.goals.values() if a == athlete_id]
        return max(mine, key=lambda g: g.created_at, default=None)

    def add_plan(self, athlete_id, plan):
        self.m.plans[plan.id] = (athlete_id, plan)
        self._one_each(athlete_id)

    def plan(self, plan_id, *, for_update=False):
        found = self.m.plans.get(plan_id)
        return found[1] if found else None

    def plans(self, athlete_id, statuses, *, for_update=False):
        mine = [
            p
            for a, p in self.m.plans.values()
            if a == athlete_id and p.status in statuses
        ]
        return sorted(mine, key=lambda p: p.created_at, reverse=True)

    def save_plan(self, plan):
        athlete_id = self.m.plans[plan.id][0]
        self.m.plans[plan.id] = (athlete_id, plan)
        self._one_each(athlete_id)

    def _one_each(self, athlete_id):
        # The partial unique indexes of the migration.
        for status in ("proposed", "active"):
            n = sum(
                1
                for a, p in self.m.plans.values()
                if a == athlete_id and p.status == status
            )
            assert n <= 1, f"two {status} plans"

    def save_workouts(self, plan_id, workouts):
        for w in workouts:
            self.m.workouts[w.id] = w

    def workouts(self, plan_id):
        return sorted(
            (w for w in self.m.workouts.values() if w.plan_id == plan_id),
            key=lambda w: w.day,
        )

    def workout(self, workout_id):
        return self.m.workouts.get(workout_id)

    def attachments(self, athlete_id):
        return sorted(
            (
                replace(a, locked=(who, rid) in self.m.feelings)
                for (who, rid), a in self.m.attachments.items()
                if who == athlete_id
            ),
            key=lambda a: a.started_at,
        )

    def proposals(self, athlete_id, *, open_only=True):
        mine = [
            p
            for who, p in self.m.proposals.values()
            if who == athlete_id and (not open_only or p.status.value == "open")
        ]
        return sorted(mine, key=lambda p: p.created_at)

    def proposal(self, proposal_id):
        found = self.m.proposals.get(proposal_id)
        return found[1] if found else None

    def save_proposal(self, athlete_id, proposal):
        self.m.proposals[proposal.id] = (athlete_id, proposal)
        open_kinds = [
            p.kind
            for who, p in self.m.proposals.values()
            if who == athlete_id and p.status.value == "open"
        ]
        assert len(open_kinds) == len(set(open_kinds)), "one open proposal per kind"

    def review(self, plan_id):
        return self.m.reviews.get(plan_id)

    def save_review(self, athlete_id, plan_id, body, at):
        self.m.reviews.setdefault(plan_id, body)

    def record_chore(self, run):
        self.m.chores.append(run)

    def last_chore(self, chore, *, ok=None):
        found = [r for r in self.m.chores if r.chore is chore and ok in (None, r.ok)]
        return max(found, key=lambda r: r.finished_at, default=None)

    def note(self, athlete_id, icu_activity_id):
        return self.m.notes.get((athlete_id, icu_activity_id))

    def save_note(self, athlete_id, icu_activity_id, text, at):
        assert (athlete_id, icu_activity_id) in self.m.attachments
        assert len(text) <= 2000
        self.m.notes[(athlete_id, icu_activity_id)] = text

    def feedback(self, athlete_id, icu_activity_id):
        return self.m.feedbacks.get((athlete_id, icu_activity_id))

    def save_feedback(self, athlete_id, feedback):
        key = (athlete_id, feedback.icu_activity_id)
        assert key in self.m.attachments, "a Feedback needs its attachment row"
        assert (feedback.status is FeedbackStatus.READY) == (feedback.text is not None)
        assert 0 <= feedback.relaunch_count <= 2
        self.m.feedbacks[key] = feedback

    def compliances(self, athlete_id):
        return [c for (who, _), c in self.m.compliances.items() if who == athlete_id]

    def save_compliance(self, athlete_id, compliance, parameter_set_id, at):
        key = (athlete_id, compliance.icu_activity_id)
        assert key in self.m.attachments, "a Conformité needs its attachment row"
        self.m.compliances[key] = compliance

    def feeling(self, athlete_id, icu_activity_id):
        return self.m.feelings.get((athlete_id, icu_activity_id))

    def add_feeling(self, athlete_id, feeling):
        key = (athlete_id, feeling.icu_activity_id)
        assert key in self.m.attachments, "a Ressenti needs its attachment row"
        self.m.feelings.setdefault(key, feeling)

    def feelings(self, athlete_id):
        runs = sorted(
            (a.started_at, rid)
            for (who, rid), a in self.m.attachments.items()
            if who == athlete_id and (who, rid) in self.m.feelings
        )
        return [(rid, self.m.feelings[(athlete_id, rid)].value) for _, rid in runs]

    def calibration_episodes(self, athlete_id):
        return sorted(
            (e for who, e in self.m.calibration.values() if who == athlete_id),
            key=lambda e: e.starts_on,
        )

    def add_calibration_episode(self, athlete_id, episode, at):
        self.m.calibration[episode.id] = (athlete_id, episode)

    def remove_calibration_episode(self, athlete_id, episode_id):
        found = self.m.calibration.get(episode_id)
        if found is None or found[0] != athlete_id:
            return False
        del self.m.calibration[episode_id]
        return True

    def overload_episodes(self, athlete_id):
        return sorted(
            (e for who, e in self.m.episodes.values() if who == athlete_id),
            key=lambda e: e.triggered_on,
        )

    def save_overload_episode(self, athlete_id, episode, parameter_set_id, at):
        self.m.episodes[episode.id] = (athlete_id, episode)
        opened = [
            e for who, e in self.m.episodes.values() if who == athlete_id and e.open
        ]
        assert len(opened) <= 1, "one open overload episode"

    def save_attachments(self, athlete_id, attachments, at):
        for a in attachments:
            self.m.attachments[(athlete_id, a.icu_activity_id)] = a
            holders = [
                x.icu_activity_id
                for (who, _), x in self.m.attachments.items()
                if who == athlete_id
                and x.workout_id is not None
                and x.workout_id == a.workout_id
                and x.status.value in ("proposed", "confirmed")
            ]
            assert len(holders) <= 1, f"two runs hold one Séance: {holders}"

    def erase_trial_state(self, athlete_id):
        plans = {i for i, (who, _) in self.m.plans.items() if who == athlete_id}
        self.m.reviews = {k: v for k, v in self.m.reviews.items() if k not in plans}
        self.m.proposals = {
            k: v for k, v in self.m.proposals.items() if v[0] != athlete_id
        }
        self.m.episodes = {
            k: v for k, v in self.m.episodes.items() if v[0] != athlete_id
        }
        self.m.attachments = {
            k: v for k, v in self.m.attachments.items() if k[0] != athlete_id
        }
        self.m.feelings = {
            k: v for k, v in self.m.feelings.items() if k[0] != athlete_id
        }
        self.m.compliances = {
            k: v for k, v in self.m.compliances.items() if k[0] != athlete_id
        }
        self.m.feedbacks = {
            k: v for k, v in self.m.feedbacks.items() if k[0] != athlete_id
        }
        self.m.notes = {k: v for k, v in self.m.notes.items() if k[0] != athlete_id}
        self.m.outbox = [o for o in self.m.outbox if o.get("athlete_id") != athlete_id]
        self.m.workouts = {
            i: w for i, w in self.m.workouts.items() if w.plan_id not in plans
        }
        self.m.plans = {i: v for i, v in self.m.plans.items() if i not in plans}
        self.m.goals = {i: v for i, v in self.m.goals.items() if v[0] != athlete_id}
        self.m.thresholds.pop(athlete_id, None)
        self.m.profiles.pop(athlete_id, None)

    def set_workout_status(self, workout_id, status):
        self.m.workouts[workout_id] = replace(
            self.m.workouts[workout_id], status=status
        )

    def enqueue_publication(self, athlete_id, workout_id, operation, at):
        self.m.outbox.append(
            {
                "id": len(self.m.outbox) + 1,
                "athlete_id": athlete_id,
                "workout_id": workout_id,
                "operation": operation,
                "sent_at": None,
                "attempts": 0,
                "error_code": None,
            }
        )

    def pending_publications(self, athlete_id, limit):
        rows = [
            r
            for r in self.m.outbox
            if r["athlete_id"] == athlete_id and not r["sent_at"]
        ]
        return [
            Publication(r["id"], r["workout_id"], r["operation"], r["attempts"])
            for r in rows[:limit]
        ]

    def publication_done(self, publication_id, at):
        self.m.outbox[publication_id - 1]["sent_at"] = at

    def publication_failed(self, publication_id, code):
        row = self.m.outbox[publication_id - 1]
        row["attempts"] += 1
        row["error_code"] = code

    def publication_status(self, athlete_id):
        return self.m.publication.get(
            athlete_id, PublicationStatus(None, None, None, None)
        )

    def save_publication_status(self, athlete_id, status, at):
        self.m.publication[athlete_id] = status

    def add_llm_call(self, athlete_id, call):
        self.m.llm_calls.append((athlete_id, call))

    def llm_calls_since(self, athlete_id, since):
        return [
            c for a, c in self.m.llm_calls if a == athlete_id and c.created_at >= since
        ]


class FakeStore:
    def __init__(self) -> None:
        self.memory = Memory()

    @contextmanager
    def transaction(self) -> Iterator[FakeTx]:
        yield FakeTx(self.memory)


class FakeJobs:
    def __init__(self) -> None:
        self.batches: list[int] = []
        self.syncs = 0
        self.running_batch: int | None = None
        self.running_sync: int | None = None
        self.generations: list[UUID] = []
        self.feedbacks: list[str] = []
        self.ai_edits: list[str] = []
        self.job_status: dict[int, str] = {}  # feedback jobs: queued until a test says
        self.publications = 0

    def request_sync(self, athlete_id: UUID) -> int:
        if self.running_sync is None:
            self.syncs += 1
            self.running_sync = 100 + self.syncs
        return self.running_sync

    def enqueue_batch(self, athlete_id: UUID, seq: int) -> int:
        self.batches.append(seq)
        return seq

    def active_sync(self, athlete_id: UUID) -> int | None:
        return self.running_sync

    def active_batch(self, athlete_id: UUID) -> int | None:
        return self.running_batch

    def enqueue_ai_edit(self, athlete_id: UUID, instruction: str) -> int:
        self.ai_edits.append(instruction)
        return 800 + len(self.ai_edits)

    def enqueue_feedback(self, athlete_id: UUID, icu_activity_id: str) -> int:
        self.feedbacks.append(icu_activity_id)
        job_id = 700 + len(self.feedbacks)
        self.job_status[job_id] = "queued"
        return job_id

    def enqueue_generation(self, athlete_id: UUID, plan_id: UUID) -> int:
        self.generations.append(plan_id)
        return 500 + len(self.generations)

    def request_publication(self, athlete_id: UUID) -> int:
        self.publications += 1
        return 900

    def state(self, job_id: int) -> JobState | None:
        if job_id in self.job_status:
            return JobState(
                job_id,
                "feedback",
                self.job_status[job_id],
                0,
                0,
                None,
                None,  # type: ignore[arg-type]
            )
        if job_id != self.running_sync:
            return None
        return JobState(job_id, "sync", "running", 1, 2, "transformation", None)


def run(icu_id: str, day: str, metres: int = 5000) -> Raw:
    return {
        "id": icu_id,
        "type": "Run",
        "start_date_local": f"{day}T07:30:00",
        "distance": metres,
    }


class FakeSource:
    def __init__(
        self, activities: Sequence[Raw] = (), first_day: date | None = None
    ) -> None:
        self.listed = list(activities)
        self.first_day = first_day
        self.failure: str | None = None
        self.calls: list[str] = []

    def _maybe_fail(self) -> None:
        if self.failure:
            raise SourceFailure(self.failure)

    def first_activity_day(self) -> date | None:
        self._maybe_fail()
        return self.first_day

    def activities(self, oldest: date, newest: date) -> list[Raw]:
        self._maybe_fail()
        self.calls.append(f"activities {oldest} {newest}")
        return [
            a
            for a in self.listed
            if oldest <= date.fromisoformat(a["start_date_local"][:10]) <= newest
        ]

    def streams(self, activity_id: str) -> Raw:
        self.calls.append(f"streams {activity_id}")
        return {"time": [0, 1], "distance": [0.0, 4.0]}

    def laps(self, activity_id: str) -> list[Raw]:
        self.calls.append(f"laps {activity_id}")
        return []

    def wellness(self, oldest: date, newest: date) -> list[Raw]:
        return []

    def run_settings(self) -> Raw:
        return {"hr_zones": [120, 150, 160, 180, 195]}


class FakeBronze:
    def __init__(self) -> None:
        self.appends: list[dict] = []

    def append(self, fetched_at, **parts) -> None:
        self.appends.append(parts)


class FakeTransformer:
    def __init__(self) -> None:
        self.builds = 0
        self.fail = False

    def build(self, sources) -> None:
        if self.fail:
            raise RuntimeError("dbt build failed")
        self.builds += 1


class FakeFacts:
    def __init__(self) -> None:
        self.efforts: list[BestEffort] = []
        self.rest: list[RestDay] = []
        self.load: list[LoadDay] = []
        self.zones: tuple[int, ...] = (120, 150, 160, 180, 195)
        self.latest: ReceivedRun | None = None
        self.known: dict[str, date] = {}  # activity id → day
        self.cover_since: date | None = None
        self.run_days: list[RunDay] = []
        self.received: list[ReceivedRun] = []
        self.summaries: dict[str, RunSummary] = {}
        self.run_laps: dict[str, list[RunLap]] = {}
        self.temperatures: dict[str, float] = {}
        self.run_series: dict[str, RunSeries] = {}

    def best_efforts(self, since: date) -> list[BestEffort]:
        return [e for e in self.efforts if e.day >= since]

    def streams_cover_since(self) -> date | None:
        return self.cover_since

    def rest_days(self, since: date) -> list[RestDay]:
        return [r for r in self.rest if r.day >= since]

    def hr_zone_bounds(self) -> tuple[int, ...]:
        return self.zones

    def latest_run(self) -> ReceivedRun | None:
        return self.latest

    def activity_ids(self, oldest: date, newest: date) -> set[str]:
        return {i for i, day in self.known.items() if oldest <= day <= newest}

    def runs(self, since: date) -> list[RunDay]:
        return sorted((r for r in self.run_days if r.day >= since), key=lambda r: r.day)

    def received_runs(self, since: datetime) -> list[ReceivedRun]:
        return sorted(
            (r for r in self.received if r.started_at >= since),
            key=lambda r: r.started_at,
        )

    def load_days(self, since: date) -> list[LoadDay]:
        return [d for d in self.load if d.day >= since]

    def run(self, icu_activity_id: str) -> RunSummary | None:
        return self.summaries.get(icu_activity_id)

    def run_summaries(self, since: date) -> list[RunSummary]:
        return sorted(
            (r for r in self.summaries.values() if r.started_at.date() >= since),
            key=lambda r: r.started_at,
        )

    def series(self, icu_activity_id: str) -> RunSeries | None:
        return self.run_series.get(icu_activity_id)

    def laps(self, icu_activity_id: str) -> list[RunLap]:
        return list(self.run_laps.get(icu_activity_id, []))

    def temperature_c(self, icu_activity_id: str) -> float | None:
        return self.temperatures.get(icu_activity_id)


def batch_statuses(store: FakeStore) -> list[BatchStatus]:
    return [b.status for b in store.memory.history[ATHLETE].batches]


__all__ = ["Batch", "ThresholdStatus"]
