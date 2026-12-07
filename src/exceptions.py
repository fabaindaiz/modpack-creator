"""The API's errors. Each one answers `{"detail": ..., "code": ...}` (d-7985ee-ca8f3c): `detail` is the text it
always had, and `code` a short word a script can branch on, the error's own or its status's. `add_error_handlers`
installs the handlers that write that shape, also for the errors FastAPI and Starlette raise themselves."""
import logging
import math as _math
from typing import Any, Optional
from typing import ClassVar as _ClassVar
from fastapi import HTTPException, status
# Private names: half the code base does `from src.exceptions import *`, and these must not leak into it.
from fastapi import FastAPI as _FastAPI, Request as _Request
from fastapi.encoders import jsonable_encoder as _jsonable_encoder
from fastapi.exceptions import RequestValidationError as _RequestValidationError
from fastapi.utils import is_body_allowed_for_status_code as _is_body_allowed_for_status_code
from starlette.exceptions import HTTPException as _StarletteHTTPException
from starlette.responses import JSONResponse as _JSONResponse, Response as _Response
from src.library.resolution import Lock

logger = logging.getLogger("ExceptionsLogger")

# The code of an error that names none: its status's. An unknown status is "error".
STATUS_CODES: dict[int, str] = {
    400: "bad_request",
    401: "not_authenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
    408: "request_timeout",
    409: "conflict",
    413: "content_too_large",
    422: "unprocessable",
    429: "too_many_requests",
    500: "internal_error",
    501: "not_implemented",
    502: "bad_gateway",
    503: "unavailable",
    504: "gateway_timeout",
}
# A request that fails FastAPI's validation (its detail is FastAPI's list of errors).
INVALID_REQUEST = "invalid_request"
# The `Retry-After` of a 429 that does not know the wait: the Modrinth limiter's pause for a bare 429
# (`BARE_429_PAUSE`, which this module cannot import without a cycle; tests/test_api_key_rate.py keeps them equal).
RETRY_AFTER_UNKNOWN = 2


class ApiError(HTTPException):
    """An error of this API: the status is the class's `STATUS`, the code its `code` unless one is given."""
    STATUS: _ClassVar[int]
    code: str = "error"

    def __init__(self, detail: Optional[str] = None, *, code: Optional[str] = None,
                 headers: Optional[dict[str, str]] = None):
        super().__init__(self.STATUS, detail, headers)
        if code is not None:
            self.code = code


def error_code(error: _StarletteHTTPException) -> str:
    """The `code` of an error: its own, or its status's."""
    own = getattr(error, "code", None)
    if isinstance(own, str) and own:
        return own
    return STATUS_CODES.get(error.status_code, "error")


async def http_error_handler(request: _Request, exc: Exception) -> _Response:
    """FastAPI's handler for an HTTPException, with the `code` next to the `detail`."""
    if not isinstance(exc, _StarletteHTTPException):
        raise exc
    headers = getattr(exc, "headers", None)
    if exc.status_code == 429 and "Retry-After" not in (headers or {}):
        # Every 429 says how long to wait (RFC 9110 §10.2.3), in whole seconds, as the schema declares: the wait it
        # knows, or the pause of a bare 429 (Modrinth sends no Retry-After).
        retry_after = getattr(exc, "retry_after", None)
        wait = max(1, _math.ceil(retry_after)) if retry_after is not None else RETRY_AFTER_UNKNOWN
        headers = {**(headers or {}), "Retry-After": str(wait)}
    if not _is_body_allowed_for_status_code(exc.status_code):
        return _Response(status_code=exc.status_code, headers=headers)
    return _JSONResponse({"detail": exc.detail, "code": error_code(exc)}, status_code=exc.status_code,
                        headers=headers)


async def validation_error_handler(request: _Request, exc: Exception) -> _Response:
    """FastAPI's handler for a request that fails validation, with `code: invalid_request`."""
    if not isinstance(exc, _RequestValidationError):
        raise exc
    return _JSONResponse({"detail": _jsonable_encoder(exc.errors()), "code": INVALID_REQUEST}, status_code=422)


def add_error_handlers(app: _FastAPI) -> None:
    """Install the handlers on an app; installing them twice changes nothing."""
    app.add_exception_handler(_StarletteHTTPException, http_error_handler)
    app.add_exception_handler(_RequestValidationError, validation_error_handler)

class HTTP_400_BAD_REQUEST(ApiError):
    """Used when the user sends a malformed request"""
    STATUS = status.HTTP_400_BAD_REQUEST
    code = "bad_request"
    
class HTTP_401_UNAUTHORIZED(ApiError):
    """Used when the user is not authenticated"""
    STATUS = status.HTTP_401_UNAUTHORIZED
    code = "not_authenticated"
    
class HTTP_403_FORBIDDEN(ApiError):
    """Used when the user tries to access a resource that he is not allowed to"""
    STATUS = status.HTTP_403_FORBIDDEN
    code = "forbidden"
    
class HTTP_404_NOT_FOUND(ApiError):
    """Used when the requested resource is not found"""
    STATUS = status.HTTP_404_NOT_FOUND
    code = "not_found"

class HTTP_405_METHOD_NOT_ALLOWED(ApiError):
    """Used when the method is not allowed"""
    STATUS = status.HTTP_405_METHOD_NOT_ALLOWED
    code = "method_not_allowed"
    
class HTTP_408_REQUEST_TIMEOUT(ApiError):
    """Used when the request takes too long to process"""
    STATUS = status.HTTP_408_REQUEST_TIMEOUT
    code = "request_timeout"
    
class HTTP_409_CONFLICT(ApiError):
    """Used when the request conflicts with the current state of the resource"""
    STATUS = status.HTTP_409_CONFLICT
    code = "conflict"

class BuildBlocked(HTTP_409_CONFLICT):
    """A build refused because its lock is not ready. Carries the fresh `lock`, and whether the only
    thing missing is the admin's decision on some mods (`only_undecided`), so the panel can show
    them to decide instead of an error."""
    code = "build_blocked"

    def __init__(self, detail: str, lock: Lock, only_undecided: bool):
        super().__init__(detail)
        self.lock = lock
        self.only_undecided = only_undecided

class DowngradeRefused(HTTP_409_CONFLICT):
    """A pin before the floor sent without confirming it (F27, d-7985ee-c62c61): the detail says the
    step back; `downgrade` (a PinDowngrade) carries it, so the panel can ask to confirm."""
    code = "downgrade_refused"

    def __init__(self, detail: str, downgrade: Any):
        super().__init__(detail)
        self.downgrade = downgrade

class ViaChangeRefused(HTTP_409_CONFLICT):
    """Moving a mod between its native and bridged versions without confirming it (batch C,
    d-7985ee-7e602f): the detail says the change; the panel asks with a dialog, `/v1` repeats with
    `confirm_via=true`."""
    code = "via_change_refused"

    def __init__(self, detail: str, project_id: str, title: str, to_native: bool, change: str = ""):
        super().__init__(detail)
        self.project_id = project_id
        self.title = title
        self.to_native = to_native
        # The change alone ("FabricMod: vía Connector → nativa (neoforge)"): the dialog adds the risk.
        self.change = change or detail

class CatalogPending(HTTP_409_CONFLICT):
    """The pack needs information from Modrinth the catalog lacks: a job brings it (spec
    2026-10-09-economia-de-requests, E6) and the pack resolves when it ends. `job` is that job."""
    code = "catalog_pending"

    def __init__(self, job: Any, detail: str = "Preparing the Modrinth catalog for this modpack: it resolves by itself when it finishes."):
        super().__init__(detail)
        self.job = job

# Adding a mod through a bridge the catalog cannot place yet (O6): the catalog job looks it up.
BRIDGE_PENDING = "Looking up in Modrinth how this mod runs through the bridge: add it again when that finishes."

class HTTP_413_CONTENT_TOO_LARGE(ApiError):
    """Used when a request body is larger than the route accepts"""
    STATUS = status.HTTP_413_CONTENT_TOO_LARGE
    code = "content_too_large"

class HTTP_422_UNPROCESSABLE_ENTITY(ApiError):
    """Used when a value is well formed as a request but not acceptable"""
    STATUS = status.HTTP_422_UNPROCESSABLE_CONTENT
    code = "unprocessable"

class HTTP_429_TOO_MANY_REQUESTS(ApiError):
    """Used when an upstream API rate-limits us; carries how long it asked to wait, if it did"""
    STATUS = status.HTTP_429_TOO_MANY_REQUESTS
    code = "too_many_requests"

    def __init__(self, detail: Optional[str] = None, retry_after: Optional[float] = None, *,
                 code: Optional[str] = None):
        super().__init__(detail, code=code)
        self.retry_after = retry_after

class QuotaExceeded(HTTP_429_TOO_MANY_REQUESTS):
    """Refused here, before sending: the user (or the app) has no requests left this minute; the
    detail says how long to wait, in words for the panel (spec 2026-10-09-economia-de-requests, E5)."""
    code = "quota_exceeded"

class HTTP_500_INTERNAL_SERVER_ERROR(ApiError):
    """Used when an unexpected error occurs"""
    STATUS = status.HTTP_500_INTERNAL_SERVER_ERROR
    code = "internal_error"

class HTTP_501_NOT_IMPLEMENTED(ApiError):
    """Used when the requested method is not implemented"""
    STATUS = status.HTTP_501_NOT_IMPLEMENTED
    code = "not_implemented"

class HTTP_502_BAD_GATEWAY(ApiError):
    """Used when a request to another api fails"""
    STATUS = status.HTTP_502_BAD_GATEWAY
    code = "bad_gateway"

class HTTP_504_GATEWAY_TIMEOUT(ApiError):
    """Used when a request to another api takes too long to process"""
    STATUS = status.HTTP_504_GATEWAY_TIMEOUT
    code = "gateway_timeout"

class UpstreamError(HTTPException):
    """An external service (Modrinth, Pterodactyl, ...) failed. `detail` is the English text /v1
    returns; the panel shows its own Spanish message from `service` and `upstream_status`, plus
    `raw` (sanitized) as a detail."""
    code = "upstream_error"

    def __init__(self, service: str, upstream_status: int, detail: Optional[str] = None, raw: str = ""):
        super().__init__(upstream_status, detail if detail is not None else raw)
        self.service = service
        self.upstream_status = upstream_status
        self.raw = raw

class InvalidToken(HTTP_401_UNAUTHORIZED):
    """An API key that does not authenticate: malformed, unknown, revoked, expired, of an owner no longer
    authorized, or any key while API_KEYS is off. One generic answer for all of them (OWASP: "no such key" and
    "revoked" are not told apart), with the RFC 6750 §3 header."""
    code = "invalid_token"

    def __init__(self) -> None:
        super().__init__("Invalid API key", headers={"WWW-Authenticate": 'Bearer error="invalid_token"'})

class InsufficientScope(HTTP_403_FORBIDDEN):
    """A valid API key asking for something it may not do (RFC 6750 §3). The detail says what."""
    code = "insufficient_scope"

    def __init__(self, detail: str) -> None:
        super().__init__(detail, headers={"WWW-Authenticate": 'Bearer error="insufficient_scope"'})

class DangerousForKey(InsufficientScope):
    """A dangerous action asked by an API key (d-7985ee-a6964a, 058658, 658aa9): no key does it, whatever its
    permissions; it stays for the panel. A 403 with its own `code`, so a script tells it from a missing area."""
    code = "dangerous_action"
