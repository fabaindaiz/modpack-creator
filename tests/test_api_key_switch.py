"""The API keys' kill switch (d-7985ee-016ae3, risk 4 of the plan; kill-switch-reaches-every-path): with `API_KEYS`
off, which is the default, creating a key is 403 and no key resolves, by one predicate checked first. Tasks 4, 7, 8
and 9 add their paths (the header, the page, a queued job, the docs) to this file."""
import ast
import asyncio
from pathlib import Path
from typing import Any, cast

import pytest

from src.exceptions import HTTP_401_UNAUTHORIZED, HTTP_403_FORBIDDEN
from src.library.auth import api_key as api_key_module
from src.library.auth.api_key import api_keys_enabled, switch_enabled
from src.services.api_keys import ApiKeyService
from src.services.users import UsersService
from tests._actors import EDITOR, RecordingAudit
from tests.test_api_keys_service import EDIT_NOTES, FRESH, Clock, FakeKeys, FakeUsersDB, offline_documents, stored_user

SERVICE = Path(__file__).resolve().parent.parent / "src" / "services" / "api_keys.py"


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    offline_documents(monkeypatch)


def make() -> tuple[ApiKeyService, FakeKeys]:
    keys = FakeKeys()
    service = ApiKeyService(cast(Any, keys), UsersService(cast(Any, FakeUsersDB(stored_user(EDITOR)))),
                            RecordingAudit(), clock=Clock())
    return service, keys


@pytest.mark.parametrize("value, on", [
    (None, False), ("", False), ("off", False), ("true", False), ("1", False), ("enable", False),
    ("enabled", True), (" Enabled ", True),
])
def test_only_enabled_turns_keys_on(value: Any, on: bool) -> None:
    assert switch_enabled(value) is on


def test_keys_are_off_unless_configured() -> None:
    # conftest sets no API_KEYS: the process starts with keys off.
    assert api_key_module.API_KEYS is False and api_keys_enabled() is False


def test_with_keys_off_creating_is_403_and_a_valid_key_does_not_resolve(monkeypatch: pytest.MonkeyPatch) -> None:
    service, keys = make()
    monkeypatch.setattr(api_key_module, "API_KEYS", True)
    created = asyncio.run(service.key_create(EDITOR, name="ci", permissions=EDIT_NOTES, login_at=FRESH))
    assert asyncio.run(service.key_resolve(created.secret)).key is not None

    monkeypatch.setattr(api_key_module, "API_KEYS", False)
    with pytest.raises(HTTP_403_FORBIDDEN) as refused:
        asyncio.run(service.key_create(EDITOR, name="other", permissions=EDIT_NOTES, login_at=FRESH))
    assert refused.value.code == "api_keys_disabled" and len(keys.keys) == 1
    keys.lookups = 0
    with pytest.raises(HTTP_401_UNAUTHORIZED) as unresolved:
        asyncio.run(service.key_resolve(created.secret))
    # The same generic answer as any bad key, decided before the base is asked.
    assert unresolved.value.code == "invalid_token" and keys.lookups == 0


def test_with_keys_off_an_owner_still_revokes_and_deletes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Off cuts every use of a key; cleaning up is not a use (the switch's off state must not be a danger)."""
    service, keys = make()
    monkeypatch.setattr(api_key_module, "API_KEYS", True)
    created = asyncio.run(service.key_create(EDITOR, name="ci", permissions=EDIT_NOTES, login_at=FRESH))
    monkeypatch.setattr(api_key_module, "API_KEYS", False)
    asyncio.run(service.key_revoke(EDITOR, str(created.key.id)))
    asyncio.run(service.key_delete(EDITOR, str(created.key.id)))
    assert keys.keys == {} and asyncio.run(service.key_list(EDITOR)) == []


def test_one_predicate_is_the_first_thing_creating_and_resolving_check() -> None:
    """Read from the source: `key_create` and `key_resolve` call `api_keys_enabled()` before awaiting anything,
    and nothing in the service reads `API_KEYS` or the environment another way."""
    source = SERVICE.read_text()
    tree = ast.parse(source)
    methods = {n.name: n for n in ast.walk(tree) if isinstance(n, ast.AsyncFunctionDef)}
    for name in ("key_create", "key_resolve"):
        body = [s for s in methods[name].body if not (isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant))]
        first = body[0]
        assert isinstance(first, ast.If) and "api_keys_enabled()" in ast.unparse(first.test), name
    # In code, not in prose: no name or attribute API_KEYS, no environment read.
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)} | {
        n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    assert "API_KEYS" not in names and not any("getenv" in n or n == "environ" for n in names)


def test_with_keys_off_a_valid_key_in_the_header_is_401(monkeypatch: pytest.MonkeyPatch) -> None:
    """Task 4: the header path asks the same predicate. The key worked while on; off, the same request is the generic
    401 and the base is never asked."""
    from tests.test_api_key_auth import INVALID, bearer, build_world

    worlds = build_world(monkeypatch)
    world = next(worlds)
    try:
        assert world.client.get("/who", headers=bearer(world.editor_key)).status_code == 200
        monkeypatch.setattr(api_key_module, "API_KEYS", False)
        world.keys.lookups = 0
        for path in ("/who", "/me"):
            answer = world.client.get(path, headers=bearer(world.editor_key))
            assert (answer.status_code, answer.json()) == (401, INVALID), path
        assert world.keys.lookups == 0
    finally:
        worlds.close()
