"""The error shape of the API (d-7985ee-ca8f3c): every error keeps its `detail` as it is today and adds a `code`,
a short snake_case word a script can branch on. Today's scripts read `detail` and do not notice the change."""
import inspect
import re
from typing import Any

import pytest
from fastapi.encoders import jsonable_encoder
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from starlette.exceptions import HTTPException as StarletteHTTPException

import src.exceptions as exceptions
from src.exceptions import (
    HTTP_401_UNAUTHORIZED,
    HTTP_404_NOT_FOUND,
    HTTP_409_CONFLICT,
    InsufficientScope,
    InvalidToken,
    add_error_handlers,
    error_code,
)

CODE = re.compile(r"[a-z][a-z_]*[a-z]")
from src.library.resolution import Lock  # noqa: E402
from src.services.modpack import PinDowngrade  # noqa: E402

ARGS: dict[str, tuple[Any, ...]] = {
    # T8: these carry data, so they get a real lock and a real step back (tests/test_error_data.py).
    "BuildBlocked": ("blocked", Lock(entries=[], problems=[], suggestions=[], needs_projects=set(), needs_types=set(),
                                     needs_versions=set()), False),
    "DowngradeRefused": ("down", PinDowngrade(project_id="P1", title="Mod", floor_version="new", floor_number="2",
                                               pin_version="old", pin_number="1", used_by=["el build 7"])),
    "ViaChangeRefused": ("via", "P1", "Mod", True),
    "CatalogPending": (None,),
    "UpstreamError": ("Modrinth", 502, "Modrinth answered 502"),
    "InvalidToken": (),
}


def every_error() -> list[type[HTTPException]]:
    return [cls for _, cls in inspect.getmembers(exceptions, inspect.isclass)
            if issubclass(cls, HTTPException) and cls.__module__ == exceptions.__name__ and cls is not exceptions.ApiError]


def raising_app(error: Exception) -> TestClient:
    app = FastAPI()
    add_error_handlers(app)

    @app.get("/boom")
    async def boom() -> None:
        raise error

    @app.get("/typed/{n}")
    async def typed(n: int) -> int:
        return n

    return TestClient(app, base_url="https://testserver")


def test_the_module_has_errors_to_check() -> None:
    assert len(every_error()) >= 20


@pytest.mark.parametrize("cls", every_error(), ids=lambda c: c.__name__)
def test_every_error_keeps_its_detail_and_adds_a_code(cls: type[HTTPException]) -> None:
    error = cls(*ARGS.get(cls.__name__, ("Something specific happened",)))
    response = raising_app(error).get("/boom")
    body = response.json()
    assert response.status_code == error.status_code
    # T8: an error with data adds its members (and every 429 its `retry_after`); the rest is detail and code.
    data = dict(error.extra()) if hasattr(error, "extra") else {}
    if error.status_code == 429:
        data["retry_after"] = int(response.headers["Retry-After"])
    assert body == {"detail": error.detail, "code": error_code(error), **jsonable_encoder(data)}
    assert CODE.fullmatch(body["code"]), body


def test_the_status_gives_the_code_unless_the_error_names_its_own() -> None:
    assert error_code(HTTP_404_NOT_FOUND("Bundle 'b1' not found")) == "not_found"
    assert error_code(HTTP_409_CONFLICT("busy")) == "conflict"
    assert error_code(HTTP_409_CONFLICT("busy", code="key_active")) == "key_active"
    assert error_code(InvalidToken()) == "invalid_token"
    assert error_code(InsufficientScope("A key cannot manage keys")) == "insufficient_scope"
    # An error raised by FastAPI or Starlette themselves, or a bare HTTPException in a service.
    assert error_code(HTTPException(422, "mode must be A or B")) == "unprocessable"
    assert error_code(StarletteHTTPException(405)) == "method_not_allowed"
    assert error_code(HTTPException(418)) == "error"


def test_a_bearer_error_carries_its_www_authenticate_header() -> None:
    """RFC 6750 §3: a bad token is 401 `invalid_token`, a missing scope 403 `insufficient_scope`, each with the
    error in `WWW-Authenticate`; the detail stays generic, the same for every bad key (OWASP)."""
    for error, status, header in ((InvalidToken(), 401, 'Bearer error="invalid_token"'),
                                  (InsufficientScope("A key cannot manage API keys"), 403,
                                   'Bearer error="insufficient_scope"')):
        response = raising_app(error).get("/boom")
        assert response.status_code == status and response.headers["WWW-Authenticate"] == header
    assert InvalidToken().detail == "Invalid API key"


def test_a_plain_401_keeps_its_detail_and_says_not_authenticated() -> None:
    response = raising_app(HTTP_401_UNAUTHORIZED("Not authenticated")).get("/boom")
    assert response.json() == {"detail": "Not authenticated", "code": "not_authenticated"}


def test_framework_errors_get_a_code_too() -> None:
    client = raising_app(RuntimeError())
    missing = client.get("/nowhere")
    assert missing.status_code == 404 and missing.json() == {"detail": "Not Found", "code": "not_found"}
    wrong_verb = client.post("/typed/1")
    assert wrong_verb.status_code == 405 and wrong_verb.json()["code"] == "method_not_allowed"
    invalid = client.get("/typed/x")
    assert invalid.status_code == 422 and invalid.json()["code"] == "invalid_request"
    # The validation detail is FastAPI's list, unchanged.
    assert isinstance(invalid.json()["detail"], list) and invalid.json()["detail"][0]["loc"] == ["path", "n"]


def test_the_app_and_the_v1_routers_install_the_handlers() -> None:
    import main
    from src.routers.v1 import include_routers_v1

    assert main.app.exception_handlers[StarletteHTTPException] is exceptions.http_error_handler
    app = FastAPI()
    include_routers_v1(app)
    assert app.exception_handlers[StarletteHTTPException] is exceptions.http_error_handler
