"""An import upload asks the key before it reserves any temporary disk (task 6 of the API keys plan; d-7985ee-4c3f11
and its `IMPORT_TMP_MAX_MIB`): `import/mrpack` calls `import_allowed` first, so a key that may not import into that
pack never takes room from the uploads of the people who may, and nothing of its body is read.

The budget is a counting double in place of the route's `UPLOADS`; the import service is the real one (its check is
the decorator) for the refusals, and a double that lets everyone through for the case that reserves.
"""
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager
from typing import Any, cast

import pytest
from dependency_injector import providers
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.library.upload_budget import UploadBudget
from src.model.users.actor import Actor
from tests._actors import EDITOR
from tests.test_api_key_scopes import A, B, key

PACK = ("pack.mrpack", b"PK not read", "application/zip")


class CountingBudget(UploadBudget):
    """IMPORT_TMP_MAX_MIB's budget, counting every reservation asked of it."""

    def __init__(self) -> None:
        super().__init__(max_bytes=10 * 1024 * 1024)
        self.asked: list[int] = []

    @asynccontextmanager
    async def reserve(self, size: int) -> AsyncIterator[None]:
        self.asked.append(size)
        async with super().reserve(size):
            yield


@pytest.fixture
def budget(monkeypatch: pytest.MonkeyPatch) -> Iterator[CountingBudget]:
    from src.routers.web import modpacks as web

    counting = CountingBudget()
    monkeypatch.setattr(web, "UPLOADS", counting)
    yield counting


def client(actor: Actor, importer: Any) -> TestClient:
    import main
    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1

    main.container.modpackImportService.override(providers.Object(importer))
    app = FastAPI()
    include_routers_v1(app)
    app.dependency_overrides[get_current_actor] = lambda: actor
    return TestClient(app, base_url="https://testserver")


@pytest.fixture
def real_importer() -> Iterator[Any]:
    import main
    from src.services.modpack_import import ModpackImportService

    yield ModpackImportService(*(cast(Any, None) for _ in range(6)))
    main.container.modpackImportService.reset_override()


@pytest.mark.parametrize("actor, params, answer", [
    (key(modpacks="edit"), {}, (403, "insufficient_scope")),
    (key(import_="read"), {}, (403, "insufficient_scope")),
    (key(import_="edit", all_packs=False, packs=frozenset({A})), {}, (403, "insufficient_scope")),
    (key(import_="edit", all_packs=False, packs=frozenset({A})), {"into": B}, (404, "not_found")),
], ids=["no-import", "import-read", "limited-new-pack", "limited-other-pack"])
def test_a_key_refused_an_import_reserves_no_disk(budget: CountingBudget, real_importer: Any, actor: Actor,
                                                  params: dict[str, str], answer: tuple[int, str]) -> None:
    response = client(actor, real_importer).post("/v1/modpack/import/mrpack", params=params, files={"archivo": PACK})
    assert (response.status_code, response.json().get("code")) == answer
    assert budget.asked == [] and budget.in_use == 0


def test_an_allowed_import_reserves_and_frees_its_room(budget: CountingBudget) -> None:
    """The counter is the route's: an import that may go on reserves its upload, then the copy for its job."""
    import main
    from tests.test_web_import import FakeImport

    fake = FakeImport()
    try:
        response = client(EDITOR, fake).post("/v1/modpack/import/mrpack", files={"archivo": PACK})
    finally:
        main.container.modpackImportService.reset_override()
    assert response.status_code == 202, response.text
    assert len(budget.asked) == 2 and budget.in_use == 0
