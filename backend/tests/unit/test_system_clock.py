from datetime import UTC

from running.adapters.clock.system import SystemClock
from running.application.ports.clock import Clock


def test_system_clock_returns_utc_instant() -> None:
    clock: Clock = SystemClock()

    assert clock.now().tzinfo is UTC