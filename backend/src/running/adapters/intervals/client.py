"""HTTP access to intervals.icu with a personal API key, shared by every adapter.

Every call goes through one rate limiter and one retry loop (AD-15): at most about
8 requests per second, and a growing wait after a 429, a 5xx or a network error.
Only idempotent calls go through it, so retrying is safe.
"""

import time
from collections.abc import Callable
from typing import Any

import httpx2

BASE_URL = "https://intervals.icu/api/v1"


class IntervalsUnavailable(Exception):
    """intervals.icu refused the request, or kept failing after the retries.

    `status` is the last HTTP status, None after network errors only.
    """

    def __init__(self, message: str, status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class RateLimiter:
    """Spaces requests at least `interval_s` apart: 0.125 s is 8 requests per second."""

    def __init__(
        self,
        interval_s: float = 0.125,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._interval_s = interval_s
        self._monotonic = monotonic
        self._sleep = sleep
        self._next_at = 0.0

    def wait(self) -> None:
        now = self._monotonic()
        if now < self._next_at:
            self._sleep(self._next_at - now)
            now = self._next_at
        self._next_at = now + self._interval_s


class IntervalsClient:
    def __init__(
        self,
        api_key: str,
        athlete_id: str = "0",
        *,
        transport: httpx2.BaseTransport | None = None,
        limiter: RateLimiter | None = None,
        sleep: Callable[[float], None] = time.sleep,
        max_attempts: int = 5,
        first_wait_s: float = 0.5,
        max_wait_s: float = 60.0,
    ) -> None:
        self.athlete_id = athlete_id
        self._http = httpx2.Client(
            base_url=BASE_URL,
            auth=httpx2.BasicAuth("API_KEY", api_key),
            headers={"User-Agent": "running/0.1"},
            timeout=30.0,
            transport=transport,
        )
        self._limiter = limiter or RateLimiter()
        self._sleep = sleep
        self._max_attempts = max_attempts
        self._first_wait_s = first_wait_s
        self._max_wait_s = max_wait_s

    def close(self) -> None:
        self._http.close()

    def athlete(self, path: str = "") -> str:
        """The path of the athlete's resources, e.g. athlete("/events")."""
        return f"/athlete/{self.athlete_id}{path}"

    def request(self, method: str, path: str, **kwargs: Any) -> httpx2.Response:
        for attempt in range(1, self._max_attempts + 1):
            self._limiter.wait()
            response: httpx2.Response | None = None
            try:
                response = self._http.request(method, path, **kwargs)
            except httpx2.TransportError:
                pass  # network trouble: retried like a 5xx
            else:
                if not _retryable(response.status_code):
                    if response.is_error:
                        raise IntervalsUnavailable(
                            f"intervals.icu answered {response.status_code}"
                            f" to {method} {path}",
                            response.status_code,
                        )
                    return response
            if attempt == self._max_attempts:
                break
            wait_s = self._first_wait_s * 2 ** (attempt - 1)
            retry_after = _retry_after_s(response)
            if retry_after is not None:
                wait_s = max(wait_s, retry_after)
            if wait_s > self._max_wait_s:
                break
            self._sleep(wait_s)
        raise IntervalsUnavailable(
            f"intervals.icu kept failing on {method} {path}",
            response.status_code if response is not None else None,
        )


def _retryable(status: int) -> bool:
    return status == 429 or status >= 500


def _retry_after_s(response: httpx2.Response | None) -> float | None:
    """Seconds from a Retry-After header; an HTTP date is ignored."""
    if response is None:
        return None
    value = response.headers.get("retry-after", "")
    return float(value) if value.isdigit() else None
