import logging
import time
import uuid

from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from backend.api.errors import error_response

logger = logging.getLogger("backend.request")


class RequestContextMiddleware:
    """Adds a request ID and safe headers, logs metadata only, and contains crashes."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid.uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        started_at = time.perf_counter()
        status: int | None = None

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers.setdefault("Cache-Control", "no-store")
            await send(message)

        try:
            await self.app(scope, receive, send_with_headers)
        except Exception:
            logger.exception("Unhandled error", extra={"request_id": request_id})
            if status is not None:
                # Too late for an error response: abort without repeating the original message.
                raise RuntimeError("Response aborted after an unhandled error") from None
            response = error_response(
                500, "internal_error", "Something went wrong on our side", request_id
            )
            await response(scope, receive, send_with_headers)
        finally:
            # The route template, never the raw URL: paths and queries can hold private data.
            route = getattr(scope.get("route"), "path", "unmatched")
            logger.info(
                "Request handled",
                extra={
                    "request_id": request_id,
                    "method": scope["method"],
                    "route": route,
                    "status": status,
                    "duration_ms": round((time.perf_counter() - started_at) * 1000, 1),
                },
            )
