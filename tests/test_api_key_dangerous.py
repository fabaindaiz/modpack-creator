"""No API key does a dangerous action, whatever its permissions (task 6 of the API keys plan and the danger part of
task 16; d-7985ee-a6964a, 058658, 658aa9, with d-7985ee-56a529 intact).

Dangerous for a key: going back a version (a pin before its floor, confirmed), changing a mod's way (confirmed),
adding or removing a bridge, changing a pack's loader or Minecraft version, changing a loader version that was
already set, making client-only a mod the build in force or a linked server runs, removing such a mod or one of an
active bridge, and recommending a build older than the one in force. Each is a 403 `dangerous_action` before
anything is written; a session keeps doing each one as today, and the safe neighbour of each stays open to a key.
Also for everyone (point 2 of 658aa9): a pin sent in the pack's PATCH passes «fijar»'s review of the mod's way.

Doubles stand for the databases: the floors (`_floor_sources`) and the downgrades (`pin_downgrades`) are fixed, so
the tests pin who may do what, not how a floor is found (`tests/test_pin_downgrade.py` pins that, against MongoDB).
"""
import asyncio
from types import SimpleNamespace
from typing import Any, Optional, cast

import pytest
from fastapi import HTTPException

from src.library.bridges import CONNECTOR, FORGIFIED_FABRIC_API
from src.model.modpack import ModpackBuild, ModpackBundle, ModpackBundlePatch, PackProject, ProjectOrigin
from src.model.utils import MinecraftLoaders
from src.services.modpack import ModpackService, PinDowngrade
from tests._actors import EDITOR, RecordingAudit
from tests.test_api_key_scopes import key
from tests.test_mod_list import entry, lock

A = "a" * 24
J, N, M = "JJJJJJJJ", "NNNNNNNN", "MMMMMMMM"  # JEI (installed), a mod never built, an admin's mod
OLD, NEW, FABRIC = "jei-old0", "jei-new0", "jei-fab0"  # versions of JEI: before its floor, after it, the other way

EDIT_ALL = key(modpacks="edit", builds="edit", notes="edit", knowledge="edit", replacements="edit", import_="edit",
               servers="read")
DANGEROUS = (403, "dangerous_action")

# Every write of the databases the tests reach: none may run for a refused action.
WRITES = ("bundle_update", "bundle_insert", "bundle_native_only_set", "bundle_project_remove", "bundle_pack_replace",
          "bundle_recommend_build", "build_approve", "bundle_latest_build", "bundle_decision_set",
          "bundle_decisions_set", "bundle_pin_set_unrecorded", "bundle_pin_record_set")


def pack(**fields: Any) -> ModpackBundle:
    """A NeoForge 1.21.1 pack with Connector on: JEI runs in build 12 (recommended; 14 is the latest)."""
    base: dict[str, Any] = dict(
        id=A, name="pack", description="", version="1.21.1", loader=MinecraftLoaders.neoforge,
        loader_version="21.1.77", secondary_loaders=["connector"], channels=["release"],
        projects=[PackProject(project_id=p, origin=ProjectOrigin.pack) for p in (J, N, CONNECTOR, FORGIFIED_FABRIC_API)]
        + [PackProject(project_id=M, origin=ProjectOrigin.admin)],
        pins={}, pin_origins={}, server_decisions={J: True}, channel_exceptions={}, replacements={},
        recommended_build=12, latest_build=14)
    # model_construct: a Beanie Document is not instantiated without init_beanie.
    return ModpackBundle.model_construct(**(base | fields))


class Base:
    """The pack's database: reads answer the pack and its builds; every write is recorded."""

    def __init__(self, bundle: ModpackBundle) -> None:
        self.bundle = bundle
        self.writes: list[str] = []

    async def bundle_get(self, bundle_id: str) -> ModpackBundle:
        return self.bundle

    async def build_get(self, bundle_id: str, number: int) -> ModpackBuild:
        # 11 and 15 are tests not yet approved; the others are normal builds.
        return cast(ModpackBuild, SimpleNamespace(number=number, test=number in (11, 15), created_at=None))

    async def build_find(self, bundle_id: str) -> list[Any]:
        return []

    async def resolution_get(self, bundle_id: Any) -> Any:
        # The saved resolution runs JEI natively.
        return SimpleNamespace(lock=lock(entry(J, "19.57")))

    def __getattr__(self, name: str) -> Any:
        if name not in WRITES:
            raise AttributeError(name)

        async def write(*args: Any, **kwargs: Any) -> Any:
            self.writes.append(name)
            if name == "bundle_project_remove":
                return self.bundle.projects, {}
            if name in ("bundle_pack_replace",):
                return self.bundle.projects
            if name in ("build_approve", "bundle_pin_set_unrecorded", "bundle_pin_record_set"):
                return True
            return self.bundle

        return write


class Catalog:
    async def project_find_by_modrinth_id(self, ids: list[str]) -> list[Any]:
        return []


def service(bundle: Optional[ModpackBundle] = None) -> tuple[ModpackService, Base]:
    base = Base(bundle or pack())
    found = ModpackService(modpackDB=cast(Any, base), modrinthDB=cast(Any, Catalog()), modrinthAPI=cast(Any, None),
                           loaderAPI=cast(Any, None), audit=cast(Any, RecordingAudit()))
    stub = cast(Any, found)

    async def floor_sources(bundle: ModpackBundle, read: Any = None) -> dict[str, dict[str, list[str]]]:
        return {J: {"jei-1957": ["el build 12"]}}

    async def pin_downgrades(bundle: ModpackBundle, pins: Any, fetch: bool = True, sources: Any = None) -> dict[str, Any]:
        return {p: PinDowngrade(project_id=p, title="JEI", floor_version="jei-1957", floor_number="19.57",
                                pin_version=v, pin_number="19.51", used_by=["el build 12"])
                for p, v in pins.items() if v == OLD}

    async def found_version(version_id: str) -> Any:
        # A plain object: a ModrinthVersion is a Beanie Document too.
        loaders = ["fabric"] if version_id == FABRIC else ["neoforge"]
        return SimpleNamespace(version_id=version_id, project_id=J, version_number=version_id, loaders=loaders)

    async def no_dependents(bundle_id: str, project_id: str) -> Optional[list[str]]:
        return None

    async def projects(refs: list[str]) -> list[Any]:
        return [SimpleNamespace(project_id=r) for r in refs]

    stub._floor_sources = floor_sources
    stub.pin_downgrades = pin_downgrades
    stub._version = found_version
    stub.project_dependents = no_dependents
    stub._modrinth_projects = projects
    return found, base


def outcome(coroutine: Any) -> tuple[int, str]:
    try:
        asyncio.run(coroutine)
    except HTTPException as error:
        return error.status_code, getattr(error, "code", "")
    return 200, ""


def refused_detail(coroutine: Any) -> str:
    with pytest.raises(HTTPException) as error:
        asyncio.run(coroutine)
    assert (error.value.status_code, getattr(error.value, "code", "")) == DANGEROUS
    return str(error.value.detail)


def patch(**fields: Any) -> ModpackBundlePatch:
    return ModpackBundlePatch.model_validate(fields)


# Going back a version (#12, N7 when task 11 adds it).

def test_a_key_cannot_confirm_a_downgrade() -> None:
    svc, base = service()
    detail = refused_detail(svc.bundle_update(A, patch(pins={J: OLD}), EDIT_ALL, confirm_downgrade=True))
    assert "JEI 19.57 → 19.51" in detail and "panel" in detail
    assert base.writes == []


def test_without_confirming_a_key_gets_the_same_409_as_today() -> None:
    svc, base = service()
    assert outcome(svc.bundle_update(A, patch(pins={J: OLD}), EDIT_ALL)) == (409, "downgrade_refused")
    assert base.writes == []


def conflict_detail(coroutine: Any, code: str) -> str:
    with pytest.raises(HTTPException) as error:
        asyncio.run(coroutine)
    assert (error.value.status_code, getattr(error.value, "code", "")) == (409, code)
    return str(error.value.detail)


def test_a_key_s_downgrade_409_sends_it_to_the_panel_not_to_a_confirmation_it_may_not_send() -> None:
    """T2 of d-7985ee-bba5b4: «repite con confirm_downgrade=true» leads a key straight into a 403 `dangerous_action`.
    The PATCH and `PUT …/pins` alike; a session keeps the hint to confirm."""
    svc, base = service()
    for coroutine in (svc.bundle_update(A, patch(pins={J: OLD}), EDIT_ALL), svc.pin_set(A, J, OLD, EDIT_ALL)):
        detail = conflict_detail(coroutine, "downgrade_refused")
        assert "JEI 19.57 → 19.51" in detail
        assert "confirm_downgrade" not in detail and "desde el panel" in detail, detail
    assert "repite con confirm_downgrade=true" in conflict_detail(
        svc.bundle_update(A, patch(pins={J: OLD}), EDITOR), "downgrade_refused")
    assert base.writes == []


def test_a_key_s_change_of_way_409_sends_it_to_the_panel_not_to_a_confirmation_it_may_not_send() -> None:
    """T2 of d-7985ee-bba5b4, for «repite con confirm_via=true»; a session keeps the hint."""
    svc, base = service()
    detail = conflict_detail(svc.via_set(A, J, True, EDIT_ALL), "via_change_refused")
    assert "confirm_via" not in detail and "desde el panel" in detail, detail
    assert "repite con confirm_via=true" in conflict_detail(svc.via_set(A, J, True, EDITOR), "via_change_refused")
    assert base.writes == []


def test_a_session_still_confirms_a_downgrade_and_a_key_pins_forward() -> None:
    svc, base = service()
    assert outcome(svc.bundle_update(A, patch(pins={J: OLD}), EDITOR, confirm_downgrade=True)) == (200, "")
    assert outcome(svc.bundle_update(A, patch(pins={J: NEW}), EDIT_ALL, confirm_downgrade=True)) == (200, "")
    assert base.writes == ["bundle_update", "bundle_update"]


def test_pin_set_refuses_a_key_s_confirmed_downgrade_before_writing() -> None:
    """The service `PUT …/pins` (N7, task 11) will call: closed now, whatever route reaches it."""
    svc, base = service()
    refused_detail(svc.pin_set(A, J, OLD, EDIT_ALL, confirm_downgrade=True))
    assert base.writes == []
    assert outcome(svc.pin_set(A, J, OLD, EDITOR, confirm_downgrade=True)) == (200, "")
    assert outcome(svc.pin_set(A, J, NEW, EDIT_ALL)) == (200, "")


# Changing a mod's way (#17).

def test_a_key_cannot_confirm_a_change_of_way() -> None:
    svc, base = service()
    refused_detail(svc.via_set(A, J, True, EDIT_ALL, confirm=True))
    assert base.writes == []
    # Unconfirmed, the 409 that describes the change, as today; a session confirms it.
    assert outcome(svc.via_set(A, J, True, EDIT_ALL)) == (409, "via_change_refused")
    assert outcome(svc.via_set(A, J, True, EDITOR, confirm=True)) == (200, "")
    assert base.writes == ["bundle_native_only_set"]


def test_a_pin_sent_in_the_patch_passes_the_review_of_the_mod_s_way_for_everyone() -> None:
    """Point 2 of d-7985ee-658aa9: `PATCH pins` ran no `_pin_checked`, so a pin changed a mod's way unasked."""
    svc, base = service()
    assert outcome(svc.bundle_update(A, patch(pins={J: FABRIC}), EDITOR)) == (422, "unprocessable")
    assert outcome(svc.bundle_update(A, patch(pins={J: FABRIC}), EDIT_ALL, confirm_downgrade=True)) == \
        (422, "unprocessable")
    # A project that is neither the pack's nor its resolution's is refused as «fijar» refuses it.
    assert outcome(svc.bundle_update(A, patch(pins={"ZZZZZZZZ": NEW}), EDITOR)) == (422, "unprocessable")
    assert base.writes == []
    # Removing a pin needs no review.
    assert outcome(svc.bundle_update(A, patch(pins={J: None}), EDIT_ALL)) == (200, "")


# The pack's loader, Minecraft version, loader version and bridges (#6, #7, #8, #15).

@pytest.mark.parametrize("fields", [
    {"loader": "fabric"},
    {"version": "1.21"},
    {"loader_version": "21.1.80"},
    {"loader_version": None},
    {"secondary_loaders": []},
], ids=["loader", "version", "loader_version", "loader_version-cleared", "secondary_loaders"])
def test_a_key_cannot_change_the_pack_s_target_or_its_bridges(fields: dict[str, Any]) -> None:
    svc, base = service()
    refused_detail(svc.bundle_update(A, patch(**fields), EDIT_ALL))
    assert base.writes == []
    assert outcome(svc.bundle_update(A, patch(**fields), EDITOR)) == (200, "")


def test_adding_a_bridge_is_refused_to_a_key_too() -> None:
    svc, base = service(pack(secondary_loaders=[]))
    refused_detail(svc.bundle_update(A, patch(secondary_loaders=["connector"]), EDIT_ALL))
    assert base.writes == []


def test_a_dangerous_field_refuses_the_whole_patch() -> None:
    """A name sent with a loader is not written either: the refusal comes before any write."""
    svc, base = service()
    refused_detail(svc.bundle_update(A, patch(name="renamed", loader="fabric"), EDIT_ALL))
    assert base.writes == []


def test_the_same_values_and_a_first_loader_version_stay_open_to_a_key() -> None:
    svc, base = service(pack(loader_version=None))
    same = patch(name="renamed", loader="neoforge", version="1.21.1", secondary_loaders=["connector"],
                 loader_version="21.1.77")
    assert outcome(svc.bundle_update(A, same, EDIT_ALL)) == (200, "")
    assert base.writes == ["bundle_update"]


def test_creating_a_pack_with_its_loader_and_version_stays_open_to_a_key() -> None:
    svc, base = service()
    created = pack(id=None, loader=MinecraftLoaders.fabric, version="1.20.1", secondary_loaders=[])
    assert outcome(svc.bundle_create(created, EDIT_ALL)) == (200, "")
    assert base.writes == ["bundle_insert"]


# Making a mod client-only (point 3).

def test_a_key_cannot_take_off_the_server_a_mod_that_runs_there() -> None:
    svc, base = service()
    detail = refused_detail(svc.bundle_update(A, patch(server_decisions={J: False}), EDIT_ALL))
    assert J in detail
    assert base.writes == []
    # A mod never built, or one kept on the server: open. A session decides as today.
    assert outcome(svc.bundle_update(A, patch(server_decisions={N: False, J: True}), EDIT_ALL)) == (200, "")
    assert outcome(svc.bundle_update(A, patch(server_decisions={J: False}), EDITOR)) == (200, "")


def test_the_panel_s_decisions_refuse_a_key_too() -> None:
    """`decision_set` and `decisions_set` have no /v1 route (inventory §8): the rule holds there as well."""
    svc, base = service()
    refused_detail(svc.decision_set(A, J, False, EDIT_ALL))
    refused_detail(svc.decisions_set(A, {N: False, J: False}, EDIT_ALL))
    assert base.writes == []
    assert outcome(svc.decisions_set(A, {N: False}, EDIT_ALL)) == (200, "")


# Removing a mod (point 4, «quitar un puente» of A3).

@pytest.mark.parametrize("removed", [J, CONNECTOR, FORGIFIED_FABRIC_API], ids=["installed", "bridge", "companion"])
def test_a_key_cannot_remove_an_installed_mod_or_one_of_an_active_bridge(removed: str) -> None:
    svc, base = service()
    assert removed in refused_detail(svc.project_remove(A, removed, EDIT_ALL))
    assert base.writes == []
    assert outcome(svc.project_remove(A, removed, EDITOR)) == (200, "")


def test_a_key_removes_a_mod_never_built() -> None:
    svc, base = service()
    assert outcome(svc.project_remove(A, N, EDIT_ALL)) == (200, "")
    assert base.writes == ["bundle_project_remove"]


def test_a_bridge_that_is_off_is_no_reason_to_refuse() -> None:
    svc, base = service(pack(secondary_loaders=[]))
    assert outcome(svc.project_remove(A, CONNECTOR, EDIT_ALL)) == (200, "")


def test_replacing_the_pack_s_mods_refuses_a_key_what_it_would_remove() -> None:
    svc, base = service()
    detail = refused_detail(svc.pack_replace(A, [N], EDIT_ALL))
    assert J in detail and CONNECTOR in detail
    assert base.writes == []
    # Keeping them, and dropping only the mod never built: open. The admin's mod never counts (it stays).
    assert outcome(svc.pack_replace(A, [J, CONNECTOR, FORGIFIED_FABRIC_API], EDIT_ALL)) == (200, "")
    assert outcome(svc.pack_replace(A, [N], EDITOR)) == (200, "")
    assert base.writes == ["bundle_pack_replace", "bundle_pack_replace"]


# Moving the recommended back (point 6).

def test_a_key_cannot_recommend_a_build_older_than_the_one_in_force() -> None:
    svc, base = service()
    assert "12" in refused_detail(svc.build_recommend(A, 10, EDIT_ALL))
    assert base.writes == []
    assert outcome(svc.build_recommend(A, 14, EDIT_ALL)) == (200, "")
    assert outcome(svc.build_recommend(A, 10, EDITOR)) == (200, "")


def test_without_a_recommended_the_latest_is_the_build_in_force() -> None:
    svc, base = service(pack(recommended_build=None))
    refused_detail(svc.build_recommend(A, 12, EDIT_ALL))
    assert base.writes == []


def test_a_key_cannot_approve_and_recommend_an_older_test() -> None:
    svc, base = service()
    refused_detail(svc.build_approve(A, 11, EDIT_ALL, recommend=True))
    assert base.writes == []
    # Approving it without recommending, or approving and recommending a newer test: open.
    assert outcome(svc.build_approve(A, 11, EDIT_ALL)) == (200, "")
    assert outcome(svc.build_approve(A, 15, EDIT_ALL, recommend=True)) == (200, "")
    assert outcome(svc.build_approve(A, 11, EDITOR, recommend=True)) == (200, "")


def test_every_refusal_says_the_panel_does_it() -> None:
    """The texts of /v1 are English (d-7985ee-9352c3) and say where the action stays."""
    svc, _ = service()
    for coroutine in (svc.bundle_update(A, patch(loader="fabric"), EDIT_ALL),
                      svc.via_set(A, J, True, EDIT_ALL, confirm=True),
                      svc.project_remove(A, J, EDIT_ALL),
                      svc.build_recommend(A, 10, EDIT_ALL)):
        detail = refused_detail(coroutine)
        assert detail.startswith("An API key cannot ") and detail.endswith("do it in the panel"), detail


def test_a_session_and_an_internal_call_are_never_refused() -> None:
    from src.library.auth.scopes import key_dangerous

    key_dangerous(EDITOR, "anything")
    key_dangerous(None, "anything")
    with pytest.raises(HTTPException):
        key_dangerous(EDIT_ALL, "anything")
