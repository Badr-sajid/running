"""Errors as RFC 9457 problem details, each with a stable `code` (AD-18)."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from running.application.feedback import FeedbackError
from running.application.feelings import FeelingError
from running.application.notes import NoteError
from running.application.plans import PlanError
from running.application.ports.source import SourceFailure
from running.application.publication import PublicationDisabled
from running.application.review import ReviewError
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
    # Values the screen needs with the refusal, such as the first possible day.
    data: dict[str, str] | None = None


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
    (PublicationDisabled, 409, "Publication disabled"),
]

# PlanError codes that are not a 409 conflict with the current state.
_PLAN_STATUS = {
    "GOAL_INVALID": 422,
    "GOAL_TOO_SOON": 422,
    "INSTRUCTION_EMPTY": 422,
    "INSTRUCTION_TOO_LONG": 422,
    "EDIT_INVALID": 422,
    "GOAL_NOT_FOUND": 404,
    "PLAN_NOT_FOUND": 404,
    "WORKOUT_NOT_FOUND": 404,
    "PROPOSAL_NOT_FOUND": 404,
}


def problem(
    status: int,
    code: str,
    title: str,
    detail: str | None = None,
    data: dict[str, str] | None = None,
) -> JSONResponse:
    body = Problem(title=title, status=status, code=code, detail=detail, data=data)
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

    @app.exception_handler(FeelingError)
    def feeling_refused(_: Request, error: FeelingError) -> JSONResponse:
        status = 404 if error.code == "RUN_NOT_FOUND" else 409
        return problem(status, error.code, "Feeling refused", error.message)

    @app.exception_handler(FeedbackError)
    def feedback_refused(_: Request, error: FeedbackError) -> JSONResponse:
        status = 404 if error.code == "RUN_NOT_FOUND" else 409
        return problem(status, error.code, "Feedback refused", error.message)

    @app.exception_handler(NoteError)
    def note_refused(_: Request, error: NoteError) -> JSONResponse:
        status = 404 if error.code == "RUN_NOT_FOUND" else 422
        return problem(status, error.code, "Note refused", error.message)

    @app.exception_handler(ReviewError)
    def review_refused(_: Request, error: ReviewError) -> JSONResponse:
        status = 404 if error.code == "PLAN_NOT_FOUND" else 409
        data = {"pending": ",".join(error.pending)} if error.pending else None
        return problem(status, error.code, "Review refused", str(error), data)

    @app.exception_handler(PlanError)
    def plan_refused(_: Request, error: PlanError) -> JSONResponse:
        # The message is written for the athlete, in French: shown as is.
        status = _PLAN_STATUS.get(error.code, 409)
        data = {k: str(v) for k, v in error.detail.items() if v is not None}
        return problem(
            status, error.code, "Plan refused", error.message or None, data or None
        )
