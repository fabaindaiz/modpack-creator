"""Every parameter says what it is (T10 of `docs/superpowers/plans/2026-12-07-api-ia-p2.md`): without it, an agent
guesses, and a MongoDB id, a Modrinth slug and a Modrinth id look alike.

- Each parameter of each operation has a `description` of at least a few words.
- Each path id that is a MongoDB document (a modpack, a note, a knowledge entry, a job) declares the ObjectId
  `pattern`, so a malformed one is a 422 before anything is looked up.
- A Modrinth project parameter says it takes an id or a slug, as Modrinth does."""
from typing import Any

from tests.test_openapi import operations, schema

OBJECT_ID = "^[0-9a-fA-F]{24}$"
# The path parameters that name a MongoDB document, by the path they appear in.
DOCUMENT_IDS = {("/v1/modpack/", "id"), ("/v1/note/", "note_id"), ("/v1/knowledge/", "issue_id"), ("/v1/job/", "id")}


def parameters() -> list[tuple[str, str, dict[str, Any]]]:
    return [(op["operationId"], path, parameter) for _, path, op in operations(schema())
            for parameter in op.get("parameters", [])]


def test_every_parameter_is_described():
    missing = sorted({f"{op_id}: {p['name']}" for op_id, _, p in parameters()
                      if len(p.get("description", "").split()) < 3})
    assert missing == []


def test_every_document_id_in_a_path_declares_the_objectid_pattern():
    wrong = sorted({f"{op_id}: {p['name']}" for op_id, path, p in parameters() if p["in"] == "path"
                    and any(path.startswith(prefix) and p["name"] == name for prefix, name in DOCUMENT_IDS)
                    and p["schema"].get("pattern") != OBJECT_ID})
    assert wrong == []


def test_a_modrinth_project_parameter_takes_an_id_or_a_slug():
    wrong = sorted({f"{op_id}: {p['name']}" for op_id, path, p in parameters() if p["name"] == "project_id"
                    and not ("id" in p.get("description", "") and "slug" in p.get("description", ""))})
    assert wrong == []


def test_a_malformed_modpack_id_is_a_422_before_anything_is_looked_up():
    from fastapi.testclient import TestClient

    from src.dependences import get_current_actor
    from tests.test_openapi import build_app
    from tests.test_routes_key_scopes import EDIT_ALL, key_actor

    app = build_app()
    app.dependency_overrides[get_current_actor] = lambda: key_actor(EDIT_ALL)
    response = TestClient(app, base_url="https://testserver").get("/v1/modpack/not-an-id")
    assert response.status_code == 422 and response.json()["code"] == "invalid_request"


def test_an_uppercase_document_id_is_still_accepted():
    """Review of 2026-12-07: `PydanticObjectId` takes uppercase hex, and clients that wrote ids by hand did."""
    import re

    assert re.fullmatch(OBJECT_ID.strip("^$"), "65F0C0FFEE0000000000ABCD")
