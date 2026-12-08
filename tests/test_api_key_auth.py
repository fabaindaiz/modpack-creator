"""Authentication by API key, task 4 of the API keys plan: a key counts only in `Authorization: Bearer`, never in a
cookie or the query; no credential is a 401 with `WWW-Authenticate: Bearer`; every bad key is the same 401; with both
a header and a session the header decides (A7, d-7985ee-9118ec); a key is never an operator (d-7985ee-4c05dc); and
the panel ignores the header.

The dependencies are the real ones from `src/dependences.py`, wired by `main`'s container; the key service is the real
`ApiKeyService` over the base double of `tests/test_api_keys_service.py`, so a lookup is counted and a malformed key
never reaches it."""
import ast
from collections.abc import Generator, Iterator
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any, cast

import pytest
from dependency_injector import providers
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request

from src.dependences import get_current_actor, get_current_user
from src.exceptions import add_error_handlers
from src.library.auth import api_key as api_key_module
from src.model.users import UsersInternal
from src.model.users.actor import Actor
from src.services.api_keys import ApiKeyService
from src.services.users import UsersService
from tests._actors import EDITOR, OPERATOR, RecordingAudit, session_for
from tests._session import session_cookie
from tests.test_api_keys_service import (
    EDIT_NOTES, FRESH, NOW, Clock, FakeKeys, FakeUsersDB, offline_documents, stored_user,
)

DEPENDENCES = Path(__file__).resolve().parent.parent / "src" / "dependences.py"
SECRET = "test-session-secret"
INVALID = {"detail": "Invalid API key", "code": "invalid_token"}
UNKNOWN_KEY = "mpc_" + "A" * 43


@dataclass
class World:
    client: TestClient
    keys: FakeKeys
    clock: Clock
    editor_key: str
    operator_key: str
    revoked_key: str
    expired_key: str


def app_under_test() -> FastAPI:
    """Three routes on the real dependencies: who the actor is, who the user is, and an operator-only action."""
    import main

    app = FastAPI()
    add_error_handlers(app)
    app.add_middleware(SessionMiddleware, secret_key=SECRET)

    @app.get("/who")
    async def who(actor: Actor = Depends(get_current_actor)) -> dict[str, Any]:
        return {"sub": actor.sub, "key": actor.key.name if actor.key else None, "is_operator": actor.is_operator,
                "groups": sorted(actor.groups)}

    @app.get("/me")
    async def me(user: UsersInternal = Depends(get_current_user)) -> dict[str, Any]:
        return {"sub": user.provider.sub}

    @app.post("/rollback")
    async def rollback(actor: Actor = Depends(get_current_actor)) -> None:
        # An operator-only method of a real service: the decorator refuses before the body touches anything.
        await main.container.updateService().enqueue_rollback("x", "x", "A", actor=actor)

    return app


def build_world(monkeypatch: pytest.MonkeyPatch) -> Generator[World, None, None]:
    import main

    offline_documents(monkeypatch)
    monkeypatch.setattr(api_key_module, "API_KEYS", True)
    keys, clock = FakeKeys(), Clock()
    users = UsersService(cast(Any, FakeUsersDB(
        stored_user(EDITOR), stored_user(OPERATOR, groups=("modpack-admins", "modpack-operators")))))
    service = ApiKeyService(cast(Any, keys), users, RecordingAudit(), clock=clock)

    async def create(actor: Actor, name: str, **kwargs: Any) -> Any:
        return await service.key_create(actor, name=name, permissions=EDIT_NOTES, login_at=FRESH, **kwargs)

    import asyncio
    editor = asyncio.run(create(EDITOR, "ci"))
    operator = asyncio.run(create(OPERATOR, "op-script"))
    revoked = asyncio.run(create(EDITOR, "old"))
    asyncio.run(service.key_revoke(EDITOR, str(revoked.key.id)))
    expired = asyncio.run(create(EDITOR, "short", expires_in_days=7))
    clock.now = NOW + timedelta(days=8)

    main.container.apiKeyService.override(providers.Object(service))
    main.container.usersService.override(providers.Object(users))
    try:
        yield World(TestClient(app_under_test(), base_url="https://testserver"), keys, clock,
                    editor.secret, operator.secret, revoked.secret, expired.secret)
    finally:
        main.container.apiKeyService.reset_override()
        main.container.usersService.reset_override()


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    yield from build_world(monkeypatch)


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def with_session(client: TestClient, actor: Actor) -> TestClient:
    client.cookies.set("session", session_cookie(session_for(actor), SECRET))
    return client


def test_a_key_in_the_header_authenticates_as_its_owner(world: World) -> None:
    who = world.client.get("/who", headers=bearer(world.editor_key))
    assert who.status_code == 200
    assert who.json() == {"sub": EDITOR.sub, "key": "ci", "is_operator": False, "groups": ["modpack-admins"]}
    me = world.client.get("/me", headers=bearer(world.editor_key))
    assert (me.status_code, me.json()) == (200, {"sub": EDITOR.sub})
    # Through the service: the base double counted the lookups.
    assert world.keys.lookups == 2


@pytest.mark.parametrize("place", ["cookie session", "cookie key", "cookie access_token", "cookie Authorization",
                                   "query key", "query access_token"])
@pytest.mark.parametrize("path", ["/who", "/me"])
def test_a_key_anywhere_but_the_header_is_401(world: World, place: str, path: str) -> None:
    where, name = place.split()
    if where == "cookie":
        world.client.cookies.set(name, world.editor_key)
        answer = world.client.get(path)
    else:
        answer = world.client.get(path, params={name: world.editor_key})
    assert answer.status_code == 401
    assert world.keys.lookups == 0


@pytest.mark.parametrize("path", ["/who", "/me"])
def test_no_credential_is_401_with_a_bearer_challenge(world: World, path: str) -> None:
    answer = world.client.get(path)
    assert answer.status_code == 401
    assert answer.headers["WWW-Authenticate"] == "Bearer"
    assert answer.json() == {"detail": "Not authenticated", "code": "not_authenticated"}


@pytest.mark.parametrize("path", ["/who", "/me"])
def test_revoked_expired_unknown_and_malformed_keys_get_the_same_401(world: World, path: str) -> None:
    for key in (world.revoked_key, world.expired_key, UNKNOWN_KEY, "not-a-key", world.editor_key + "x"):
        answer = world.client.get(path, headers=bearer(key))
        assert (answer.status_code, answer.json()) == (401, INVALID), key
        assert answer.headers["WWW-Authenticate"] == 'Bearer error="invalid_token"'


def test_the_header_decides_over_the_session_cookie(world: World) -> None:
    """A7 (d-7985ee-9118ec): with both, the cookie is ignored; a bad header is 401 even beside a good cookie."""
    client = with_session(world.client, OPERATOR)
    assert client.get("/who").json()["sub"] == OPERATOR.sub
    keyed = client.get("/who", headers=bearer(world.editor_key)).json()
    assert (keyed["sub"], keyed["key"], keyed["is_operator"]) == (EDITOR.sub, "ci", False)
    assert client.get("/me", headers=bearer(world.editor_key)).json() == {"sub": EDITOR.sub}
    for header in (f"Bearer {world.revoked_key}", f"Bearer {UNKNOWN_KEY}", "Bearer", "Basic b3A6cHc=",
                   world.editor_key):
        for path in ("/who", "/me"):
            answer = client.get(path, headers={"Authorization": header})
            assert (answer.status_code, answer.json()) == (401, INVALID), (path, header)


def test_a_key_is_never_operator_even_with_operator_groups(world: World) -> None:
    """Risk 1 of the plan (d-7985ee-4c05dc): the owner is an operator, the key is not, and `operator_only` refuses."""
    who = world.client.get("/who", headers=bearer(world.operator_key)).json()
    assert who["sub"] == OPERATOR.sub and "modpack-operators" in who["groups"] and who["is_operator"] is False
    refused = world.client.post("/rollback", headers=bearer(world.operator_key))
    assert refused.status_code == 403
    assert refused.json() == {"detail": "This action requires the operator role", "code": "forbidden"}
    # The same person by session is an operator.
    assert with_session(world.client, OPERATOR).get("/who").json()["is_operator"] is True


def test_the_panel_ignores_the_header(world: World) -> None:
    import main
    from src.web import get_web_actor

    page = TestClient(main.app, base_url="https://testserver").get(
        "/", headers=bearer(world.editor_key), follow_redirects=False)
    assert page.status_code == 303 and page.headers["location"].startswith("/v1/login")
    assert world.keys.lookups == 0

    import asyncio
    request = Request({"type": "http", "method": "GET", "path": "/", "query_string": b"",
                       "headers": [(b"authorization", f"Bearer {UNKNOWN_KEY}".encode())],
                       "session": session_for(OPERATOR)})
    actor = asyncio.run(get_web_actor(request))
    assert (actor.sub, actor.is_operator, actor.key) == (OPERATOR.sub, True, None)


def test_the_dependencies_ask_the_key_service_never_a_database() -> None:
    """Read from the source: the /v1 dependencies take `HTTPBearer(auto_error=False)` and the key service, and name no
    database (the routers only inject services, and neither do their dependencies)."""
    tree = ast.parse(DEPENDENCES.read_text())
    functions = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)}
    for name in ("get_current_user", "get_current_actor"):
        source = ast.unparse(functions[name])
        assert "Database" not in source, name
    # The scheme itself, not its spelling: it carries a description for the schema since T16.
    from fastapi.security import HTTPBearer
    from src.dependences import bearer_scheme
    assert isinstance(bearer_scheme, HTTPBearer) and bearer_scheme.auto_error is False
    resolving = {name for name, fn in functions.items() if "key_resolve" in ast.unparse(fn)}
    assert resolving, "no dependency resolves a key"
