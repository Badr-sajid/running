"""What every Calendar must do.

A test class inherits CalendarContract and provides a `calendar` fixture.
"""

from dataclasses import replace
from datetime import date
from uuid import UUID

from running.application.ports.calendar import Calendar
from running.domain.workout import HrZones, PaceRange, Repeat, Step, StepKind, Workout

TEST_WORKOUT = Workout(
    id=UUID("0194f3a0-0000-7000-8000-000000000001"),
    day=date(2027, 1, 5),
    name="Séance de test",
    blocks=(
        Step(kind=StepKind.WARMUP, target=HrZones(2, 2), duration_s=900),
        Repeat(
            count=5,
            steps=(
                Step(kind=StepKind.ACTIVE, target=PaceRange(270, 280), distance_m=1000),
                Step(kind=StepKind.RECOVERY, target=HrZones(1, 1), duration_s=120),
            ),
        ),
        Step(kind=StepKind.COOLDOWN, target=HrZones(1, 1), duration_s=600),
    ),
)

OTHER_WORKOUT = replace(
    TEST_WORKOUT, id=UUID("0194f3a0-0000-7000-8000-000000000002"), name="Autre"
)


class CalendarContract:
    def test_unpublished_workout_is_absent(self, calendar: Calendar) -> None:
        assert calendar.get(TEST_WORKOUT.id) is None

    def test_published_workout_reads_back_identical(self, calendar: Calendar) -> None:
        calendar.upsert(TEST_WORKOUT)

        assert calendar.get(TEST_WORKOUT.id) == TEST_WORKOUT

    def test_republished_edited_and_moved_workout_keeps_latest_version(
        self, calendar: Calendar
    ) -> None:
        edited = replace(TEST_WORKOUT, name="Séance de test modifiée")
        moved = replace(edited, day=date(2027, 1, 7))

        calendar.upsert(TEST_WORKOUT)
        calendar.upsert(TEST_WORKOUT)
        calendar.upsert(edited)
        calendar.upsert(moved)

        assert calendar.get(TEST_WORKOUT.id) == moved

    def test_deleted_workout_disappears(self, calendar: Calendar) -> None:
        calendar.upsert(TEST_WORKOUT)

        calendar.delete(TEST_WORKOUT.id)

        assert calendar.get(TEST_WORKOUT.id) is None

    def test_deleting_an_absent_workout_does_nothing(self, calendar: Calendar) -> None:
        calendar.delete(TEST_WORKOUT.id)

        assert calendar.get(TEST_WORKOUT.id) is None

    def test_delete_leaves_other_workouts_alone(self, calendar: Calendar) -> None:
        calendar.upsert(TEST_WORKOUT)
        calendar.upsert(OTHER_WORKOUT)

        calendar.delete(TEST_WORKOUT.id)

        assert calendar.get(OTHER_WORKOUT.id) == OTHER_WORKOUT
