"""What an API key may do, checked in the services (d-7985ee-ea4bd5), as `operator_only` checks the role.

A key has a level per area (d-7985ee-949803, with Servers from d-7985ee-8b8143) and reaches every pack or only
some (d-7985ee-167102). `key_area(area, level)` marks a service method with the area and level it needs; the
check runs before the body awaits anything, so a key without the level gets 403 `insufficient_scope` before the
base is touched. `pack=` names the argument that holds the pack: a key limited to other packs gets 404, the same
answer as a pack that does not exist. `all_packs=True` marks an action that creates a pack or reaches every pack
(A6 of the plan): a limited key gets 403. `key_closed(reason)` marks what no key does whatever its permissions:
a server's writes and its files (d-7985ee-8b8143, d-7985ee-658aa9). `key_dangerous(actor, what)` refuses a
dangerous action to every key (403 `dangerous_action`, d-7985ee-a6964a, 058658, 658aa9): unlike the two
decorators it runs inside the method, once the service has read whether the change is dangerous (a loader that
differs, a mod that is installed, a build older than the one in force), and always before the first write.
A key marked «De operador» whose owner still is one (`key_limited` false) passes both, as a session does
(d-7985ee-734fba, d-7985ee-ac53bb).

A request without a key (a session) always passes: the panel's checks are the roles. `actor=None` is an internal
call (a job, the scheduler, another service after its own check) and passes too: every route passes its `Actor`,
which `tests/test_routes_key_scopes.py` proves by sending a key to every route of `/v1`.

Calls between services: the check is on the public method a route calls. A service that calls another inside
its own work (an import creating its pack and replacing its content) calls that service's private, undecorated
implementation after its own check, so importing never asks for Modpacks · edit; the pack scope is checked by
the caller.
"""
import functools
import inspect
from collections.abc import Callable, Coroutine, Iterable
from dataclasses import dataclass
from enum import Enum
from typing import Any, Literal, Optional, ParamSpec, TypeVar, Union

from fastapi import HTTPException

from src.exceptions import HTTP_404_NOT_FOUND, DangerousForKey, InsufficientScope
from src.model.users.actor import Actor, ActorKey
from src.model.users.api_key import ApiKeyPermissions


class Area(str, Enum):
    """The seven areas; each value is the field of `ApiKeyPermissions` that holds its level."""
    MODPACKS = "modpacks"
    BUILDS = "builds"
    NOTES = "notes"
    KNOWLEDGE = "knowledge"
    REPLACEMENTS = "replacements"
    IMPORT = "import_"
    SERVERS = "servers"


AREAS: tuple[Area, ...] = tuple(Area)
Level = Literal["read", "edit"]
_RANK = {"none": 0, "read": 1, "edit": 2}
# How the API names each area in an error (`/v1` speaks English, d-7985ee-9352c3).
AREA_NAMES: dict[Area, str] = {
    Area.MODPACKS: "Modpacks",
    Area.BUILDS: "Publish builds",
    Area.NOTES: "Notes",
    Area.KNOWLEDGE: "Knowledge",
    Area.REPLACEMENTS: "Global replacements",
    Area.IMPORT: "Import",
    Area.SERVERS: "Servers",
}


@dataclass(frozen=True)
class KeyRule:
    """What a marked method asks of a key: one of `areas` at `level` (None: no key, ever), and how it scopes."""
    areas: tuple[Area, ...]
    level: Optional[Level]
    pack: Optional[str] = None
    all_packs: bool = False
    new_pack_if_none: bool = False
    reason: str = ""


# "Class.method" of every method marked with `key_area` or `key_closed`, with its rule.
KEY_METHODS: dict[str, KeyRule] = {}

P = ParamSpec("P")
R = TypeVar("R")


def level_of(key: ActorKey, area: Area) -> str:
    level = getattr(key.permissions, area.value, "none")
    return level if level in _RANK else "none"


def key_allows(actor: Optional[Actor], area: Area, level: Level) -> bool:
    """Whether this caller may do `level` in `area`: always without a key."""
    if actor is None or actor.key is None:
        return True
    return _RANK[level_of(actor.key, area)] >= _RANK[level]


def scope_name(area: Area, level: Level) -> str:
    """The permission `level` in `area` as the 403's `WWW-Authenticate` names it (T16): the key's permission as its
    owner sets it (`import`, not the field `import_`), a colon and the level, as `modpacks:edit`. RFC 6749 §3.3's
    scope-token allows the colon; a space would split it in two."""
    field = ApiKeyPermissions.model_fields[area.value]
    return f"{field.alias or area.value}:{level}"


def key_require(actor: Optional[Actor], area: Area, level: Level) -> None:
    """403 `insufficient_scope` for a key without `level` in `area`, naming that scope."""
    if not key_allows(actor, area, level):
        raise InsufficientScope(f"This API key cannot {_verb(level)} in the area {AREA_NAMES[area]}",
                                scope=scope_name(area, level))


def key_packs(actor: Optional[Actor]) -> Optional[frozenset[str]]:
    """The packs this caller is limited to; None when it reaches every pack (a session, or a key for all)."""
    if actor is None or actor.key is None or actor.key.all_packs:
        return None
    return actor.key.bundle_ids


def in_scope(actor: Optional[Actor], bundle_id: Optional[str]) -> bool:
    """Whether this pack is within the caller's packs; no pack (None) is within only for a caller with all."""
    packs = key_packs(actor)
    if packs is None:
        return True
    return bundle_id is not None and str(bundle_id) in packs


def not_found(kind: str, ident: Optional[str]) -> HTTPException:
    """The 404 of something out of a key's scope: word for word the one the base answers when it does not exist
    (`src/database/`: «Bundle 'x' not found», «Note 'x' not found»…), so a key cannot tell them apart
    (d-7985ee-167102)."""
    return HTTP_404_NOT_FOUND(f"{kind} '{ident}' not found")


def key_pack(actor: Optional[Actor], bundle_id: Optional[str]) -> None:
    """404 for a pack out of the key's scope: the answer of a pack that does not exist (d-7985ee-167102)."""
    if not in_scope(actor, bundle_id):
        raise not_found("Bundle", bundle_id)


def key_all_packs(actor: Optional[Actor]) -> None:
    """403 for a key limited to some packs, before an action that creates a pack or reaches every pack (A6)."""
    if key_packs(actor) is not None:
        raise InsufficientScope("This API key is limited to some modpacks: this action needs a key for all of them")


def is_key(actor: Optional[Actor]) -> bool:
    """Whether this caller is an API key (not a session, not an internal call)."""
    return actor is not None and actor.key is not None


def key_limited(actor: Optional[Actor]) -> bool:
    """Whether this caller is a key that is not an operator: what no key did before operator keys
    (d-7985ee-8c565a) stays closed to it. A key marked «De operador» whose owner still is one does what the panel
    does (d-7985ee-734fba, ac53bb)."""
    return is_key(actor) and not (actor is not None and actor.is_operator)


def key_dangerous(actor: Optional[Actor], what: str) -> None:
    """403 `dangerous_action` for a key that is not an operator, whatever its permissions (d-7985ee-a6964a, 058658,
    658aa9): `what` says the action, in English as all of /v1 (d-7985ee-9352c3). A session passes, and so does an
    operator key (d-7985ee-ac53bb): the panel keeps asking both to confirm (d-7985ee-56a529). Called by the service
    before it writes anything, once it knows the action is dangerous."""
    if key_limited(actor):
        raise DangerousForKey(f"An API key cannot {what}: do it in the panel")


def _verb(level: Level) -> str:
    return "read" if level == "read" else "edit"


def _register(fn: Callable[..., Any], rule: KeyRule, decorator: str) -> inspect.Signature:
    if not inspect.iscoroutinefunction(fn):
        raise TypeError(f"{fn.__qualname__} is {decorator} but is not an async function")
    signature = inspect.signature(fn)
    if "actor" not in signature.parameters:
        raise TypeError(f"{fn.__qualname__} is {decorator} but has no 'actor' parameter")
    for name in (rule.pack,) if rule.pack else ():
        if name not in signature.parameters:
            raise TypeError(f"{fn.__qualname__} is {decorator} with pack={name!r}, which it has no parameter for")
    KEY_METHODS[fn.__qualname__] = rule
    return signature


def _caller(signature: inspect.Signature, args: Iterable[Any], kwargs: dict[str, Any]) -> tuple[Optional[Actor], dict[str, Any]]:
    bound = signature.bind(*args, **kwargs)
    bound.apply_defaults()
    actor = bound.arguments.get("actor")
    if actor is not None and not isinstance(actor, Actor):
        # Fail closed: something that is not a caller never passes as one.
        raise InsufficientScope("This action needs a known caller")
    return actor, bound.arguments


def key_area(area: Union[Area, tuple[Area, ...]], level: Level, *, pack: Optional[str] = None,
             all_packs: bool = False, new_pack_if_none: bool = False
             ) -> Callable[[Callable[P, Coroutine[Any, Any, R]]], Callable[P, Coroutine[Any, Any, R]]]:
    """Mark an async service method with an `actor` parameter as needing `level` in `area` from a key (a tuple:
    in any one of them; the body asks the precise one). `pack` names the argument holding the pack (404 out of
    scope); with `new_pack_if_none`, an empty one means a new pack, which a limited key may not create (403).
    `all_packs`: the action reaches every pack, and a limited key gets 403."""
    areas = area if isinstance(area, tuple) else (area,)
    if not areas:
        raise TypeError("key_area needs at least one area")
    rule = KeyRule(areas=areas, level=level, pack=pack, all_packs=all_packs, new_pack_if_none=new_pack_if_none)

    def decorate(fn: Callable[P, Coroutine[Any, Any, R]]) -> Callable[P, Coroutine[Any, Any, R]]:
        signature = _register(fn, rule, "key_area")

        @functools.wraps(fn)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            actor, arguments = _caller(signature, args, kwargs)
            if actor is not None and actor.key is not None:
                if not any(key_allows(actor, a, level) for a in areas):
                    if len(areas) == 1:
                        key_require(actor, areas[0], level)
                    raise InsufficientScope(f"This API key cannot {_verb(level)} in any of the areas "
                                            + ", ".join(AREA_NAMES[a] for a in areas))
                if all_packs:
                    key_all_packs(actor)
                if pack is not None:
                    value = arguments.get(pack)
                    if value is None:
                        if new_pack_if_none:
                            key_all_packs(actor)
                    else:
                        key_pack(actor, str(value))
            return await fn(*args, **kwargs)

        return wrapper

    return decorate


def key_closed(reason: str) -> Callable[[Callable[P, Coroutine[Any, Any, R]]], Callable[P, Coroutine[Any, Any, R]]]:
    """Mark an async service method with an `actor` parameter that no key may call, whatever its permissions, except
    an operator key (d-7985ee-734fba): 403 `insufficient_scope` with `reason`, before the body runs."""
    rule = KeyRule(areas=(), level=None, reason=reason)

    def decorate(fn: Callable[P, Coroutine[Any, Any, R]]) -> Callable[P, Coroutine[Any, Any, R]]:
        signature = _register(fn, rule, "key_closed")

        @functools.wraps(fn)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            actor, _ = _caller(signature, args, kwargs)
            if key_limited(actor):
                raise InsufficientScope(reason)
            return await fn(*args, **kwargs)

        return wrapper

    return decorate
