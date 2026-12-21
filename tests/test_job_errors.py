"""A job that fails keeps what a request that fails keeps (i-7985ee-5ccf45, E2 of the plan; d-7985ee-4a7337):

- its message redacted (a secret in an exception's text never reaches the base, nor `/v1`);
- the exception's type and its redacted traceback, for an unexpected error; a controlled failure (`JobFailed`,
  `RetryLater`) keeps its words only, as a controlled error of `/v1` keeps its code;
- the id of the request that queued it, also on its diagnostics event;
- the traceback only for an operator: `job_get` hides it from anyone else.
"""
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, Optional, cast

import pytest

from src.library.diagnostics import DiagnosticsRecorder
from src.library.logging import _request_id
from src.model.jobs import Job
from src.model.users import ApiKeyPermissions
from src.model.users.actor import Actor, ActorKey
from src.services.diagnostics import observed
from src.services.jobs import JobContext, JobFailed, JobWorker, RetryLater
from tests._actors import EDITOR, OPERATOR

T0 = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
SECRET = "hunter2-SECRET-xyz"


class Jobs:
    """The worker's part of JobDatabase: one job to claim, and what `finish` and `release` were told."""

    def __init__(self, job: Job) -> None:
        self.job: Optional[Job] = job
        self.finished: list[dict[str, Any]] = []
        self.released: list[dict[str, Any]] = []

    async def claim(self, owner: str, now: datetime, lease: timedelta) -> Optional[Job]:
        job, self.job = self.job, None
        return job

    async def finish(self, job_id: Any, owner: str, now: datetime, error: Optional[str], **details: Any) -> bool:
        self.finished.append({"error": error, **details})
        return True

    async def release(self, job_id: Any, owner: str, error: str, now: datetime, attempts: int,
                      wait: Optional[timedelta] = None, **details: Any) -> bool:
        self.released.append({"error": error, **details})
        return True

    async def heartbeat(self, *args: Any) -> bool:
        return True


def job(attempts: int = 3, request_id: Optional[str] = "rid-1") -> Job:
    return Job.model_construct(id="j1", kind="server_scan", attempts=attempts, max_attempts=3, payload={},
                               checkpoint={}, created_at=T0, request_id=request_id)


def failing() -> None:
    empty: dict[str, int] = {}
    try:
        empty["missing"]
    except KeyError as missing:
        raise RuntimeError(f"the scan failed with token={SECRET}") from missing


def run(raised: Any, attempts: int = 3) -> Jobs:
    jobs = Jobs(job(attempts))

    async def handler(job: Job, context: Any) -> None:
        if raised is None:
            failing()
        raise raised

    asyncio.run(JobWorker(cast(Any, jobs), {"server_scan": handler}, owner="w1").run_once())
    return jobs


def test_an_unexpected_failure_keeps_its_type_and_redacted_traceback_and_no_secret() -> None:
    jobs = run(None)
    [finished] = jobs.finished
    assert finished["error"].startswith("RuntimeError: the scan failed") and SECRET not in finished["error"]
    assert finished["error_type"] == "RuntimeError"
    assert "failing" in finished["traceback"] and "KeyError" in finished["traceback"]
    assert SECRET not in finished["traceback"]


def test_a_failure_with_attempts_left_keeps_the_same_on_its_release() -> None:
    jobs = run(None, attempts=1)
    [released] = jobs.released
    assert released["error_type"] == "RuntimeError" and SECRET not in released["error"] + released["traceback"]


@pytest.mark.parametrize("raised", [JobFailed("no bundle"), RetryLater(timedelta(seconds=5), "429")])
def test_a_controlled_failure_keeps_its_words_only(raised: Exception) -> None:
    [finished] = run(raised).finished
    assert finished["error"] == str(raised)
    assert finished.get("error_type") is None and finished.get("traceback") is None


def test_a_job_that_succeeds_clears_what_a_failed_attempt_left() -> None:
    jobs = Jobs(job())

    async def handler(job: Job, context: Any) -> None:
        return None

    asyncio.run(JobWorker(cast(Any, jobs), {"server_scan": handler}, owner="w1").run_once())
    assert jobs.finished == [{"error": None, "error_type": None, "traceback": None}]


def test_a_job_keeps_the_id_of_the_request_that_queued_it(monkeypatch: pytest.MonkeyPatch) -> None:
    from src.database.jobs import JobDatabase

    monkeypatch.setattr(Job, "get_pymongo_collection", classmethod(lambda cls: None))

    async def insert(self: Any) -> Any:
        return self

    monkeypatch.setattr(Job, "insert", insert)
    token = _request_id.set("rid-queued")
    try:
        queued = asyncio.run(JobDatabase().enqueue("server_scan", "server:s1", {"server_id": "s1"}))
    finally:
        _request_id.reset(token)
    assert queued.request_id == "rid-queued"


def test_the_diagnostics_event_of_a_failed_run_says_its_type_and_request() -> None:
    recorder = DiagnosticsRecorder(b"k" * 32)

    async def handler(job: Job, context: Any) -> None:
        failing()

    wrapped = observed({"server_scan": handler}, recorder)["server_scan"]
    with pytest.raises(RuntimeError):
        asyncio.run(cast(Any, wrapped(job(), cast(JobContext, None))))
    [event] = recorder.drain(10)
    assert (event["error_type"], event["request_id"]) == ("RuntimeError", "rid-1")
    assert SECRET not in event["message"]


def marked_key() -> Actor:
    return Actor(iss=OPERATOR.iss, sub=OPERATOR.sub, name=OPERATOR.name, groups=OPERATOR.groups, is_operator=True,
                 key=ActorKey(id="k9", name="op", permissions=ApiKeyPermissions(servers="read"), all_packs=True,
                              bundle_ids=frozenset(), operator=True))


def unmarked_key() -> Actor:
    return Actor(iss=EDITOR.iss, sub=EDITOR.sub, name=EDITOR.name, groups=EDITOR.groups, is_operator=False,
                 key=ActorKey(id="k1", name="ci", permissions=ApiKeyPermissions(servers="read"), all_packs=True,
                              bundle_ids=frozenset()))


@pytest.mark.parametrize("actor, sees", [(OPERATOR, True), (marked_key(), True), (EDITOR, False),
                                         (unmarked_key(), False)], ids=["operator", "operator-key", "editor", "key"])
def test_only_an_operator_reads_a_failed_job_s_traceback(actor: Actor, sees: bool) -> None:
    from tests.test_api_key_scopes import UNLINKED, jobs as job_service

    failed = Job.model_construct(id="j" * 24, kind="server_scan", payload={"server_id": str(UNLINKED.id)},
                                 status="failed", created_at=T0, error="RuntimeError: boom",
                                 error_type="RuntimeError", traceback="Traceback …", request_id="rid-1")
    seen = asyncio.run(job_service(failed).get(str(failed.id), actor=actor))
    assert (seen.error, seen.error_type, seen.request_id) == ("RuntimeError: boom", "RuntimeError", "rid-1")
    assert (seen.traceback is not None) is sees
