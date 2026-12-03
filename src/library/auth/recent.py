"""A recent login, made real with the IdP (d-7985ee-bc0725).

The panel's session says when the panel last saw a login, but with single sign-on a login can be a redirect that
asks the person nothing. OpenID Connect Core 1.0 gives the client two tools: the `max_age` request parameter, «the
allowable elapsed time in seconds since the last time the End-User was actively authenticated by the OP», and the
ID token's `auth_time` claim, the «time when the End-User authentication occurred», REQUIRED when `max_age` was
sent (§2, §3.1.2.1). The client SHOULD check `auth_time` itself and ask again if too much time passed (§3.1.3.7,
item 13): authlib only checks that the claim is there and is a number. authentik asks for the credentials again
when its login event is older than `max_age`, and sets `auth_time` to that login event's time.

So the login that leads to creating a key asks for `max_age=RECENT_LOGIN`, the callback keeps the token's
`auth_time` in the session (`AUTH_TIME`), and the key service measures that moment, never the panel's own login
time. A session without it is an old login (d-7985ee-33ba13, fail closed).
"""
from collections.abc import Mapping, MutableMapping
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

# How old the last authentication may be to create an API key (d-7985ee-42a7b3).
RECENT_LOGIN = timedelta(minutes=10)
MAX_AGE = int(RECENT_LOGIN.total_seconds())
# The session's key for the ID token's `auth_time`, as an ISO 8601 moment in UTC.
AUTH_TIME = "auth_time"


def keep_auth_time(session: MutableMapping[str, Any], claims: Mapping[str, Any]) -> None:
    """Keep the claims' `auth_time` (seconds since the epoch, a JSON number) in the session, or drop any kept one:
    a token without it, or with anything else there, leaves an old login."""
    raw = claims.get("auth_time")
    if isinstance(raw, (int, float)) and not isinstance(raw, bool):
        try:
            session[AUTH_TIME] = datetime.fromtimestamp(raw, tz=timezone.utc).isoformat()
            return
        except (OverflowError, OSError, ValueError):
            pass
    session.pop(AUTH_TIME, None)


def auth_time_of(session: Mapping[str, Any]) -> Optional[datetime]:
    """When the person last authenticated at the IdP, from the session; None when it is not known."""
    raw = session.get(AUTH_TIME)
    if not isinstance(raw, str):
        return None
    try:
        value = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return value if value.tzinfo is not None else None
