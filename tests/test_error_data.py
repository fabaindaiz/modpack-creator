"""Errors with data, and `code` as an enum (T8 of `docs/superpowers/plans/2026-12-07-api-ia-p2.md`).

RFC 9457 §3.2: the data a client acts on travels in members of its own, next to `detail`, so nobody parses the
prose. Every `code` the API can answer is in `ERROR_CODES`, which the schema gives as the enum of `code` and
`/llms.txt` explains one by one."""
import ast
import asyncio
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from typing import Any

from fastapi.testclient import TestClient

from src.exceptions import (ERROR_CODES, STATUS_CODES, BuildBlocked, CatalogPending, DowngradeRefused,
                            HTTP_429_TOO_MANY_REQUESTS, QuotaExceeded, ViaChangeRefused, http_error_handler)
from src.library.resolution import Lock, LockEntry, Problem

ROOT = Path(__file__).resolve().parents[1]


def codes_in_source() -> set[str]:
    """Every code the source can answer: each class's `code`, each `code="…"` given to an error, each `"code": "…"`
    of a body written by hand, and each status's code."""
    found = set(STATUS_CODES.values()) | {"error", "invalid_request"}
    for path in (ROOT / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ClassDef):
                for item in node.body:
                    if (isinstance(item, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "code"
                                                             for t in item.targets)
                            and isinstance(item.value, ast.Constant) and isinstance(item.value.value, str)):
                        found.add(item.value.value)
            elif isinstance(node, ast.keyword) and node.arg == "code" and isinstance(node.value, ast.Constant):
                if isinstance(node.value.value, str):
                    found.add(node.value.value)
            elif isinstance(node, ast.Dict):
                for key, value in zip(node.keys, node.values):
                    if (isinstance(key, ast.Constant) and key.value == "code" and isinstance(value, ast.Constant)
                            and isinstance(value.value, str)):
                        found.add(value.value)
    return found


def test_error_codes_are_every_code_the_source_answers():
    assert len(ERROR_CODES) == len(set(ERROR_CODES))
    assert set(ERROR_CODES) == codes_in_source()


def test_the_schema_gives_code_as_the_enum_of_error_codes():
    from tests.test_openapi import schema as openapi

    schema = openapi()["components"]["schemas"]["ErrorResponse"]
    assert schema["properties"]["code"]["enum"] == list(ERROR_CODES)


def test_llms_txt_explains_every_code():
    text = (ROOT / "src/web/llms.md").read_text(encoding="utf-8")
    assert [code for code in ERROR_CODES if f"`{code}`" not in text] == []


def body(error: Exception) -> tuple[dict[str, Any], dict[str, str]]:
    response = asyncio.run(http_error_handler(SimpleNamespace(), error))  # type: ignore[arg-type]
    return json.loads(bytes(response.body)), dict(response.headers)


def entry(project_id: str) -> LockEntry:
    return LockEntry.model_validate({"project_id": project_id, "version_id": "v", "version_number": "1", "file": None,
                                     "environment": None, "server": "include", "reason": "en el modpack",
                                     "requested_by": []})


def test_build_blocked_carries_the_problems_and_the_undecided_mods():
    problem = Problem(kind="unresolvable", project_id="AAAA", detail="sin versión para 1.21 con fabric")
    lock = Lock(entries=[entry("BBBB")], problems=[problem], suggestions=[], needs_projects=set(), needs_types=set(),
                needs_versions=set())
    data, _ = body(BuildBlocked("This lock cannot be frozen: x", lock, only_undecided=False))
    assert data["code"] == "build_blocked"
    assert data["problems"] == [problem.model_dump(mode="json")]
    assert data["undecided"] == [e.project_id for e in lock.undecided]
    assert data["complete"] is lock.complete


def downgrade(project_id: str) -> Any:
    from src.services.modpack import PinDowngrade

    return PinDowngrade(project_id=project_id, title="JEI", floor_version="new", floor_number="19.57",
                        pin_version="old", pin_number="19.51", used_by=["el build 7"])


def test_downgrade_refused_carries_every_step_back():
    first, second = downgrade("JJJJ"), downgrade("KKKK")
    data, _ = body(DowngradeRefused("Downgrade: …", first, [first, second]))
    assert data["code"] == "downgrade_refused"
    assert data["downgrades"] == [
        {"project_id": d.project_id, "from_version_id": "new", "from_version": "19.57", "to_version_id": "old",
         "to_version": "19.51"} for d in (first, second)]


def test_one_downgrade_is_a_list_of_one():
    only = downgrade("JJJJ")
    data, _ = body(DowngradeRefused("Downgrade: …", only))
    assert [d["project_id"] for d in data["downgrades"]] == ["JJJJ"]


def test_via_change_refused_carries_the_mod_and_the_direction():
    data, _ = body(ViaChangeRefused("FabricMod: …", "FFFF", "FabricMod", to_native=True))
    assert (data["code"], data["project_id"], data["to_native"]) == ("via_change_refused", "FFFF", True)


def test_catalog_pending_carries_the_job_to_follow():
    data, _ = body(CatalogPending(SimpleNamespace(id="65f0c0ffee0000000000abcd")))
    assert (data["code"], data["job_id"]) == ("catalog_pending", "65f0c0ffee0000000000abcd")


def test_every_429_carries_retry_after_as_the_header_says():
    from src.library.auth.rate import KeyRateLimited

    for error in (KeyRateLimited(11.2, 120), QuotaExceeded("wait", 4.0), HTTP_429_TOO_MANY_REQUESTS("Modrinth")):
        data, headers = body(error)
        assert data["retry_after"] == int(headers["retry-after"]) >= 1, data


def test_an_error_without_data_has_only_detail_and_code():
    from src.exceptions import HTTP_404_NOT_FOUND

    data, _ = body(HTTP_404_NOT_FOUND("Bundle 'x' not found"))
    assert data == {"detail": "Bundle 'x' not found", "code": "not_found"}


def test_a_route_answers_the_data():
    """Through the app, not only the handler: a /v1 route that raises `CatalogPending` answers `job_id`."""
    import main
    from fastapi import APIRouter

    router = APIRouter()

    @router.get("/v1/_test_catalog_pending")
    async def pending() -> None:
        raise CatalogPending(SimpleNamespace(id="abc"))

    main.app.include_router(router)
    try:
        response = TestClient(main.app).get("/v1/_test_catalog_pending")
    finally:
        main.app.router.routes[:] = [r for r in main.app.router.routes
                                     if getattr(r, "path", "") != "/v1/_test_catalog_pending"]
    assert response.status_code == 409 and response.json()["job_id"] == "abc"


def test_a_429_whose_retry_after_is_not_a_number_still_answers_429():
    error = HTTP_429_TOO_MANY_REQUESTS("busy")
    error.headers = {"Retry-After": "Wed, 21 Oct 2026 07:28:00 GMT"}
    data, headers = body(error)
    assert data["code"] == "too_many_requests" and "retry_after" not in data
    assert headers["retry-after"] == "Wed, 21 Oct 2026 07:28:00 GMT"


def test_the_data_of_an_error_never_replaces_its_detail_or_code():
    class Loud(HTTP_429_TOO_MANY_REQUESTS):
        def extra(self) -> dict[str, Any]:
            return {"detail": "other", "code": "other"}

    data, _ = body(Loud("busy"))
    assert (data["detail"], data["code"]) == ("busy", "too_many_requests")
