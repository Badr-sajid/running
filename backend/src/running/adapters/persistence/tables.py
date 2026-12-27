"""Tables of the app database, as the migrations create them (Alembic owns them)."""

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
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
    Column("reception_ok", Boolean, nullable=False),
    Column("reception_code", Text),
    Column("last_sync_at", TS),
    Column("updated_at", TS, nullable=False),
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
