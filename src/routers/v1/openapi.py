"""What the OpenAPI schema says of `/v1`'s errors (task 9 of the API keys plan; d-7985ee-ca8f3c).

Every error of `/v1` answers `{"detail": ..., "code": ...}` (`src/exceptions.py`). `errors(...)` builds the
`responses=` of a route: FastAPI documents each status with `ErrorResponse` as its JSON schema, merges the
description and example given here, and, once a 422 is listed, leaves out its own `HTTPValidationError`, which has no
`code`. Documentation only: nothing here changes what a route answers."""
from collections.abc import Mapping
from typing import Any, Optional, Union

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

# The 403 of an action only the operator role does: a key is never an operator (d-7985ee-4c05dc).
OPERATOR_403 = ("The operator role is missing (`forbidden`): an API key never has it, whatever its permissions; or a "
                "write sent from another origin (`cross_origin`).")
# The 403 of an action no key does (d-7985ee-8b8143, d-7985ee-658aa9).
CLOSED_403 = ("Any API key, whatever its permissions (`insufficient_scope`); or a write sent from another origin "
              "(`cross_origin`).")
# The 403 of a route that may be dangerous for a key (d-7985ee-a6964a, d-7985ee-058658).
DANGEROUS_403 = ("An API key without the area or level it needs (`insufficient_scope`); a dangerous change, which no "
                 "key makes whatever its permissions and the panel keeps (`dangerous_action`); or a write sent from "
                 "another origin (`cross_origin`).")


# The limit of an API key holds on every operation (`src/library/auth/rate.py`), so every one documents its 429: this
# first, then what else a 429 means on that route, then the header.
KEY_LIMIT_429 = ("Too many requests: this API key passed its 120 requests a minute (`rate_limited`), on any "
                 "operation.")
RETRY_429 = "Wait the seconds `Retry-After` gives, then try again."
RETRY_AFTER_HEADER = {"Retry-After": {"description": "Seconds to wait before trying again.",
                                      "schema": {"type": "integer", "minimum": 1}}}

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
