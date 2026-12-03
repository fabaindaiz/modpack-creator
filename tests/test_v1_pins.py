"""Pin and unpin a mod by `/v1` (task 11 of the API keys plan: N6, N7 and N8 of the inventory §9; d-7985ee-8a1be1,
a6964a, 658aa9).

`PUT /v1/modpack/{id}/pins/{project_id}` is the panel's «fijar» (`ModpackService.pin_set`), with its checks: a
version of another project, or of the other way (native or through a bridge), is a 422; one before the mod's floor
is the 409 `downgrade_refused` unless `confirm_downgrade=true`, and no API key confirms it (403 `dangerous_action`,
N7). `DELETE …/pins/{project_id}` is «desfijar» (`ModpackService.pin_unset`): a pin with origins leaves «resolución»
in use, as the panel does. Both need Modpacks · edit; a key limited to another pack gets 404 (the sweep of
`tests/test_routes_key_scopes.py` pins every route; here, these two by name).

The pack and its floors are the doubles of `tests/test_api_key_dangerous.py`: JEI (JJJJJJJJ) runs natively in the
build in force at 19.57; `jei-old0` is before that floor, `jei-new0` after it and `jei-fab0` a Fabric version (the
other way on NeoForge with Connector).
"""
from collections.abc import Iterator
from typing import Any, Optional

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.model.modpack import ModpackBundle, PinOrigin, PinRecord, PinSource
from tests._actors import EDITOR
from tests.test_api_key_dangerous import A, EDIT_ALL, FABRIC, J, N, NEW, OLD, Base, pack, service
from tests.test_api_key_scopes import key

READ_ONLY = key(modpacks="read")
OTHER_PACK = key(modpacks="edit", all_packs=False, packs=frozenset({"c" * 24}))


class Recording(Base):
    """`Base` that also keeps the arguments of each pin write."""

    def __init__(self, bundle: ModpackBundle) -> None:
        super().__init__(bundle)
        self.args: list[tuple[str, tuple[Any, ...]]] = []

    async def bundle_pin_set_unrecorded(self, bundle_id: str, project_id: str, pin: Optional[str]) -> bool:
        self.writes.append("bundle_pin_set_unrecorded")
        self.args.append(("bundle_pin_set_unrecorded", (project_id, pin)))
        return True

    async def bundle_pin_record_set(self, bundle_id: str, project_id: str, record: PinRecord, pin: Optional[str],
                                    **kwargs: Any) -> bool:
        self.writes.append("bundle_pin_record_set")
        self.args.append(("bundle_pin_record_set", (project_id, record, pin)))
        return True


@pytest.fixture
def world() -> Iterator[tuple[Any, Base]]:
    yield from _world(None)


def _world(bundle: Optional[ModpackBundle]) -> Iterator[tuple[Any, Base]]:
    import main
    from dependency_injector import providers

    svc, base = service(bundle)
    recording = Recording(base.bundle)
    svc.modpackDB = recording  # type: ignore[assignment]
    main.container.modpackService.override(providers.Object(svc))
    try:
        yield svc, recording
    finally:
        main.container.modpackService.reset_override()


def client(actor: Any) -> TestClient:
    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1

    application = FastAPI()
    include_routers_v1(application)
    application.dependency_overrides[get_current_actor] = lambda: actor
    return TestClient(application, raise_server_exceptions=False)


def put(actor: Any, project_id: str, version_id: str, **params: str) -> tuple[int, Any]:
    answer = client(actor).put(f"/v1/modpack/{A}/pins/{project_id}", params=params, json={"version_id": version_id})
    return answer.status_code, answer.json()


def delete(actor: Any, project_id: str, bundle_id: str = A) -> tuple[int, Any]:
    answer = client(actor).delete(f"/v1/modpack/{bundle_id}/pins/{project_id}")
    return answer.status_code, answer.json()


# N6: pin, with pin_set's checks.

def test_a_key_pins_a_mod_forward_and_the_pin_is_written(world: tuple[Any, Recording]) -> None:
    svc, base = world
    status, body = put(EDIT_ALL, J, NEW)
    assert status == 200, body
    assert body["_id"] == A
    assert base.args == [("bundle_pin_set_unrecorded", (J, NEW))]
    action, _, details, _, _ = svc.audit.events[-1]
    assert (action, details["project_id"], details["version_id"]) == ("bundle.pin", J, NEW)


def test_a_version_of_another_project_is_422_and_nothing_is_written(world: tuple[Any, Recording]) -> None:
    _, base = world
    # The double's versions are all JEI's: one of them for the never-built mod N is another project's.
    status, body = put(EDIT_ALL, N, NEW)
    assert (status, body["code"]) == (422, "unprocessable")
    assert base.writes == []


def test_a_version_of_the_other_way_is_422_and_nothing_is_written(world: tuple[Any, Recording]) -> None:
    _, base = world
    status, body = put(EDITOR, J, FABRIC)
    assert (status, body["code"]) == (422, "unprocessable")
    assert "vía" in body["detail"]
    assert base.writes == []


def test_below_the_floor_without_confirming_is_the_409_with_the_risk(world: tuple[Any, Recording]) -> None:
    _, base = world
    for actor in (EDIT_ALL, EDITOR):
        status, body = put(actor, J, OLD)
        assert (status, body["code"]) == (409, "downgrade_refused")
        assert "19.57 → 19.51" in body["detail"] and "romper mundos" in body["detail"]
    assert base.writes == []


# N7: confirming the step back is never a key's.

def test_no_key_confirms_a_downgrade_and_a_session_does(world: tuple[Any, Recording]) -> None:
    _, base = world
    status, body = put(EDIT_ALL, J, OLD, confirm_downgrade="true")
    assert (status, body["code"]) == (403, "dangerous_action")
    assert "19.57 → 19.51" in body["detail"] and "panel" in body["detail"]
    assert base.writes == []
    status, body = put(EDITOR, J, OLD, confirm_downgrade="true")
    assert status == 200, body
    assert base.args == [("bundle_pin_set_unrecorded", (J, OLD))]


# N8: unpin.

def test_unpinning_a_pin_with_origins_leaves_resolution_in_use() -> None:
    record = PinRecord(origins=[PinOrigin(source=PinSource.admin, version_id=NEW)], selected=PinSource.admin)
    for svc, base in _world(pack(pins={J: NEW}, pin_origins={J: record})):
        status, body = delete(EDIT_ALL, J)
        assert status == 200, body
        [(name, (project_id, written, pin))] = base.args
        assert (name, project_id, pin) == ("bundle_pin_record_set", J, None)
        assert written.selected == PinSource.resolution
        assert [o.source for o in written.origins] == [PinSource.admin]
        assert svc.audit.events[-1][0] == "bundle.pin"


def test_unpinning_a_plain_pin_clears_it(world: tuple[Any, Recording]) -> None:
    _, base = world
    status, _ = delete(EDIT_ALL, J)
    assert status == 200
    assert base.args == [("bundle_pin_set_unrecorded", (J, None))]


# The area and the pack.

@pytest.mark.parametrize("method", ["put", "delete"])
def test_pinning_needs_modpacks_edit_and_the_key_s_pack(world: tuple[Any, Recording], method: str) -> None:
    _, base = world

    def call(actor: Any) -> tuple[int, Any]:
        return put(actor, J, NEW) if method == "put" else delete(actor, J)

    status, body = call(READ_ONLY)
    assert (status, body["code"]) == (403, "insufficient_scope")
    assert "Modpacks" in body["detail"]
    status, body = call(OTHER_PACK)
    assert (status, body) == (404, {"detail": f"Bundle '{A}' not found", "code": "not_found"})
    assert base.writes == []
