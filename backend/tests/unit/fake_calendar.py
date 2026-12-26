from uuid import UUID

from running.domain.workout import Workout


class InMemoryCalendar:
    """A Calendar kept in a dict, for tests that must not reach intervals.icu."""

    def __init__(self) -> None:
        self.workouts: dict[UUID, Workout] = {}

    def upsert(self, workout: Workout) -> None:
        self.workouts[workout.id] = workout

    def delete(self, workout_id: UUID) -> None:
        self.workouts.pop(workout_id, None)

    def get(self, workout_id: UUID) -> Workout | None:
        return self.workouts.get(workout_id)
