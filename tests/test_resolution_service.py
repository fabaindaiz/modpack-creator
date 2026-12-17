"""Resolver un modpack guardado (i-7985ee-7f735a): el servicio arma el pedido desde el bundle,
trae de Modrinth lo que el lock pide y guarda lo traído en el catálogo. Contra MongoDB real y
respuestas grabadas de Modrinth (tests/_modrinth.py)."""
from typing import Any, cast

import pytest
from fastapi import HTTPException

from src.database.modpack import ModpackDatabase
from src.database.modrinth import ModrinthDatabase
from src.model.modpack import ModpackBundle, ModpackReplacement, ProjectOrigin
from src.model.modrinth import ModrinthVersion
from src.model.utils import MinecraftLoaders
from src.services.modpack import ModpackService
from tests._actors import EDITOR, RecordingAudit
from tests._modrinth import IRIS, SHADER, SODIUM, RecordedModrinthAPI
from tests.conftest import MongoRunner
from tests.test_builds import FakeLoaders

pytestmark = pytest.mark.network


async def bundle(api: RecordedModrinthAPI, *slugs: str, **fields: Any) -> tuple[ModpackService, str]:
    service = ModpackService(modpackDB=ModpackDatabase(), modrinthDB=ModrinthDatabase(), modrinthAPI=cast(Any, api),
                             loaderAPI=cast(Any, FakeLoaders()), audit=RecordingAudit())
    created = await service.bundle_create(ModpackBundle(
        name="pack", description="", version="26.3", loader=MinecraftLoaders.fabric, **fields), actor=EDITOR)
    await service.project_add(str(created.id), list(slugs), ProjectOrigin.pack, actor=EDITOR)
    return service, str(created.id)


def test_resolving_a_bundle_fetches_what_the_lock_needs_and_stores_it(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[dict[str, str], list[tuple[str, Any]], set[str]]:
        api = RecordedModrinthAPI()
        service, bundle_id = await bundle(api, "iris")
        api.calls.clear()
        lock = await service.resolve_fetching(bundle_id)
        assert lock.complete and not lock.problems
        stored = {v.version_id async for v in ModrinthVersion.find()}
        return {e.project_id: e.version_id for e in lock.entries}, api.calls, stored

    chosen, calls, stored = mongo(scenario)
    assert chosen[SODIUM] == "bAZQdGpg"
    # Iris: su tipo ya está en el catálogo (lo guardó project_add), así que solo sus versiones para
    # 26.3 y fabric (spec 2026-10-09-economia-de-requests). Después, la versión exacta de Sodium que
    # fija, y el proyecto Sodium solo para saber su tipo, sin traer todas sus versiones.
    assert calls == [("project_versions", (IRIS, ("fabric",), ("26.3",))),
                     ("version_get_many", ("bAZQdGpg",)), ("project_get_many", (SODIUM,))]
    assert {chosen[IRIS], "bAZQdGpg"} <= stored


def test_a_shader_resolves_in_a_fabric_pack_and_stays_off_the_server(mongo: MongoRunner) -> None:
    async def scenario() -> dict[str, str]:
        service, bundle_id = await bundle(RecordedModrinthAPI(), "complementary-reimagined")
        lock = await service.resolve_fetching(bundle_id)
        assert not lock.problems
        return {e.project_id: e.server for e in lock.entries}

    assert mongo(scenario) == {SHADER: "exclude"}


def test_a_pack_rule_overrides_the_global_one(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[set[str], list[str]]:
        await ModpackDatabase().replacement_set(ModpackReplacement(project_id=SODIUM, replacement="embeddium"))
        service, bundle_id = await bundle(RecordedModrinthAPI(), "iris", replacements={SODIUM: None})
        lock = await service.resolve_fetching(bundle_id)
        return {e.project_id for e in lock.entries}, [p.kind for p in lock.problems]

    # La global cambiaría Sodium por embeddium, que no tiene versiones grabadas: daría un
    # problema "unresolvable". La del pack lo quita, sin problemas.
    assert mongo(scenario) == ({IRIS}, [])


def test_bundles_stored_before_resolution_fields_still_load(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[dict[str, Any], dict[str, str], list[str], list[Any]]:
        result = await ModpackBundle.get_pymongo_collection().insert_one(
            {"name": "old", "description": "", "version": "1.21.1", "loader": "fabric"})
        stored = await ModpackBundle.get(result.inserted_id)
        assert stored is not None
        return stored.replacements, stored.pins, stored.channels, stored.projects

    assert mongo(scenario) == ({}, {}, ["release"], [])


def test_resolve_stores_the_latest_resolution_with_its_digest(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[Any, Any, Any]:
        service, bundle_id = await bundle(RecordedModrinthAPI(), "iris")
        before = await service.resolution(bundle_id)
        lock = await service.resolve_fetching(bundle_id)
        return before, lock, await service.resolution(bundle_id)

    before, lock, after = mongo(scenario)
    assert before is None
    saved, stale = after
    assert saved.lock == lock and stale is False


def test_a_change_to_the_pack_makes_the_resolution_stale(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[bool, bool]:
        service, bundle_id = await bundle(RecordedModrinthAPI(), "iris")
        await service.resolve_fetching(bundle_id)
        await service.pin_set(bundle_id, IRIS, "bAdKrpw8", EDITOR)
        stale = (await service.resolution(bundle_id))[1]  # type: ignore[index]
        await service.resolve_fetching(bundle_id)
        return stale, (await service.resolution(bundle_id))[1]  # type: ignore[index]

    assert mongo(scenario) == (True, False)


def test_a_dependency_of_the_last_resolution_can_be_pinned(mongo: MongoRunner) -> None:
    # "Usar la beta" on a dependency's card: the dependency is not in the pack, but the pack's last
    # resolution names it. A project neither in the pack nor in that resolution is still refused.
    async def scenario() -> tuple[dict[str, str], int]:
        api = RecordedModrinthAPI()
        service, bundle_id = await bundle(api, "iris")
        with pytest.raises(HTTPException) as before:
            await service.pin_set(bundle_id, SODIUM, "v4PSXean", EDITOR)  # nothing resolved yet
        await service.resolve_fetching(bundle_id)
        await service.pin_set(bundle_id, SODIUM, "v4PSXean", EDITOR)
        return (await ModpackDatabase().bundle_get(bundle_id)).pins, before.value.status_code

    assert mongo(scenario) == ({SODIUM: "v4PSXean"}, 422)


def test_a_channel_exception_is_stored_audited_and_reaches_the_request(mongo: MongoRunner) -> None:
    # "Acepta beta para este mod" (owner, 2026-10-09): stored as the admin's choice; whether it has
    # an effect is derived at each resolution (tests/test_resolution.py).
    async def scenario() -> tuple[Any, ...]:
        audit = RecordingAudit()
        service, bundle_id = await bundle(RecordedModrinthAPI(), "iris")
        service.audit = audit
        await service.resolve_fetching(bundle_id)
        await service.channel_exception_set(bundle_id, IRIS, "beta", EDITOR)
        stored = (await ModpackDatabase().bundle_get(bundle_id)).channel_exceptions
        stale = (await service.resolution(bundle_id))[1]  # type: ignore[index]
        await service.channel_exception_unset(bundle_id, IRIS, EDITOR)
        after = (await ModpackDatabase().bundle_get(bundle_id)).channel_exceptions
        return stored, stale, after, [(e[0], e[2]) for e in audit.events]

    stored, stale, after, events = mongo(scenario)
    assert stored == {IRIS: "beta"} and stale is True and after == {}
    assert events == [("bundle.channel_exception", {"project_id": IRIS, "channel": "beta"}),
                      ("bundle.channel_exception.delete", {"project_id": IRIS})]


@pytest.mark.parametrize("project, channel", [("IRIS", "release"), ("IRIS", "nightly"), ("SODIUM", "beta"),
                                              ("not/an.id", "beta")])
def test_a_channel_exception_is_refused_for_a_bad_channel_or_a_project_the_pack_does_not_name(
        mongo: MongoRunner, project: str, channel: str) -> None:
    async def scenario() -> tuple[int, dict[str, str]]:
        service, bundle_id = await bundle(RecordedModrinthAPI(), "iris")
        target = {"IRIS": IRIS, "SODIUM": SODIUM}.get(project, project)
        with pytest.raises(HTTPException) as refused:
            await service.channel_exception_set(bundle_id, target, channel, EDITOR)  # nothing resolved yet
        return refused.value.status_code, (await ModpackDatabase().bundle_get(bundle_id)).channel_exceptions

    assert mongo(scenario) == (422, {})


def test_the_request_carries_the_build_in_force_as_floors(mongo: MongoRunner) -> None:
    # A mod never goes back (owner, 2026-10-12): every project of the recommended build, else the
    # latest, is a floor of the next resolution; a pack without builds has none.
    async def scenario() -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, list[str]]]:
        service, bundle_id = await bundle(RecordedModrinthAPI(), "iris")
        stored = await ModpackDatabase().bundle_get(bundle_id)
        before = (await service._request(stored)).floors
        build = await service.build_create(bundle_id, actor=EDITOR)
        after = (await service._request(await ModpackDatabase().bundle_get(bundle_id))).floors
        return before, after, {e.project_id: [e.version_id] for e in build.lock.entries}

    before, after, locked = mongo(scenario)
    assert before == {} and after == locked and SODIUM in after


def test_what_a_linked_server_runs_is_a_floor_too_and_the_newer_one_wins(mongo: MongoRunner) -> None:
    # Owner, 2026-10-12: a pack imported from a server has no build yet, and a server may run
    # something newer than the build: the last scan of every linked server counts as well.
    from datetime import datetime, timezone

    from src.database.pterodactyl import PterodactylDatabase
    from src.library.scan import ScanFile
    from src.model.pterodactyl import PterodactylServer, ServerScan

    def jar(path: str, project_id: str | None, version_id: str | None) -> ScanFile:
        return ScanFile(path=path, size=1, modified_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
                        status="identified" if version_id else "unknown", project_id=project_id, version_id=version_id)

    async def scenario() -> tuple[dict[str, list[str]], dict[str, list[str]], dict[str, Any]]:
        api = RecordedModrinthAPI()
        service, bundle_id = await bundle(api, "iris")
        server = await PterodactylDatabase().server_insert(PterodactylServer(
            identifier="1a2b3c4d", internal_id=1, uuid="1a2b3c4d-0000", name="Survival", node="n1", description="",
            status=None, is_suspended=False, is_installing=False, is_transferring=False, bundle_id=bundle_id))
        await PterodactylDatabase().scan_insert(ServerScan(
            server_id=server.id, directory="/mods", scanned_at=datetime(2026, 10, 1, tzinfo=timezone.utc),  # type: ignore[arg-type]
            full=False, files=[jar("/mods/sodium.jar", SODIUM, "v4PSXean"), jar("/mods/x.jar", None, None)]))
        without_build = (await service._request(await ModpackDatabase().bundle_get(bundle_id))).floors
        await service.build_create(bundle_id, actor=EDITOR)
        with_build = (await service._request(await ModpackDatabase().bundle_get(bundle_id))).floors
        dates = {v["id"]: v["date_published"] for v in api.versions if v["id"] in ("v4PSXean", "bAZQdGpg")}
        return without_build, with_build, dates

    without_build, with_build, dates = mongo(scenario)
    assert without_build == {SODIUM: ["v4PSXean"]}
    # Both are the floor's candidates: the resolver takes the newest that fits.
    assert with_build[SODIUM] == sorted(dates) and IRIS in with_build


def test_a_server_version_for_another_target_never_displaces_the_builds_floor(mongo: MongoRunner) -> None:
    # Code review (2026-10-12): a newer version for another Minecraft won the floor, the resolver
    # dropped it as not fitting, and the project was left with no floor at all.
    from datetime import datetime, timezone

    from src.database.modrinth import ModrinthDatabase
    from src.database.pterodactyl import PterodactylDatabase
    from src.library.scan import ScanFile
    from src.model.modrinth import ModrinthVersion
    from src.model.pterodactyl import PterodactylServer, ServerScan

    async def scenario() -> tuple[str, str]:
        api = RecordedModrinthAPI()
        service, bundle_id = await bundle(api, "iris")
        await service.build_create(bundle_id, actor=EDITOR)
        build = await service.build_get(bundle_id, 1, actor=None)
        locked = next(e.version_id for e in build.lock.entries if e.project_id == SODIUM)
        other = ModrinthVersion.parse(
            id="OTHERMC1", project_id=SODIUM, author_id="a", name="x", version_number="9.9", version_type="release",
            status="listed", downloads=1, game_versions=["1.21.1"], loaders=["fabric"], featured=False,
            date_published="2030-01-01T00:00:00Z", dependencies=[], files=[], changelog=None)
        await ModrinthDatabase().version_upsert_many([other])
        server = await PterodactylDatabase().server_insert(PterodactylServer(
            identifier="1a2b3c4d", internal_id=1, uuid="1a2b3c4d-0000", name="Survival", node="n1", description="",
            status=None, is_suspended=False, is_installing=False, is_transferring=False, bundle_id=bundle_id))
        await PterodactylDatabase().scan_insert(ServerScan(
            server_id=server.id, directory="/mods", scanned_at=datetime(2026, 10, 1, tzinfo=timezone.utc),  # type: ignore[arg-type]
            full=False, files=[ScanFile(path="/mods/s.jar", size=1, modified_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
                                        status="identified", project_id=SODIUM, version_id="OTHERMC1")]))
        second = await service.build_create(bundle_id, actor=EDITOR)
        return next(e.version_id for e in second.lock.entries if e.project_id == SODIUM), locked

    again, locked = mongo(scenario)
    assert again == locked  # the newer one is for 1.21.1: it is not the floor, and nothing goes back


def test_a_shader_the_catalog_did_not_know_asks_for_its_versions_with_shader_loaders(mongo: MongoRunner) -> None:
    # Roadmap (round 1 review): a shader or resource pack the catalog did not know was asked for its
    # versions with a mod's loaders. Its type is read first, so its own loaders are used.
    async def scenario() -> list[Any]:
        api = RecordedModrinthAPI()
        service, bundle_id = await bundle(api, "complementary-reimagined")
        await ModrinthVersion.find().delete()
        api.calls.clear()
        await service.resolve_fetching(bundle_id)
        return [c for c in api.calls if c[0] == "project_versions"]

    [call] = mongo(scenario)
    assert "fabric" not in call[1][1] and "iris" in call[1][1]


# H1 (owner, 2026-10-26, d-7985ee-3bb53b): a test build installed on a server sets no floor for the
# pack until it is approved; the user-walk found it raised the floor of every build after it.


async def _server_running(bundle_id: str, build: int | None, sodium: str) -> str:
    """A server linked to the pack whose last scan has Sodium at `sodium`, and whose last real update,
    done, installed `build` (None: the panel never installed anything)."""
    from datetime import datetime, timezone

    from src.database.pterodactyl import PterodactylDatabase
    from src.library.scan import ScanFile
    from src.model.jobs import Job
    from src.model.pterodactyl import PterodactylServer, ServerScan

    when = datetime(2026, 10, 1, tzinfo=timezone.utc)
    server = await PterodactylDatabase().server_insert(PterodactylServer(
        identifier="1a2b3c4d", internal_id=1, uuid="1a2b3c4d-0000", name="Pruebas", node="n1", description="",
        status=None, is_suspended=False, is_installing=False, is_transferring=False, bundle_id=bundle_id))
    await PterodactylDatabase().scan_insert(ServerScan(
        server_id=server.id, directory="/mods", scanned_at=when, full=False,  # type: ignore[arg-type]
        files=[ScanFile(path="/mods/sodium.jar", size=1, modified_at=when, status="identified",
                        project_id=SODIUM, version_id=sodium)]))
    if build is not None:
        await Job(kind="server_update", key=f"server:{server.id}", status="done", active=False, created_at=when,
                  finished_at=when, payload={"server_id": str(server.id), "bundle_id": bundle_id, "build": build,
                                             "dry_run": False}).insert()
    return str(server.id)


def test_a_server_running_an_unapproved_test_is_not_a_floor(mongo: MongoRunner) -> None:
    async def scenario() -> dict[str, list[str]]:
        service, bundle_id = await bundle(RecordedModrinthAPI(), "iris")
        await service.build_create(bundle_id, actor=EDITOR, test=True)  # 1, a test: no build in force
        await _server_running(bundle_id, 1, "v4PSXean")
        return (await service._request(await ModpackDatabase().bundle_get(bundle_id))).floors

    assert SODIUM not in mongo(scenario)


def test_once_approved_the_test_servers_scan_is_a_floor_again(mongo: MongoRunner) -> None:
    async def scenario() -> list[str]:
        service, bundle_id = await bundle(RecordedModrinthAPI(), "iris")
        await service.build_create(bundle_id, actor=EDITOR, test=True)
        await _server_running(bundle_id, 1, "v4PSXean")
        await service.build_approve(bundle_id, 1, EDITOR)
        return (await service._request(await ModpackDatabase().bundle_get(bundle_id))).floors.get(SODIUM, [])

    assert "v4PSXean" in mongo(scenario)


def test_a_server_running_a_normal_build_is_still_a_floor(mongo: MongoRunner) -> None:
    async def scenario() -> dict[str, list[str]]:
        service, bundle_id = await bundle(RecordedModrinthAPI(), "iris")
        await _server_running(bundle_id, None, "v4PSXean")  # installed by hand: still a floor
        return (await service._request(await ModpackDatabase().bundle_get(bundle_id))).floors

    assert mongo(scenario).get(SODIUM) == ["v4PSXean"]


def test_a_datapack_modrinth_types_mod_resolves_as_a_datapack_on_the_server(mongo: MongoRunner) -> None:
    # i-7985ee-479112, with Modrinth's recorded answer: the project says `project_type: mod`, its only loader is
    # `datapack`, and its version for 26.3 has only that loader.
    async def scenario() -> tuple[list[str], dict[str, tuple[str, str]]]:
        service, bundle_id = await bundle(RecordedModrinthAPI(), "blazeandcaves-advancements-pack")
        lock = await service.resolve_fetching(bundle_id)
        return [p.kind for p in lock.problems], {e.project_id: (e.project_type, e.server) for e in lock.entries}

    problems, entries = mongo(scenario)
    assert problems == []
    assert entries == {"VoVJ47kN": ("datapack", "include")}


def test_a_required_dependency_for_no_accepted_loader_is_left_out_unless_the_pack_requires_it(
        mongo: MongoRunner) -> None:
    # d-7985ee-91fca5, with Modrinth's recorded answers: Iris's versions require Sodium; here Sodium's project says it
    # exists for NeoForge only, as KotlinLangForge does for the Fabric version of Zoomify.
    async def scenario() -> tuple[list[str], list[str], list[str]]:
        api = RecordedModrinthAPI()
        for key in (SODIUM, "sodium"):
            api.projects[key] = {**api.projects[key], "loaders": ["neoforge"]}
        api.versions = [v for v in api.versions if v["project_id"] != SODIUM]
        for version in api.versions:
            if version["project_id"] == IRIS:
                version["dependencies"] = [{"project_id": SODIUM, "version_id": None, "file_name": None,
                                            "dependency_type": "required"}]
        service, bundle_id = await bundle(api, "iris")
        lock = await service.resolve_fetching(bundle_id)
        from src.model.modpack import ModpackBundlePatch
        await service.bundle_update(bundle_id, ModpackBundlePatch(required_dependencies=[SODIUM]), EDITOR)
        again = await service.resolve_fetching(bundle_id)
        return ([o.project_id for o in lock.omitted], [p.project_id or "" for p in lock.problems],
                [p.project_id or "" for p in again.problems])

    omitted, problems, required = mongo(scenario)
    assert (omitted, problems) == ([SODIUM], [])
    assert required == [SODIUM]
