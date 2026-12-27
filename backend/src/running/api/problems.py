"""Errors as RFC 9457 problem details, each with a stable `code` (AD-18)."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from running.application.ports.source import SourceFailure
from running.application.runner_profile import (
    ProfileAlreadyValidated,
    ProfileNotValidated,
)
from running.application.threshold import ThresholdBeforeProfile
from running.domain.athlete import InvalidFirstName
from running.domain.pace_threshold import ImplausibleThreshold
from running.domain.runner_profile import InvalidProfile

MEDIA_TYPE = "application/problem+json"


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    code: str
    detail: str | None = None


# `model` registers the schema; the problem media type is the one actually sent.
_PROBLEM_SCHEMA = {"schema": {"$ref": "#/components/schemas/Problem"}}


def problems(*statuses: int) -> dict[int | str, dict[str, object]]:
    return {
        status: {"model": Problem, "content": {MEDIA_TYPE: _PROBLEM_SCHEMA}}
        for status in statuses
    }


PROBLEM_RESPONSES = problems(422)

# Refusals of the domain and use cases: (exception, HTTP status, title).
_REFUSALS: list[tuple[type[Exception], int, str]] = [
    (InvalidFirstName, 422, "Invalid first name"),
    (InvalidProfile, 422, "Invalid runner profile"),
    (ImplausibleThreshold, 422, "Pace threshold out of range"),
    (ProfileAlreadyValidated, 409, "Runner profile already validated"),
    (ProfileNotValidated, 409, "Runner profile not validated yet"),
    (ThresholdBeforeProfile, 409, "Runner profile not validated yet"),
    (SourceFailure, 502, "intervals.icu could not be read"),
]


def problem(
    status: int, code: str, title: str, detail: str | None = None
) -> JSONResponse:
    body = Problem(title=title, status=status, code=code, detail=detail)
    return JSONResponse(body.model_dump(), status_code=status, media_type=MEDIA_TYPE)


def add_problem_handlers(app: FastAPI) -> None:
    @app.exception_handler(RequestValidationError)
    def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
        fields = ", ".join(".".join(map(str, e["loc"])) for e in error.errors())
        return problem(422, "VALIDATION_ERROR", "Invalid request", fields)

    for kind, status, title in _REFUSALS:

        def refused(
            _: Request, error: Exception, status=status, title=title
        ) -> JSONResponse:
            # The code only: a source error message may name a URL, never shown.
            return problem(status, getattr(error, "code"), title)

        app.add_exception_handler(kind, refused)
