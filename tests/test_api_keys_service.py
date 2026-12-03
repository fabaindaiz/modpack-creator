"""The API key service, task 3 of the API keys plan: creating (the secret once, only the hash kept), the expiry
choices (d-7985ee-4f1e3f), the cap of 10 counting every key (d-7985ee-170188), a recent login to create
(d-7985ee-42a7b3, d-7985ee-33ba13), revoking by the owner or an operator (d-7985ee-195bf5), deleting only a spent
key, no key managing keys, and resolving a key to an `Actor` that is never an operator (d-7985ee-4c05dc) with one
generic 401 for every bad key and for an owner no longer authorized (d-7985ee-84f6d6).

The base is a double with the real one's refusals (test-double-fidelity): a malformed key is never looked up, a
second key with the same hash is refused, and only a spent key is deleted. MongoDB itself is in
`tests/test_api_key_db.py` and at the end of this file."""
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, cast

import pytest
from beanie import PydanticObjectId
from pymongo.errors import DuplicateKeyError

from src.exceptions import HTTP_403_FORBIDDEN, HTTP_404_NOT_FOUND, HTTP_409_CONFLICT, HTTP_422_UNPROCESSABLE_ENTITY
from src.exceptions import HTTP_401_UNAUTHORIZED
from src.library.auth import api_key as api_key_module
from src.library.auth.api_key import generate_key, is_well_formed, key_hash
from src.library.auth.roles import operator_only
from src.model.users import ApiKey, ApiKeyPermissions, UsersInternal, UsersProviderAuthentik
from src.model.users.actor import Actor, ActorKey
from src.services.api_keys import KEY_CAP, ApiKeyService
from src.services.users import UsersService
from tests._actors import EDITOR, OPERATOR, RecordingAudit

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)
FRESH = NOW - timedelta(minutes=2)
EDIT_NOTES = ApiKeyPermissions(notes="edit", modpacks="read")


class FakeKeys:
    """ApiKeyDatabase with its refusals: a malformed key is None without a lookup, a duplicate hash raises, and
    `key_delete_spent` deletes only a revoked or expired key."""

    def __init__(self) -> None:
        self.keys: dict[str, ApiKey] = {}
        self.lookups = 0
        self.touches = 0

    async def key_insert(self, key: ApiKey) -> ApiKey:
        if any(k.hash == key.hash for k in self.keys.values()):
            raise DuplicateKeyError("hash_1")
        key.id = PydanticObjectId()
        self.keys[str(key.id)] = key.model_copy(deep=True)
        return key

    async def key_find(self, key: str) -> Optional[ApiKey]:
        if not is_well_formed(key):
            return None
        self.lookups += 1
        return next((k.model_copy(deep=True) for k in self.keys.values() if k.hash == key_hash(key)), None)

    async def key_get(self, key_id: str) -> Optional[ApiKey]:
        found = self.keys.get(key_id)
        return found.model_copy(deep=True) if found else None

    async def key_list(self, iss: str, sub: str) -> list[ApiKey]:
        return [k.model_copy(deep=True) for k in self.keys.values() if (k.iss, k.sub) == (iss, sub)]

    async def key_list_every(self) -> list[ApiKey]:
        return [k.model_copy(deep=True) for k in self.keys.values()]

    async def key_count(self, iss: str, sub: str) -> int:
        return len(await self.key_list(iss, sub))

    async def key_revoke(self, key_id: str, at: datetime) -> Optional[ApiKey]:
        found = self.keys.get(key_id)
        if found is None:
            return None
        if found.revoked_at is None:
            found.revoked_at = at
        return found.model_copy(deep=True)

    async def key_delete_spent(self, key_id: str, now: datetime) -> bool:
        found = self.keys.get(key_id)
        if found is None or (found.revoked_at is None and found.expires_at > now):
            return False
        del self.keys[key_id]
        return True

    async def key_touch(self, key_id: str, at: datetime, before: datetime) -> bool:
        """`last_used_at` = `at` only when it is unset or not after `before`, as the base's conditional update.
        `touches` counts the writes asked of the base, done or not: what the service must keep to one a minute."""
        self.touches += 1
        found = self.keys.get(key_id)
        if found is None or (found.last_used_at is not None and found.last_used_at > before):
            return False
        found.last_used_at = at
        return True


def stored_user(actor: Actor, groups: tuple[str, ...] = ("modpack-admins",), logged_in: bool = True) -> UsersInternal:
    email = f"{actor.sub}@idp.test"
    return UsersInternal(email=email, name=actor.name, groups=list(groups),
                         last_login_at=NOW - timedelta(days=1) if logged_in else None,
                         provider=UsersProviderAuthentik(iss=actor.iss, sub=actor.sub, name=actor.name, email=email,
                                                         email_verified=True))


class FakeUsersDB:
    def __init__(self, *users: UsersInternal) -> None:
        self.users = list(users)

    async def user_find(self, iss: str, sub: str) -> Optional[UsersInternal]:
        return next((u for u in self.users if (u.provider.iss, u.provider.sub) == (iss, sub)), None)


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> datetime:
        return self.now


def make(*users: UsersInternal) -> tuple[ApiKeyService, FakeKeys, RecordingAudit, Clock]:
    keys, audit, clock = FakeKeys(), RecordingAudit(), Clock()
    service = ApiKeyService(cast(Any, keys), UsersService(cast(Any, FakeUsersDB(*users))), audit, clock=clock)
    return service, keys, audit, clock


def offline_documents(monkeypatch: pytest.MonkeyPatch) -> None:
    """The service builds an ApiKey, and Beanie's Document.__init__ only asks for its collection, which exists
    after init_beanie (it connects). Stubbing that one lookup keeps pydantic's validation and opens nothing."""
    for document in (ApiKey, UsersInternal):
        monkeypatch.setattr(document, "get_pymongo_collection", classmethod(lambda cls: None))


@pytest.fixture(autouse=True)
def keys_on(monkeypatch: pytest.MonkeyPatch, request: pytest.FixtureRequest) -> None:
    if request.node.get_closest_marker("network") is None:
        offline_documents(monkeypatch)
    monkeypatch.setattr(api_key_module, "API_KEYS", True)


def run(coro: Any) -> Any:
    return asyncio.run(coro)


async def create(service: ApiKeyService, actor: Actor = EDITOR, **fields: Any) -> Any:
    fields.setdefault("name", "ci")
    fields.setdefault("permissions", EDIT_NOTES)
    fields.setdefault("login_at", FRESH)
    return await service.key_create(actor, **fields)


def as_key_actor(actor: Actor) -> Actor:
    key = ActorKey(id="k1", name="ci", permissions=ApiKeyPermissions(modpacks="edit"), all_packs=True,
                   bundle_ids=frozenset())
    return Actor(iss=actor.iss, sub=actor.sub, name=actor.name, groups=actor.groups, is_operator=actor.is_operator,
                 key=key)


# ── Creating ────────────────────────────────────────────────────────────────────────────────────────────────


def test_create_returns_the_secret_once_and_stores_only_its_hash() -> None:
    service, keys, audit, _ = make()
    created = run(create(service, name="  ci  ", bundle_ids=["b1", "b1", "b2"]))
    assert is_well_formed(created.secret)
    stored = keys.keys[str(created.key.id)]
    assert stored.hash == key_hash(created.secret) and stored.prefix == created.secret[:10]
    assert created.secret not in stored.model_dump_json()
    assert (stored.iss, stored.sub, stored.name) == (EDITOR.iss, EDITOR.sub, "ci")
    assert stored.permissions == EDIT_NOTES and stored.bundle_ids == ["b1", "b2"] and not stored.all_packs
    assert stored.created_at == NOW and stored.revoked_at is None
    # Listing never brings the secret back: only what was stored.
    listed = run(service.key_list(EDITOR))
    assert [k.id for k in listed] == [created.key.id] and created.secret not in repr(listed)
    # Audited by id and name, never the secret.
    [(action, target, details, _, ref)] = audit.events
    assert action == "api_key.create" and (target.kind, target.id, target.name) == ("api_key", str(created.key.id), "ci")
    assert ref == EDITOR.ref() and created.secret not in repr(details) and details["prefix"] == stored.prefix


def test_a_key_for_every_pack_keeps_no_pack_list() -> None:
    service, keys, _, _ = make()
    created = run(create(service, all_packs=True, bundle_ids=["b1"]))
    assert keys.keys[str(created.key.id)].all_packs and keys.keys[str(created.key.id)].bundle_ids == []


@pytest.mark.parametrize("days", [7, 30, 90, 365])
def test_the_expiry_is_one_of_the_offered_spans(days: int) -> None:
    service, keys, _, _ = make()
    created = run(create(service, expires_in_days=days))
    assert keys.keys[str(created.key.id)].expires_at == NOW + timedelta(days=days)


def test_the_expiry_is_30_days_by_default() -> None:
    service, keys, _, _ = make()
    assert run(create(service)).key.expires_at == NOW + timedelta(days=30)


def test_a_date_expires_at_the_end_of_that_day_up_to_a_year() -> None:
    service, _, _, _ = make()
    last = (NOW + timedelta(days=365)).date()
    assert run(create(service, expires_on=last)).key.expires_at == datetime(2027, 12, 4, tzinfo=timezone.utc)
    moment = NOW + timedelta(days=3, hours=5)
    assert run(create(service, expires_on=moment)).key.expires_at == moment


@pytest.mark.parametrize("fields", [
    {"expires_in_days": 0}, {"expires_in_days": 14}, {"expires_in_days": 366}, {"expires_in_days": 3650},
    {"expires_on": (NOW + timedelta(days=366)).date()},
    {"expires_on": NOW + timedelta(days=365, seconds=1)},
    {"expires_on": NOW.date()}, {"expires_on": NOW - timedelta(seconds=1)},
    {"expires_in_days": 30, "expires_on": (NOW + timedelta(days=10)).date()},
])
def test_no_key_without_expiry_or_beyond_a_year(fields: dict[str, Any]) -> None:
    service, keys, audit, _ = make()
    with pytest.raises(HTTP_422_UNPROCESSABLE_ENTITY) as refused:
        run(create(service, **fields))
    assert refused.value.code == "unprocessable" and keys.keys == {} and audit.events == []


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_a_key_needs_a_short_name(name: str) -> None:
    service, keys, _, _ = make()
    with pytest.raises(HTTP_422_UNPROCESSABLE_ENTITY):
        run(create(service, name=name))
    assert keys.keys == {}


def test_the_eleventh_key_is_refused_even_with_revoked_and_expired_ones() -> None:
    service, keys, _, clock = make()
    created = [run(create(service, name=f"k{i}", expires_in_days=7 if i < 3 else 30)) for i in range(KEY_CAP)]
    run(service.key_revoke(EDITOR, str(created[5].key.id)))
    clock.now = NOW + timedelta(days=8)  # the first three expired
    with pytest.raises(HTTP_409_CONFLICT) as refused:
        run(create(service, name="eleventh", login_at=clock.now))
    assert refused.value.code == "key_limit_reached" and len(keys.keys) == KEY_CAP
    # Another user's keys do not count.
    run(create(service, OPERATOR, login_at=clock.now))
    # Deleting a spent one makes room for one more.
    run(service.key_delete(EDITOR, str(created[0].key.id)))
    assert run(create(service, name="eleventh", login_at=clock.now)).key.name == "eleventh"


def test_creating_needs_a_login_from_the_last_10_minutes() -> None:
    service, keys, _, _ = make()
    run(create(service, login_at=NOW - timedelta(minutes=10)))
    for old in (NOW - timedelta(minutes=10, seconds=1), None):  # a session without login_at counts as old
        with pytest.raises(HTTP_403_FORBIDDEN) as refused:
            run(create(service, login_at=old))
        assert refused.value.code == "recent_login_required"
    assert len(keys.keys) == 1


def test_a_naive_login_time_reads_as_utc() -> None:
    service, _, _, _ = make()
    run(create(service, login_at=FRESH.replace(tzinfo=None)))


# ── A key never manages keys ────────────────────────────────────────────────────────────────────────────────


def test_an_actor_with_a_key_cannot_create_revoke_or_delete_keys() -> None:
    service, keys, audit, clock = make()
    mine = run(create(service))
    run(service.key_revoke(EDITOR, str(mine.key.id)))
    other = run(create(service, name="other"))
    audit.events.clear()
    by_key = as_key_actor(EDITOR)
    attempts = [create(service, by_key), service.key_revoke(by_key, str(other.key.id)),
                service.key_delete(by_key, str(mine.key.id))]
    for attempt in attempts:
        with pytest.raises(HTTP_403_FORBIDDEN) as refused:
            run(attempt)
        assert refused.value.code == "insufficient_scope"
    assert len(keys.keys) == 2 and keys.keys[str(other.key.id)].revoked_at is None and audit.events == []


def test_a_key_is_never_an_operator() -> None:
    key_operator = as_key_actor(OPERATOR)
    assert OPERATOR.is_operator and not key_operator.is_operator

    class Guarded:
        @operator_only
        async def act(self, actor: Actor) -> str:
            return "done"

    assert run(Guarded().act(OPERATOR)) == "done"
    with pytest.raises(HTTP_403_FORBIDDEN):
        run(Guarded().act(key_operator))


def test_an_operator_with_a_key_cannot_list_every_key() -> None:
    service, _, _, _ = make()
    with pytest.raises(HTTP_403_FORBIDDEN):
        run(service.key_list_all(as_key_actor(OPERATOR)))


# ── Revoking, deleting and listing ──────────────────────────────────────────────────────────────────────────


def test_the_owner_revokes_their_key_and_revoking_again_keeps_the_first_time() -> None:
    service, keys, audit, clock = make()
    created = run(create(service))
    revoked = run(service.key_revoke(EDITOR, str(created.key.id)))
    assert revoked.revoked_at == NOW
    clock.now = NOW + timedelta(hours=1)
    assert run(service.key_revoke(EDITOR, str(created.key.id))).revoked_at == NOW
    assert [e[0] for e in audit.events] == ["api_key.create", "api_key.revoke", "api_key.revoke"]
    assert audit.events[1][1].id == str(created.key.id)


def test_an_editor_cannot_revoke_another_s_key_and_an_operator_can() -> None:
    service, keys, audit, _ = make()
    theirs = run(create(service, OPERATOR))
    with pytest.raises(HTTP_403_FORBIDDEN):
        run(service.key_revoke(EDITOR, str(theirs.key.id)))
    assert keys.keys[str(theirs.key.id)].revoked_at is None
    mine = run(create(service, EDITOR))
    assert run(service.key_revoke(OPERATOR, str(mine.key.id))).revoked_at == NOW
    assert audit.events[-1][4] == OPERATOR.ref()


def test_revoking_or_deleting_a_missing_key_is_404() -> None:
    service, _, _, _ = make()
    for attempt in (service.key_revoke(EDITOR, str(PydanticObjectId())), service.key_revoke(EDITOR, "not-an-id"),
                    service.key_delete(EDITOR, str(PydanticObjectId()))):
        with pytest.raises(HTTP_404_NOT_FOUND) as missing:
            run(attempt)
        assert missing.value.code == "not_found"


def test_delete_removes_a_revoked_or_expired_key_and_refuses_an_active_one() -> None:
    service, keys, audit, clock = make()
    active = run(create(service, name="active"))
    revoked = run(create(service, name="revoked"))
    expiring = run(create(service, name="expiring", expires_in_days=7))
    run(service.key_revoke(EDITOR, str(revoked.key.id)))
    with pytest.raises(HTTP_409_CONFLICT) as refused:
        run(service.key_delete(EDITOR, str(active.key.id)))
    assert refused.value.code == "key_active" and str(active.key.id) in keys.keys
    run(service.key_delete(EDITOR, str(revoked.key.id)))
    clock.now = NOW + timedelta(days=7)
    run(service.key_delete(EDITOR, str(expiring.key.id)))
    assert list(keys.keys) == [str(active.key.id)]
    deleted = [e for e in audit.events if e[0] == "api_key.delete"]
    assert [(e[1].id, e[1].name) for e in deleted] == [(str(revoked.key.id), "revoked"), (str(expiring.key.id), "expiring")]


def test_an_editor_cannot_delete_another_s_spent_key_and_an_operator_can() -> None:
    service, keys, _, _ = make()
    theirs = run(create(service, OPERATOR))
    run(service.key_revoke(OPERATOR, str(theirs.key.id)))
    with pytest.raises(HTTP_403_FORBIDDEN):
        run(service.key_delete(EDITOR, str(theirs.key.id)))
    assert str(theirs.key.id) in keys.keys
    mine = run(create(service, EDITOR))
    run(service.key_revoke(EDITOR, str(mine.key.id)))
    run(service.key_delete(OPERATOR, str(mine.key.id)))
    assert str(mine.key.id) not in keys.keys


def test_each_user_lists_their_own_keys_and_only_an_operator_lists_every_key() -> None:
    service, _, _, _ = make()
    mine = run(create(service, EDITOR))
    theirs = run(create(service, OPERATOR))
    assert [k.id for k in run(service.key_list(EDITOR))] == [mine.key.id]
    assert {k.id for k in run(service.key_list_all(OPERATOR))} == {mine.key.id, theirs.key.id}
    with pytest.raises(HTTP_403_FORBIDDEN):
        run(service.key_list_all(EDITOR))


# ── Resolving ───────────────────────────────────────────────────────────────────────────────────────────────


def test_a_valid_key_resolves_to_its_owner_with_its_permissions_and_scope() -> None:
    service, _, _, _ = make(stored_user(OPERATOR, groups=("modpack-admins", "modpack-operators")))
    created = run(create(service, OPERATOR, permissions=EDIT_NOTES, bundle_ids=["b1"]))
    actor = run(service.key_resolve(created.secret))
    assert (actor.iss, actor.sub, actor.name) == (OPERATOR.iss, OPERATOR.sub, OPERATOR.name)
    assert actor.key is not None and not actor.is_operator
    assert (actor.key.id, actor.key.name) == (str(created.key.id), "ci")
    assert actor.key.permissions == EDIT_NOTES and not actor.key.all_packs and actor.key.bundle_ids == frozenset({"b1"})
    # The audit's reference is the owner's identity, as for a session, and names the key (task 8).
    assert actor.ref().model_copy(update={"key_id": None, "key_name": None}) == OPERATOR.ref()
    assert (actor.ref().key_id, actor.ref().key_name) == (str(created.key.id), "ci")


def _assert_generic_401(service: ApiKeyService, secret: str) -> dict[str, Any]:
    with pytest.raises(HTTP_401_UNAUTHORIZED) as refused:
        run(service.key_resolve(secret))
    error = refused.value
    assert error.code == "invalid_token"
    return {"detail": error.detail, "headers": error.headers}


def test_every_bad_key_gets_the_same_generic_401() -> None:
    editor = stored_user(EDITOR)
    gone = stored_user(OPERATOR)
    service, keys, _, clock = make(editor, gone)
    revoked = run(create(service))
    run(service.key_revoke(EDITOR, str(revoked.key.id)))
    expired = run(create(service, expires_in_days=7))
    orphan = run(create(service, Actor(iss=EDITOR.iss, sub="nobody", name="x", groups=frozenset(), is_operator=False)))
    unauthorized = run(create(service, OPERATOR))
    valid = run(create(service))
    clock.now = NOW + timedelta(days=7)
    run(service.key_resolve(valid.secret))
    keys.lookups = 0
    gone.groups = ["players"]  # the owner's last login lost the group
    bodies = [_assert_generic_401(service, secret) for secret in (
        revoked.secret, expired.secret, orphan.secret, unauthorized.secret, generate_key(), "mpc_short", "Bearer x", "")]
    assert all(body == bodies[0] for body in bodies)
    assert bodies[0]["headers"] == {"WWW-Authenticate": 'Bearer error="invalid_token"'}
    # A malformed key never reaches the base.
    assert keys.lookups == 5


def test_a_key_stops_resolving_when_its_owner_leaves_the_allowed_groups(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.services import users as users_module

    service, _, _, _ = make(stored_user(EDITOR))
    created = run(create(service))
    run(service.key_resolve(created.secret))
    monkeypatch.setattr(users_module, "OIDC_ALLOWED_GROUPS", frozenset({"someone-else"}))
    _assert_generic_401(service, created.secret)


def test_an_owner_stored_before_logins_were_cannot_use_a_key() -> None:
    service, _, _, _ = make(stored_user(EDITOR, logged_in=False))
    _assert_generic_401(service, run(create(service)).secret)


# ── MongoDB: the two lookups this service adds ──────────────────────────────────────────────────────────────


@pytest.mark.network
def test_every_key_is_listed_for_an_operator_and_a_user_is_found_by_identity(mongo: Any) -> None:
    from src.database.api_key import ApiKeyDatabase
    from src.database.users import UsersDatabase

    async def scenario() -> tuple[list[str], Optional[UsersInternal], Optional[UsersInternal]]:
        db = ApiKeyDatabase()
        for sub, name, created in (("u2", "later", NOW), ("u1", "first", NOW - timedelta(days=1))):
            await db.key_insert(ApiKey(iss=EDITOR.iss, sub=sub, name=name, hash=key_hash(generate_key()),
                                       created_at=created, expires_at=created + timedelta(days=30)))
        users = UsersDatabase()
        await users.user_from_provider(stored_user(EDITOR).provider, groups=["modpack-admins"], login_at=NOW)
        return ([k.name for k in await db.key_list_every()], await users.user_find(EDITOR.iss, EDITOR.sub),
                await users.user_find(EDITOR.iss, "someone-else"))

    names, found, missing = mongo(scenario)
    assert names == ["first", "later"]
    assert found is not None and found.provider.sub == EDITOR.sub and found.groups == ["modpack-admins"]
    assert missing is None



def test_a_login_from_the_future_is_not_recent() -> None:
    """An `auth_time` ahead of the clock (an IdP clock running fast) counted as recent until that much time had passed,
    not 10 minutes (clean review, 2026-12-03). A minute of skew is allowed; an hour ahead is refused."""
    service, _keys, _audit, clock = make()
    now = clock()
    assert service.login_is_recent(now - timedelta(minutes=9))
    assert service.login_is_recent(now + timedelta(seconds=30))
    assert not service.login_is_recent(now + timedelta(hours=1))
    assert not service.login_is_recent(now - timedelta(minutes=11))
