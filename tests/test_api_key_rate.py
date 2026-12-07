"""How much a key may ask, and when it was last used (task 8 of the API keys plan).

- **The input limit.** Each key makes at most `KEY_REQUESTS_PER_MINUTE` (120) requests in any sliding minute; the
  next is a 429 with `code: rate_limited` and `Retry-After`, the seconds until the oldest leaves the window. It is per
  key: another key of the same owner, and the owner's session, are not touched. No count switches it off
  (abuser-controlled-exemption): the 500th is refused like the 121st. In process, as the Modrinth limiter
  (in-process-guarantees): the app runs as one uvicorn process.
- **Last used.** Resolving a key stamps `last_used_at` at most once a minute: the request already reads the key, so
  it knows when it was last stamped and writes only when that is a minute old. The keys page shows it.
- Any 429 of the API carries `Retry-After`: the wait when it knows it (a Modrinth quota too), and the limiter's pause
  for a bare 429 when it does not.
"""
import asyncio
import math
from datetime import timedelta
from typing import Any, cast

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from src.exceptions import QuotaExceeded, add_error_handlers
from src.library.auth import api_key as api_key_module
from src.library.auth.rate import KEY_REQUESTS_PER_MINUTE, KeyRate, KeyRateLimited
from src.model.users import ApiKeyPermissions
from src.model.users.actor import Actor
from tests._actors import EDITOR
from tests.test_api_key_auth import World, bearer, build_world
from tests.test_api_keys_service import NOW, create, make, stored_user
# The keys page's fixture (`world`) and browser, for «Último uso».
from tests.test_web_api_keys import World as PageWorld, client as page_client, world  # noqa: F401


class Tick:
    def __init__(self) -> None:
        self.now = 5000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture(autouse=True)
def keys_on(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.test_api_keys_service import offline_documents

    offline_documents(monkeypatch)
    monkeypatch.setattr(api_key_module, "API_KEYS", True)


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


# ── The input limit ─────────────────────────────────────────────────────────────────────────────────────────


def test_the_limit_is_120_a_minute() -> None:
    assert KEY_REQUESTS_PER_MINUTE == 120


def test_request_121_of_a_minute_is_refused_with_the_seconds_to_wait() -> None:
    tick = Tick()
    rate = KeyRate(clock=tick)
    for _ in range(KEY_REQUESTS_PER_MINUTE):
        rate.take("k1")
        tick.now += 0.25  # 120 requests over 30 s
    with pytest.raises(KeyRateLimited) as refused:
        rate.take("k1")
    error = refused.value
    assert (error.status_code, error.code) == (429, "rate_limited")
    # The first request left at 5000.0 and leaves the window at 5060.0; now is 5030.0.
    assert error.headers == {"Retry-After": "30"} and error.retry_after == pytest.approx(30.0)
    assert "120" in str(error.detail)
    # Another key of the same owner has its own minute.
    rate.take("k2")
    # Once the oldest leaves the window, there is room for one again.
    tick.now = 5060.0
    rate.take("k1")
    with pytest.raises(KeyRateLimited):
        rate.take("k1")


def test_no_count_switches_the_limit_off() -> None:
    """abuser-controlled-exemption: hammering past the limit never opens it; refused requests do not count, so the
    key gets room back exactly when its oldest accepted request leaves the window."""
    tick = Tick()
    rate = KeyRate(clock=tick)
    for _ in range(KEY_REQUESTS_PER_MINUTE):
        rate.take("k1")
    refusals = 0
    for _ in range(500):
        try:
            rate.take("k1")
        except KeyRateLimited:
            refusals += 1
    assert refusals == 500
    tick.now = 5059.5
    with pytest.raises(KeyRateLimited):
        rate.take("k1")
    tick.now = 5060.0
    rate.take("k1")


def test_a_key_past_its_limit_gets_a_429_before_anything_else_and_the_session_does_not(
        monkeypatch: pytest.MonkeyPatch) -> None:
    worlds = build_world(monkeypatch)
    world: World = next(worlds)
    try:
        import main

        main.container.apiKeyService().rate = KeyRate(clock=Tick())
        for _ in range(KEY_REQUESTS_PER_MINUTE):
            assert world.client.get("/who", headers=bearer(world.editor_key)).status_code == 200
        refused = world.client.get("/who", headers=bearer(world.editor_key))
        assert refused.status_code == 429
        assert refused.json()["code"] == "rate_limited" and refused.headers["Retry-After"] == "60"
        # Another key of another owner, and a bad key (still the generic 401), are not held by this one.
        assert world.client.get("/who", headers=bearer(world.operator_key)).status_code == 200
        assert world.client.get("/who", headers=bearer(world.revoked_key)).status_code == 401
    finally:
        worlds.close()


def test_a_429_of_the_api_says_when_to_try_again() -> None:
    app = FastAPI()
    add_error_handlers(app)

    @app.get("/busy")
    async def busy() -> None:
        raise QuotaExceeded("Modrinth is busy", 12.2)

    answer = TestClient(app).get("/busy")
    assert answer.status_code == 429 and answer.headers["Retry-After"] == str(math.ceil(12.2))
    assert answer.json() == {"detail": "Modrinth is busy", "code": "quota_exceeded", "retry_after": 13}


def test_a_429_that_does_not_know_the_wait_still_says_when_to_try_again() -> None:
    """Modrinth's own 429 carries no Retry-After (`src/library/api/limiter.py`), and once the read's retries are
    spent it reaches the route without a wait. Every documented 429 declares the header (T3 of the AI-ready
    research), so it answers the limiter's pause for a bare 429 rather than nothing."""
    from src.exceptions import HTTP_429_TOO_MANY_REQUESTS, RETRY_AFTER_UNKNOWN
    from src.library.api.limiter import BARE_429_PAUSE

    app = FastAPI()
    add_error_handlers(app)

    @app.get("/busy")
    async def busy() -> None:
        raise HTTP_429_TOO_MANY_REQUESTS("Rate limited: Too Many Requests")

    answer = TestClient(app).get("/busy")
    assert answer.status_code == 429 and answer.headers["Retry-After"] == str(RETRY_AFTER_UNKNOWN)
    assert RETRY_AFTER_UNKNOWN == math.ceil(BARE_429_PAUSE)
    assert answer.json() == {"detail": "Rate limited: Too Many Requests", "code": "too_many_requests",
                             "retry_after": RETRY_AFTER_UNKNOWN}


# ── Last used ───────────────────────────────────────────────────────────────────────────────────────────────


def test_last_used_is_written_at_most_once_a_minute() -> None:
    service, keys, _, clock = make(stored_user(EDITOR))
    created = run(create(service))
    stored = keys.keys[str(created.key.id)]
    assert stored.last_used_at is None
    run(service.key_resolve(created.secret))
    assert stored.last_used_at == NOW and keys.touches == 1
    clock.now = NOW + timedelta(seconds=59)
    run(service.key_resolve(created.secret))
    assert stored.last_used_at == NOW and keys.touches == 1, "no write within the minute"
    clock.now = NOW + timedelta(seconds=60)
    run(service.key_resolve(created.secret))
    assert stored.last_used_at == NOW + timedelta(seconds=60) and keys.touches == 2


def test_a_refused_key_is_not_marked_used() -> None:
    service, keys, _, clock = make(stored_user(EDITOR))
    created = run(create(service))
    run(service.key_revoke(EDITOR, str(created.key.id)))
    with pytest.raises(Exception):
        run(service.key_resolve(created.secret))
    assert keys.keys[str(created.key.id)].last_used_at is None and keys.touches == 0


def test_a_failing_stamp_never_refuses_a_valid_key() -> None:
    service, keys, _, _ = make(stored_user(EDITOR))
    created = run(create(service))

    async def broken(*args: Any) -> bool:
        raise RuntimeError("the base is away")

    cast(Any, keys).key_touch = broken
    assert run(service.key_resolve(created.secret)).key is not None


def test_the_keys_page_shows_when_a_key_was_last_used(world: PageWorld) -> None:
    created = run(world.service.key_create(EDITOR, name="Mi script", permissions=ApiKeyPermissions(modpacks="read"),
                                           login_at=world.service.clock()))
    assert "Nunca" in page_client(EDITOR).get("/ajustes/claves").text
    run(world.service.key_resolve(created.secret))
    assert world.keys.keys[str(created.key.id)].last_used_at is not None
    assert "Nunca" not in page_client(EDITOR).get("/ajustes/claves").text


# ── The Modrinth quota of a key ─────────────────────────────────────────────────────────────────────────────


def test_a_key_s_requests_to_modrinth_count_against_the_key_not_its_owner(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.dependences import get_current_actor
    from src.library.api.limiter import CURRENT_USER, quota_user

    worlds = build_world(monkeypatch)
    world: World = next(worlds)
    try:
        app = FastAPI()

        @app.get("/quota")
        async def quota(actor: Actor = Depends(get_current_actor)) -> dict[str, Any]:
            return {"user": CURRENT_USER.get(), "key": actor.key.id if actor.key else None}

        answer = TestClient(app, base_url="https://testserver").get("/quota", headers=bearer(world.editor_key)).json()
        assert answer["user"] == quota_user(EDITOR.iss, EDITOR.sub, answer["key"])
        assert answer["user"] != quota_user(EDITOR.iss, EDITOR.sub, None)
    finally:
        worlds.close()
