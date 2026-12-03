"""A field a body does not know is a 422 that names it, never a 200 that ignores it (T5 of d-7985ee-f3ccd6).

`{"pinz": …}` sent to `PATCH /v1/modpack/{id}` answered 200 with the modpack unchanged, and a client that misspelt
`pins` believed the pin was set. Now the route answers 422 `invalid_request` with the field in `detail` and writes
nothing. `tests/test_openapi.py` pins every body's schema (`additionalProperties: false`) and model.

What must not refuse: a model that is also stored. `NoteTarget` lives inside a stored `VersionNote`, which may carry a
field an older version wrote; the body takes its own subclass. And the panel: its routes take form fields, never a JSON
model, and build the body models in code with the fields they declare.
"""
import ast
from pathlib import Path
from typing import Any

from dependency_injector import providers
from fastapi import FastAPI
from fastapi.params import Body
from fastapi.routing import APIRoute, iter_route_contexts
from fastapi.testclient import TestClient
from pydantic import BaseModel

from src.exceptions import add_error_handlers
from tests._actors import EDITOR
from tests.test_api_key_dangerous import A, J, NEW, service

ROOT = Path(__file__).resolve().parent.parent


def v1(actor: Any = EDITOR) -> TestClient:
    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1

    app = FastAPI()
    add_error_handlers(app)
    include_routers_v1(app)
    app.dependency_overrides[get_current_actor] = lambda: actor
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)


def test_a_patch_with_a_misspelt_field_is_a_422_that_names_it_and_writes_nothing() -> None:
    import main

    svc, base = service()
    main.container.modpackService.override(providers.Object(svc))
    try:
        answer = v1().patch(f"/v1/modpack/{A}", json={"pinz": {J: NEW}})
        control = v1().patch(f"/v1/modpack/{A}", json={"pins": {J: NEW}})
    finally:
        main.container.modpackService.reset_override()
    assert answer.status_code == 422, answer.text
    body = answer.json()
    assert body["code"] == "invalid_request"
    assert [(e["type"], e["loc"]) for e in body["detail"]] == [("extra_forbidden", ["body", "pinz"])]
    # The same patch spelt right reaches the base: the 422 above is the field, not the double.
    assert control.status_code == 200, control.text
    assert base.writes == ["bundle_update"]


def test_a_field_unknown_inside_a_nested_object_is_named_with_its_path() -> None:
    answer = v1().post(f"/v1/modpack/{A}/notes", json={"target": {"build": 3}, "verdict": "fails", "key": "k1"})
    assert answer.status_code == 422, answer.text
    assert ("extra_forbidden", ["body", "target", "build"]) in [(e["type"], e["loc"]) for e in answer.json()["detail"]]


def test_a_stored_note_target_still_loads_a_field_an_older_version_wrote() -> None:
    from src.model.modpack.note import NoteTarget

    assert NoteTarget.model_validate({"build_number": 3, "retired_field": 1}).build_number == 3
    assert NoteTarget.model_config.get("extra") != "forbid"


def test_the_note_service_gets_the_stored_target_not_the_body_s() -> None:
    """The body's `NoteTargetInput` refuses unknown fields; what the service stores is the plain `NoteTarget`."""
    import main
    from src.model.modpack.note import NoteTarget

    got: list[Any] = []

    class Notes:
        async def create(self, bundle_id: str, target: Any, *args: Any) -> Any:
            got.append(target)
            raise RuntimeError("stop: the route's answer is not under test")

    main.container.noteService.override(providers.Object(Notes()))
    try:
        v1().post(f"/v1/modpack/{A}/notes", json={"target": {"build_number": 3}, "verdict": "fails", "key": "k1"})
    finally:
        main.container.noteService.reset_override()
    assert [type(t) for t in got] == [NoteTarget] and got[0].build_number == 3


# The panel.

def test_no_panel_route_takes_a_json_body() -> None:
    """The panel posts forms: a form field is read by name, so one the route does not declare never reaches a model."""
    import main

    json_bodies = []
    for context in iter_route_contexts(main.app.routes):
        route = context.original_route
        if not isinstance(route, APIRoute):
            continue
        for param in context.dependant.body_params:
            if type(param.field_info) is Body:
                json_bodies.append((route.path, param.name))
    assert json_bodies == []


def _forbidding_models() -> dict[str, set[str]]:
    """The body models that refuse unknown fields, by class name, with the names they accept."""
    from src.model.modpack import project
    from src.routers.v1 import knowledge, modpack, notes
    from src.services import knowledge as knowledge_service

    found = {}
    for module in (project, knowledge, modpack, notes, knowledge_service):
        for name, value in vars(module).items():
            if isinstance(value, type) and issubclass(value, BaseModel) and value.model_config.get("extra") == "forbid":
                found[name] = {f.alias or n for n, f in value.model_fields.items()}
    return found


def test_the_panel_builds_each_body_model_only_with_the_fields_it_declares() -> None:
    """The panel builds `ModpackBundleCreate`, `ModpackBundlePatch` and `SideInput` from its forms: every call names its
    fields, none unpacks a dict (`**form`), and each name is the model's, so a refusing model never refuses the panel."""
    models = _forbidding_models()
    assert {"ModpackBundleCreate", "ModpackBundlePatch", "SideInput"} <= set(models)
    calls, wrong = 0, []
    for path in sorted((ROOT / "src" / "routers" / "web").glob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in models):
                continue
            calls += 1
            for keyword in node.keywords:
                if keyword.arg is None or keyword.arg not in models[node.func.id]:
                    wrong.append((path.name, node.lineno, node.func.id, keyword.arg))
            if node.args:
                wrong.append((path.name, node.lineno, node.func.id, "positional"))
    assert wrong == []
    assert calls >= 5
