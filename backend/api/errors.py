"""One error shape for every failure: {"error": {"code", "message", "request_id"}}."""

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


def error_response(
    status: int, code: str, message: str, request_id: str, **details: object
) -> JSONResponse:
    error = {"code": code, "message": message, "request_id": request_id, **details}
    return JSONResponse({"error": error}, status_code=status)


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)  # noqa: S101 - narrows the type for mypy
    response = error_response(
        exc.status_code, f"http_{exc.status_code}", str(exc.detail), request.state.request_id
    )
    response.headers.update(exc.headers or {})
    return response


async def _validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101 - narrows the type for mypy
    # FastAPI's default response echoes the rejected input, which may be a private message.
    fields = [{"location": e["loc"], "type": e["type"]} for e in exc.errors()]
    return error_response(
        422, "validation_error", "Invalid request", request.state.request_id, fields=fields
    )


def register_error_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
