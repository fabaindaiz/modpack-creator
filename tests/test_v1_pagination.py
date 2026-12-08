"""Every `/v1` list that grows is read by pages (T12 of `docs/superpowers/plans/2026-12-08-api-ia-p3.md`,
d-7985ee-3560bf): the body stays a JSON list; `limit` (1 to 200, 100 by default) and the cursor `before`, the `_id`
of the last item read; newest first by `_id`, which is unique, so a page never skips nor repeats an item; and, when
more items exist, `Link: <path?…&limit=N&before=X>; rel="next"`, relative and keeping the other query parameters.

Two halves:
- the routes, over service doubles that page as the databases do (no MongoDB): `limit=1` gives one item and a `Link`
  that leads to the next, the last page has no `Link`, and a `limit` out of range or a cursor that is not an id is a
  422 before any service is asked;
- the databases, against a real MongoDB (`scripts/test-mongo.sh`): each page method walks every item once, newest
  first, and a key limited to some modpacks pages only those.

The lists left whole are small and bounded: a modpack's mods (`project_find`) and the versions of one mod, the
servers, the global replacement rules."""
import asyncio
import copy
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import parse_qs, urlsplit

import pytest
from beanie import PydanticObjectId
from dependency_injector import providers
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.library.paging import DEFAULT_LIMIT, MAX_LIMIT, Page
from tests._actors import EDITOR
from tests.conftest import MongoRunner

PACK = "a" * 24


def ids(n: int) -> list[PydanticObjectId]:
    """`n` ids, oldest first: the order MongoDB gives the ids of documents inserted one after another."""
    return [PydanticObjectId(f"{i + 1:024x}") for i in range(n)]


def paged(items: list[Any], before: Optional[str], limit: int) -> Page[Any]:
    """What a database's page method answers: newest first by `_id`, after the cursor, `limit` of them."""
    ordered = sorted(items, key=lambda item: item.id, reverse=True)
    if before is not None:
        ordered = [item for item in ordered if item.id < PydanticObjectId(before)]
    return Page.of(ordered[:limit + 1], limit)


@dataclass
class Fake:
    """A service whose page method answers `items` as the database would, and keeps what each call asked."""
    items: list[Any]
    calls: list[dict[str, Any]] = field(default_factory=list)

    def page(self, before: Optional[str], limit: int, **asked: Any) -> Page[Any]:
        self.calls.append({"before": before, "limit": limit, **asked})
        return paged(self.items, before, limit)


class FakeModpacks(Fake):
    async def bundle_page(self, *, actor: Any, before: Optional[str] = None, limit: int = DEFAULT_LIMIT) -> Page[Any]:
        return self.page(before, limit)

    async def build_page(self, bundle_id: str, *, actor: Any, before: Optional[str] = None,
                         limit: int = DEFAULT_LIMIT) -> Page[Any]:
        return self.page(before, limit, bundle_id=bundle_id)


class FakeNotes(Fake):
    async def page(self, bundle_id: str, *, actor: Any, build_number: Optional[int] = None,  # type: ignore[override]
                   project_id: Optional[str] = None, archived: bool = False, before: Optional[str] = None,
                   limit: int = DEFAULT_LIMIT) -> Page[Any]:
        return Fake.page(self, before, limit, bundle_id=bundle_id, build_number=build_number, project_id=project_id,
                         archived=archived)


class FakeKnowledge(Fake):
    async def page(self, project: Optional[str] = None, status: Optional[str] = None,  # type: ignore[override]
                   game_version: Optional[str] = None, before: Optional[str] = None, limit: int = DEFAULT_LIMIT, *,
                   actor: Any) -> Page[Any]:
        return Fake.page(self, before, limit, project=project, status=status, game_version=game_version)


class FakeModrinth(Fake):
    async def project_page(self, game_version: Optional[str] = None, loader: Optional[str] = None, *, actor: Any,
                           before: Optional[str] = None, limit: int = DEFAULT_LIMIT) -> Page[Any]:
        return self.page(before, limit, game_version=game_version, loader=loader)


def _items() -> dict[str, list[Any]]:
    """Three of each listed document, every field their models have filled (the samples of `tests/test_openapi.py`)."""
    from tests.test_openapi import _samples
    from tests.test_page_reads import build_of, bundle

    samples = {path: value for _, _, method, path, value in _samples() if method == "GET"}
    pack = samples["/v1/modpack"][0]
    note = samples[f"/v1/note/{'c' * 24}"]
    issue = samples[f"/v1/knowledge/{'d' * 24}"]
    build = build_of(bundle("Pack"), 1)
    return {
        "bundles": [pack.model_copy(update={"id": i, "name": f"Pack {n}"}) for n, i in enumerate(ids(3))],
        "builds": [build.model_copy(update={"id": i, "number": n + 1}) for n, i in enumerate(ids(3))],
        "notes": [note.model_copy(update={"id": i, "key": f"n{n}"}) for n, i in enumerate(ids(3))],
        "issues": [issue.model_copy(update={"id": i, "key": f"k{n}"}) for n, i in enumerate(ids(3))],
        "projects": [p.model_copy(update={"id": i}) for p, i in zip(_catalog(), ids(3))],
    }


def _catalog() -> list[Any]:
    """Three catalog projects from the recorded Modrinth answers, built offline (only the collection lookup of
    Beanie's Document is stubbed, as `offline_documents` does)."""
    from src.model.modrinth import ModrinthProject
    from tests._modrinth import load

    found = ModrinthProject.get_pymongo_collection
    ModrinthProject.get_pymongo_collection = classmethod(lambda cls: None)  # type: ignore[method-assign,assignment]
    try:
        return [ModrinthProject.parse(**copy.deepcopy(load(f"project-{name}.json")))
                for name in ("sodium", "iris", "lithium")]
    finally:
        ModrinthProject.get_pymongo_collection = found  # type: ignore[method-assign]


@dataclass
class World:
    modpacks: FakeModpacks
    notes: FakeNotes
    knowledge: FakeKnowledge
    modrinth: FakeModrinth


@pytest.fixture
def world() -> Iterator[World]:
    import main

    items = _items()
    found = World(FakeModpacks(items["bundles"]), FakeNotes(items["notes"]), FakeKnowledge(items["issues"]),
                  FakeModrinth(items["projects"]))
    # The builds are the modpack service's too: one double answers both, each from its own items.
    builds = FakeModpacks(items["builds"])
    found.modpacks.build_page = builds.build_page  # type: ignore[method-assign]
    overrides = {"modpackService": found.modpacks, "noteService": found.notes, "knowledgeService": found.knowledge,
                 "modrinthService": found.modrinth}
    for name, value in overrides.items():
        getattr(main.container, name).override(providers.Object(value))
    try:
        yield found
    finally:
        for name in overrides:
            getattr(main.container, name).reset_override()


def client() -> TestClient:
    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1

    application = FastAPI()
    include_routers_v1(application)
    application.dependency_overrides[get_current_actor] = lambda: EDITOR
    return TestClient(application, base_url="https://testserver")


# Each paginated list: its path, the query it is read with, and the `_id`s of its three items, newest first.
LISTS: dict[str, tuple[str, dict[str, str]]] = {
    "bundle_find": ("/v1/modpack", {}),
    "build_find": (f"/v1/modpack/{PACK}/build", {}),
    "note_find": (f"/v1/modpack/{PACK}/notes", {"archived": "true", "build": "2"}),
    "knowledge_find": ("/v1/knowledge", {"status": "suspected", "game_version": "1.21.1"}),
    "modrinth_project_find": ("/v1/modrinth/project", {"game_version": "1.21.1", "loader": "fabric"}),
}
NEWEST_FIRST = [str(i) for i in reversed(ids(3))]
NEXT_LINK = r'^<(?P<url>[^>]+)>; rel="next"$'


def next_url(answer: Any) -> Optional[str]:
    import re

    link = answer.headers.get("Link")
    if link is None:
        return None
    match = re.match(NEXT_LINK, link)
    assert match, link
    return match["url"]


@pytest.mark.parametrize("name", LISTS)
def test_limit_one_gives_one_item_and_a_link_to_the_next_until_the_last(world: World, name: str) -> None:
    path, query = LISTS[name]
    c = client()
    answer = c.get(path, params={**query, "limit": 1})
    seen: list[str] = []
    while True:
        assert answer.status_code == 200, answer.text
        body = answer.json()
        assert isinstance(body, list) and len(body) == 1, body
        seen.append(body[0]["_id"])
        url = next_url(answer)
        if url is None:
            break
        # Relative: the path of the list, with its own query kept, the limit and the cursor.
        parts = urlsplit(url)
        assert not parts.scheme and not parts.netloc and parts.path == path, url
        params = parse_qs(parts.query)
        assert params["limit"] == ["1"] and params["before"] == [seen[-1]], url
        for key, value in query.items():
            assert params[key] == [value], (key, url)
        answer = c.get(url)
    assert seen == NEWEST_FIRST


@pytest.mark.parametrize("name", LISTS)
def test_a_page_that_holds_the_rest_has_no_link(world: World, name: str) -> None:
    path, query = LISTS[name]
    answer = client().get(path, params=query)
    assert answer.status_code == 200, answer.text
    assert [item["_id"] for item in answer.json()] == NEWEST_FIRST
    assert "Link" not in answer.headers
    # The same with a `limit` that the list fills exactly.
    exact = client().get(path, params={**query, "limit": 3})
    assert len(exact.json()) == 3 and "Link" not in exact.headers


@pytest.mark.parametrize("name", LISTS)
def test_the_default_limit_is_100_and_the_query_reaches_the_service(world: World, name: str) -> None:
    path, query = LISTS[name]
    fake = {"bundle_find": world.modpacks, "note_find": world.notes, "knowledge_find": world.knowledge,
            "modrinth_project_find": world.modrinth}.get(name)
    answer = client().get(path, params=query)
    assert answer.status_code == 200, answer.text
    if fake is not None:
        assert fake.calls[-1]["limit"] == DEFAULT_LIMIT == 100 and fake.calls[-1]["before"] is None
    cursor = NEWEST_FIRST[0]
    client().get(path, params={**query, "before": cursor, "limit": 2})
    if fake is not None:
        assert fake.calls[-1]["before"] == cursor and fake.calls[-1]["limit"] == 2


@pytest.mark.parametrize("name", LISTS)
@pytest.mark.parametrize("limit", [0, MAX_LIMIT + 1, -1])
def test_a_limit_out_of_range_is_422(world: World, name: str, limit: int) -> None:
    path, query = LISTS[name]
    answer = client().get(path, params={**query, "limit": limit})
    assert answer.status_code == 422, answer.text
    assert answer.json()["code"] == "invalid_request"


@pytest.mark.parametrize("name", LISTS)
def test_a_cursor_that_is_not_an_id_is_422(world: World, name: str) -> None:
    path, query = LISTS[name]
    answer = client().get(path, params={**query, "before": "2026-12-08T00:00:00Z"})
    assert answer.status_code == 422, answer.text


def test_the_filters_reach_the_service(world: World) -> None:
    client().get(f"/v1/modpack/{PACK}/notes", params={"archived": "true", "build": "2", "project": "AANobbMI"})
    assert world.notes.calls[-1] == {"before": None, "limit": 100, "bundle_id": PACK, "build_number": 2,
                                     "project_id": "AANobbMI", "archived": True}
    client().get("/v1/knowledge", params={"project": "AANobbMI", "status": "confirmed", "game_version": "1.21.1"})
    assert world.knowledge.calls[-1] == {"before": None, "limit": 100, "project": "AANobbMI", "status": "confirmed",
                                         "game_version": "1.21.1"}
    client().get("/v1/modrinth/project", params={"loader": "fabric"})
    assert world.modrinth.calls[-1] == {"before": None, "limit": 100, "game_version": None, "loader": "fabric"}


class AskedPages:
    """A database double for the page methods: what each was asked, and an empty page."""

    def __init__(self) -> None:
        self.asked: list[tuple[str, tuple[Any, ...], dict[str, Any]]] = []

    def __getattr__(self, name: str) -> Any:
        async def method(*args: Any, **kwargs: Any) -> Page[Any]:
            self.asked.append((name, args, kwargs))
            return Page()
        return method


def test_a_key_limited_to_some_modpacks_pages_only_those_and_the_limit_is_held() -> None:
    """The filter is the database's (a page filtered after the read would come back short while more remain), and a
    caller that is not a route has its `limit` held to 1..200."""
    from typing import cast
    from tests.test_api_key_scopes import key
    from tests.test_page_reads import PterodactylCounting, service

    db = AskedPages()
    modpacks = service(cast(Any, db), PterodactylCounting([]))
    asyncio.run(modpacks.bundle_page(actor=key(modpacks="read", all_packs=False, packs=frozenset({PACK})), limit=500))
    asyncio.run(modpacks.bundle_page(actor=EDITOR, before="b" * 24, limit=0))
    assert db.asked == [("bundle_page", (frozenset({PACK}), None, MAX_LIMIT), {}),
                        ("bundle_page", (None, "b" * 24, 1), {})]


def test_page_of_cuts_at_the_limit_and_names_the_last_item_as_the_cursor() -> None:
    items = [type("Item", (), {"id": i})() for i in reversed(ids(4))]
    page = Page.of(items, 3)
    assert list(page) == items[:3] and page.next == str(items[2].id)
    whole = Page.of(items[:3], 3)
    assert list(whole) == items[:3] and whole.next is None


# The databases, against MongoDB.

async def walk_async(read: Callable[[Optional[str]], Any]) -> list[list[str]]:
    """Every page, following each page's cursor until the last one."""
    pages: list[list[str]] = []
    cursor: Optional[str] = None
    while True:
        page = await read(cursor)
        pages.append([str(item.id) for item in page])
        if page.next is None:
            return pages
        assert page.next == pages[-1][-1]
        cursor = page.next


def newest_first(documents: list[Any]) -> list[str]:
    return [str(d.id) for d in sorted(documents, key=lambda d: d.id, reverse=True)]


@pytest.mark.network
def test_the_modpacks_page_by_id_and_a_limited_key_pages_only_its_own(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[list[list[str]], list[str], list[list[str]], list[str], list[list[str]]]:
        from src.database.modpack import ModpackDatabase
        from src.model.modpack import ModpackBundle
        from src.model.utils import MinecraftLoaders

        db = ModpackDatabase()
        packs = [await db.bundle_insert(ModpackBundle(name=f"p{n}", description="", version="1.21.1",
                                                      loader=MinecraftLoaders.fabric)) for n in range(5)]
        every = await walk_async(lambda cursor: db.bundle_page(None, cursor, 2))
        own = [str(packs[0].id), str(packs[3].id), str(packs[4].id)]
        limited = await walk_async(lambda cursor: db.bundle_page(own, cursor, 2))
        none = await walk_async(lambda cursor: db.bundle_page([], cursor, 2))
        return every, newest_first(packs), limited, sorted(own, reverse=True), none

    every, expected, limited, own, none = mongo(scenario)
    assert [len(p) for p in every] == [2, 2, 1] and sum(every, []) == expected
    assert sum(limited, []) == own and [len(p) for p in limited] == [2, 1]
    # A key that reaches no modpack reads none, never every one.
    assert none == [[]]


@pytest.mark.network
def test_the_builds_page_by_id_within_their_modpack(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[list[list[str]], list[str]]:
        from src.database.modpack import ModpackDatabase
        from src.library.resolution import ResolveRequest, Target
        from src.model.modpack import ModpackBuild, ModpackBundle
        from src.model.utils import MinecraftLoaders
        from tests.test_mod_list import NOW, lock

        db = ModpackDatabase()
        pack, other = [await db.bundle_insert(ModpackBundle(name=name, description="", version="1.21.1",
                                                            loader=MinecraftLoaders.fabric)) for name in ("a", "b")]
        request = ResolveRequest(target=Target(game_version="1.21.1", loader="fabric",
                                               channels=frozenset({"release"})), projects=[])
        builds = []
        for number in range(1, 4):
            for owner in (pack, other):
                built = await db.build_insert(ModpackBuild(bundle_id=owner.id, number=number,  # type: ignore[arg-type]
                                                           created_at=NOW, request=request, lock=lock()))
                if owner is pack:
                    builds.append(built)
        return await walk_async(lambda cursor: db.build_page(str(pack.id), cursor, 2)), newest_first(builds)

    pages, expected = mongo(scenario)
    assert [len(p) for p in pages] == [2, 1] and sum(pages, []) == expected


@pytest.mark.network
def test_the_notes_page_by_id_with_their_filters(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[list[list[str]], list[str]]:
        from datetime import datetime, timezone
        from src.database.note import NoteDatabase
        from src.model.modpack.note import VersionNote

        db = NoteDatabase()
        kept = []
        for n in range(5):
            note = await db.insert(VersionNote(bundle_id=PACK, build_number=2 if n % 2 == 0 else 3, verdict="fails",
                                               text="x", author=EDITOR.ref(), at=datetime.now(timezone.utc),
                                               key=f"k{n}"))
            if n % 2 == 0:
                kept.append(note)
        await db.insert(VersionNote(bundle_id="b" * 24, build_number=2, verdict="fails", text="x",
                                    author=EDITOR.ref(), at=datetime.now(timezone.utc), key="other"))
        pages = await walk_async(lambda cursor: db.page(PACK, build_number=2, before=cursor, limit=2))
        return pages, newest_first(kept)

    pages, expected = mongo(scenario)
    assert [len(p) for p in pages] == [2, 1] and sum(pages, []) == expected


@pytest.mark.network
def test_the_knowledge_pages_by_id_with_its_filters(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[list[list[str]], list[str]]:
        from src.database.knowledge import KnowledgeDatabase
        from src.model.modpack.known_issue import KnownIssue
        from tests.test_knowledge import stored

        found = [await KnownIssue.insert(stored(f"m{n}", status="suspected" if n != 1 else "rejected"))
                 for n in range(4)]
        db = KnowledgeDatabase()
        pages = await walk_async(lambda cursor: db.page(status=["suspected"], before=cursor, limit=2))
        return pages, newest_first([f for n, f in enumerate(found) if n != 1])

    pages, expected = mongo(scenario)
    assert [len(p) for p in pages] == [2, 1] and sum(pages, []) == expected


@pytest.mark.network
def test_the_catalog_pages_by_id(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[list[list[str]], list[str]]:
        from src.database.modrinth import ModrinthDatabase
        from tests._modrinth import FABRIC_API, IRIS, SODIUM, RecordedModrinthAPI

        db = ModrinthDatabase()
        stored = await db.project_upsert_many(await RecordedModrinthAPI().project_get_many([SODIUM, IRIS, FABRIC_API]))
        pages = await walk_async(lambda cursor: db.project_page(before=cursor, limit=2))
        return pages, newest_first(stored)

    pages, expected = mongo(scenario)
    assert [len(p) for p in pages] == [2, 1] and sum(pages, []) == expected


@pytest.mark.network
def test_a_malformed_cursor_reaching_a_database_is_422(mongo: MongoRunner) -> None:
    async def scenario() -> int:
        from fastapi import HTTPException
        from src.database.modpack import ModpackDatabase
        try:
            await ModpackDatabase().bundle_page(None, "not-an-id", 2)
        except HTTPException as refused:
            return refused.status_code
        return 200

    assert mongo(scenario) == 422


def test_a_browser_on_a_named_origin_can_read_the_link_header() -> None:
    """CORS hides every response header but the safelisted ones: without `expose_headers`, a page on a named origin
    (`CORS_ALLOW_ORIGINS`) gets the first page and cannot see the `Link` to the next."""
    import ast
    from pathlib import Path

    tree = ast.parse((Path(__file__).resolve().parent.parent / "main.py").read_text())
    [call] = [node for node in ast.walk(tree) if isinstance(node, ast.Call) and any(
        isinstance(arg, ast.Name) and arg.id == "CORSMiddleware" for arg in node.args)]
    exposed = [ast.literal_eval(k.value) for k in call.keywords if k.arg == "expose_headers"] or [[]]
    assert "Link" in exposed[0]
