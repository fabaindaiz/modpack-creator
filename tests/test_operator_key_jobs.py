"""A job an operator key queued runs only while that key still is an operator's (finding of M1's review,
d-7985ee-8333a3): the import, the update and the rollback rebuild the key's actor when they run, as the build and the
modpack import already did (`job_actor`). A key revoked, expired or deleted meanwhile, or an owner who left the
operator role, fails the job before any step; a session's job runs as before; the import's audit names the key."""
import asyncio
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Optional, cast

import pytest

from src.exceptions import InvalidToken
from src.model.jobs import Job
from src.model.users import ApiKeyPermissions
from src.model.users.actor import Actor, ActorKey, ActorRef
from src.services.jobs import JobFailed
from src.services.pterodactyl import PterodactylService
from src.services.update import UpdateService
from tests._actors import OPERATOR

KEY_REF = ActorRef(iss=OPERATOR.iss, sub=OPERATOR.sub, name=OPERATOR.name, key_id="k9", key_name="op")


def key_actor(*, operator: bool) -> Actor:
    return Actor(iss=OPERATOR.iss, sub=OPERATOR.sub, name=OPERATOR.name, groups=OPERATOR.groups, is_operator=operator,
                 key=ActorKey(id="k9", name="op", permissions=ApiKeyPermissions(), all_packs=True,
                              bundle_ids=frozenset(), operator=True))


class Keys:
    """`ApiKeyService.key_rebuild`'s answers: the key's actor, or InvalidToken for one that no longer holds."""

    def __init__(self, answer: Optional[Actor]) -> None:
        self.answer = answer
        self.asked: list[ActorRef] = []

    async def key_rebuild(self, ref: ActorRef) -> Actor:
        self.asked.append(ref)
        if self.answer is None:
            raise InvalidToken()
        return self.answer


class Context:
    def __init__(self) -> None:
        self.steps: list[str] = []

    async def step(self, name: str, action: Callable[[], Awaitable[Any]]) -> Any:
        self.steps.append(name)
        return await action()

    async def progress(self, label: str, done: int, total: int) -> None:
        return None


def job(kind: str, ref: ActorRef) -> Job:
    payload: dict[str, Any] = {"server_id": "s1"}
    if kind == "server_rollback":
        payload |= {"update_id": "u1", "mode": "A"}
    return Job.model_construct(kind=kind, payload=payload, checkpoint={}, requested_by=ref,
                               created_at=datetime.now(timezone.utc))


def pterodactyl(keys: Optional[Keys]) -> tuple[PterodactylService, list[Actor]]:
    none = cast(Any, None)
    svc = PterodactylService(pterodactylAPI=none, PterodactylDB=none, modrinthAPI=none, modrinthDB=none,
                             modpackDB=none, audit=none, jobDB=cast(Any, object()), keys=cast(Any, keys))
    seen: list[Actor] = []

    async def import_server(server_id: str, actor: Actor, report: Any = None) -> Any:
        seen.append(actor)
        return type("Result", (), {"model_dump": lambda self, mode="json": {}})()

    cast(Any, svc).import_server = import_server
    return svc, seen


def update(keys: Optional[Keys]) -> UpdateService:
    none = cast(Any, None)

    class NoServer:
        async def server_get(self, server_id: str) -> Any:
            raise AssertionError("the job read the server before checking who asked for it")

    return UpdateService(pterodactylAPI=none, pterodactylService=none, pterodactylDB=cast(Any, NoServer()),
                         modpackDB=none, downloader=none, jobDB=none, audit=none, keys=cast(Any, keys))


def test_an_import_a_marked_key_queued_runs_as_that_key() -> None:
    keys = Keys(key_actor(operator=True))
    svc, seen = pterodactyl(keys)
    asyncio.run(svc._import_run(job("server_import", KEY_REF), cast(Any, Context())))
    assert keys.asked == [KEY_REF]
    (actor,) = seen
    assert actor.is_operator and actor.key is not None and actor.key.id == "k9"


@pytest.mark.parametrize("answer", [None, key_actor(operator=False)], ids=["key-gone", "owner-not-operator"])
def test_an_import_whose_key_no_longer_holds_fails_before_importing(answer: Optional[Actor]) -> None:
    svc, seen = pterodactyl(Keys(answer))
    context = Context()
    with pytest.raises(JobFailed):
        asyncio.run(svc._import_run(job("server_import", KEY_REF), cast(Any, context)))
    assert seen == [] and context.steps == []


def test_without_the_key_service_a_key_s_import_fails_closed() -> None:
    svc, seen = pterodactyl(None)
    with pytest.raises(JobFailed):
        asyncio.run(svc._import_run(job("server_import", KEY_REF), cast(Any, Context())))
    assert seen == []


def test_a_session_s_import_runs_as_before_without_asking_the_keys() -> None:
    keys = Keys(None)
    svc, seen = pterodactyl(keys)
    asyncio.run(svc._import_run(job("server_import", OPERATOR.ref()), cast(Any, Context())))
    assert keys.asked == [] and seen[0].is_operator and seen[0].key is None


def test_a_key_follows_the_job_it_queued_whatever_its_scope() -> None:
    """M1's review: a marked key limited to pack A updates a server of pack B (an operator's action asks no area);
    it then follows that job with `job_get`, as the route says. Another key's job stays out of its scope."""
    from tests.test_api_key_scopes import LINKED_B, jobs, key

    limited = key(modpacks="read", all_packs=False, packs=frozenset({"a" * 24}))
    assert limited.key is not None
    mine = Job.model_construct(id="j" * 24, kind="server_update", payload={"server_id": str(LINKED_B.id)},
                               status="done", created_at=datetime.now(timezone.utc),
                               requested_by=ActorRef(iss=limited.iss, sub=limited.sub, name=limited.name,
                                                     key_id=limited.key.id, key_name=limited.key.name))
    assert asyncio.run(jobs(mine).get(str(mine.id), actor=limited)) is mine
    other = mine.model_copy(update={"requested_by": KEY_REF})
    with pytest.raises(Exception) as hidden:
        asyncio.run(jobs(other).get(str(other.id), actor=limited))
    assert getattr(hidden.value, "status_code", None) == 404


@pytest.mark.parametrize("kind", ["server_update", "server_rollback"])
@pytest.mark.parametrize("answer", [None, key_actor(operator=False)], ids=["key-gone", "owner-not-operator"])
def test_an_update_or_rollback_whose_key_no_longer_holds_fails_before_any_step(kind: str,
                                                                               answer: Optional[Actor]) -> None:
    svc = update(Keys(answer))
    context = Context()
    with pytest.raises(JobFailed):
        asyncio.run(cast(Any, svc.handlers()[kind](job(kind, KEY_REF), cast(Any, context))))
    assert context.steps == []


@pytest.mark.parametrize("kind", ["server_update", "server_rollback"])
def test_a_session_s_update_or_rollback_goes_past_the_check_without_asking_the_keys(kind: str) -> None:
    """Second review of M1: the check stops only a key's job; a session's reaches its first read (here the server)."""
    keys = Keys(None)
    svc = update(keys)
    with pytest.raises(AssertionError, match="read the server"):
        asyncio.run(cast(Any, svc.handlers()[kind](job(kind, OPERATOR.ref()), cast(Any, Context()))))
    assert keys.asked == []


@pytest.mark.parametrize("answer", [None, key_actor(operator=False)], ids=["key-gone", "owner-not-operator"])
def test_a_scan_whose_key_no_longer_holds_fails_before_reading_the_server(answer: Optional[Actor]) -> None:
    from src.services.jobs import JobService

    class NoScan:
        async def scan(self, *args: Any, **kwargs: Any) -> Any:
            raise AssertionError("the scan ran")

    svc = JobService(cast(Any, None), cast(Any, NoScan()), cast(Any, None), cast(Any, None), keys=cast(Any, Keys(answer)))
    context = Context()
    with pytest.raises(JobFailed):
        asyncio.run(cast(Any, svc.handlers()["server_scan"](job("server_scan", KEY_REF), cast(Any, context))))
    assert context.steps == []
