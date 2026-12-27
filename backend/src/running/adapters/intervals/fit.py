"""Read the steps of a planned-workout FIT file, as a watch would receive them."""

from dataclasses import dataclass

from garmin_fit_sdk import Decoder, Stream


@dataclass(frozen=True)
class FitStep:
    intensity: str | None
    duration: str  # "900 s", "1000 m" or "repeat"
    target: str  # "pace 270-280 s/km", "hr 120-149 bpm", "none" or "x5"


def planned_steps(content: bytes) -> list[FitStep]:
    messages, errors = Decoder(Stream.from_byte_array(bytearray(content))).read()
    if errors:
        raise ValueError(f"unreadable FIT file: {errors}")
    return [_step(raw) for raw in messages.get("workout_step_mesgs", [])]


def _step(raw: dict) -> FitStep:
    kind = raw.get("duration_type")
    if kind == "repeat_until_steps_cmplt":
        return FitStep(None, "repeat", f"x{raw.get('repeat_steps')}")
    if kind == "distance":
        duration = f"{raw.get('duration_distance', 0):.0f} m"
    else:
        duration = f"{raw.get('duration_time', 0):.0f} s"
    return FitStep(raw.get("intensity"), duration, _target(raw))


def _target(raw: dict) -> str:
    match raw.get("target_type"):
        case "speed":
            # FIT speeds in m/s: the fast end is the high speed.
            slow, fast = raw["custom_target_speed_low"], raw["custom_target_speed_high"]
            return f"pace {round(1000 / fast)}-{round(1000 / slow)} s/km"
        case "heart_rate":
            # Above 100, FIT heart rates are bpm + 100; below, a percentage of max.
            low = raw["custom_target_heart_rate_low"]
            high = raw["custom_target_heart_rate_high"]
            if low > 100:
                return f"hr {low - 100}-{high - 100} bpm"
            return f"hr {low}-{high} %max"
        case _:
            return "none"
