"""Errors of the API, in the format of RFC 9457 (application/problem+json)."""

import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError
from starlette.exceptions import HTTPException

from .schemas import Problem

log = logging.getLogger(__name__)


class ApiError(Exception):
    """`code` is stable, for programs. `detail` is for people."""

    def __init__(self, status: int, code: str, detail: str, errors: list[str] | None = None):
        super().__init__(detail)
        self.status, self.code, self.detail, self.errors = status, code, detail, errors


class NotFound(ApiError):
    """Also for what the caller cannot see: nothing must say that it exists."""

    def __init__(self):
        super().__init__(404, "not_found", "It does not exist, or you do not have access to it.")


DESCRIPTIONS = {
    401: "Log in is needed, or the credentials are not valid",
    402: "No key to pay with, or not enough budget",
    403: "Not allowed for this account, or registration closed",
    404: "It does not exist, or the caller cannot see it",
    409: "The name is taken, or the state does not allow it",
    413: "File too large",
    422: "Invalid input, with the list of errors",
    429: "Too many attempts. Try again later",
    503: "The model provider does not answer. Try again later",
}


def responses(*statuses: int) -> dict:
    """The errors of an operation, for its contract."""
    return {s: {"description": DESCRIPTIONS[s], "model": Problem} for s in statuses}


def problem(status: int, code: str, detail: str | None = None, errors: list[str] | None = None) -> JSONResponse:
    body = Problem(
        type="about:blank", title=HTTPStatus(status).phrase, status=status, code=code, detail=detail, errors=errors
    )
    return JSONResponse(
        body.model_dump(by_alias=True, exclude_none=True), status, media_type="application/problem+json"
    )


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    def _api_error(request: Request, exc: ApiError) -> JSONResponse:
        return problem(exc.status, exc.code, exc.detail, exc.errors)

    @app.exception_handler(RequestValidationError)
    def _invalid(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Only the place and the reason. The value could be a password or a key.
        errors = [f"{'.'.join(str(p) for p in e['loc'][1:]) or e['loc'][0]}: {e['msg']}" for e in exc.errors()]
        return problem(422, "invalid_input", "The input is not valid.", errors)

    @app.exception_handler(HTTPException)
    def _http(request: Request, exc: HTTPException) -> JSONResponse:
        code = "too_large" if exc.status_code == 413 else HTTPStatus(exc.status_code).name.lower()
        response = problem(exc.status_code, code, str(exc.detail))
        response.headers.update(exc.headers or {})
        return response

    @app.exception_handler(DataError)
    def _not_storable(request: Request, exc: DataError) -> JSONResponse:
        # A null character in a text, or a number that is too large for PostgreSQL.
        log.warning("Value refused by the database in %s %s", request.method, request.url.path)
        return problem(422, "invalid_input", "The input has a character or a number that is not valid.")

    @app.exception_handler(Exception)
    def _fault(request: Request, exc: Exception) -> JSONResponse:
        log.error("Fault in %s %s", request.method, request.url.path, exc_info=exc)
        return problem(500, "internal", "Something failed in the service.")
