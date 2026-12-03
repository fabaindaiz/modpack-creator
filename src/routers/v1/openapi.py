"""What the OpenAPI schema says of `/v1`'s errors (task 9 of the API keys plan; d-7985ee-ca8f3c).

Every error of `/v1` answers `{"detail": ..., "code": ...}` (`src/exceptions.py`). `errors(...)` builds the
`responses=` of a route: FastAPI documents each status with `ErrorResponse` as its JSON schema, merges the
description and example given here, and, once a 422 is listed, leaves out its own `HTTPValidationError`, which has no
`code`. Documentation only: nothing here changes what a route answers."""
from collections.abc import Mapping
from typing import Any, Optional, Union

from fastapi.openapi.models import Example
from pydantic import BaseModel, Field

# The `openapi_examples` of a body: FastAPI puts them in the request body's `examples`, by name.
Examples = dict[str, Example]


class ErrorResponse(BaseModel):
    """The body of every error of `/v1`."""
    detail: Union[str, list[dict[str, Any]]] = Field(
        description="What went wrong, in words. For `invalid_request`, FastAPI's list of validation errors.")
    code: str = Field(
        description="A short word a script can branch on: the error's own (`insufficient_scope`, "
                    "`dangerous_action`, `downgrade_refused`...) or its status's (`not_found`, `conflict`...).",
        examples=["insufficient_scope"])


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
          {"detail": "El archivo pesa más de 1 GiB", "code": "content_too_large"}),
    422: ("The request does not validate (`invalid_request`, with FastAPI's list of errors as `detail`), or a value "
          "is well formed but not acceptable (`unprocessable`).",
          {"detail": "Send `name`, `starred`, `stable` or several", "code": "unprocessable"}),
    429: ("Too many requests: Modrinth asked us to wait (`too_many_requests`), or this user's quota of requests to "
          "it is spent for this minute (`quota_exceeded`).",
          {"detail": "Demasiadas consultas a Modrinth: intenta en 12 s", "code": "quota_exceeded"}),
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


def errors(*statuses: int, described: Optional[Mapping[int, str]] = None) -> dict[Union[int, str], dict[str, Any]]:
    """The `responses=` of a route: 401 always, and each status given, with `ErrorResponse` as its body. `described`
    replaces the default description of a status, to say what it means on that route."""
    own = dict(described or {})
    found: dict[Union[int, str], dict[str, Any]] = {}
    for status in sorted({401, *statuses, *own}):
        description, example = DEFAULTS[status]
        found[status] = {"model": ErrorResponse, "description": own.get(status, description),
                         "content": {"application/json": {"example": example}}}
    return found
