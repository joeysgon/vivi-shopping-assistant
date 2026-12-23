"""Keeps the dashboard private to this computer.

Every request must come from a local Host, and if it has an Origin header
(browsers add it for requests started by web pages) that must be local too.
This stops other websites open in your browser from talking to the app.
"""

from urllib.parse import urlparse

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from shopping_agent import texts

# "testserver" is the host name FastAPI's TestClient uses in tests.
ALLOWED_HOSTS = ("127.0.0.1", "localhost", "testserver")


def _hostname(value: str) -> str | None:
    """Host name part of "host:port" or of a full URL like "http://host:port"."""
    try:
        if "://" not in value:
            value = "//" + value
        return urlparse(value).hostname
    except ValueError:
        return None


class LocalOnlyMiddleware(BaseHTTPMiddleware):
    """Answer 403 unless Host (and Origin, when present) are local."""

    async def dispatch(self, request, call_next):
        host_ok = _hostname(request.headers.get("host", "")) in ALLOWED_HOSTS
        origin = request.headers.get("origin")
        origin_ok = origin is None or _hostname(origin) in ALLOWED_HOSTS
        if not (host_ok and origin_ok):
            return JSONResponse(
                {"error": {"code": "forbidden", "message": texts.FORBIDDEN, "fields": None}},
                status_code=403,
            )
        return await call_next(request)
