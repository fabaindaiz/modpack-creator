"""Per-user API keys (d-7985ee-36a9c9; the plan docs/superpowers/plans/2026-12-02-api-keys.md, task 3).

A key is created after a recent login (d-7985ee-42a7b3, d-7985ee-33ba13), always expires within a year
(d-7985ee-4f1e3f), and each user holds at most 10, revoked and expired ones included (d-7985ee-170188). Its owner
revokes it, or an operator does (d-7985ee-195bf5); a spent key can then be deleted to make room. A key never manages
keys, and a request with a key is an operator only when the key is marked so (d-7985ee-8c565a).

`key_resolve` turns a key into the `Actor` of a request, checking on every use that the owner would still be let in
(d-7985ee-84f6d6). Every refusal is the same generic 401, so nobody learns whether a key exists.

`API_KEYS` (d-7985ee-016ae3) is asked first, through `api_keys_enabled()`, by creating and by resolving: off, no key
authenticates and none is created. Listing, revoking and deleting still work: cleaning up is not a use of a key, and
an off switch must not keep a leaked key from being revoked.

Permissions are checked here, never in a route (d-7985ee-edef1e): the same rules hold for /v1 and for the panel.
"""
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from src.database.api_key import ApiKeyDatabase
from src.exceptions import (
    HTTP_403_FORBIDDEN,
    HTTP_404_NOT_FOUND,
    HTTP_409_CONFLICT,
    HTTP_422_UNPROCESSABLE_ENTITY,
    InsufficientScope,
    InvalidToken,
)
from src.library.auth.api_key import api_keys_enabled, generate_key, key_hash, visible_prefix
# How old the login may be to create a key (d-7985ee-42a7b3): one value for the service and the IdP's max_age.
from src.library.auth.rate import KeyRate
from src.library.auth.recent import RECENT_LOGIN

# How far ahead of this clock a login moment may be and still count, for an IdP whose clock runs a little fast.
LOGIN_CLOCK_SKEW = timedelta(minutes=1)
from src.library.utils import as_utc, utcnow
from src.model.audit import AuditTarget
from src.model.users import ApiKey, ApiKeyPermissions
from src.model.users.actor import Actor, ActorKey, ActorRef
from src.services.audit import AuditSink
from src.services.users import UsersService

# Every key a user holds counts, revoked and expired too (d-7985ee-170188).
KEY_CAP = 10
# The spans offered, in days; 30 when none is chosen (d-7985ee-4f1e3f).
EXPIRY_DAYS = (7, 30, 90, 365)
DEFAULT_EXPIRY_DAYS = 30
MAX_EXPIRY = timedelta(days=365)
NAME_MAX = 100
# `last_used_at` is written at most this often per key (task 8): «Último uso» is shown to the minute or coarser, and a
# script making requests every second would otherwise write on every one.
LAST_USED_EVERY = timedelta(minutes=1)

logger = logging.getLogger("modpack.api_keys")

# Why a job an API key queued did not run (task 8): the key no longer holds. English like every error; the panel reads
# its Spanish through src/web/messages.py (text not yet seen by the owner).
KEY_SPENT = ("The API key that asked for this job is no longer valid: it was revoked, expired or deleted, or API "
             "keys are turned off. Nothing was done.")



@dataclass(frozen=True)
class NewApiKey:
    """A key just created and its secret: the only time the secret exists outside the caller's hands."""
    key: ApiKey
    secret: str


def _target(key: ApiKey) -> AuditTarget:
    # By id and name, never the secret (d-7985ee-170188): the events outlive a deleted key.
    return AuditTarget(kind="api_key", id=str(key.id), name=key.name)


def _refuse_a_key(actor: Actor) -> None:
    if actor.key is not None:
        raise InsufficientScope("An API key cannot create, revoke or delete API keys: use the panel")


def _owns(actor: Actor, key: ApiKey) -> bool:
    return (key.iss, key.sub) == (actor.iss, actor.sub)


class ApiKeyService:
    def __init__(self, keyDB: ApiKeyDatabase, users: UsersService, audit: AuditSink,
                 clock: Callable[[], datetime] = utcnow, rate: Optional[KeyRate] = None) -> None:
        self.keyDB = keyDB
        self.users = users
        self.audit = audit
        self.clock = clock
        # Each key's requests of the minute (task 8), in this process: the service is a singleton.
        self.rate = rate or KeyRate()

    def _expiry(self, now: datetime, expires_in_days: Optional[int], expires_on: Optional[date]) -> datetime:
        """When a new key expires: one of the offered spans, or a date (it works through that day, UTC) or a moment;
        never none, never in the past, never more than a year away."""
        if expires_in_days is not None and expires_on is not None:
            raise HTTP_422_UNPROCESSABLE_ENTITY("Choose either a number of days or a date for the key to expire")
        if expires_on is None:
            days = DEFAULT_EXPIRY_DAYS if expires_in_days is None else expires_in_days
            if days not in EXPIRY_DAYS:
                raise HTTP_422_UNPROCESSABLE_ENTITY("An API key expires in 7, 30, 90 or 365 days")
            return now + timedelta(days=days)
        if isinstance(expires_on, datetime):  # a moment (a datetime is also a date)
            expires_at = as_utc(expires_on)
            if not now < expires_at <= now + MAX_EXPIRY:
                raise HTTP_422_UNPROCESSABLE_ENTITY("An API key expires after today and within a year")
            return expires_at
        if not now.date() < expires_on <= (now + MAX_EXPIRY).date():
            raise HTTP_422_UNPROCESSABLE_ENTITY("An API key expires after today and within a year")
        return datetime.combine(expires_on + timedelta(days=1), time(), tzinfo=timezone.utc)

    def login_is_recent(self, login_at: Optional[datetime]) -> bool:
        """Whether a login at `login_at` still lets its session create a key: none is an old one
        (d-7985ee-33ba13). `key_create` asks this, and the panel asks it to offer the form or the login."""
        if login_at is None:
            return False
        # A moment ahead of the clock counts only within LOGIN_CLOCK_SKEW: an IdP clock running fast would otherwise keep
        # a login «recent» for as long as it runs ahead, not 10 minutes (clean review, 2026-12-03).
        age = self.clock() - as_utc(login_at)
        return -LOGIN_CLOCK_SKEW <= age <= RECENT_LOGIN

    async def key_create(self, actor: Actor, *, name: str, permissions: ApiKeyPermissions,
                         login_at: Optional[datetime], all_packs: bool = False, bundle_ids: Sequence[str] = (),
                         expires_in_days: Optional[int] = None, expires_on: Optional[date] = None,
                         operator: bool = False) -> NewApiKey:
        """Create a key for the actor and give its secret back, once; only its hash is stored. `login_at` is when the
        actor's session logged in: none, or older than 10 minutes, is refused (d-7985ee-33ba13). `operator` marks it
        «De operador», which only an operator may do (d-7985ee-1488b6)."""
        if not api_keys_enabled():
            raise HTTP_403_FORBIDDEN("API keys are turned off here: set API_KEYS to enabled to use them",
                                     code="api_keys_disabled")
        _refuse_a_key(actor)
        if operator and not actor.is_operator:
            raise HTTP_403_FORBIDDEN("Only an operator can create an operator API key")
        now = self.clock()
        if not self.login_is_recent(login_at):
            raise HTTP_403_FORBIDDEN("Creating an API key needs a login from the last 10 minutes: log in again",
                                     code="recent_login_required")
        name = name.strip()
        if not name or len(name) > NAME_MAX:
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"An API key needs a name of 1 to {NAME_MAX} characters")
        expires_at = self._expiry(now, expires_in_days, expires_on)
        if await self.keyDB.key_count(actor.iss, actor.sub) >= KEY_CAP:
            raise HTTP_409_CONFLICT(
                "You have 10 API keys, revoked and expired ones included: delete one to create another",
                code="key_limit_reached")
        secret = generate_key()
        key = await self.keyDB.key_insert(ApiKey(
            iss=actor.iss, sub=actor.sub, name=name, hash=key_hash(secret), prefix=visible_prefix(secret),
            permissions=permissions, all_packs=all_packs,
            bundle_ids=[] if all_packs else list(dict.fromkeys(bundle_ids)),
            created_at=now, expires_at=expires_at, operator=operator))
        await self.audit.record(actor, "api_key.create", _target(key), {
            "prefix": key.prefix, "expires_at": expires_at.isoformat(),
            "permissions": key.permissions.model_dump(), "all_packs": key.all_packs, "bundle_ids": key.bundle_ids,
            "operator": key.operator})
        return NewApiKey(key=key, secret=secret)

    async def key_list(self, actor: Actor) -> list[ApiKey]:
        """The actor's own keys, revoked and expired ones included (a read)."""
        return await self.keyDB.key_list(actor.iss, actor.sub)

    async def key_list_all(self, actor: Actor) -> list[ApiKey]:
        """Every key, for an operator (d-7985ee-195bf5; a read). Not `operator_only`: it writes nothing, and the
        role table lists writes."""
        if not actor.is_operator:
            raise HTTP_403_FORBIDDEN("Only an operator sees every API key")
        return await self.keyDB.key_list_every()

    async def key_owner_names(self, actor: Actor, keys: Sequence[ApiKey]) -> dict[tuple[str, str], str]:
        """The name of each key's owner, by `(iss, sub)`, for the operator's list (d-7985ee-195bf5; a read): the
        IdP's name, then the email, then the subject of an owner no longer stored."""
        if not actor.is_operator:
            raise HTTP_403_FORBIDDEN("Only an operator sees every API key")
        names: dict[tuple[str, str], str] = {}
        for owner in dict.fromkeys((key.iss, key.sub) for key in keys):
            user = await self.users.user_find(*owner)
            names[owner] = next((v for v in ((user.name, user.email) if user else ()) if v), owner[1])
        return names

    async def _managed(self, actor: Actor, key_id: str) -> ApiKey:
        """The key the actor may revoke or delete: theirs, or anyone's for an operator (like `NoteService.archive`).
        Never by a key, except an operator key (d-7985ee-734fba)."""
        if not actor.is_operator:
            _refuse_a_key(actor)
        key = await self.keyDB.key_get(key_id)
        if key is None:
            raise HTTP_404_NOT_FOUND(f"API key {key_id} not found")
        if not _owns(actor, key) and not actor.is_operator:
            raise HTTP_403_FORBIDDEN("Only an operator manages the API key of another person")
        return key

    async def key_revoke(self, actor: Actor, key_id: str) -> ApiKey:
        """Revoke a key, at once: the next request with it is a 401. Revoking again keeps the first time."""
        await self._managed(actor, key_id)
        revoked = await self.keyDB.key_revoke(key_id, self.clock())
        if revoked is None:
            raise HTTP_404_NOT_FOUND(f"API key {key_id} not found")
        await self.audit.record(actor, "api_key.revoke", _target(revoked), {"prefix": revoked.prefix})
        return revoked

    async def key_delete(self, actor: Actor, key_id: str) -> None:
        """Delete a revoked or expired key, to make room under the cap (d-7985ee-170188); an active one is a 409. The
        audit keeps its id and name."""
        key = await self._managed(actor, key_id)
        if not await self.keyDB.key_delete_spent(key_id, self.clock()):
            if await self.keyDB.key_get(key_id) is None:
                raise HTTP_404_NOT_FOUND(f"API key {key_id} not found")
            raise HTTP_409_CONFLICT("Only a revoked or expired API key can be deleted: revoke it first", code="key_active")
        await self.audit.record(actor, "api_key.delete", _target(key), {"prefix": key.prefix})

    async def key_resolve(self, secret: str) -> Actor:
        """The Actor of a request that came with `secret`: its owner, with the key's permissions and packs, an operator
        only when the key is marked and its owner still is one (d-7985ee-8333a3). A malformed, unknown, revoked or expired key, an owner gone or no longer authorized, and any key
        while API_KEYS is off are the same `InvalidToken`. A key that resolves counts one request against its
        minute (`KeyRate`: past it, a 429) and is stamped as used, at most once every `LAST_USED_EVERY`."""
        if not api_keys_enabled():
            raise InvalidToken()
        key = await self.keyDB.key_find(secret)
        if key is None:
            raise InvalidToken()
        actor = await self._actor_of(key)
        self.rate.take(str(key.id))
        await self._stamp_used(key)
        return actor

    async def key_rebuild(self, ref: ActorRef) -> Actor:
        """The Actor of a job an API key queued (`ref.key_id`), when the job runs: the key again by its id, under the
        same rules as a request (`InvalidToken` if it was revoked, expired or deleted meanwhile, its owner is no
        longer let in, or API_KEYS is off), so the job does what the key may and its audit names it. Not counted
        against the key's minute nor stamped as used: the request that queued it was."""
        if not api_keys_enabled() or ref.key_id is None:
            raise InvalidToken()
        key = await self.keyDB.key_get(ref.key_id)
        if key is None or (key.iss, key.sub) != (ref.iss, ref.sub):
            raise InvalidToken()
        return await self._actor_of(key)

    async def _actor_of(self, key: ApiKey) -> Actor:
        """The Actor of a stored key that still holds: not revoked, not expired, its owner still let in. A marked
        key is an operator while its owner's last login still puts them in `OIDC_OPERATOR_GROUPS`; otherwise it serves
        as an editor (d-7985ee-8333a3)."""
        if key.revoked_at is not None or as_utc(key.expires_at) <= self.clock():
            raise InvalidToken()
        owner = await self.users.user_find(key.iss, key.sub)
        if owner is None or not self.users.authorized_now(owner):
            raise InvalidToken()
        name = next((v for v in (owner.name, owner.email) if v), key.sub)
        operator = key.operator and self.users.operator_now(owner)
        return Actor(iss=key.iss, sub=key.sub, name=name, groups=frozenset(owner.groups), is_operator=operator,
                     key=ActorKey(id=str(key.id), name=key.name, permissions=key.permissions,
                                  all_packs=key.all_packs, bundle_ids=frozenset(key.bundle_ids),
                                  operator=key.operator))

    async def _stamp_used(self, key: ApiKey) -> None:
        """`last_used_at`, written only when the stored one is `LAST_USED_EVERY` old: the request has just read the
        key, so most requests write nothing. A failing write is logged and the request goes on: when a key was last
        used is a hint for its owner, never a reason to refuse a valid key."""
        now = self.clock()
        if key.last_used_at is not None and now - as_utc(key.last_used_at) < LAST_USED_EVERY:
            return
        try:
            await self.keyDB.key_touch(str(key.id), now, now - LAST_USED_EVERY)
        except Exception:
            logger.warning("stamping an API key as used failed", exc_info=True, extra={"key_id": str(key.id)})


# Why an operator's job that an API key queued did not run: the key no longer holds the operator role. In English,
# as all of /v1 (d-7985ee-9352c3); the panel shows its Spanish through src/web/messages.py (text «sin ver»).
OPERATOR_KEY_SPENT = ("The API key that asked for this job no longer holds the operator role: it was revoked, expired "
                      "or deleted, its owner is no longer an operator, or API keys are turned off. Nothing was done.")


async def operator_job_actor(ref: ActorRef, keys: Optional["ApiKeyService"]) -> Actor:
    """Who runs an operator's job (an import, an update, a rollback), from who asked for it: a session's request
    runs as that operator, as it always did (only an operator could queue it); an API key's runs as that key again,
    and only while it is still an operator's (d-7985ee-8333a3, M1's review). `InvalidToken` otherwise, before the
    job does anything: the handler fails it with `OPERATOR_KEY_SPENT`."""
    if ref.key_id is None:
        return Actor(iss=ref.iss, sub=ref.sub, name=ref.name, groups=frozenset(), is_operator=True)
    actor = await job_actor(ref, keys)
    if not actor.is_operator:
        raise InvalidToken()
    return actor


async def job_actor(ref: ActorRef, keys: Optional["ApiKeyService"]) -> Actor:
    """Who runs a job, from who asked for it (`job.requested_by`): a session's request runs as that person, never an
    operator (each handler that needs the role says so itself); an API key's runs as that key again
    (`ApiKeyService.key_rebuild`), and fails closed without the key service. `InvalidToken` when the key no longer
    holds: the handler fails the job before doing anything."""
    if ref.key_id is None:
        return Actor(iss=ref.iss, sub=ref.sub, name=ref.name, groups=frozenset(), is_operator=False)
    if keys is None:
        raise InvalidToken()
    return await keys.key_rebuild(ref)
