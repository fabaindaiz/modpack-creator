"""The exit codes of the design's table (docs/superpowers/specs/2026-12-07-cli-design.md, «Códigos de salida») and the
error every command raises: `CliError`, with its exit code and, when the API answered, its error body untouched."""
from enum import IntEnum
from typing import Any

import httpx


class Exit(IntEnum):
    OK = 0
    ERROR = 1
    USAGE = 2
    AUTH = 3
    FORBIDDEN = 4
    NOT_FOUND = 5
    CONFLICT = 6
    INVALID = 7
    RATE_LIMITED = 8
    SERVER = 9
    JOB_FAILED = 10
    TIMEOUT = 11


# What each code means, for `modpack --help` and the README.
EXIT_CODES: dict[Exit, str] = {
    Exit.OK: "success",
    Exit.ERROR: "an error none of the codes below names",
    Exit.USAGE: "usage: a malformed command, parameter or body; destructive without --yes; a 400 of the API",
    Exit.AUTH: "401: no API key, or the key does not authenticate",
    Exit.FORBIDDEN: "403: the key does not reach it, or it is done in the panel only",
    Exit.NOT_FOUND: "404: not found",
    Exit.CONFLICT: "409: a conflict with the current state",
    Exit.INVALID: "422: the API refused a value",
    Exit.RATE_LIMITED: "429: rate limited, after the retries of a read, or on a write",
    Exit.SERVER: "5xx, an external service down, the server unreachable, or a connection cut while answering",
    Exit.JOB_FAILED: "a job ended in failed",
    Exit.TIMEOUT: "--timeout ran out waiting for a job",
}

# Every `code` the API answers (src/exceptions.py `ERROR_CODES`; tests/test_cli_transport.py keeps them equal). Each
# maps by its status, except those in `CODE_EXITS`.
KNOWN_CODES: tuple[str, ...] = (
    "api_keys_disabled", "bad_gateway", "bad_request", "build_blocked", "catalog_pending", "conflict",
    "content_too_large", "cross_origin", "dangerous_action", "downgrade_refused", "error", "forbidden",
    "gateway_timeout", "insufficient_scope", "internal_error", "invalid_request", "invalid_token", "key_active",
    "key_limit_reached", "method_not_allowed", "not_authenticated", "not_found", "not_implemented",
    "quota_exceeded", "rate_limited", "recent_login_required", "request_timeout", "too_many_requests",
    "unavailable", "unprocessable", "upstream_error", "via_change_refused",
)
# A code that decides over the status: an external service that failed answers with its own status (a 404 of
# Modrinth's is not a 404 of this API).
CODE_EXITS: dict[str, Exit] = {"upstream_error": Exit.SERVER}
STATUS_EXITS: dict[int, Exit] = {
    400: Exit.USAGE,
    401: Exit.AUTH,
    403: Exit.FORBIDDEN,
    404: Exit.NOT_FOUND,
    409: Exit.CONFLICT,
    422: Exit.INVALID,
    429: Exit.RATE_LIMITED,
}


def exit_code(status: int, code: str | None = None) -> Exit:
    """The exit code of an HTTP answer: its status's, or its `code`'s where that decides."""
    if 200 <= status < 300:
        return Exit.OK
    if code is not None and code in CODE_EXITS:
        return CODE_EXITS[code]
    if status >= 500:
        return Exit.SERVER
    return STATUS_EXITS.get(status, Exit.ERROR)


class CliError(Exception):
    """A command that ends with `exit`. `message` is one line for a person; `body` is the API's error body exactly as
    it came (None when the API did not answer one), and `status` its HTTP status. Neither ever holds the API key."""

    def __init__(self, exit: Exit, message: str, *, body: Any = None, status: int | None = None) -> None:
        super().__init__(message)
        self.exit = exit
        self.message = message
        self.body = body
        self.status = status


def from_response(response: httpx.Response) -> CliError:
    """The error of an answer that is not a success: `code: detail` when the API wrote its body, else the status."""
    try:
        body: Any = response.json()
    except ValueError:
        body = None
    code = body.get("code") if isinstance(body, dict) else None
    code = code if isinstance(code, str) else None
    if code is not None:
        detail = body.get("detail")
        message = f"{code}: {detail if isinstance(detail, str) else _compact(detail)}"
    else:
        message = f"HTTP {response.status_code} {response.reason_phrase}".rstrip()
    return CliError(exit_code(response.status_code, code), message, body=body, status=response.status_code)


def _compact(detail: Any) -> str:
    """FastAPI's list of validation errors, one `where: what` per error; anything else as it is."""
    if isinstance(detail, list) and all(isinstance(e, dict) for e in detail):
        return "; ".join(f"{'.'.join(str(p) for p in e.get('loc', []))}: {e.get('msg', '')}" for e in detail)
    return str(detail)
