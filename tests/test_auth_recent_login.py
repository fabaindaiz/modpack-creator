"""A recent login before creating an API key (d-7985ee-bc0725): `/v1/login?recent=true` asks the IdP for OIDC
`max_age`, the callback keeps the token's `auth_time`, and logout forgets it."""

import asyncio
from datetime import datetime, timezone
from typing import Any, Optional, cast

import pytest
from starlette.requests import Request


class FakeAuthlib:
    def __init__(self, userinfo: Optional[dict[str, Any]] = None) -> None:
        self.oauth2 = self
        self.userinfo = userinfo or {}
        self.redirects: list[dict[str, Any]] = []

    async def authorize_redirect(self, request: Request, redirect_uri: Any, **kwargs: Any) -> str:
        self.redirects.append(kwargs)
        return "redirected"

    async def authorize_access_token(self, request: Request) -> dict[str, Any]:
        return {"userinfo": self.userinfo}


class LoginRequest:
    """What `login` reads of its request: the session and the callback's URL."""

    def __init__(self) -> None:
        self.session: dict[str, Any] = {}

    def url_for(self, name: str) -> Any:
        from starlette.datastructures import URL

        assert name == "login_callback"
        return URL("https://testserver/v1/login/callback")


def login_request() -> Any:
    return LoginRequest()


def test_a_recent_login_asks_the_idp_for_max_age_600() -> None:
    from src.routers.v1.auth import login

    oauth = FakeAuthlib()
    asyncio.run(login(login_request(), redirect="/ajustes/claves", recent=True, authlib_oauth=cast(Any, oauth)))
    asyncio.run(login(login_request(), redirect="/", recent=False, authlib_oauth=cast(Any, oauth)))
    assert oauth.redirects == [{"max_age": 600}, {}]


def test_the_callback_keeps_the_tokens_auth_time_and_logout_clears_it() -> None:
    from src.routers.v1.auth import login_callback, logout
    from src.services.users import UsersService
    from tests.test_auth import RecordingUsersDatabase, claims

    authenticated = datetime(2026, 12, 3, 11, 58, tzinfo=timezone.utc)
    request = Request({"type": "http", "session": {"auth_time": "2026-01-01T00:00:00+00:00"}})
    users = UsersService(cast(Any, RecordingUsersDatabase()))
    oauth = FakeAuthlib(claims(groups=["modpack-admins"], auth_time=int(authenticated.timestamp())))
    asyncio.run(login_callback(request, redirect="/", authlib_oauth=cast(Any, oauth), users=users))
    assert datetime.fromisoformat(request.session["auth_time"]) == authenticated

    # A token without `auth_time` leaves no stale one behind: that login is an old one.
    oauth = FakeAuthlib(claims(groups=["modpack-admins"]))
    asyncio.run(login_callback(request, redirect="/", authlib_oauth=cast(Any, oauth), users=users))
    assert "auth_time" not in request.session

    request.session["auth_time"] = authenticated.isoformat()
    asyncio.run(logout(request, redirect="/"))
    assert "auth_time" not in request.session


@pytest.mark.parametrize("auth_time", ["soon", True, None, [1]])
def test_a_malformed_auth_time_is_not_kept(auth_time: Any) -> None:
    from src.routers.v1.auth import login_callback
    from src.services.users import UsersService
    from tests.test_auth import RecordingUsersDatabase, claims

    request = Request({"type": "http", "session": {}})
    users = UsersService(cast(Any, RecordingUsersDatabase()))
    oauth = FakeAuthlib(claims(groups=["modpack-admins"], auth_time=auth_time))
    asyncio.run(login_callback(request, redirect="/", authlib_oauth=cast(Any, oauth), users=users))
    assert "auth_time" not in request.session

