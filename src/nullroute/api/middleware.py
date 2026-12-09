"""Security headers, header CR/LF sanitization, and request size guard middleware."""

from __future__ import annotations

from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

MAX_API_BODY_BYTES = 1_048_576  # 1 MiB

CSP_POLICY = (
    "default-src 'self'; "
    "script-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; "
    "connect-src 'self'; "
    "font-src 'self'; "
    "object-src 'none'; "
    "base-uri 'self'; "
    "frame-ancestors 'none'"
)


def sanitize_header_value(value: str) -> str:
    return value.replace("\r", "").replace("\n", "")


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attaches strict security headers and enforces API request body limits."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                if int(content_length) > MAX_API_BODY_BYTES:
                    return Response("Payload Too Large", status_code=413)
            except ValueError:
                return Response("Bad Request", status_code=400)

        response = await call_next(request)
        response.headers["Content-Security-Policy"] = sanitize_header_value(CSP_POLICY)
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
        return response
