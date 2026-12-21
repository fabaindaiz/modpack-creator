"""Errors that say what happened (i-7985ee-5ccf45, d-7985ee-4a7337; design
`docs/superpowers/specs/2026-12-17-errores-design.md`), on `/v1`:

- every error carries the request's id, the one of its `X-Request-ID` header;
- an unexpected exception answers JSON: `detail` «Unexpected error: <type>», `code` `internal_error`, the type in
  `error_type`, instead of Starlette's plain text;
- an operator (a session's, or a key marked as operator, d-7985ee-734fba) also gets `debug`: the redacted traceback,
  the chain of causes, the route and method, and for an external service its name, status and raw answer;
- nobody else gets `debug`, a secret in the exception's text reaches no answer, and a controlled error keeps its
  `{detail, code}` as it was.
"""
from typing import Any, Optional

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

from src.exceptions import HTTP_404_NOT_FOUND, UpstreamError, add_error_handlers, unexpected_error_response
from src.library.logging import RequestIdMiddleware
from src.model.users import ApiKeyPermissions
from src.model.users.actor import Actor, ActorKey
from tests._actors import EDITOR, OPERATOR

SECRET_TOKEN = "s3cr3t-T0KEN-value"
API_KEY = "mpc_" + "A" * 43


def keyed(actor: Actor, *, marked: bool) -> Actor:
    return Actor(iss=actor.iss, sub=actor.sub, name=actor.name, groups=actor.groups, is_operator=actor.is_operator,
                 key=ActorKey(id="k1", name="ci", permissions=ApiKeyPermissions(), all_packs=True,
                              bundle_ids=frozenset(), operator=marked))


def lookup() -> dict[str, Any]:
    empty: dict[str, dict[str, Any]] = {}
    try:
        return empty["missing"]
    except KeyError as missing:
        raise RuntimeError(f"loading the pack failed with token={SECRET_TOKEN} and {API_KEY}") from missing


def build(actor: Optional[Actor]) -> TestClient:
    app = FastAPI()
    add_error_handlers(app)

    async def who(request: Request) -> Optional[Actor]:
        # What `get_current_actor` does once it resolved the caller.
        request.state.actor = actor
        return actor

    @app.get("/v1/boom/{bundle_id}")
    async def boom(bundle_id: str, caller: Optional[Actor] = Depends(who)) -> None:
        lookup()

    @app.get("/v1/missing")
    async def missing(caller: Optional[Actor] = Depends(who)) -> None:
        raise HTTP_404_NOT_FOUND("Bundle 'x' not found")

    @app.get("/v1/upstream")
    async def upstream(caller: Optional[Actor] = Depends(who)) -> None:
        raise UpstreamError("Pterodactyl", 500, "Pterodactyl answered 500",
                            raw=f'{{"errors": "bad", "url": "https://panel.test/api?token={SECRET_TOKEN}"}}')

    @app.get("/v1/typed/{n}")
    async def typed(n: int, caller: Optional[Actor] = Depends(who)) -> int:
        return n

    @app.get("/panel/boom")
    async def panel_boom() -> None:
        lookup()

    app.add_middleware(RequestIdMiddleware, error_response=unexpected_error_response)
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)


def no_secret(text: str) -> None:
    assert SECRET_TOKEN not in text and API_KEY not in text and API_KEY[4:20] not in text


@pytest.mark.parametrize("path", ["/v1/missing", "/v1/typed/x", "/v1/upstream", "/v1/boom/b1"])
def test_every_v1_error_carries_the_request_id_of_its_header(path: str) -> None:
    response = build(EDITOR).get(path)
    assert response.status_code >= 400
    assert response.json()["request_id"] == response.headers["X-Request-ID"]


def test_a_controlled_error_keeps_its_shape_and_adds_only_the_id() -> None:
    response = build(OPERATOR).get("/v1/missing")
    assert response.status_code == 404
    assert response.json() == {"detail": "Bundle 'x' not found", "code": "not_found",
                               "request_id": response.headers["X-Request-ID"]}


def test_an_unexpected_error_answers_json_with_its_type_and_no_debug_for_an_editor() -> None:
    response = build(EDITOR).get("/v1/boom/b1")
    assert response.status_code == 500
    assert response.json() == {"detail": "Unexpected error: RuntimeError", "code": "internal_error",
                               "error_type": "RuntimeError", "request_id": response.headers["X-Request-ID"]}
    no_secret(response.text)


@pytest.mark.parametrize("actor", [OPERATOR, keyed(OPERATOR, marked=True)], ids=["session", "operator-key"])
def test_an_operator_gets_the_debug_of_an_unexpected_error(actor: Actor) -> None:
    response = build(actor).get("/v1/boom/b1")
    body = response.json()
    assert body["code"] == "internal_error" and body["error_type"] == "RuntimeError"
    debug = body["debug"]
    assert debug["route"] == "/v1/boom/{bundle_id}" and debug["method"] == "GET"
    assert "lookup" in debug["traceback"] and "RuntimeError" in debug["traceback"]
    assert [c["type"] for c in debug["causes"]] == ["RuntimeError", "KeyError"]
    assert "loading the pack failed" in debug["causes"][0]["message"]
    no_secret(response.text)


@pytest.mark.parametrize("actor", [EDITOR, keyed(OPERATOR, marked=False), None], ids=["editor", "unmarked-key", "none"])
def test_nobody_but_an_operator_gets_debug(actor: Optional[Actor]) -> None:
    for path in ("/v1/boom/b1", "/v1/upstream"):
        assert "debug" not in build(actor).get(path).json(), path


def test_an_operator_sees_the_external_service_s_answer_redacted() -> None:
    response = build(OPERATOR).get("/v1/upstream")
    assert response.status_code == 500
    body = response.json()
    assert (body["detail"], body["code"]) == ("Pterodactyl answered 500", "upstream_error")
    assert body["debug"]["service"] == "Pterodactyl" and body["debug"]["upstream_status"] == 500
    assert '"errors": "bad"' in body["debug"]["raw"]
    no_secret(response.text)


def test_outside_v1_an_unexpected_error_stays_plain_text_with_its_id() -> None:
    response = build(OPERATOR).get("/panel/boom")
    assert response.status_code == 500
    assert response.text == "Internal Server Error" and response.headers["X-Request-ID"]


def test_the_v1_actor_is_left_where_the_error_handlers_read_it() -> None:
    """`get_current_actor` puts the caller on `request.state.actor`: the handlers never derive it again."""
    import asyncio

    from starlette.requests import Request as StarletteRequest

    from src.dependences import get_current_actor
    from tests._actors import session_for

    scope: dict[str, Any] = {"type": "http", "method": "GET", "path": "/v1/x", "headers": [], "state": {},
                             "session": session_for(OPERATOR)}
    request = StarletteRequest(scope)
    actor = asyncio.run(get_current_actor.__wrapped__(request, None, keys=None))  # type: ignore[attr-defined]
    assert actor.is_operator and scope["state"]["actor"] is actor
