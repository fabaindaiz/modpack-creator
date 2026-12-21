"""Every route of /v1 asks an API key for its area, level and pack in the service (tasks 5 and 15 of the API keys
plan; d-7985ee-949803, 167102, 8b8143, 658aa9, ea4bd5).

The routes are discovered, not listed: the real routes of `/v1`, and for each one the service methods its body
calls, resolved by type (the receiver is a parameter of the endpoint annotated with a service class), so
`notes.get` is `NoteService.get` and never another class's `get`. Every one of those methods is marked with
`key_area` or `key_closed` (`KEY_METHODS`) or is an operator's (`OPERATOR_METHODS`: only a key marked as operator
is one, d-7985ee-8c565a), or the route is in `UNMARKED_ROUTES` with its reason.

Then each route is sent, with a key's `Actor` in place of the session's:
- a key with no permission at all gets 403 on every route, before the base is touched: the tests open no
  connection, so a route that reached MongoDB or an API would answer an error, not a 403;
- a key that reads everything gets 403 on every write;
- a key that edits everything but only pack A gets 404 on every route that names pack B (in its path, `into`
  or `bundle_id`), and 403 on what creates a pack or reaches every pack (A6).
The reads that find their pack in the base (a note, a server, a job, an entry of the knowledge base) are pinned
in `tests/test_api_key_scopes.py` with doubles.

Known limits:
- The call graph is the endpoint's own body: a helper function of the router module is not followed (no /v1 route
  calls a service through one today; `_into`, `_upload_room` and `_copy_room` call none).
- Bodies are built from the route's models with a placeholder per type; a route whose placeholder body fails
  validation answers 422, and the test names it rather than passing it.
"""
import ast
import inspect
import re
import textwrap
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from types import UnionType
from typing import Annotated, Any, Literal, Optional, Union, get_args, get_origin

import pytest
from fastapi import FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from pydantic import BaseModel

from src.model.users.actor import Actor, ActorKey
from src.routers.v1.marks import service_calls  # noqa: F401  (also imported from here by other tests)
from src.model.users.api_key import ApiKeyPermissions

PACK_A = "a" * 24
PACK_B = "b" * 24
# A note, an entry, a job that does not exist: well formed, since a malformed id is a 422 before the service (T10).
DOCUMENT_ID = "c" * 24
UNSAFE = {"POST", "PUT", "PATCH", "DELETE"}
# Routes of /v1 that reach no marked method, each with its reason. A new one has to justify itself here.
UNMARKED_ROUTES: dict[tuple[str, str], str] = {
    ("src.routers.v1.users", "users_me"): (
        "«users/me» answers any key (inventory #68): it reads the caller's own user, never a pack"),
    ("src.routers.v1.auth", "login"): "the browser's OIDC login (inventory #93): out of the schema, never a key's",
    ("src.routers.v1.auth", "login_callback"): "the IdP's return (inventory #94): out of the schema, never a key's",
    ("src.routers.v1.auth", "logout"): "the browser's logout (inventory #95): out of the schema, never a key's",
}


def app() -> FastAPI:
    import main  # noqa: F401  wires the container
    from src.routers.v1 import include_routers_v1

    application = FastAPI()
    include_routers_v1(application)
    return application


def key_actor(permissions: ApiKeyPermissions, *, all_packs: bool = True,
              bundle_ids: frozenset[str] = frozenset()) -> Actor:
    """A key's caller whose owner is an operator: the key must still be nothing more than its permissions."""
    return Actor(iss="https://idp.test", sub="op-1", name="Olga Operator",
                 groups=frozenset({"modpack-admins", "modpack-operators"}), is_operator=True,
                 key=ActorKey(id="k1", name="ci", permissions=permissions, all_packs=all_packs, bundle_ids=bundle_ids))


NOTHING = ApiKeyPermissions()
READ_ALL = ApiKeyPermissions.model_validate({"modpacks": "read", "builds": "read", "notes": "read", "knowledge": "read",
                                          "replacements": "read", "import": "read", "servers": "read"})
EDIT_ALL = ApiKeyPermissions.model_validate({"modpacks": "edit", "builds": "edit", "notes": "edit", "knowledge": "edit",
                                          "replacements": "edit", "import": "edit", "servers": "read"})


def marked() -> set[str]:
    import main  # noqa: F401  importing the services registers their methods
    from src.library.auth.roles import OPERATOR_METHODS
    from src.library.auth.scopes import KEY_METHODS

    return set(KEY_METHODS) | set(OPERATOR_METHODS)


def is_document_id(info: Any) -> bool:
    """Whether a parameter declares the ObjectId pattern of `src/routers/v1/params.py`."""
    from src.routers.v1.params import OBJECT_ID

    return any(getattr(m, "pattern", None) == OBJECT_ID for m in info.metadata)


def flat(dependant: Dependant) -> Iterator[Dependant]:
    yield dependant
    for sub in dependant.dependencies:
        yield from flat(sub)


def sample(annotation: Any, name: str = "") -> Any:
    """A value FastAPI accepts for this type: the first member of an enum or a Literal, one item in a list."""
    if name in ("into", "bundle_id", "id"):
        return PACK_B
    if name == "mode":
        return "A"
    origin = get_origin(annotation)
    if origin is Annotated:
        return sample(get_args(annotation)[0], name)
    if origin in (Union, UnionType):
        return sample(next(a for a in get_args(annotation) if a is not type(None)), name)
    if origin is Literal:
        return get_args(annotation)[0]
    if origin in (list, set, tuple):
        return [sample(get_args(annotation)[0])] if get_args(annotation) else []
    if origin is dict:
        return {}
    if inspect.isclass(annotation):
        if issubclass(annotation, Enum):
            return next(iter(annotation)).value
        if issubclass(annotation, BaseModel):
            return {f.alias or n: sample(f.annotation, n) for n, f in annotation.model_fields.items()}
        if issubclass(annotation, bool):
            return False
        if issubclass(annotation, int):
            return 1
        if issubclass(annotation, datetime):
            return "2026-01-01T00:00:00Z"
    return "x"


@dataclass
class Route:
    method: str
    path: str
    key: tuple[str, str]
    calls: set[str]
    params: dict[str, Any] = field(default_factory=dict)
    body: Any = None
    names_pack: bool = False


def routes(application: FastAPI) -> list[Route]:
    found = []
    for context in iter_route_contexts(application.routes):
        if not isinstance(context.original_route, APIRoute):
            continue
        endpoint, path, verbs = context.endpoint, context.path, context.methods
        assert endpoint is not None and path is not None and verbs is not None
        dependants = list(flat(context.dependant))
        names_pack = False
        for param in (p for d in dependants for p in d.path_params):
            value = sample(param.field_info.annotation, param.alias) if param.alias == "id" and \
                path.startswith("/v1/modpack/") else DOCUMENT_ID if is_document_id(param.field_info) \
                else sample(param.field_info.annotation)
            names_pack |= value == PACK_B
            path = path.replace("{" + param.alias + "}", str(value))
        params = {p.alias: sample(p.field_info.annotation, p.alias)
                  for d in dependants for p in d.query_params
                  if p.field_info.is_required() or p.alias in ("into", "bundle_id")}
        names_pack |= PACK_B in params.values()
        bodies = [p for d in dependants for p in d.body_params]
        body: Any = None
        if len(bodies) == 1 and not getattr(bodies[0].field_info, "embed", False):
            body = sample(bodies[0].field_info.annotation, bodies[0].alias)
        elif bodies:
            body = {p.alias: sample(p.field_info.annotation, p.alias) for p in bodies}
        names_pack |= isinstance(body, dict) and body.get("bundle_id") == PACK_B
        for verb in sorted(verbs):
            found.append(Route(verb, path, (endpoint.__module__, endpoint.__name__), service_calls(endpoint),
                               params, body, names_pack))
    return found


def answers(actor: Actor, chosen: list[Route]) -> dict[str, tuple[int, str]]:
    from src.dependences import get_current_actor, get_current_user

    application = app()
    application.dependency_overrides[get_current_actor] = lambda: actor

    def no_session() -> None:
        raise AssertionError("a /v1 route asked for the session's user instead of the actor")

    application.dependency_overrides[get_current_user] = no_session
    client = TestClient(application, raise_server_exceptions=False)
    result = {}
    for route in chosen:
        response = client.request(route.method, route.path, params=route.params,
                                  json=route.body if route.body is not None else None)
        try:
            code = response.json().get("code", "")
        except (ValueError, AttributeError):
            code = ""
        result[f"{route.method} {route.path}"] = (response.status_code, code)
    return result


def swept(application: FastAPI) -> list[Route]:
    return [r for r in routes(application) if r.key not in UNMARKED_ROUTES]


def test_every_route_reaches_only_marked_methods_or_is_listed() -> None:
    application = app()
    known = marked()
    every = routes(application)
    assert len({r.key for r in every}) >= 60, "the sweep found fewer /v1 routes than exist: discovery broke"
    unmarked = sorted(f"{r.method} {r.path} -> {sorted(r.calls - known) or 'no service call'}"
                      for r in every if r.key not in UNMARKED_ROUTES and (not r.calls or r.calls - known))
    assert unmarked == [], "routes of /v1 that reach a service method no key check marks: " + "; ".join(unmarked)
    stale = sorted(k for k in UNMARKED_ROUTES if k not in {r.key for r in every})
    assert stale == [], f"UNMARKED_ROUTES names routes that no longer exist: {stale}"


def test_a_key_without_permissions_gets_403_on_every_route_before_the_base() -> None:
    chosen = swept(app())
    result = answers(key_actor(NOTHING), chosen)
    assert len(result) == len(chosen) == 66
    wrong = {k: v for k, v in result.items() if v != (403, "insufficient_scope") and v[0] != 403}
    assert wrong == {}
    # A key's 403 says why; an operator's method says the role.
    assert any(code == "insufficient_scope" for _, code in result.values())


def test_a_read_only_key_gets_403_on_every_write() -> None:
    chosen = [r for r in swept(app()) if r.method in UNSAFE]
    result = answers(key_actor(READ_ALL), chosen)
    assert len(result) == len(chosen) == 40
    assert {k: v for k, v in result.items() if v[0] != 403} == {}


GLOBAL_WRITES = {
    ("POST", "/v1/modpack"),
    ("PUT", "/v1/replacement/x"),
    ("DELETE", "/v1/replacement/x"),
}


def test_a_key_limited_to_pack_a_gets_404_on_every_route_of_pack_b() -> None:
    from src.library.auth.roles import OPERATOR_METHODS

    every = swept(app())
    # An operator's route that names a pack (linking a server) is a 403 for any key: the Pterodactyl test pins it.
    chosen = [r for r in every if r.names_pack and not r.calls <= OPERATOR_METHODS]
    actor = key_actor(EDIT_ALL, all_packs=False, bundle_ids=frozenset({PACK_A}))
    result = answers(actor, chosen)
    # The 26 routes under /v1/modpack/{id}, the three imports into a pack, the two of knowledge with a `bundle_id`
    # and compare with one.
    assert len(result) == 32
    assert {k: v for k, v in result.items() if v[0] != 404} == {}
    # What creates a pack or reaches every pack is a 403 for a limited key (A6), also an import without `into`.
    creating = [r for r in every if (r.method, r.path) in GLOBAL_WRITES or
                (r.path.startswith("/v1/modpack/import/") and r.method == "POST")]
    for route in creating:
        route.params = {k: v for k, v in route.params.items() if k != "into"}
    created = answers(actor, creating)
    assert len(created) == len(GLOBAL_WRITES) + 3
    assert {k: v for k, v in created.items() if v != (403, "insufficient_scope")} == {}


def test_no_unmarked_key_reaches_a_pterodactyl_write(monkeypatch: pytest.MonkeyPatch) -> None:
    """Risk 1 of the plan (d-7985ee-8b8143; since d-7985ee-734fba, for a key not marked as operator): with every area at its highest, every write
    of /v1/server… is a 403 and nothing calls `PterodactylAPI._write`; the files of a server too (658aa9)."""
    from src.library.api.client.pterodactyl import PterodactylAPI

    writes: list[Any] = []

    async def recorded(self: Any, *args: Any, **kwargs: Any) -> None:
        writes.append((args, kwargs))
        raise AssertionError("a key reached a Pterodactyl write")

    monkeypatch.setattr(PterodactylAPI, "_write", recorded)
    monkeypatch.setenv("PTERODACTYL_WRITES", "enabled")
    every = swept(app())
    chosen = [r for r in every if r.path.startswith("/v1/server") and
              (r.method in UNSAFE or r.path.endswith("/files"))]
    result = answers(key_actor(EDIT_ALL), chosen)
    # #74 to #86 of the inventory: the files, create, refresh, two scans, link, import ×3, update (#83, #84), rollback
    # (#85, #86).
    assert len(result) == 11
    assert {k: v for k, v in result.items() if v[0] != 403} == {}
    assert writes == []


def test_a_key_marked_as_operator_passes_every_operator_and_closed_route(monkeypatch: pytest.MonkeyPatch) -> None:
    """The other side of the sweep (d-7985ee-734fba): a key marked as operator, whose owner still is one, gets past
    the role and the closed check of every route an unmarked key is refused; nothing writes to Pterodactyl, since the
    gate stays off (`PTERODACTYL_WRITES`), and the routes answer whatever their doubles make them answer, never the
    403 of the role or of a closed action."""
    from src.library.auth.roles import OPERATOR_METHODS
    from src.library.auth.scopes import KEY_METHODS

    monkeypatch.delenv("PTERODACTYL_WRITES", raising=False)
    closed = {name for name, rule in KEY_METHODS.items() if rule.level is None}
    chosen = [r for r in swept(app()) if r.calls & (OPERATOR_METHODS | closed)]
    assert len(chosen) >= 12, "the sweep found fewer operator or closed routes than exist: discovery broke"
    operator = Actor(iss="https://idp.test", sub="op-1", name="Olga Operator",
                     groups=frozenset({"modpack-admins", "modpack-operators"}), is_operator=True,
                     key=ActorKey(id="k1", name="op", permissions=NOTHING, all_packs=True, bundle_ids=frozenset(),
                                  operator=True))
    result = answers(operator, chosen)
    refused = {k: v for k, v in result.items() if v in ((403, "forbidden"), (403, "insufficient_scope"))}
    assert refused == {}
    # The same key unmarked is refused on each of them, as before.
    unmarked = answers(key_actor(NOTHING), chosen)
    assert {k: v for k, v in unmarked.items() if v[0] != 403} == {}


def test_the_sweep_resolves_a_call_by_the_receivers_class() -> None:
    """`notes.get` is NoteService.get, never KnowledgeService.get: a name alone would confuse them."""
    from src.routers.v1.notes import note_get

    assert service_calls(note_get) == {"NoteService.get"}


# Each dangerous action of the inventory, by its route or its field (task 6 and the danger part of 16; d-7985ee-a6964a,
# 058658, 658aa9): method, the path after the pack, query, body, and the inventory's row. The pack is the double of
# `tests/test_api_key_dangerous.py`: JEI (JJJJJJJJ) runs in the build in force (12), Connector is on, 11 is a test.
DANGEROUS_REQUESTS: list[tuple[str, str, dict[str, str], Any, str]] = [
    ("PATCH", "", {}, {"version": "1.21"}, "#6 Minecraft version"),
    ("PATCH", "", {}, {"loader": "fabric"}, "#7 loader"),
    ("PATCH", "", {}, {"loader_version": "21.1.80"}, "#8 a loader version already set"),
    ("PATCH", "", {"confirm_downgrade": "true"}, {"pins": {"JJJJJJJJ": "jei-old0"}}, "#12 a confirmed downgrade"),
    ("PATCH", "", {}, {"server_decisions": {"JJJJJJJJ": False}}, "#14 client-only a mod that runs"),
    ("PATCH", "", {}, {"secondary_loaders": []}, "#15 a bridge"),
    ("PATCH", "", {}, {"name": "renamed", "loader": "fabric"}, "#7 with a safe field"),
    ("POST", "/via", {"confirm_via": "true"}, {"project_id": "JJJJJJJJ", "native": True}, "#17 a confirmed way"),
    ("PUT", "/project", {}, ["NNNNNNNN"], "#22 a replace that removes what runs"),
    ("DELETE", "/project/JJJJJJJJ", {}, None, "#23 removing a mod that runs"),
    ("DELETE", "/project/u58R1TMW", {}, None, "#23 removing an active bridge"),
    ("POST", "/build/11/approve", {"recommend": "true"}, None, "#32 approving and recommending an older test"),
    ("PUT", "/recommended/10", {}, None, "#37 recommending an older build"),
    ("PUT", "/pins/JJJJJJJJ", {"confirm_downgrade": "true"}, {"version_id": "jei-old0"}, "N7 a confirmed downgrade"),
]


def test_no_key_does_a_dangerous_action_by_any_route_or_field() -> None:
    """With every area at edit and every pack, each dangerous route or field of /v1 is a 403 `dangerous_action`,
    and the base is never written (the double records every write)."""
    import main
    from dependency_injector import providers

    from src.dependences import get_current_actor
    from tests.test_api_key_dangerous import service

    modpack, base = service()
    main.container.modpackService.override(providers.Object(modpack))
    try:
        application = app()
        application.dependency_overrides[get_current_actor] = lambda: key_actor(EDIT_ALL)
        client = TestClient(application, raise_server_exceptions=False)
        result = {}
        for method, tail, params, body, row in DANGEROUS_REQUESTS:
            response = client.request(method, f"/v1/modpack/{PACK_A}{tail}", params=params, json=body)
            result[row] = (response.status_code, response.json().get("code"))
    finally:
        main.container.modpackService.reset_override()
    assert len(result) == len(DANGEROUS_REQUESTS)
    assert {row: answer for row, answer in result.items() if answer != (403, "dangerous_action")} == {}
    assert base.writes == []


# T16: the 403 `insufficient_scope` names the missing permission in `WWW-Authenticate` (RFC 6750 §3.1).
SCOPE_ATTRIBUTE = re.compile(r'^Bearer error="insufficient_scope"(, scope="[a-z]+:(read|edit)( [a-z]+:(read|edit))*")?$')


def test_the_403_insufficient_scope_names_the_missing_scope() -> None:
    """A key that reads Modpacks and asks to change one gets `scope="modpacks:edit"`; one without Import asking to
    import gets `scope="import:edit"`, the permission's own name."""
    from src.dependences import get_current_actor

    application = app()
    application.dependency_overrides[get_current_actor] = lambda: key_actor(READ_ALL)
    client = TestClient(application, raise_server_exceptions=False)
    changed = client.patch(f"/v1/modpack/{PACK_A}", json={"name": "renamed"})
    assert (changed.status_code, changed.json()["code"]) == (403, "insufficient_scope")
    assert changed.headers["WWW-Authenticate"] == 'Bearer error="insufficient_scope", scope="modpacks:edit"'
    imported = client.post("/v1/modpack/import/modrinth", params={"ref": "fabulously-optimized"})
    assert (imported.status_code, imported.json()["code"]) == (403, "insufficient_scope")
    assert imported.headers["WWW-Authenticate"] == 'Bearer error="insufficient_scope", scope="import:edit"'


def test_every_403_insufficient_scope_answers_the_bearer_header() -> None:
    """Swept over every route with a key without permissions: each `insufficient_scope` carries the header, with a
    well-formed `scope` when one permission would let it through."""
    from src.dependences import get_current_actor

    application = app()
    application.dependency_overrides[get_current_actor] = lambda: key_actor(NOTHING)
    client = TestClient(application, raise_server_exceptions=False)
    examined, scoped, wrong = 0, 0, []
    for route in swept(application):
        response = client.request(route.method, route.path, params=route.params,
                                  json=route.body if route.body is not None else None)
        if response.status_code != 403 or response.json().get("code") != "insufficient_scope":
            continue
        examined += 1
        header = response.headers.get("WWW-Authenticate", "")
        if not SCOPE_ATTRIBUTE.match(header):
            wrong.append((route.method, route.path, header))
        scoped += "scope=" in header
    assert wrong == []
    assert examined >= 40 and scoped >= 30, (examined, scoped)
