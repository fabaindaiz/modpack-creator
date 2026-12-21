from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any, Optional
from src.database.users import UsersDatabase
from src.library.auth import authorize, parse_allowlist
from src.library.utils import getenv, getenv_opt
from src.model.users import UsersInternal, UsersProviderAuthentik
from src.exceptions import *

# Who may use the API besides being able to log in to the IdP (i-7985ee-c64e06). Required, so a
# deploy that forgets it does not start; an empty value authorizes nobody.
OIDC_ALLOWED_GROUPS = parse_allowlist(getenv("OIDC_ALLOWED_GROUPS"))
OIDC_OPERATOR_GROUPS = parse_allowlist(getenv("OIDC_OPERATOR_GROUPS"))
OIDC_ALLOWED_EMAILS = parse_allowlist(getenv_opt("OIDC_ALLOWED_EMAILS"))

class UsersService():
    def __init__(self,
            usersDB: UsersDatabase) -> None:
        self.usersDB = usersDB

    async def user_get(self, user_id: str) -> UsersInternal:
        return await self.usersDB.user_get(user_id)

    async def user_find(self, iss: str, sub: str) -> Optional[UsersInternal]:
        """The user with this identity, or None."""
        return await self.usersDB.user_find(iss, sub)

    async def login(self, claims: Mapping[str, Any]) -> UsersInternal:
        """
        Authorize the claims of a verified ID token and return the matching user.

        :param claims: The ID token claims (`token["userinfo"]`).
        :return: The UsersInternal object, created on the first authorized login.
        """
        if not authorize(claims, OIDC_ALLOWED_GROUPS, OIDC_ALLOWED_EMAILS):
            raise HTTP_403_FORBIDDEN(f"User '{claims.get('email')}' is not allowed to use this API")
        return await self.usersDB.user_from_provider(
            UsersProviderAuthentik(**claims),
            groups=claim_groups(claims),
            login_at=datetime.now(timezone.utc),
        )

    def operator_now(self, user: UsersInternal) -> bool:
        """Whether a user would still be an operator, from the groups their last login stored, against
        `OIDC_OPERATOR_GROUPS` as configured now (d-7985ee-8333a3): a marked API key asks this on every use. Fails
        closed: no login stored is not an operator."""
        return user.last_login_at is not None and bool(OIDC_OPERATOR_GROUPS & frozenset(user.groups))

    def authorized_now(self, user: UsersInternal) -> bool:
        """
        Whether a user would still be let in, from what their last login stored (the groups and
        `email_verified`), against the allow-lists as configured now (d-7985ee-84f6d6). An API key
        asks this on every use. Fails closed: a user with no login stored is not authorized.

        :param user: The stored user.
        :return: True if `authorize` passes on the stored login.
        """
        if user.last_login_at is None:
            return False
        stored = {
            "groups": list(user.groups),
            "email": user.provider.email,
            "email_verified": user.provider.email_verified,
        }
        return authorize(stored, OIDC_ALLOWED_GROUPS, OIDC_ALLOWED_EMAILS)


def claim_groups(claims: Mapping[str, Any]) -> list[str]:
    """The `groups` claim as a list of names; anything that is not a string is dropped."""
    raw = claims.get("groups")
    return [g for g in raw if isinstance(g, str)] if isinstance(raw, list) else []
