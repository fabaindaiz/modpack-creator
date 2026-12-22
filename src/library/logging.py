"""Structured logs (i-7985ee-90f944): one JSON object per line, with the id of the request being
served, so a request can be followed from the proxy to every line it caused."""
import json
import logging
import re
import time
import traceback
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any, Callable, Optional
from uuid import uuid4
from starlette.responses import PlainTextResponse, Response
from starlette.types import ASGIApp, Message, Receive, Scope, Send

_request_id: ContextVar[Optional[str]] = ContextVar("request_id", default=None)
# An incoming id (the proxy's) is logged beside ours only if it cannot break a log line (i-7985ee-7e0de9).
SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")
# LogRecord's own attributes; anything else on a record is an `extra` field, logged as is.
_RECORD_FIELDS = set(vars(logging.LogRecord("", 0, "", 0, "", None, None))) | {"message", "asctime", "color_message"}

def request_id() -> Optional[str]:
    """The id of the request being served, or None outside a request."""
    return _request_id.get()

class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id(),
        }
        line.update({k: v for k, v in vars(record).items() if k not in _RECORD_FIELDS})
        if record.exc_info:
            line["exception"] = "".join(traceback.format_exception(*record.exc_info))
        return json.dumps(line, default=str, ensure_ascii=False)

def configure_logging(level: str = "INFO") -> None:
    """JSON on stderr for the app's loggers and uvicorn's. Uvicorn's access log is replaced by
    the request line of RequestIdMiddleware (run uvicorn with --no-access-log)."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
    # Python warnings (a deprecated library, say) as JSON lines too, not loose text on stderr.
    logging.captureWarnings(True)
    for name in ("uvicorn", "uvicorn.error"):
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
    access = logging.getLogger("uvicorn.access")
    access.handlers = []
    access.propagate = False

class RequestIdMiddleware:
    """Gives every HTTP request an id (always a new one; a safe incoming X-Request-ID is logged beside it), returns
    it in the response, and logs one line per request: method, path, status and duration. The
    query string is left out: it can carry login data. `on_finish`, when given, is told of every
    request as it ends (scope, status, duration in ms, the exception the app raised or None): the
    diagnostics (O7) record it. It must not block; if it raises, the request is not affected."""
    def __init__(self, app: ASGIApp,
                 on_finish: Optional[Callable[[Scope, int, float, Optional[BaseException]], None]] = None,
                 error_response: Optional[Callable[[Scope, BaseException], Response]] = None) -> None:
        self.app = app
        self.on_finish = on_finish
        # The answer to an exception no handler answered (`src.exceptions.unexpected_error_response`: JSON with its
        # type on /v1, d-7985ee-4a7337); plain text without it.
        self.error_response = error_response
        self.logger = logging.getLogger("modpack.request")

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        # Always minted here: an operator finds an error by this id, so a client never chooses it (i-7985ee-7e0de9).
        # A safe incoming one (the proxy's) goes beside it in the request's log line, to match the proxy's log.
        incoming = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        upstream = {"upstream_request_id": incoming} if SAFE_ID.match(incoming) else {}
        rid = uuid4().hex
        token = _request_id.set(rid)
        status = 500
        start = time.perf_counter()

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                message["headers"] = [*message.get("headers", []), (b"x-request-id", rid.encode())]
            await send(message)

        started = False
        error: Optional[BaseException] = None

        async def send_tracked(message: Message) -> None:
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send_with_id(message)

        try:
            await self.app(scope, receive, send_tracked)
        except Exception as raised:
            error = raised
            # Answer the 500 here, with the id, so the panel can show it; Starlette's error
            # middleware, outside this one, sees the response started and only re-raises.
            if not started:
                # Sent from here, outside `SecurityHeadersMiddleware`: it carries the headers itself.
                from src.library.web_security import SECURITY_HEADERS

                answer: Response = PlainTextResponse("Internal Server Error", status_code=500,
                                                     headers=dict(SECURITY_HEADERS))
                if self.error_response is not None:
                    try:
                        answer = self.error_response(scope, raised)
                    except Exception:
                        self.logger.warning("building the error's answer failed", exc_info=True)
                await answer(scope, receive, send_with_id)
            raise
        finally:
            duration_ms = (time.perf_counter() - start) * 1000
            self.logger.info("request", extra={
                "method": scope["method"], "path": scope["path"], "status": status,
                "duration_ms": round(duration_ms, 2), **upstream})
            if self.on_finish is not None:
                try:
                    self.on_finish(scope, status, duration_ms, error)
                except Exception:
                    self.logger.warning("recording the request's diagnostics failed", exc_info=True)
            _request_id.reset(token)
