"""One error format for the whole API (see docs/API_CONVENTIONS.md).

Every error the API sends looks like this:

    {"error": {"code": "service_not_found", "message": "Service 5 was not found."}}

`code` is a short machine-readable word the Angular app can switch on.
`message` is plain English for people. Validation errors also carry `details`.

In an endpoint, raise ApiError (or one of the helpers below) instead of HTTPException:

    raise not_found("service_not_found", f"Service {service_id} was not found.")
"""
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("athwelalk")

# Codes for errors that FastAPI itself raises (unknown URL, wrong method, ...).
HTTP_ERROR_CODES = {
    400: "bad_request",
    401: "unauthorized",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    402: "payment_required",
    409: "conflict",
    413: "payload_too_large",
    422: "validation_error",
    429: "too_many_requests",
    501: "not_implemented",
    503: "service_unavailable",
}


class ApiError(Exception):
    """An error the client should see, with its HTTP status and a stable code."""

    def __init__(self, status_code: int, code: str, message: str, details: list | None = None):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details


def bad_request(code: str, message: str, details: list | None = None) -> ApiError:
    return ApiError(400, code, message, details)


def not_found(code: str, message: str) -> ApiError:
    return ApiError(404, code, message)


def not_implemented(feature: str) -> ApiError:
    return ApiError(501, "not_implemented", f"{feature} is planned but not built yet.")


def error_body(code: str, message: str, details: list | None = None) -> dict:
    error: dict = {"code": code, "message": message}
    if details:
        error["details"] = details
    return {"error": error}


def register_error_handlers(app: FastAPI) -> None:
    """Call once in main.py. Makes every error use the format above."""

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError):
        return JSONResponse(error_body(exc.code, exc.message, exc.details), status_code=exc.status_code)

    @app.exception_handler(StarletteHTTPException)
    async def handle_http_error(request: Request, exc: StarletteHTTPException):
        code = HTTP_ERROR_CODES.get(exc.status_code, "http_error")
        message = exc.detail if isinstance(exc.detail, str) else code.replace("_", " ").capitalize()
        return JSONResponse(error_body(code, message), status_code=exc.status_code,
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(request: Request, exc: RequestValidationError):
        details = [
            {"field": ".".join(str(part) for part in err["loc"]), "message": err["msg"]}
            for err in exc.errors()
        ]
        return JSONResponse(
            error_body("validation_error", "The request is not valid.", details), status_code=422
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception):
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            error_body("server_error", "Something went wrong on the server."), status_code=500
        )
