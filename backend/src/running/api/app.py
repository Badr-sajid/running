"""The HTTP API. It knows only ports: running.bootstrap plugs adapters in (ADR 0002)."""

from datetime import date, datetime
from typing import Literal

from fastapi import FastAPI, status
from pydantic import BaseModel, Field

from running.api.plans import router as plans_router
from running.api.problems import (
    PROBLEM_RESPONSES,
    add_problem_handlers,
    problem,
    problems,
)
from running.api.proposals import router as proposals_router
from running.api.runs import router as runs_router
from running.api.services import S, Services
from running.application import (
    backup,
    feelings,
    history_import,
    me,
    runner_profile,
    sync,
    threshold,
)
from running.domain.athlete import Athlete
from running.domain.backup import BackupState
from running.domain.pace_threshold import ThresholdVersion
from running.domain.parameters import Parameters
from running.domain.runner_profile import DAYS, RunnerProfile, Unavailability
from running.domain.trends import Trend

Day = Literal["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
assert set(Day.__args__) == set(DAYS)


class HealthResponse(BaseModel):
    status: Literal["ok"]


class Me(BaseModel):
    first_name: str | None
    # Where the first opening goes on (welcome, import, done), decided by the backend.
    onboarding: Literal["welcome", "import", "done"]


class FirstName(BaseModel):
    first_name: str


class HistoryImportOut(BaseModel):
    status: Literal["not_started", "running", "failed", "done"]
    batches_done: int
    batches_total: int
    ready: bool
    error_code: str | None
    active_job_id: int | None


class JobAccepted(BaseModel):
    job_id: int


class JobOut(BaseModel):
    job_id: int
    kind: str
    status: Literal["queued", "running", "succeeded", "failed"]
    steps_done: int
    steps_total: int
    step: str | None
    error_code: str | None


class LastRun(BaseModel):
    started_at: datetime
    # None while the run waits for its Ressenti (AD-23).
    distance_m: int | None
    moving_time_s: int | None
    figures_hidden: bool


class BackupOut(BaseModel):
    state: BackupState
    last_success_at: datetime | None
    # NOT_CONFIGURED, DUMP_FAILED, UPLOAD_FAILED, PRUNE_FAILED or STALE
    cause: str | None


class SyncStatusOut(BaseModel):
    # None until the first sync.
    reception_ok: bool | None
    reception_code: str | None
    last_sync_at: datetime | None
    last_run: LastRun | None
    active_job_id: int | None
    backup: BackupOut


class UnavailabilityIO(BaseModel):
    start_on: date
    end_on: date
    note: str = ""


class ProfileFields(BaseModel):
    injuries_current: str = ""
    injuries_past: str = ""
    available_days: list[Day]
    long_run_day: Day
    unavailabilities: list[UnavailabilityIO] = []
    timezone: str


class ProfileValidation(ProfileFields):
    threshold_s_per_km: int | None


class TrendOut(BaseModel):
    latest: float | None
    latest_day: date | None
    before: float | None


class RecordOut(BaseModel):
    distance_m: int
    time_s: int
    day: date


class RecordsOut(BaseModel):
    basis: Literal["gap", "real"]
    covers_since: date | None
    efforts: list[RecordOut]


class HrZonesOut(BaseModel):
    bounds: list[int]
    imported_count: int
    too_few: bool


class ThresholdValue(BaseModel):
    s_per_km: int
    effective_from: date


class ProposalOut(BaseModel):
    s_per_km: int | None
    reason: str


class SignalOut(BaseModel):
    name: Literal["resting_hr", "sleep"]
    days: int = Field(description="Measured days in the Ligne de base.")
    needed: int
    ready: bool = Field(description="False: the signal is ignored (AD-29).")
    mean: float | None
    recent: float | None = Field(description="Mean of the last 7 days.")
    gap: float | None = Field(description="In spreads; > 0 is the worse side.")


class MeasuredOut(BaseModel):
    name: Literal["resting_hr", "sleep"]
    gap: float = Field(description="In spreads, on the worse side.")
    recent: float
    mean: float


class EpisodeOut(BaseModel):
    triggered_on: date
    ended_on: date | None
    measured: list[MeasuredOut]


class FatigueOut(BaseModel):
    observation_only: bool
    signals: list[SignalOut]
    episodes: list[EpisodeOut] = Field(description="Newest first (story 8.2).")


class ProfileOut(BaseModel):
    validated: bool
    profile: ProfileFields | None
    records: RecordsOut
    resting_hr: TrendOut
    sleep_s: TrendOut
    ctl: TrendOut = Field(description="Descriptive: shown as indicative only (AD-26).")
    hr_zones: HrZonesOut
    threshold_in_force: ThresholdValue | None
    threshold_proposal: ProposalOut | None
    threshold_min_s_per_km: int
    threshold_max_s_per_km: int
    trend_days: int
    fatigue: FatigueOut


class ThresholdChange(BaseModel):
    s_per_km: int
    effective_from: date
    reason: str
    origin: str


class ThresholdOut(BaseModel):
    in_force: ThresholdValue | None
    history: list[ThresholdChange]
    min_s_per_km: int
    max_s_per_km: int


class Correction(BaseModel):
    s_per_km: int


def _me(athlete: Athlete, s: Services) -> Me:
    if athlete.first_name is None:
        return Me(first_name=None, onboarding="welcome")
    with s.store.transaction() as tx:
        validated = tx.profile(athlete.id) is not None
    return Me(
        first_name=athlete.first_name, onboarding="done" if validated else "import"
    )


def _trend(value: Trend) -> TrendOut:
    return TrendOut(
        latest=value.latest, latest_day=value.latest_day, before=value.before
    )


def _fields(profile: RunnerProfile) -> ProfileFields:
    return ProfileFields(
        injuries_current=profile.injuries_current,
        injuries_past=profile.injuries_past,
        available_days=[d for d in DAYS if d in profile.available_days],
        long_run_day=profile.long_run_day,
        unavailabilities=[
            UnavailabilityIO(start_on=u.start_on, end_on=u.end_on, note=u.note)
            for u in profile.unavailabilities
        ],
        timezone=profile.timezone,
    )


def _domain_profile(body: ProfileFields) -> RunnerProfile:
    return RunnerProfile(
        injuries_current=body.injuries_current.strip(),
        injuries_past=body.injuries_past.strip(),
        available_days=frozenset(body.available_days),
        long_run_day=body.long_run_day,
        unavailabilities=tuple(
            Unavailability(u.start_on, u.end_on, u.note.strip())
            for u in body.unavailabilities
        ),
        timezone=body.timezone,
    )


def _value(version: ThresholdVersion | None) -> ThresholdValue | None:
    if version is None or version.effective_from is None:
        return None
    return ThresholdValue(
        s_per_km=version.s_per_km, effective_from=version.effective_from
    )


def _profile_out(s: Services) -> ProfileOut:
    athlete_id = s.current_athlete()
    view = runner_profile.profile_view(
        s.store, s.decision_facts, s.descriptive_facts, s.clock, athlete_id
    )
    thresholds = threshold.threshold_view(s.store, s.clock, athlete_id)
    return ProfileOut(
        validated=view.profile is not None,
        profile=_fields(view.profile) if view.profile else None,
        records=RecordsOut(
            basis=view.records.basis,  # type: ignore[arg-type]
            covers_since=view.records.covers_since,
            efforts=[
                RecordOut(distance_m=e.distance_m, time_s=e.time_s, day=e.day)
                for e in view.records.efforts
            ],
        ),
        resting_hr=_trend(view.resting_hr),
        sleep_s=_trend(view.sleep_s),
        ctl=_trend(view.ctl),
        hr_zones=HrZonesOut(
            bounds=list(view.hr_zones.bounds),
            imported_count=view.hr_zones.imported_count,
            too_few=view.hr_zones.too_few,
        ),
        threshold_in_force=_value(thresholds.in_force),
        threshold_proposal=(
            ProposalOut(s_per_km=view.proposal.s_per_km, reason=view.proposal.reason)
            if view.proposal
            else None
        ),
        threshold_min_s_per_km=thresholds.min_s_per_km,
        threshold_max_s_per_km=thresholds.max_s_per_km,
        trend_days=view.trend_days,
        fatigue=FatigueOut(
            observation_only=view.observation_only,
            signals=[
                SignalOut(
                    name=sig.name,  # type: ignore[arg-type]
                    days=sig.days,
                    needed=sig.needed,
                    ready=sig.ready,
                    mean=sig.mean,
                    recent=sig.recent,
                    gap=None if sig.gap is None else round(sig.gap, 1),
                )
                for sig in view.signals
            ],
            episodes=[
                EpisodeOut(
                    triggered_on=e.triggered_on,
                    ended_on=e.ended_on,
                    measured=[
                        MeasuredOut(
                            name=m.name,  # type: ignore[arg-type]
                            gap=round(m.gap, 1),
                            recent=m.recent,
                            mean=m.mean,
                        )
                        for m in e.measured
                    ],
                )
                for e in view.episodes
            ],
        ),
    )


def _threshold_out(s: Services) -> ThresholdOut:
    view = threshold.threshold_view(s.store, s.clock, s.current_athlete())
    return ThresholdOut(
        in_force=_value(view.in_force),
        history=[
            ThresholdChange(
                s_per_km=v.s_per_km,
                effective_from=v.effective_from,
                reason=v.reason,
                origin=v.origin.value,
            )
            for v in view.history
            if v.effective_from is not None
        ],
        min_s_per_km=view.min_s_per_km,
        max_s_per_km=view.max_s_per_km,
    )


def _history_out(view: history_import.HistoryView) -> HistoryImportOut:
    return HistoryImportOut(
        status=view.status,
        batches_done=view.batches_done,
        batches_total=view.batches_total,
        ready=view.ready,
        error_code=view.error_code,
        active_job_id=view.active_job_id,
    )


def create_app(services: Services) -> FastAPI:
    app = FastAPI(title="running", generate_unique_id_function=lambda r: r.name)
    app.state.services = services
    add_problem_handlers(app)

    @app.get("/health")
    def get_health() -> HealthResponse:
        return HealthResponse(status="ok")

    @app.get("/me")
    def get_me(s: S) -> Me:
        return _me(me.read_me(s.athletes, s.current_athlete()), s)

    @app.put("/me/first-name", responses=PROBLEM_RESPONSES)
    def put_first_name(body: FirstName, s: S) -> Me:
        athlete = me.give_first_name(
            s.athletes, s.clock, s.current_athlete(), body.first_name
        )
        return _me(athlete, s)

    @app.get("/history-import")
    def get_history_import(s: S) -> HistoryImportOut:
        view = history_import.import_status(
            s.store, s.jobs(), s.clock, s.current_athlete()
        )
        return _history_out(view)

    @app.post(
        "/history-import", status_code=status.HTTP_202_ACCEPTED, responses=problems(502)
    )
    def post_history_import(s: S) -> HistoryImportOut:
        """Start the import, or resume it at its first batch not done (Réessayer)."""
        view = history_import.start_import(
            s.store, s.source(), s.jobs(), s.clock, s.current_athlete()
        )
        return _history_out(view)

    @app.post("/sync", status_code=status.HTTP_202_ACCEPTED)
    def post_sync(s: S) -> JobAccepted:
        """Idempotent: the sync already queued or running, else a new one (AR24)."""
        return JobAccepted(job_id=sync.request_sync(s.jobs(), s.current_athlete()))

    @app.get("/jobs/{job_id}", responses=problems(404))
    def get_job(job_id: int, s: S) -> JobOut:
        state = s.jobs().state(job_id)
        if state is None:
            return problem(404, "JOB_NOT_FOUND", "No such job")  # type: ignore[return-value]
        return JobOut(**state.__dict__)

    @app.get("/sync-status")
    def get_sync_status(s: S) -> SyncStatusOut:
        athlete_id = s.current_athlete()
        with s.store.transaction() as tx:
            saved = tx.sync_status(athlete_id)
        latest = feelings.latest_run(s.store, s.decision_facts, athlete_id)
        return SyncStatusOut(
            reception_ok=saved.reception_ok if saved else None,
            reception_code=saved.reception_code if saved else None,
            last_sync_at=saved.last_sync_at if saved else None,
            last_run=(
                LastRun(
                    started_at=latest.started_at,
                    distance_m=latest.distance_m,
                    moving_time_s=latest.moving_time_s,
                    figures_hidden=latest.figures_hidden,
                )
                if latest
                else None
            ),
            active_job_id=s.jobs().active_sync(athlete_id),
            backup=BackupOut(
                **backup.backup_status(s.store, s.clock, Parameters()).__dict__
            ),
        )

    @app.get("/runner-profile")
    def get_runner_profile(s: S) -> ProfileOut:
        return _profile_out(s)

    @app.put("/runner-profile", responses=problems(409, 422))
    def put_runner_profile(body: ProfileValidation, s: S) -> ProfileOut:
        """« Valider mon profil » : profile and pace threshold together, once (FR-2)."""
        runner_profile.validate_profile(
            s.store,
            s.clock,
            s.current_athlete(),
            _domain_profile(body),
            body.threshold_s_per_km,
        )
        return _profile_out(s)

    @app.put("/runner-profile/details", responses=problems(409, 422))
    def put_runner_profile_details(body: ProfileFields, s: S) -> ProfileOut:
        """Availability, injuries… without validating the profile again (FR-3)."""
        runner_profile.update_profile(
            s.store, s.clock, s.current_athlete(), _domain_profile(body)
        )
        return _profile_out(s)

    @app.get("/pace-threshold")
    def get_pace_threshold(s: S) -> ThresholdOut:
        return _threshold_out(s)

    @app.post("/pace-threshold/corrections", responses=problems(409, 422))
    def post_pace_threshold_correction(body: Correction, s: S) -> ThresholdOut:
        """« Corriger » : in force at once, reason « Corrigé par toi » (FR-23)."""
        athlete_id = s.current_athlete()
        if threshold.correct_threshold(s.store, s.clock, athlete_id, body.s_per_km):
            # The active Plan's Séances from tomorrow take the new paces (AR53).
            s.jobs().request_publication(athlete_id)
        return _threshold_out(s)

    app.include_router(plans_router)
    app.include_router(runs_router)
    app.include_router(proposals_router)
    return app
