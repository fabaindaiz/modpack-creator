"""What the OpenAPI schema says of `/v1`'s errors (task 9 of the API keys plan; d-7985ee-ca8f3c).

Every error of `/v1` answers `{"detail": ..., "code": ...}` (`src/exceptions.py`). `errors(...)` builds the
`responses=` of a route: FastAPI documents each status with `ErrorResponse` as its JSON schema, merges the
description and example given here, and, once a 422 is listed, leaves out its own `HTTPValidationError`, which has no
`code`. Documentation only: nothing here changes what a route answers."""
import copy
import json
from collections.abc import Mapping
from typing import Any, Optional, Union

from fastapi import FastAPI
from fastapi.openapi.models import Example
from pydantic import BaseModel, Field

from src.exceptions import ERROR_CODES

# The `openapi_examples` of a body: FastAPI puts them in the request body's `examples`, by name.
Examples = dict[str, Example]


class ErrorResponse(BaseModel):
    """The body of every error of `/v1`."""
    detail: Union[str, list[dict[str, Any]]] = Field(
        description="What went wrong, in words. For `invalid_request`, FastAPI's list of validation errors.")
    code: str = Field(
        description="A short word a script can branch on: the error's own (`insufficient_scope`, "
                    "`dangerous_action`, `downgrade_refused`...) or its status's (`not_found`, `conflict`...). "
                    "`/llms.txt` says what to do for each.",
        examples=["insufficient_scope"], json_schema_extra={"enum": list(ERROR_CODES)})
    # The data of some errors (RFC 9457 §3.2), next to `detail` and `code` (T8).
    problems: Optional[list[dict[str, Any]]] = Field(
        None, description="`build_blocked`: the lock's problems, as `modpack_resolve` gives them; branch on their "
                          "`kind`.")
    undecided: Optional[list[str]] = Field(
        None, description="`build_blocked`: the mods waiting for a person to decide if they go on the server.")
    complete: Optional[bool] = Field(
        None, description="`build_blocked`: false when the resolution did not finish; resolve again.")
    downgrades: Optional[list[dict[str, str]]] = Field(
        None, description="`downgrade_refused`: each step back, as `project_id`, `from_version_id`, "
                          "`from_version`, `to_version_id` and `to_version`.")
    project_id: Optional[str] = Field(None, description="`via_change_refused`: the mod whose way would change.")
    to_native: Optional[bool] = Field(
        None, description="`via_change_refused`: true to move to the native version, false back to the bridge.")
    job_id: Optional[str] = Field(
        None, description="`catalog_pending`: the job bringing what is missing; follow it with `job_get`.")
    retry_after: Optional[int] = Field(
        None, description="Every 429: the seconds to wait, as the `Retry-After` header says.", ge=1)
    # What every error says of itself (d-7985ee-4a7337).
    request_id: Optional[str] = Field(
        None, description="The request's id, as its `X-Request-ID` header: quote it to an operator, who finds the "
                          "error by it.")
    error_type: Optional[str] = Field(
        None, description="`internal_error` that nothing expected: the exception's class, as `KeyError`.")
    debug: Optional[dict[str, Any]] = Field(
        None, description="Only for an operator (a session's, or an API key marked as operator), on an unexpected "
                          "error or an external service's: `traceback`, `causes` (each `type` and `message`), "
                          "`route` and `method`; for an external service also `service`, `upstream_status` and "
                          "`raw`. Secrets are redacted.")


# Each status: what it means anywhere in /v1, and an example body.
DEFAULTS: dict[int, tuple[str, dict[str, str]]] = {
    401: ("No credential (`not_authenticated`), or an API key that does not authenticate (`invalid_token`): "
          "malformed, unknown, revoked, expired, of an owner no longer authorized, or any key while API keys are off.",
          {"detail": "Invalid API key", "code": "invalid_token"}),
    403: ("The caller may not do this: an API key without the area or level it needs (`insufficient_scope`), "
          "or a write sent from another origin (`cross_origin`).",
          {"detail": "This API key cannot edit in the area Modpacks", "code": "insufficient_scope"}),
    404: ("It does not exist (`not_found`). For an API key limited to some modpacks, a modpack outside them, or "
          "something of one, gets this same answer.",
          {"detail": "Bundle '65f0c0ffee0000000000abcd' not found", "code": "not_found"}),
    409: ("It conflicts with the current state (`conflict`, or the error's own code).",
          {"detail": "There is already an active job for server:1a2b3c4d", "code": "conflict"}),
    413: ("The upload is larger than the route accepts (`content_too_large`).",
          {"detail": "The file is larger than 1 GiB", "code": "content_too_large"}),
    422: ("The request does not validate (`invalid_request`, with FastAPI's list of errors as `detail`), or a value "
          "is well formed but not acceptable (`unprocessable`).",
          {"detail": "Send `name`, `starred`, `stable` or several", "code": "unprocessable"}),
    429: ("Modrinth asked us to wait (`too_many_requests`), or this user's quota of requests to it is spent for this "
          "minute (`quota_exceeded`).",
          {"detail": "Too many requests with this API key: at most 120 a minute; try again in 12 s",
           "code": "rate_limited"}),
    502: ("An external service (Modrinth, Pterodactyl, CurseForge) failed or could not be reached "
          "(`upstream_error`, `bad_gateway`).",
          {"detail": "Request has failed with timeout error: Modrinth", "code": "upstream_error"}),
}

# The 403 of an action only the operator role does: a key has it only when marked as operator (d-7985ee-8c565a).
OPERATOR_403 = ("The operator role is missing (`forbidden`): an API key has it only when it was marked as operator and "
                "its owner still is one; or a write sent from another origin (`cross_origin`).")
# The 403 of an action no key does but an operator key (d-7985ee-8b8143, d-7985ee-658aa9, d-7985ee-734fba).
CLOSED_403 = ("An API key not marked as operator, whatever its permissions (`insufficient_scope`); or a write sent "
              "from another origin (`cross_origin`).")
# The 403 of a route that may be dangerous for a key (d-7985ee-a6964a, d-7985ee-058658, d-7985ee-ac53bb).
DANGEROUS_403 = ("An API key without the area or level it needs (`insufficient_scope`); a dangerous change, which no "
                 "key makes unless it is marked as operator, and then only with the action's confirm "
                 "(`dangerous_action`); or a write sent from another origin (`cross_origin`).")


# The limit of an API key holds on every operation (`src/library/auth/rate.py`), so every one documents its 429: this
# first, then what else a 429 means on that route, then the header.
KEY_LIMIT_429 = ("Too many requests: this API key passed its 120 requests a minute (`rate_limited`), on any "
                 "operation.")
RETRY_429 = "Wait the seconds `Retry-After` gives, then try again."
RETRY_AFTER_HEADER = {"Retry-After": {"description": "Seconds to wait before trying again.",
                                      "schema": {"type": "integer", "minimum": 1}}}

RESPONSE_REF = "#/components/responses/"
# The name of a shared answer, by its status and description (i-7985ee-661163). A repeated answer not named here takes
# its status's word and a number, in the order of how many operations give it.
STATUS_NAMES = {"401": "Unauthorized", "403": "Forbidden", "404": "NotFound", "409": "Conflict",
                "413": "ContentTooLarge", "422": "InvalidRequest", "429": "TooManyRequests", "502": "BadGateway"}
NAMED: dict[tuple[str, str], str] = {
    **{(str(status), description): STATUS_NAMES[str(status)] for status, (description, _) in DEFAULTS.items()
       if status != 429},
    ("403", OPERATOR_403): "OperatorOnly",
    ("403", CLOSED_403): "NoApiKey",
    ("403", DANGEROUS_403): "DangerousForKey",
    ("429", f"{KEY_LIMIT_429} {RETRY_429}"): "RateLimited",
    ("429", f"{KEY_LIMIT_429} {DEFAULTS[429][0]} {RETRY_429}"): "TooManyRequests",
}


def share_errors(schema: dict[str, Any]) -> dict[str, Any]:
    """Write once, in `components/responses`, each error answer that two operations or more give word for word, and
    point them to it (i-7985ee-661163): the same answers in about half the size. An answer only its operation gives
    stays in place. In place; returns `schema`."""
    # Keyed by the status and the answer, so two statuses never share one; the first answer is kept as it was
    # declared (its keys in their order), not as the key reads.
    uses: dict[tuple[str, str], list[tuple[dict[str, Any], str]]] = {}
    first: dict[tuple[str, str], dict[str, Any]] = {}
    for item in schema.get("paths", {}).values():
        for op in item.values():
            if not isinstance(op, dict):
                continue
            for status, answer in op.get("responses", {}).items():
                if str(status)[0] in "45" and "$ref" not in answer:
                    key = (str(status), json.dumps(answer, sort_keys=True))
                    first.setdefault(key, answer)
                    uses.setdefault(key, []).append((op, str(status)))
    shared = schema.setdefault("components", {}).setdefault("responses", {})
    counts: dict[str, int] = {}
    for key, where in sorted(uses.items(), key=lambda kv: (kv[0][0], -len(kv[1]), kv[0][1])):
        if len(where) < 2:
            continue
        answer, status = copy.deepcopy(first[key]), key[0]
        name = NAMED.get((status, answer.get("description", "")))
        if name is None or name in shared:
            counts[status] = counts.get(status, 1) + 1
            name = f"{STATUS_NAMES.get(status, 'Error' + status)}{counts[status]}"
        shared[name] = answer
        for op, at in where:
            op["responses"][at] = {"$ref": RESPONSE_REF + name}
    if not shared:
        del schema["components"]["responses"]
    return schema


def install_shared_errors(app: FastAPI) -> None:
    """Make `app.openapi()` answer the schema with its errors shared; FastAPI caches it, so it is done once."""
    build = app.openapi

    def openapi() -> dict[str, Any]:
        cached = app.openapi_schema is not None
        schema = build()
        return schema if cached else share_errors(schema)

    app.openapi = openapi  # type: ignore[method-assign]


def errors(*statuses: int, described: Optional[Mapping[int, str]] = None) -> dict[Union[int, str], dict[str, Any]]:
    """The `responses=` of a route: 401 and 429 always, and each status given, with `ErrorResponse` as its body.
    `described` replaces the default description of a status, to say what it means on that route; for a 429 it says
    what else it means there, after the key's limit. A 429 listed in `statuses` adds the Modrinth one."""
    own = dict(described or {})
    found: dict[Union[int, str], dict[str, Any]] = {}
    for status in sorted({401, 429, *statuses, *own}):
        description, example = DEFAULTS[status]
        if status == 429:
            more = own.get(429, description if 429 in statuses else "")
            found[status] = {"model": ErrorResponse, "description": " ".join(filter(None, (KEY_LIMIT_429, more,
                                                                                          RETRY_429))),
                             "headers": RETRY_AFTER_HEADER, "content": {"application/json": {"example": example}}}
            continue
        found[status] = {"model": ErrorResponse, "description": own.get(status, description),
                         "content": {"application/json": {"example": example}}}
    return found


# The 202 of an operation that queues a job: `src/routers/v1/jobs.py` `accepted` sets the header.
LOCATION_HEADER = {"Location": {"description": "Where to follow the job: `/v1/job/{id}`, its `job_get`.",
                                "schema": {"type": "string", "example": "/v1/job/65f0c0ffee0000000000abcd"}}}


def accepted(description: str = "The job, queued; follow it with `job_get` at `Location`.",
             model: Optional[type[BaseModel]] = None, example: Any = None) -> dict[Union[int, str], dict[str, Any]]:
    """The `responses=` entry of a 202 that answers a job: its description, the `Location` header and, if given, an
    example of the job (`src/routers/v1/examples.py`)."""
    found: dict[str, Any] = {"description": description, "headers": LOCATION_HEADER}
    if model is not None:
        found["model"] = model
    if example is not None:
        found["content"] = {"application/json": {"example": example}}
    return {202: found}


def succeeds(example: Any, status: int = 200) -> dict[Union[int, str], dict[str, Any]]:
    """The `responses=` entry that shows an example of a success (T14): FastAPI merges it with the route's
    `response_model`, which tests/test_openapi.py builds from the example."""
    return {status: {"content": {"application/json": {"example": example}}}}
