"""The reads `/v1` lacked (task 11 of the API keys plan: N1 to N5 of the inventory §9; d-7985ee-8a1be1).

Each answers what the panel shows for the same pack, from the same service method, in the same shape: the mods with
their state (`ModpackService.mod_list`, with the latest update check), the versions a mod can be pinned to
(`project_versions`), the last saved resolution without resolving again (`resolution`), the latest «buscar
actualizaciones» (`UpdateCheckService.latest`) and the pack's audit (`AuditService.bundle_page`: only the pack's
events, and no filter option that names another pack). None writes the pack. Each needs Modpacks · read; the sweep of
`tests/test_routes_key_scopes.py` pins the 403 of a key without it and the 404 of a pack outside a key's.

The databases are the counting doubles of `tests/test_page_reads.py`: no MongoDB.
"""
import asyncio
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, cast

import pytest
from beanie import PydanticObjectId
from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.testclient import TestClient
from pydantic import TypeAdapter

from src.library.resolution import Target
from src.model.audit import AuditEvent, AuditPage, AuditTarget, Facet
from src.model.modpack import AvailableUpdate, ModpackResolution, UpdateCheck
from src.services.audit import AuditService
from src.services.modpack import ModList, VersionOption
from src.services.update_check import UpdateCheckService
from tests._actors import EDITOR, RecordingAudit
from tests.test_api_key_scopes import key
from tests.test_page_reads import T0, Counting, PterodactylCounting, build_of, bundle, lock, service

READER = key(modpacks="read")
P1 = "P1"


def as_json(model: Any, value: Any) -> Any:
    """What the panel's method returned, as a route with that `response_model` writes it."""
    return TypeAdapter(model).dump_python(value, mode="json", by_alias=True)


@dataclass
class World:
    pack_id: str
    modpackDB: Counting
    modrinthDB: Counting
    checkDB: Counting
    auditDB: Counting
    modpack: Any
    checks: UpdateCheckService
    audit: AuditService


def versions() -> list[Any]:
    """Two of P1's versions for the pack (Fabric 1.21.1), and one for another Minecraft version. Plain objects: a
    ModrinthVersion is a Beanie Document, not made without init_beanie."""
    def one(version_id: str, day: int, game_version: str = "1.21.1") -> Any:
        return SimpleNamespace(version_id=version_id, project_id=P1, version_number=version_id,
                               version_type=SimpleNamespace(value="release"), status=SimpleNamespace(value="listed"),
                               game_versions=[game_version], loaders=["fabric"],
                               date_published=datetime(2026, 9, day, tzinfo=timezone.utc))
    return [one("v-old", 1), one("v-new", 9), one("v-other", 12, "1.20.1")]


def make_world(saved: bool = True, checked: bool = True) -> World:
    pack = bundle("Pack", pins={P1: "v-old"})
    pack_id = str(pack.id)
    resolution = ModpackResolution.model_construct(bundle_id=pack.id, resolved_at=T0, request_digest="before",
                                                   lock=lock()) if saved else None
    modpackDB = Counting(bundle_get=pack, resolution_get=resolution, build_get=build_of(pack, 3))
    # The catalog has P1's list of versions for the pack's target (a ModrinthVersionList is a Document too).
    loaders = sorted(Target(game_version="1.21.1", loader="fabric", channels=frozenset({"release"})).loaders("mod"))
    listed = SimpleNamespace(project_id=P1, loaders=loaders, version_ids=[v.version_id for v in versions()])
    modrinthDB = Counting(version_lists_find=lambda *args: [listed], version_find_listed=lambda *args: versions())
    reader = service(modpackDB, PterodactylCounting([]), modrinthDB=modrinthDB)
    check = UpdateCheck.model_construct(
        id=PydanticObjectId(), bundle_id=pack.id, build_number=3, checked_at=T0, error=None, notified_digest=None,
        updates=[AvailableUpdate(project_id=P1, from_version="1", to_version="2", title="Uno")]) if checked else None
    checkDB = Counting(latest=check)
    checks = UpdateCheckService(modpackDB=cast(Any, modpackDB), modrinthAPI=cast(Any, None),
                                modrinthDB=cast(Any, modrinthDB), updateCheckDB=cast(Any, checkDB),
                                jobDB=cast(Any, None), audit=RecordingAudit(), knowledgeDB=cast(Any, Counting()))
    event = AuditEvent.model_construct(id=PydanticObjectId(), at=T0, actor=EDITOR.ref(), action="bundle.pin",
                                       target=AuditTarget(kind="bundle", id=pack_id, name="Pack"),
                                       details={"project_id": P1, "version_id": "v-old"}, request_id=None)
    page = AuditPage(events=[event], actors=[Facet(value=EDITOR.sub, label=EDITOR.name, count=1)],
                     actions=[Facet(value="bundle.pin", label="bundle.pin", count=1)],
                     # The panel's target filter counts every target, other packs too: never a key's to read.
                     targets=[Facet(value=f"bundle:{pack_id}", label="Pack", count=1),
                              Facet(value="bundle:" + "9" * 24, label="Someone else's pack", count=4)])
    auditDB = Counting(page=page)
    return World(pack_id, modpackDB, modrinthDB, checkDB, auditDB, reader, checks,
                 AuditService(auditDB=cast(Any, auditDB)))


@pytest.fixture
def world() -> Iterator[World]:
    yield from wired(make_world())


def wired(found: World) -> Iterator[World]:
    import main
    from dependency_injector import providers

    overrides = {"modpackService": found.modpack, "updateCheckService": found.checks, "auditService": found.audit}
    for name, value in overrides.items():
        getattr(main.container, name).override(providers.Object(value))
    try:
        yield found
    finally:
        for name in overrides:
            getattr(main.container, name).reset_override()


def get(path: str, actor: Any = READER, **params: Any) -> Any:
    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1

    application = FastAPI()
    include_routers_v1(application)
    application.dependency_overrides[get_current_actor] = lambda: actor
    answer = TestClient(application).get(path, params=params)
    assert answer.status_code == 200, answer.text
    return answer.json()


def wrote_the_pack(db: Counting) -> list[str]:
    """The pack's writes: every call of its database that is not a read."""
    reads = {"bundle_get", "build_get", "build_find", "resolution_get", "replacement_find"}
    return sorted(name for name in db.calls if name not in reads)


# N1: the mods with their state.

def test_the_mods_are_the_panel_s_list_for_the_pack(world: World) -> None:
    body = get(f"/v1/modpack/{world.pack_id}/mods")
    check = asyncio.run(world.checks.latest(world.pack_id, actor=EDITOR))
    panel = asyncio.run(world.modpack.mod_list(world.pack_id, check, actor=EDITOR))
    assert body == as_json(ModList, panel)
    assert [row["project_id"] for row in body["rows"]] == [P1]
    assert body["rows"][0]["pinned"] is True and body["stale"] is True
    assert wrote_the_pack(world.modpackDB) == []
    # The latest check was read for the rows' newer versions.
    assert world.checkDB.calls["latest"] == 2


# N2: the versions a mod can be pinned to.

def test_the_versions_are_those_the_panel_offers(world: World) -> None:
    body = get(f"/v1/modpack/{world.pack_id}/mods/{P1}/versions")
    assert [v["version_id"] for v in body] == ["v-new", "v-old"]
    assert body == as_json(list[VersionOption], asyncio.run(world.modpack.project_versions(world.pack_id, P1, actor=EDITOR)))
    assert wrote_the_pack(world.modpackDB) == []


def test_an_id_that_is_not_modrinth_s_is_422(world: World) -> None:
    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1

    application = FastAPI()
    include_routers_v1(application)
    application.dependency_overrides[get_current_actor] = lambda: READER
    answer = TestClient(application).get(f"/v1/modpack/{world.pack_id}/mods/no.such/versions")
    assert (answer.status_code, answer.json()["code"]) == (422, "unprocessable")


# N3: the last resolution, never resolved again.

def test_the_last_resolution_is_read_without_resolving(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    async def never(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("reading the last resolution resolved again")

    monkeypatch.setattr(world.modpack, "resolve", never)
    monkeypatch.setattr(world.modpack, "resolve_current", never)
    body = get(f"/v1/modpack/{world.pack_id}/resolution")
    saved, stale = asyncio.run(world.modpack.resolution(world.pack_id, actor=EDITOR))
    assert body == {"resolution": jsonable_encoder(saved), "stale": stale}
    assert body["stale"] is True and body["resolution"]["request_digest"] == "before"
    assert wrote_the_pack(world.modpackDB) == []


def test_a_pack_never_resolved_has_no_resolution() -> None:
    for found in wired(make_world(saved=False)):
        assert get(f"/v1/modpack/{found.pack_id}/resolution") is None


# N4: the latest «buscar actualizaciones».

def test_the_updates_are_the_latest_check(world: World) -> None:
    body = get(f"/v1/modpack/{world.pack_id}/updates")
    assert body == jsonable_encoder(asyncio.run(world.checks.latest(world.pack_id, actor=EDITOR)))
    assert body["updates"][0]["to_version"] == "2"
    assert wrote_the_pack(world.modpackDB) == []


def test_a_pack_never_checked_has_no_updates() -> None:
    for found in wired(make_world(checked=False)):
        assert get(f"/v1/modpack/{found.pack_id}/updates") is None


# N5: the pack's audit.

class AuditCalls(Counting):
    """The audit's database, keeping what each page asked."""

    def __init__(self, page: AuditPage) -> None:
        super().__init__()
        self.page_value = page
        self.asked: list[dict[str, Any]] = []

    async def page(self, **kwargs: Any) -> AuditPage:  # type: ignore[override]
        self.asked.append(kwargs)
        return self.page_value


def test_the_audit_is_only_the_pack_s_events_and_names_no_other_pack(world: World) -> None:
    asked = AuditCalls(cast(Any, world.auditDB.answers["page"]))
    world.audit.auditDB = cast(Any, asked)
    body = get(f"/v1/modpack/{world.pack_id}/audit", before="c" * 24, limit=20)
    [query] = asked.asked
    assert query["target"] == ("bundle", world.pack_id)
    assert (query["before_id"], query["limit"]) == ("c" * 24, 20)
    assert query["actor_sub"] is None and query["action"] is None and query["target_name"] is None
    assert [e["details"]["project_id"] for e in body["events"]] == [P1]
    assert body["targets"] == []
    assert "Someone else's pack" not in str(body)
    assert body["actions"] == [{"value": "bundle.pin", "label": "bundle.pin", "count": 1}]


def test_the_audit_page_is_held_to_its_limits(world: World) -> None:
    asked = AuditCalls(cast(Any, world.auditDB.answers["page"]))
    world.audit.auditDB = cast(Any, asked)
    get(f"/v1/modpack/{world.pack_id}/audit")
    assert asked.asked[-1]["limit"] == 50 and asked.asked[-1]["before_id"] is None
    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1

    application = FastAPI()
    include_routers_v1(application)
    application.dependency_overrides[get_current_actor] = lambda: READER
    for limit in (0, 201):
        answer = TestClient(application).get(f"/v1/modpack/{world.pack_id}/audit", params={"limit": limit})
        assert (answer.status_code, answer.json()["code"]) == (422, "invalid_request")


# Each read for a key that only reads Modpacks, and for a session.

@pytest.mark.parametrize("tail", ["/mods", f"/mods/{P1}/versions", "/resolution", "/updates", "/audit"])
def test_each_read_opens_to_modpacks_read_and_to_a_session(world: World, tail: str) -> None:
    assert get(f"/v1/modpack/{world.pack_id}{tail}", actor=READER) == get(f"/v1/modpack/{world.pack_id}{tail}",
                                                                          actor=EDITOR)


def test_a_key_without_modpacks_reads_none_of_them(world: World) -> None:
    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1

    application = FastAPI()
    include_routers_v1(application)
    application.dependency_overrides[get_current_actor] = lambda: key(notes="edit")
    c = TestClient(application)
    for tail in ("/mods", f"/mods/{P1}/versions", "/resolution", "/updates", "/audit"):
        answer = c.get(f"/v1/modpack/{world.pack_id}{tail}")
        assert (answer.status_code, answer.json()["code"]) == (403, "insufficient_scope"), tail
    assert sum(world.modpackDB.calls.values()) == 0 and sum(world.checkDB.calls.values()) == 0
    assert sum(world.auditDB.calls.values()) == 0
