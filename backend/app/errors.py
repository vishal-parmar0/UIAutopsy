"""Unified JSON error envelope and FastAPI exception handlers."""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("uiautopsy")

STATUS_CODE_MAP: dict[int, str] = {
    400: "bad_input",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    413: "file_too_large",
    422: "invalid_data",
    429: "rate_limited",
    500: "internal_error",
    503: "service_unavailable",
}


class ApiErrorException(HTTPException):
    """HTTPException carrying an explicit machine-readable error code."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(status_code=status_code, detail=(code, message))


def error_response(status_code: int, code: str, message: str) -> JSONResponse:
    """Build the standardized UIAutopsy JSON error payload."""
    return JSONResponse(
        status_code=status_code,
        content={"error": {"code": code, "message": message}},
    )


def _extract_code_and_message(status_code: int, detail: Any) -> tuple[str, str]:
    default_code = STATUS_CODE_MAP.get(status_code, "request_error")
    if isinstance(detail, tuple) and len(detail) == 2:
        code, message = detail
        return str(code), str(message)
    if isinstance(detail, dict) and "code" in detail and "message" in detail:
        return str(detail["code"]), str(detail["message"])
    if isinstance(detail, str) and detail.strip():
        return default_code, detail
    return default_code, "Request could not be completed."


def _format_validation_message(exc: RequestValidationError) -> str:
    errors = exc.errors()
    if not errors:
        return "Invalid request payload."
    first = errors[0]
    loc = ".".join(str(part) for part in first.get("loc", ()) if part != "body")
    msg = str(first.get("msg", "Invalid value."))
    return f"{loc}: {msg}" if loc else msg


def register_exception_handlers(app: FastAPI) -> None:
    """Register global handlers normalizing all API errors to one envelope."""

    @app.exception_handler(ApiErrorException)
    async def handle_api_error(_request: Request, exc: ApiErrorException) -> JSONResponse:
        return error_response(exc.status_code, exc.code, exc.message)

    @app.exception_handler(HTTPException)
    async def handle_http_exception(_request: Request, exc: HTTPException) -> JSONResponse:
        code, message = _extract_code_and_message(exc.status_code, exc.detail)
        return error_response(exc.status_code, code, message)

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return error_response(422, "invalid_data", _format_validation_message(exc))

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(_request: Request, exc: Exception) -> JSONResponse:
        # Log class and message server-side without exposing internals to clients.
        logger.error("Unhandled server error (%s)", type(exc).__name__)
        return error_response(
            500,
            "internal_error",
            "An unexpected server error occurred.",
        )
