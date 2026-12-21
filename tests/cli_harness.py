"""The `modpack` CLI against the real app, without MongoDB (task 3 of `docs/superpowers/plans/2026-12-07-cli.md`).

The app is `/v1` and the docs as `tests/test_openapi.py::build_app` composes them: the real routes, the real schema
with its marks, the real error handlers, and the real API key authentication (`ApiKeyService` over the key double of
`tests/test_api_keys_service.py`, as `tests/test_api_key_auth.py::build_world` wires it). The services behind the
routes the CLI's shortcuts use are small doubles in the dependency container:

- two modpacks, `PACK_A` (resolves at once, builds to `done`) and `PACK_B` (its resolution waits on a catalog job
  that reaches `done`, and its build reaches `failed`);
- three servers: two linked to `PACK_A`, one to `PACK_B`;
- jobs that move one state per read: `queued`, `running`, then their final state;
- a build's `.mrpack` (`MRPACK`, bytes no text encoding takes), `pack_replace`, and an import service that keeps
  each upload it is handed.

The CLI talks to it through `AppTransport`, an httpx transport that hands each request to a `TestClient` and records
it, so a test sees exactly what the CLI sent. Later tasks extend the doubles here, keeping them small."""
import asyncio
import inspect
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any, cast

import httpx
import pytest
from beanie import PydanticObjectId
from dependency_injector import providers
from fastapi.testclient import TestClient

from modpack_cli.config import Config
from modpack_cli.transport import Client, Connection
from src.exceptions import HTTP_404_NOT_FOUND, CatalogPending, InsufficientScope
from src.library.auth.roles import OPERATOR_METHODS
from src.exceptions import HTTP_403_FORBIDDEN
from src.library.auth.scopes import key_all_packs, key_allows, key_limited, KEY_METHODS, key_pack, key_require
from src.library.auth import api_key as api_key_module
from src.library.paging import DEFAULT_LIMIT, Page
from src.library.resolution import Lock
from src.model.jobs import Job
from src.model.modpack import ModpackBundle, PackProject, ProjectOrigin
from src.model.pterodactyl import PterodactylServer
from src.model.users.actor import Actor
from src.model.users.api_key import ApiKeyPermissions
from src.services.api_keys import ApiKeyService
from src.services.jobs import JobService
from src.services.modpack import ModList, ModpackService
from src.services.modpack_import import ModpackImportService
from src.services.pterodactyl import PterodactylService
from src.services.update_check import UpdateCheckService
from src.services.users import UsersService
from tests._actors import EDITOR, RecordingAudit
from tests.test_api_keys_service import FRESH, NOW, Clock, FakeKeys, FakeUsersDB, offline_documents, stored_user
from tests.test_openapi import build_app

URL = "https://testserver"
PACK_A = "a" * 24
PACK_B = "b" * 24
UNKNOWN_PACK = "f" * 24
BUILD_JOB_A = "00000000000000000000000a"
BUILD_JOB_B = "00000000000000000000000b"
CATALOG_JOB_B = "00000000000000000000000c"
IMPORT_JOB = "00000000000000000000000d"
# A .mrpack's bytes: a zip's signature and bytes no text encoding takes.
MRPACK = b"PK\x03\x04\xff\xfe\x00binary"
SERVERS_OF_A = ("d1" * 12, "d2" * 12)
SERVER_OF_B = "d3" * 12
# What the harness's key may do: every area the shortcuts touch, on every modpack.
PERMISSIONS = ApiKeyPermissions.model_validate({"modpacks": "edit", "builds": "edit", "servers": "read",
                                                "import": "edit"})
FAILED_ERROR = "Modrinth did not answer for 3 mods"


class AppTransport(httpx.BaseTransport):
    """An httpx transport that answers from the app in a `TestClient` and keeps every request it was handed."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self.requests: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer = self.client.request(request.method, str(request.url), headers=list(request.headers.multi_items()),
                                     content=request.read())
        return httpx.Response(answer.status_code, headers=list(answer.headers.multi_items()), content=answer.content,
                              request=request)


def _bundle(bundle_id: str, name: str) -> ModpackBundle:
    return ModpackBundle(id=PydanticObjectId(bundle_id), name=name, description=f"The {name} modpack",
                         version="1.21.1", loader="fabric",  # type: ignore[arg-type]
                         projects=[PackProject(project_id="AANobbMI", origin=ProjectOrigin.pack)])


def _lock() -> Lock:
    return Lock(entries=[], problems=[], suggestions=[], needs_projects=set(), needs_types=set(), needs_versions=set())


def _job(job_id: str, kind: str, key: str) -> Job:
    return Job(id=PydanticObjectId(job_id), kind=kind, key=key, created_at=NOW)


class FakeJobs:
    """`JobService.get`: each read moves a job one state along its script and answers it; the last state stays."""

    def __init__(self) -> None:
        self.jobs: dict[str, Job] = {}
        self.scripts: dict[str, list[str]] = {}
        self.reads: dict[str, int] = {}

    def add(self, job: Job, final: str) -> Job:
        job_id = str(job.id)
        if job_id not in self.jobs:
            self.jobs[job_id] = job
            self.scripts[job_id] = ["queued", "running", final]
            self.reads[job_id] = 0
        return self.jobs[job_id]

    def status(self, job_id: str) -> str:
        return self.jobs[job_id].status

    async def get(self, id: str, *, actor: Actor) -> Job:
        job = self.jobs.get(id)
        if job is None:
            raise HTTP_404_NOT_FOUND(f"Job '{id}' not found")
        script = self.scripts[id]
        self.reads[id] += 1
        job.status = script[min(self.reads[id], len(script) - 1)]  # type: ignore[assignment]
        if job.status in ("done", "failed"):
            job.active, job.finished_at = False, NOW
            job.error = FAILED_ERROR if job.status == "failed" else None
        elif job.status == "running":
            job.attempts = 1
        return job


@dataclass
class FakeModpacks:
    """The `ModpackService` methods the shortcuts' routes call."""
    jobs: FakeJobs
    bundles: dict[str, ModpackBundle] = field(default_factory=lambda: {
        PACK_A: _bundle(PACK_A, "Survival"), PACK_B: _bundle(PACK_B, "Creative")})
    calls: list[tuple[str, Any]] = field(default_factory=list)

    def _get(self, bundle_id: str) -> ModpackBundle:
        bundle = self.bundles.get(bundle_id)
        if bundle is None:
            raise HTTP_404_NOT_FOUND(f"Bundle '{bundle_id}' not found")
        return bundle

    async def bundle_find(self, *, actor: Actor) -> list[ModpackBundle]:
        self.calls.append(("bundle_find", None))
        return list(self.bundles.values())

    async def bundle_page(self, *, actor: Actor, before: str | None = None,
                          limit: int = DEFAULT_LIMIT) -> Page[ModpackBundle]:
        """The modpacks by pages (T12), as the database answers them: newest first by `_id`, those below `before`,
        `limit` of them."""
        self.calls.append(("bundle_page", (before, limit)))
        bundles = sorted(self.bundles.values(), key=lambda b: str(b.id), reverse=True)
        below = [b for b in bundles if before is None or str(b.id) < before]
        return Page.of(below[:limit + 1], limit)

    async def bundle_get(self, *, bundle_id: str, actor: Actor) -> ModpackBundle:
        self.calls.append(("bundle_get", bundle_id))
        return self._get(bundle_id)

    async def project_add(self, *, bundle_id: str, refs: list[str], origin: ProjectOrigin,
                          actor: Actor) -> list[PackProject]:
        self.calls.append(("project_add", (bundle_id, refs, origin)))
        bundle = self._get(bundle_id)
        known = {p.project_id for p in bundle.projects}
        bundle.projects += [PackProject(project_id=ref, origin=origin) for ref in refs if ref not in known]
        return bundle.projects

    async def mod_list(self, bundle_id: str, check: Any, *, actor: Actor) -> ModList:
        self.calls.append(("mod_list", bundle_id))
        self._get(bundle_id)
        return ModList(rows=[], resolution=None, stale=False, icons_missing=0)

    async def resolve(self, *, bundle_id: str, actor: Actor) -> Lock:
        """`PACK_B` waits on its catalog job until a read of it says `done`; then it resolves like `PACK_A`."""
        self.calls.append(("resolve", bundle_id))
        self._get(bundle_id)
        if bundle_id == PACK_B:
            job = self.jobs.add(_job(CATALOG_JOB_B, "catalog_refresh", f"catalog:{PACK_B}"), "done")
            if job.status != "done":
                raise CatalogPending(job)
        return _lock()

    async def pack_replace(self, *, bundle_id: str, refs: list[str], actor: Actor) -> list[PackProject]:
        self.calls.append(("pack_replace", (bundle_id, refs)))
        bundle = self._get(bundle_id)
        bundle.projects = [p for p in bundle.projects if p.origin != ProjectOrigin.pack] + [
            PackProject(project_id=ref, origin=ProjectOrigin.pack) for ref in refs]
        return bundle.projects

    async def build_mrpack(self, bundle_id: str, number: int, *, actor: Actor) -> tuple[str, bytes]:
        self.calls.append(("build_mrpack", (bundle_id, number)))
        bundle = self._get(bundle_id)
        return f"{bundle.name}-{number}.mrpack", MRPACK

    async def build_request(self, *, bundle_id: str, actor: Actor, test: bool = False) -> Job:
        """One build per modpack, as the real one: asking again answers the same job. `PACK_B`'s fails."""
        self.calls.append(("build_request", (bundle_id, test)))
        self._get(bundle_id)
        job_id, final = (BUILD_JOB_A, "done") if bundle_id == PACK_A else (BUILD_JOB_B, "failed")
        return self.jobs.add(_job(job_id, "build_create", f"build:{bundle_id}"), final)


@dataclass
class FakeImports:
    """`ModpackImportService` for the upload: what the route handed over, and a queued import job."""
    uploads: list[tuple[bytes, str, str | None]] = field(default_factory=list)

    async def import_allowed(self, actor: Actor, into: str | None = None) -> None:
        return None

    async def import_upload(self, file: Any, filename: str, actor: Actor, into: str | None = None) -> Job:
        self.uploads.append((file.read(), filename, into))
        return _job(IMPORT_JOB, "modpack_import", "import:upload")


class FakeUpdateChecks:
    async def latest(self, bundle_id: str, *, actor: Actor | None = None) -> None:
        return None


@dataclass
class FakeServers:
    """`PterodactylService.server_find`: a modpack can be on several servers (the owner, 2026-12-07)."""
    servers: list[PterodactylServer] = field(default_factory=lambda: [
        _server(SERVERS_OF_A[0], "Survival EU", PACK_A), _server(SERVERS_OF_A[1], "Survival US", PACK_A),
        _server(SERVER_OF_B, "Creative", PACK_B)])

    async def server_find(self, *, actor: Actor) -> list[PterodactylServer]:
        return list(self.servers)


def _server(server_id: str, name: str, bundle_id: str) -> PterodactylServer:
    return PterodactylServer(id=PydanticObjectId(server_id), identifier=server_id[:8], internal_id=1,
                             uuid=f"{server_id[:8]}-0000-0000-0000-000000000000", name=name, node="n1",
                             description="", status=None, is_suspended=False, is_installing=False,
                             is_transferring=False, bundle_id=bundle_id)


class KeyGuard:
    """A double with the key rules of the service it stands for: each method the real class marks with `key_area` or
    `key_closed` (`KEY_METHODS`) refuses a key as the real one would, before the double runs. Without it a test of a
    403 would see the double's answer (review of 2026-12-07)."""

    def __init__(self, double: Any, real: type) -> None:
        self._double = double
        self._real = real

    def __getattr__(self, name: str) -> Any:
        qualified = f"{self._real.__name__}.{name}"
        rule = KEY_METHODS.get(qualified)
        operator = qualified in OPERATOR_METHODS
        # A method closed to keys or an operator's that the double does not have still refuses who the real one would.
        closed = operator or (rule is not None and rule.level is None)
        found = getattr(self._double, name, None) if closed else getattr(self._double, name)
        if (rule is None and not operator) or (found is not None and not callable(found)):
            return found
        signature = inspect.signature(inspect.unwrap(getattr(self._real, name)))

        async def guarded(*args: Any, **kwargs: Any) -> Any:
            bound = signature.bind(None, *args, **kwargs)
            actor = bound.arguments.get("actor")
            if operator and not (isinstance(actor, Actor) and actor.is_operator):
                # The role, as `operator_only` asks it of the real method.
                raise HTTP_403_FORBIDDEN("This action requires the operator role")
            if rule is not None and isinstance(actor, Actor) and actor.key is not None:
                level = rule.level
                if level is None:
                    # A key marked as operator passes, as `key_closed` lets it (d-7985ee-734fba).
                    if key_limited(actor):
                        raise InsufficientScope(rule.reason or "No API key does this")
                else:
                    if not any(key_allows(actor, area, level) for area in rule.areas):
                        key_require(actor, rule.areas[0], level)
                    if rule.all_packs:
                        key_all_packs(actor)
                    if rule.pack is not None:
                        value = bound.arguments.get(rule.pack)
                        if value is None and rule.new_pack_if_none:
                            key_all_packs(actor)
                        elif value is not None:
                            key_pack(actor, str(value))
            if found is None:
                raise AttributeError(f"the double of {self._real.__name__} has no {name}")
            return await found(*args, **kwargs)

        return guarded


@dataclass
class Harness:
    connection: Connection
    transport: AppTransport
    key: str
    modpacks: FakeModpacks
    jobs: FakeJobs
    servers: FakeServers
    imports: FakeImports
    # A key with only read in Servers, for the answers a key without an area gets.
    narrow_key: str = ""
    # A key with only read in Modpacks: no Servers.
    modpacks_key: str = ""

    @property
    def client(self) -> Client:
        return self.connection.client

    def connect(self, api_key: str | None) -> Connection:
        """Another connection to the same app, with another key (or none)."""
        return Connection(Config(url=URL, api_key=api_key), transport=self.transport)


SERVICES = ("apiKeyService", "usersService", "modpackService", "updateCheckService", "jobService",
            "pterodactylService", "modpackImportService")


def build_harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    """The app with its doubles, a real key with `PERMISSIONS`, and the CLI's connection to it; the container's
    overrides are taken back afterwards."""
    import main

    offline_documents(monkeypatch)
    for document in (Job, ModpackBundle, PterodactylServer):
        monkeypatch.setattr(document, "get_pymongo_collection", classmethod(lambda cls: None))
    monkeypatch.setattr(api_key_module, "API_KEYS", True)
    users = UsersService(cast(Any, FakeUsersDB(stored_user(EDITOR))))
    keys = ApiKeyService(cast(Any, FakeKeys()), users, RecordingAudit(), clock=Clock())
    created = asyncio.run(keys.key_create(EDITOR, name="cli", permissions=PERMISSIONS, login_at=FRESH,
                                          all_packs=True))
    narrow = asyncio.run(keys.key_create(EDITOR, name="servers", permissions=ApiKeyPermissions(servers="read"),
                                         login_at=FRESH, all_packs=True))
    reader = asyncio.run(keys.key_create(EDITOR, name="modpacks", permissions=ApiKeyPermissions(modpacks="read"),
                                         login_at=FRESH, all_packs=True))
    jobs = FakeJobs()
    modpacks, servers, imports = FakeModpacks(jobs), FakeServers(), FakeImports()
    doubles: dict[str, Any] = {"apiKeyService": keys, "usersService": users,
                               "modpackService": KeyGuard(modpacks, ModpackService),
                               "updateCheckService": KeyGuard(FakeUpdateChecks(), UpdateCheckService),
                               "jobService": KeyGuard(jobs, JobService),
                               "pterodactylService": KeyGuard(servers, PterodactylService),
                               "modpackImportService": KeyGuard(imports, ModpackImportService)}
    for name in SERVICES:
        getattr(main.container, name).override(providers.Object(doubles[name]))
    transport = AppTransport(TestClient(build_app(), base_url=URL, follow_redirects=False))
    connection = Connection(Config(url=URL, api_key=created.secret), transport=transport)
    try:
        yield Harness(connection, transport, created.secret, modpacks, jobs, servers, imports, narrow.secret, reader.secret)
    finally:
        connection.close()
        for name in SERVICES:
            getattr(main.container, name).reset_override()


