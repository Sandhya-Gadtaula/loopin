"""One error shape for the whole API:
{"error": {"code": "...", "message": "...", "fields": {"email": "..."}}}
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

log = logging.getLogger("loopin")


class AppError(Exception):
    def __init__(self, status: int, code: str, message: str, fields: dict | None = None):
        self.status, self.code, self.message, self.fields = status, code, message, fields or {}


def error_response(status: int, code: str, message: str, fields: dict | None = None) -> JSONResponse:
    return JSONResponse(
        {"error": {"code": code, "message": message, "fields": fields or {}}}, status_code=status
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(_: Request, exc: AppError):
        return error_response(exc.status, exc.code, exc.message, exc.fields)

    @app.exception_handler(RequestValidationError)
    def handle_validation(_: Request, exc: RequestValidationError):
        fields = {}
        for err in exc.errors():
            name = str(err["loc"][-1])
            fields[name] = err["msg"].removeprefix("Value error, ")
        # Never echo the submitted values back: they can contain passwords.
        return error_response(422, "validation_error", "Check the highlighted fields.", fields)

    @app.exception_handler(HTTPException)
    def handle_http(_: Request, exc: HTTPException):
        return error_response(exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(Exception)
    def handle_unexpected(request: Request, exc: Exception):
        log.error("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        return error_response(500, "server_error", "Something went wrong on our side. Try again.")
