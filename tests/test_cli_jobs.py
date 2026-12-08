"""Waiting for a job (task 7 of `docs/superpowers/plans/2026-12-07-cli.md`): `call --wait` on any 202 and
`modpack job <id> [--wait] [--timeout S]`.

The harness's jobs move one state per read (`queued`, `running`, then their final state), so a wait reads a job a
known number of times. The clock here moves only when the CLI sleeps."""
import json
from collections.abc import Iterator
from typing import Any

import httpx
import pytest
from beanie import PydanticObjectId
from typer.testing import CliRunner

from modpack_cli import jobs
from modpack_cli.app import app
from modpack_cli.config import Config
from modpack_cli.errors import CliError, Exit
from modpack_cli.transport import Connection
from src.model.jobs import Job
from tests.cli_harness import BUILD_JOB_A, BUILD_JOB_B, FAILED_ERROR, PACK_A, PACK_B, URL, Harness, build_harness
from tests.test_api_keys_service import NOW

STUCK_JOB = "0000000000000000000000ee"


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    yield from build_harness(monkeypatch)


class Waits:
    """A connection whose clock moves by what it sleeps."""

    def __init__(self, harness: Harness) -> None:
        self.harness = harness
        self.now = 0.0
        self.slept: list[float] = []
        self.connection = Connection(Config(url=URL, api_key=harness.key), transport=harness.transport,
                                     clock=lambda: self.now, sleep=self._sleep)

    def _sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

    def run(self, *args: str) -> Any:
        return CliRunner().invoke(app, list(args), obj=self.connection)

    def job_reads(self) -> int:
        return sum(1 for r in self.harness.transport.requests if r.url.path.startswith("/v1/job/"))


@pytest.fixture
def waits(harness: Harness) -> Waits:
    return Waits(harness)


def stuck(harness: Harness) -> None:
    harness.jobs.add(Job(id=PydanticObjectId(STUCK_JOB), kind="server_scan", key="scan:x", created_at=NOW), "running")


# call --wait

def test_call_wait_follows_a_202_to_done(waits: Waits) -> None:
    result = waits.run("call", "build_create", f"id={PACK_A}", "--wait")
    assert result.exit_code == 0, result.output
    job = json.loads(result.stdout)
    assert (job["_id"], job["status"]) == (BUILD_JOB_A, "done")
    assert waits.job_reads() == 2 and waits.slept == [jobs.POLL_EVERY]


def test_call_wait_on_a_failed_job_ends_with_10_and_says_why(waits: Waits) -> None:
    result = waits.run("call", "build_create", f"id={PACK_B}", "--wait")
    assert result.exit_code == Exit.JOB_FAILED, result.output
    error = json.loads(result.stderr)
    assert error["code"] == "job_failed" and FAILED_ERROR in error["detail"]
    assert error["job"]["_id"] == BUILD_JOB_B and error["job"]["status"] == "failed"
    assert result.stdout == ""


def test_call_without_wait_answers_the_queued_job(waits: Waits) -> None:
    result = waits.run("call", "build_create", f"id={PACK_A}")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["status"] == "queued"
    assert waits.job_reads() == 0


def test_wait_on_an_answer_that_is_not_a_202_changes_nothing(waits: Waits) -> None:
    result = waits.run("call", "bundle_get", f"id={PACK_A}", "--wait")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["name"] == "Survival" and waits.job_reads() == 0


# job

def test_job_shows_the_job_once(waits: Waits) -> None:
    waits.run("call", "build_create", f"id={PACK_A}")
    result = waits.run("job", BUILD_JOB_A)
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["status"] == "running" and waits.job_reads() == 1


def test_job_wait_follows_it_to_its_end(waits: Waits) -> None:
    waits.run("call", "build_create", f"id={PACK_A}")
    result = waits.run("job", BUILD_JOB_A, "--wait")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["status"] == "done"


def test_a_failed_job_is_an_error_only_when_waited_for(waits: Waits) -> None:
    waits.run("call", "build_create", f"id={PACK_B}", "--wait")
    assert waits.run("job", BUILD_JOB_B).exit_code == 0
    assert waits.run("job", BUILD_JOB_B, "--wait").exit_code == Exit.JOB_FAILED


def test_a_wait_gives_up_at_its_timeout_with_11(waits: Waits) -> None:
    stuck(waits.harness)
    result = waits.run("job", STUCK_JOB, "--wait", "--timeout", "5")
    assert result.exit_code == Exit.TIMEOUT, result.output
    assert waits.slept == [2.0, 2.0, 1.0] and waits.now == 5.0
    error = json.loads(result.stderr)
    assert error["code"] == "timeout" and error["job"]["status"] == "running"
    assert f"modpack job {STUCK_JOB} --wait" in error["detail"]


def test_a_timeout_of_zero_reads_once(waits: Waits) -> None:
    stuck(waits.harness)
    result = waits.run("job", STUCK_JOB, "--wait", "--timeout", "0")
    assert result.exit_code == Exit.TIMEOUT
    assert waits.job_reads() == 1 and waits.slept == []


def test_the_default_wait_is_ten_minutes_every_two_seconds() -> None:
    assert (jobs.DEFAULT_TIMEOUT, jobs.POLL_EVERY) == (600.0, 2.0)


def test_an_unknown_job_is_not_found(waits: Waits) -> None:
    assert waits.run("job", "f" * 24).exit_code == Exit.NOT_FOUND


# The job a 202 names

def test_the_job_is_the_one_location_names_else_the_bodys() -> None:
    assert jobs.job_id_of(httpx.Headers({"Location": "/v1/job/abc123"}), None) == "abc123"
    assert jobs.job_id_of(httpx.Headers({"Location": "/base/v1/job/abc123"}), {"_id": "zzz"}) == "abc123"
    assert jobs.job_id_of(httpx.Headers(), {"_id": "abc123"}) == "abc123"
    with pytest.raises(CliError) as caught:
        jobs.job_id_of(httpx.Headers({"Location": "/v1/modpack/x"}), {"name": "x"})
    assert caught.value.exit == Exit.ERROR


def test_a_location_on_another_host_is_read_from_this_server(harness: Harness, waits: Waits) -> None:
    """The key never follows a Location: only the job's id is taken from it."""
    job_id = jobs.job_id_of(httpx.Headers({"Location": f"https://elsewhere.example/v1/job/{BUILD_JOB_A}"}), None)
    waits.run("call", "build_create", f"id={PACK_A}")
    assert jobs.read_job(waits.connection, job_id)["_id"] == BUILD_JOB_A
    assert {r.url.host for r in harness.transport.requests} == {httpx.URL(URL).host}
