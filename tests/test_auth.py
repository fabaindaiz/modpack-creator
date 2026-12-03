"""Quién puede entrar (i-7985ee-c64e06): autenticarse en el IdP no basta para estar autorizado.

La decisión es una función pura sobre los claims del ID token, para probarla sin IdP ni base.
"""
import asyncio
from collections.abc import Sequence
from datetime import datetime, timezone
from typing import TYPE_CHECKING, Any, Optional, cast

import pytest
from starlette.requests import Request

from src.exceptions import HTTP_401_UNAUTHORIZED, HTTP_403_FORBIDDEN
from src.library.auth import authorize, parse_allowlist
from src.library.utils import as_utc
from src.model.users import UsersInternal, UsersProviderAuthentik

if TYPE_CHECKING:
    from tests.conftest import MongoRunner

GROUPS = frozenset({"modpack-admins"})
EMAILS = frozenset({"owner@example.org"})


def claims(**overrides: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "iss": "https://idp.example.org/application/o/modpack/",
        "sub": "abc123",
        "name": "Owner",
        "email": "someone@example.org",
        "email_verified": True,
        "groups": [],
    }
    base.update(overrides)
    return base


def test_member_of_an_allowed_group_is_authorized() -> None:
    assert authorize(claims(groups=["players", "modpack-admins"]), GROUPS, frozenset())


def test_allowlisted_email_is_authorized() -> None:
    assert authorize(claims(email="owner@example.org"), frozenset(), EMAILS)


def test_unverified_email_never_matches_the_email_allowlist() -> None:
    assert not authorize(claims(email="owner@example.org", email_verified=False), frozenset(), EMAILS)
    assert not authorize(claims(email="owner@example.org", email_verified=None), frozenset(), EMAILS)
    no_claim = claims(email="owner@example.org")
    del no_claim["email_verified"]
    assert not authorize(no_claim, frozenset(), EMAILS)


def test_group_membership_does_not_depend_on_the_email() -> None:
    # Authentik sends email_verified=False by default since 2025.10; a group is set by the IdP admin.
    assert authorize(claims(groups=["modpack-admins"], email_verified=False), GROUPS, frozenset())


def test_authenticated_but_not_allowed_is_refused() -> None:
    assert not authorize(claims(groups=["players"]), GROUPS, EMAILS)


def test_missing_groups_claim_only_leaves_the_email_path() -> None:
    no_groups = claims(email="owner@example.org")
    del no_groups["groups"]
    assert authorize(no_groups, GROUPS, EMAILS)
    assert not authorize(no_groups, GROUPS, frozenset())


def test_empty_configuration_refuses_everyone() -> None:
    assert not authorize(claims(groups=["modpack-admins"], email="owner@example.org"), frozenset(), frozenset())


def test_parse_allowlist() -> None:
    assert parse_allowlist(" a, b ,,c ") == frozenset({"a", "b", "c"})
    assert parse_allowlist("") == frozenset()
    assert parse_allowlist(None) == frozenset()


def test_identity_is_issuer_and_subject_not_email() -> None:
    stored = UsersProviderAuthentik(**claims())
    assert stored.users_validate(UsersProviderAuthentik(**claims(email="new-address@example.org")))
    assert not stored.users_validate(UsersProviderAuthentik(**claims(sub="someone-else")))
    assert not stored.users_validate(UsersProviderAuthentik(**claims(iss="https://other-idp.example.org/")))


def test_session_without_a_user_is_unauthenticated() -> None:
    from src.dependences import get_current_user

    request = Request({"type": "http", "headers": [], "session": {"_state_oauth2_x": "pending login"}})
    with pytest.raises(HTTP_401_UNAUTHORIZED):
        asyncio.run(get_current_user(request, credentials=None, users=cast(Any, None), keys=cast(Any, None)))


# What each login stores, so an API key can ask later whether its owner is still authorized
# (d-7985ee-84f6d6): the groups and `email_verified` of the last login, and when it was.

class RecordingUsersDatabase:
    """Records what `UsersService.login` hands to `UsersDatabase.user_from_provider`."""

    def __init__(self) -> None:
        self.calls: list[tuple[UsersProviderAuthentik, list[str], datetime]] = []

    async def user_from_provider(self, usersProvider: UsersProviderAuthentik, *, groups: Sequence[str],
                                 login_at: datetime) -> UsersInternal:
        self.calls.append((usersProvider, list(groups), login_at))
        return UsersInternal.model_construct(email=usersProvider.email, name=usersProvider.name,
                                             provider=usersProvider, groups=list(groups), last_login_at=login_at)


def stored_user(*, groups: Optional[list[str]] = None, email: str = "someone@example.org",
                email_verified: bool = True, logged_in: bool = True) -> UsersInternal:
    """A user as the database returns it; `logged_in=False` is one stored before logins were,
    built with the model's defaults for the new fields."""
    provider = UsersProviderAuthentik(**claims(email=email, email_verified=email_verified))
    if not logged_in:
        return UsersInternal.model_construct(email=email, name=provider.name, provider=provider)
    return UsersInternal.model_construct(email=email, name=provider.name, provider=provider,
                                         groups=groups if groups is not None else ["modpack-admins"],
                                         last_login_at=datetime.now(timezone.utc))


def test_login_hands_the_token_groups_and_the_time_to_the_database() -> None:
    from src.services.users import UsersService

    database = RecordingUsersDatabase()
    before = datetime.now(timezone.utc)
    user = asyncio.run(UsersService(cast(Any, database)).login(
        claims(groups=["modpack-admins", "players", 7], email_verified=False)))
    provider, groups, login_at = database.calls[0]
    assert groups == ["modpack-admins", "players"]
    assert provider.email_verified is False
    assert login_at.tzinfo is not None and before <= login_at <= datetime.now(timezone.utc)
    assert (user.groups, user.last_login_at) == (groups, login_at)


def test_a_refused_login_stores_nothing() -> None:
    from src.services.users import UsersService

    database = RecordingUsersDatabase()
    with pytest.raises(HTTP_403_FORBIDDEN):
        asyncio.run(UsersService(cast(Any, database)).login(claims(groups=["players"])))
    assert database.calls == []


def test_authorized_now_passes_a_member_of_an_allowed_group() -> None:
    from src.services.users import UsersService

    assert UsersService(cast(Any, None)).authorized_now(stored_user(groups=["modpack-admins"]))


def test_authorized_now_fails_when_the_group_leaves_the_allowlist(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.services import users as users_module

    monkeypatch.setattr(users_module, "OIDC_ALLOWED_GROUPS", frozenset({"someone-else"}))
    assert not users_module.UsersService(cast(Any, None)).authorized_now(stored_user(groups=["modpack-admins"]))


def test_authorized_now_fails_when_the_last_login_lost_the_group() -> None:
    from src.services.users import UsersService

    assert not UsersService(cast(Any, None)).authorized_now(stored_user(groups=["players"]))


def test_authorized_now_follows_the_stored_email_verified(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.services import users as users_module

    monkeypatch.setattr(users_module, "OIDC_ALLOWED_EMAILS", frozenset({"owner@example.org"}))
    service = users_module.UsersService(cast(Any, None))
    assert service.authorized_now(stored_user(groups=[], email="owner@example.org", email_verified=True))
    assert not service.authorized_now(stored_user(groups=[], email="owner@example.org", email_verified=False))


def test_authorized_now_fails_closed_for_a_user_stored_before_logins_were(monkeypatch: pytest.MonkeyPatch) -> None:
    """Nothing stored is not authorized, even with a verified, allowlisted email kept from the first login."""
    from src.services import users as users_module

    monkeypatch.setattr(users_module, "OIDC_ALLOWED_EMAILS", frozenset({"owner@example.org"}))
    legacy = stored_user(email="owner@example.org", email_verified=True, logged_in=False)
    assert legacy.groups == [] and legacy.last_login_at is None
    assert not users_module.UsersService(cast(Any, None)).authorized_now(legacy)


class FakeOAuth:
    def __init__(self, userinfo: dict[str, Any]) -> None:
        self.oauth2 = self
        self.userinfo = userinfo

    async def authorize_access_token(self, request: Request) -> dict[str, Any]:
        return {"userinfo": self.userinfo}


def test_the_login_callback_keeps_the_login_time_in_the_session_and_logout_clears_it() -> None:
    from src.routers.v1.auth import login_callback, logout
    from src.services.users import UsersService

    request = Request({"type": "http", "session": {}})
    oauth = FakeOAuth(claims(groups=["modpack-admins"]))
    users = UsersService(cast(Any, RecordingUsersDatabase()))
    asyncio.run(login_callback(request, redirect="/", authlib_oauth=cast(Any, oauth), users=users))
    login_at = datetime.fromisoformat(request.session["login_at"])
    assert login_at.tzinfo is not None
    assert abs((datetime.now(timezone.utc) - login_at).total_seconds()) < 60
    assert request.session["groups"] == ["modpack-admins"]

    asyncio.run(logout(request, redirect="/"))
    assert "login_at" not in request.session and "user" not in request.session


# The same against a real MongoDB (skipped without TEST_MONGODB_URI, like the rest of the base tests).

LOGIN_1 = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)
LOGIN_2 = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)


@pytest.mark.network
def test_every_login_stores_the_groups_email_verified_and_time(mongo: "MongoRunner") -> None:
    from src.database.users import UsersDatabase

    async def scenario() -> tuple[UsersInternal, UsersInternal, Optional[UsersInternal], int]:
        users = UsersDatabase()
        first = await users.user_from_provider(UsersProviderAuthentik(**claims()), groups=["modpack-admins"],
                                               login_at=LOGIN_1)
        again = await users.user_from_provider(UsersProviderAuthentik(**claims(email_verified=False)),
                                               groups=["players"], login_at=LOGIN_2)
        return first, again, await UsersInternal.get(first.id), await UsersInternal.count()

    first, again, stored, count = mongo(scenario)
    assert count == 1 and first.id == again.id
    assert first.groups == ["modpack-admins"]
    # The second login, without the group, replaces the groups of the user that already existed.
    for user in (again, stored):
        assert user is not None
        assert user.groups == ["players"]
        assert user.provider.email_verified is False
        assert user.last_login_at is not None and as_utc(user.last_login_at) == LOGIN_2


@pytest.mark.network
def test_a_user_stored_before_the_change_reads_with_nothing_stored(mongo: "MongoRunner") -> None:
    """New code, old document: the fields default, and `authorized_now` fails closed on them."""
    from src.services.users import UsersService

    async def scenario() -> Optional[UsersInternal]:
        old = await UsersInternal.get_pymongo_collection().insert_one({
            "email": "someone@example.org", "name": "Owner",
            "provider": UsersProviderAuthentik(**claims(groups=None)).model_dump(mode="json"),
        })
        return await UsersInternal.get(old.inserted_id)

    user = mongo(scenario)
    assert user is not None and user.groups == [] and user.last_login_at is None
    assert not UsersService(cast(Any, None)).authorized_now(user)


@pytest.mark.network
def test_a_legacy_user_matched_by_email_also_stores_the_login(mongo: "MongoRunner") -> None:
    from src.database.users import UsersDatabase

    async def scenario() -> UsersInternal:
        await UsersInternal.get_pymongo_collection().insert_one({
            "email": "someone@example.org", "name": "Old",
            "provider": {"type": "authentik", "iss": claims()["iss"], "name": "Old",
                         "email": "someone@example.org", "email_verified": True},
        })
        return await UsersDatabase().user_from_provider(UsersProviderAuthentik(**claims()),
                                                        groups=["modpack-admins"], login_at=LOGIN_1)

    user = mongo(scenario)
    assert user.groups == ["modpack-admins"]
    assert user.last_login_at is not None and as_utc(user.last_login_at) == LOGIN_1
