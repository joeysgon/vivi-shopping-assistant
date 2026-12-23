"""One error shape for the whole API: {"error": {"code", "message", "fields"}}."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from shopping_agent import texts
from shopping_agent.jsonio import JsonFileError
from shopping_agent.purchase_store import PurchaseFileError
from shopping_agent.report_store import ReportFileError
from shopping_agent.wishlist_store import WishlistFileError


def error_response(status: int, code: str, message: str, fields: dict | None = None):
    """Build a JSON error answer with the standard shape."""
    body = {"error": {"code": code, "message": message, "fields": fields}}
    return JSONResponse(body, status_code=status)


async def _validation_handler(_request, exc: RequestValidationError):
    # Name each invalid field (last part of its location) with a short reason.
    fields = {}
    for problem in exc.errors():
        name = str(problem["loc"][-1]) if problem.get("loc") else "request"
        fields[name] = problem.get("msg", "invalid")
    return error_response(422, "invalid_request", texts.INVALID_REQUEST, fields)


async def _data_file_handler(_request, exc: Exception):
    # The file is never changed; we only report the problem.
    message = texts.DATA_FILE_ERROR.format(detail=str(exc))
    return error_response(500, "data_file_error", message)


def register_error_handlers(app: FastAPI) -> None:
    """Attach the handlers to the app."""
    app.add_exception_handler(RequestValidationError, _validation_handler)
    for kind in (WishlistFileError, ReportFileError, PurchaseFileError, JsonFileError):
        app.add_exception_handler(kind, _data_file_handler)
