"""The `modpack` CLI end to end against MongoDB (task 9 of `docs/superpowers/plans/2026-12-07-cli.md`): list the
modpacks, resolve one whose catalog is empty (the CLI follows the catalog job and resolves again), build it and wait
for the build's job.

The modpack and job services are the real ones over a disposable database, with the recorded Modrinth of
`tests/test_catalog_freshness.py`; a `JobWorker` runs the jobs on the scenario's event loop, where Beanie lives. The
CLI runs in a thread, and its transport hands each request to the app on that loop. Authentication is the real key
check over the key double of `tests/cli_harness.py`. In CI and in `scripts/test-mongo.sh`."""
import asyncio
import json
from collections.abc import Callable
from typing import Any, cast

import httpx
import pytest
from dependency_injector import providers
from typer.testing import CliRunner

from modpack_cli.app import app
from modpack_cli.config import Config
from modpack_cli.transport import Connection
from src.database.jobs import JobDatabase
from src.library.auth import api_key as api_key_module
from src.services.api_keys import ApiKeyService
from src.services.jobs import JobService, JobWorker
from src.services.users import UsersService
from tests._actors import EDITOR, RecordingAudit
from tests.cli_harness import PERMISSIONS, URL
from tests.conftest import MongoRunner
from tests.test_api_keys_service import FRESH, Clock, FakeKeys, FakeUsersDB, stored_user
from tests.test_catalog_freshness import setup
from tests.test_openapi import build_app

pytestmark = pytest.mark.network

SERVICES = ("apiKeyService", "usersService", "modpackService", "jobService")


class LoopTransport(httpx.BaseTransport):
    """An httpx transport for a CLI in another thread: each request runs on `loop`, through the app."""

    def __init__(self, app: Any, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url=URL)

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        async def answer() -> tuple[int, list[tuple[str, str]], bytes]:
            got = await self.client.request(request.method, str(request.url), content=request.read(),
                                            headers=list(request.headers.multi_items()))
            return got.status_code, list(got.headers.multi_items()), got.content

        status, headers, content = asyncio.run_coroutine_threadsafe(answer(), self.loop).result(timeout=60)
        return httpx.Response(status, headers=headers, content=content, request=request)


def test_list_resolve_build_and_wait_against_mongodb(mongo: MongoRunner, monkeypatch: pytest.MonkeyPatch) -> None:
    import main

    monkeypatch.setattr(api_key_module, "API_KEYS", True)

    async def scenario() -> dict[str, Any]:
        service, _, _, bundle_id = await setup()
        users = UsersService(cast(Any, FakeUsersDB(stored_user(EDITOR))))
        keys = ApiKeyService(cast(Any, FakeKeys()), users, RecordingAudit(), clock=Clock())
        key = await keys.key_create(EDITOR, name="cli", permissions=PERMISSIONS, login_at=FRESH, all_packs=True)
        # As the container wires it: a build a key queued runs as that key again, and without the key service it
        # fails closed (API keys task 8).
        service.keys = keys
        jobs = JobService(JobDatabase(), cast(Any, None), cast(Any, None), RecordingAudit())
        doubles: dict[str, Any] = {"apiKeyService": keys, "usersService": users, "modpackService": service,
                                   "jobService": jobs}
        for name in SERVICES:
            getattr(main.container, name).override(providers.Object(doubles[name]))
        stop = asyncio.Event()
        worker = JobWorker(JobDatabase(), service.handlers(), owner="cli", clock=service.clock)

        async def work() -> None:
            while not stop.is_set():
                if not await worker.run_once():
                    await asyncio.sleep(0.02)

        transport = LoopTransport(build_app(), asyncio.get_running_loop())
        connection = Connection(Config(url=URL, api_key=key.secret), transport=transport,
                                sleep=lambda seconds: None)

        def cli(*args: str) -> Callable[[], Any]:
            return lambda: CliRunner().invoke(app, list(args), obj=connection)

        running = asyncio.create_task(work())
        try:
            listed = await asyncio.to_thread(cli("modpacks"))
            resolved = await asyncio.to_thread(cli("resolve", bundle_id, "--wait", "--timeout", "30"))
            # Every mod "Por decidir" blocks a build; deciding is the panel's (and the owner's) part of the flow.
            await service.decisions_set(bundle_id, {"AAAA": True, "BBBB": True, "LIBB": True}, EDITOR)
            built = await asyncio.to_thread(cli("build", bundle_id, "--wait", "--timeout", "30"))
        finally:
            stop.set()
            await running
            await transport.client.aclose()
            connection.close()
            for name in SERVICES:
                getattr(main.container, name).reset_override()
        return {"listed": listed, "resolved": resolved, "built": built, "bundle_id": bundle_id}

    found = mongo(scenario)
    for step in ("listed", "resolved", "built"):
        assert found[step].exit_code == 0, (step, found[step].output)
    assert [m["_id"] for m in json.loads(found["listed"].stdout)] == [found["bundle_id"]]
    lock = json.loads(found["resolved"].stdout)
    assert {e["project_id"] for e in lock["entries"]} == {"AAAA", "BBBB", "LIBB"}
    built = json.loads(found["built"].stdout)
    assert built["kind"] == "build_create" and built["status"] == "done" and built["error"] is None
    # A build made says its number; a blocked one would say `blocked` instead.
    assert built["checkpoint"]["build"] == {"number": 1}
