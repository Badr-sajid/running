"""Tables of the app database, as the migrations create them (Alembic owns them)."""

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Identity,
    Integer,
    MetaData,
    Numeric,
    Table,
    Text,
    Uuid,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

metadata = MetaData()
TS = DateTime(timezone=True)

athlete = Table(
    "athlete",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("first_name", Text),
    Column("created_at", TS, nullable=False),
    Column("updated_at", TS, nullable=False),
)

parameter_set = Table(
    "parameter_set",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("version", Integer, nullable=False),
    Column("values", JSONB, nullable=False),
    Column("created_at", TS, nullable=False),
)

history_import = Table(
    "history_import",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("started_at", TS, nullable=False),
    Column("first_activity_on", Date),
    Column("parameter_set_id", Uuid, ForeignKey("parameter_set.id"), nullable=False),
)

history_batch = Table(
    "history_batch",
    metadata,
    Column("import_id", Uuid, ForeignKey("history_import.id"), primary_key=True),
    Column("seq", Integer, primary_key=True),
    Column("oldest", Date, nullable=False),
    Column("newest", Date, nullable=False),
    Column("status", Text, nullable=False),
    Column("error_code", Text),
    Column("updated_at", TS, nullable=False),
)

pace_threshold = Table(
    "pace_threshold",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("s_per_km", Integer, nullable=False),
    Column("origin", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("reason", Text, nullable=False),
    Column("estimated_on", Date, nullable=False),
    Column("effective_from", Date),
    Column("confirmed_at", TS),
    Column("parameter_set_id", Uuid, ForeignKey("parameter_set.id"), nullable=False),
    Column("created_at", TS, nullable=False),
)

runner_profile = Table(
    "runner_profile",
    metadata,
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), primary_key=True),
    Column("injuries_current", Text, nullable=False),
    Column("injuries_past", Text, nullable=False),
    Column("available_days", ARRAY(Text), nullable=False),
    Column("long_run_day", Text, nullable=False),
    Column("timezone", Text, nullable=False),
    Column("nutrition", JSONB),
    Column("validated_at", TS, nullable=False),
    Column("updated_at", TS, nullable=False),
)

unavailability = Table(
    "unavailability",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("start_on", Date, nullable=False),
    Column("end_on", Date, nullable=False),
    Column("note", Text, nullable=False),
)

sync_status = Table(
    "sync_status",
    metadata,
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), primary_key=True),
    Column("reception_ok", Boolean),  # None: no sync yet, only a publication state
    Column("reception_code", Text),
    Column("last_sync_at", TS),
    Column("updated_at", TS, nullable=False),
    Column("publication_ok", Boolean),
    Column("publication_code", Text),
    Column("last_published_at", TS),
    Column("last_published_workout", Uuid),
)

job_progress = Table(
    "job_progress",
    metadata,
    Column("job_id", BigInteger, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("kind", Text, nullable=False),
    Column("steps_done", Integer, nullable=False),
    Column("steps_total", Integer, nullable=False),
    Column("step", Text),
    Column("error_code", Text),
    Column("updated_at", TS, nullable=False),
)

goal = Table(
    "goal",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("distance_m", Integer, nullable=False),
    Column("time_s", Integer, nullable=False),
    Column("target_on", Date, nullable=False),
    Column("max_sessions_per_week", Integer, nullable=False),
    Column("secondary", ARRAY(Text), nullable=False),
    Column("created_at", TS, nullable=False),
    Column("race", Boolean, nullable=False, server_default="false"),
)

plan = Table(
    "plan",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("goal_id", Uuid, ForeignKey("goal.id"), nullable=False),
    Column("status", Text, nullable=False),
    Column("version", Integer, nullable=False),
    Column("method", Text),
    Column("method_reason", Text),
    Column("rationale", Text),
    Column("pace_threshold_id", Uuid, ForeignKey("pace_threshold.id"), nullable=False),
    Column("parameter_set_id", Uuid, ForeignKey("parameter_set.id"), nullable=False),
    Column("goal_pace_low", Integer, nullable=False),
    Column("goal_pace_high", Integer, nullable=False),
    Column("realistic_time_s", Integer),
    Column("hr_zones", ARRAY(Integer), nullable=False),
    Column("instructions", ARRAY(Text), nullable=False),
    Column("job_id", BigInteger),
    Column("step", Text),
    Column("error_code", Text),
    Column("error_message", Text),
    Column("replaces_id", Uuid, ForeignKey("plan.id")),
    Column("revises_id", Uuid, ForeignKey("plan.id")),
    Column("revises_digest", Text),
    Column("recovery_started_on", Date),
    Column("last_run_before_break_on", Date),
    Column("last_normal_week_start", Date),
    Column("last_normal_week_volume_m", Integer),
    Column("last_normal_week_longest_m", Integer),
    Column("created_at", TS, nullable=False),
    Column("proposed_at", TS),
    Column("activated_at", TS),
    Column("ended_at", TS),
)

workout = Table(
    "workout",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("plan_id", Uuid, ForeignKey("plan.id"), nullable=False),
    Column("day", Date, nullable=False),
    Column("kind", Text, nullable=False),
    Column("intensity_ref", Text, nullable=False),
    Column("volume_amount", Integer, nullable=False),
    Column("volume_unit", Text, nullable=False),
    Column("purpose", Text, nullable=False),
    Column("justification", Text),
    Column("distance_m", Integer, nullable=False),
    Column("duration_s", Integer, nullable=False),
    Column("status", Text, nullable=False),
    Column("snapshot", JSONB, nullable=False),
)

step = Table(
    "step",
    metadata,
    Column("workout_id", Uuid, ForeignKey("workout.id"), primary_key=True),
    Column("seq", Integer, primary_key=True),
    Column("repeat_group", Integer),
    Column("repeat_count", Integer),
    Column("kind", Text, nullable=False),
    Column("intensity_ref", Text, nullable=False),
    Column("pace_low", Integer),
    Column("pace_high", Integer),
    Column("hr_low", Integer),
    Column("hr_high", Integer),
    Column("hr_first_zone", Integer),
    Column("hr_last_zone", Integer),
    Column("duration_s", Integer),
    Column("distance_m", Integer),
)

publication_outbox = Table(
    "publication_outbox",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("workout_id", Uuid, ForeignKey("workout.id"), nullable=False),
    Column("operation", Text, nullable=False),
    Column("created_at", TS, nullable=False),
    Column("sent_at", TS),
    Column("attempts", Integer, nullable=False, server_default="0"),
    Column("error_code", Text),
)

llm_call = Table(
    "llm_call",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("usage", Text, nullable=False),
    Column("model", Text, nullable=False),
    Column("effort", Text, nullable=False),
    Column("attempt", Integer, nullable=False),
    Column("input_tokens", Integer, nullable=False),
    Column("output_tokens", Integer, nullable=False),
    Column("cost_eur", Numeric(10, 6), nullable=False),
    Column("duration_s", Float, nullable=False),
    Column("outcome", Text, nullable=False),
    Column("job_id", BigInteger),
    Column("created_at", TS, nullable=False),
)

run_attachment = Table(
    "run_attachment",
    metadata,
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), primary_key=True),
    Column("icu_activity_id", Text, primary_key=True),
    Column("started_at", DateTime(timezone=False), nullable=False),
    Column("day", Date, nullable=False),
    Column("distance_m", Integer, nullable=False),
    Column("workout_id", Uuid, ForeignKey("workout.id")),
    Column("status", Text, nullable=False),
    Column("reason", Text),
    Column("decided_at", TS, nullable=False),
)

feeling = Table(
    "feeling",
    metadata,
    Column("athlete_id", Uuid, primary_key=True),
    Column("icu_activity_id", Text, primary_key=True),
    Column("value", Text, nullable=False),
    Column("recorded_at", TS, nullable=False),
    ForeignKeyConstraint(
        ["athlete_id", "icu_activity_id"],
        ["run_attachment.athlete_id", "run_attachment.icu_activity_id"],
    ),
)

compliance = Table(
    "compliance",
    metadata,
    Column("athlete_id", Uuid, primary_key=True),
    Column("icu_activity_id", Text, primary_key=True),
    Column("workout_id", Uuid, ForeignKey("workout.id")),
    Column("status", Text, nullable=False),
    Column("code", Text),
    Column("score_pct", Integer),
    Column("respected", Boolean),
    Column("raw_pace", Boolean, nullable=False),
    Column("steps", JSONB, nullable=False),
    Column("parameter_set_id", Uuid, ForeignKey("parameter_set.id"), nullable=False),
    Column("computed_at", TS, nullable=False),
    ForeignKeyConstraint(
        ["athlete_id", "icu_activity_id"],
        ["run_attachment.athlete_id", "run_attachment.icu_activity_id"],
    ),
)

feedback = Table(
    "feedback",
    metadata,
    Column("athlete_id", Uuid, primary_key=True),
    Column("icu_activity_id", Text, primary_key=True),
    Column("status", Text, nullable=False),
    Column("strength", Text),
    Column("improvement", Text),
    Column("consequence", Text),
    Column("failure_cause", Text),
    Column("relaunch_count", Integer, nullable=False),
    Column("job_id", BigInteger),
    Column("parameter_set_id", Uuid, ForeignKey("parameter_set.id")),
    Column("updated_at", TS, nullable=False),
    ForeignKeyConstraint(
        ["athlete_id", "icu_activity_id"],
        ["run_attachment.athlete_id", "run_attachment.icu_activity_id"],
    ),
)

run_note = Table(
    "run_note",
    metadata,
    Column("athlete_id", Uuid, primary_key=True),
    Column("icu_activity_id", Text, primary_key=True),
    Column("text", Text, nullable=False),
    Column("updated_at", TS, nullable=False),
    ForeignKeyConstraint(
        ["athlete_id", "icu_activity_id"],
        ["run_attachment.athlete_id", "run_attachment.icu_activity_id"],
    ),
)


chore_run = Table(
    "chore_run",
    metadata,
    Column("id", BigInteger, Identity(), primary_key=True),
    Column("chore", Text, nullable=False),
    Column("started_at", TS, nullable=False),
    Column("finished_at", TS, nullable=False),
    Column("ok", Boolean, nullable=False),
    Column("cause", Text),
)

proposal = Table(
    "proposal",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("plan_id", Uuid, ForeignKey("plan.id")),
    Column("kind", Text, nullable=False),
    Column("status", Text, nullable=False),
    Column("payload", JSONB, nullable=False),
    Column("proposed_on", Date, nullable=False),
    Column("created_at", TS, nullable=False),
    Column("base_plan_version", Integer),
    Column("dismissed_at", TS),
    Column("decided_at", TS),
)

plan_review = Table(
    "plan_review",
    metadata,
    Column("plan_id", Uuid, ForeignKey("plan.id"), primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("body", JSONB, nullable=False),
    Column("computed_at", TS, nullable=False),
)

overload_episode = Table(
    "overload_episode",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("triggered_on", Date, nullable=False),
    Column("ended_on", Date),
    Column("hard_runs", JSONB, nullable=False),
    Column("measured", JSONB, nullable=False),
    Column("proposal_id", Uuid, ForeignKey("proposal.id")),
    Column("parameter_set_id", Uuid, ForeignKey("parameter_set.id"), nullable=False),
    Column("created_at", TS, nullable=False),
)

calibration_episode = Table(
    "calibration_episode",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("athlete_id", Uuid, ForeignKey("athlete.id"), nullable=False),
    Column("starts_on", Date, nullable=False),
    Column("ends_on", Date, nullable=False),
    Column("kind", Text, nullable=False),
    Column("created_at", TS, nullable=False),
)
