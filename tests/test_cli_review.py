"""The fixes of the CLI's fresh-context review (task 11 of `docs/superpowers/plans/2026-12-07-cli.md`, 2026-12-08),
one test or more per finding, numbered as the review numbered them:

1. `resolve --wait` answered 202 again and again stops at its timeout, sleeping between rounds.
2. The key goes only to the configured server: a request to another host is refused before it is sent, and a cache
   file others may write is not read.
3. `.` and `..` are no path value: they would reach another route than the one named.
4. `modpack <id>` with a key that does not read Servers shows the modpack, its servers left out with a warning.
5. `Retry-After` is capped, and a wait never sleeps past its deadline for one.
6. A body that breaks while it is read, or a schema that is not JSON, ends with 9 and no traceback; a broken `-o`
   download leaves no partial file.
7. In a terminal, control characters from the data are never written.
9. Each shortcut calls only the operations `SHORTCUTS` names, checked on the requests it sends.
10. `call --wait` with a 202 whose `Location` names another host reads the job from this server.
11. `--body -` with a terminal on stdin is a usage error, not a wait.

The second round (2026-12-08), on the fixes:
R1. `-o` deletes only a file it started writing: never one it could not open, a directory, or a device.
R2. Where there is no user id (Windows), the cache is used without the owner check.
R3. Control characters are dropped from errors, keys and column names in a terminal too, and bidi overrides with them.
R4. In JSON mode the warning of `modpack <id>` is a JSON line on stderr.
R5. A wait whose deadline a 429 would pass ends with 11, not 8.
R6. `modpack job ..` is refused like any dot segment.
R8. The resolve test fails, not hangs, when the loop never ends."""
import json
import os
import re
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from modpack_cli import output, sending
from modpack_cli.app import app
from modpack_cli.config import Config
from modpack_cli.errors import CliError, Exit
from modpack_cli.output import Printer
from modpack_cli.shortcuts import SHORTCUTS
from modpack_cli.transport import Client, Connection
from tests.cli_harness import (
    BUILD_JOB_A, CATALOG_JOB_B, MRPACK, PACK_A, PACK_B, SERVERS_OF_A, URL, AppTransport, Harness, build_harness,
)

DOCS = ("/openapi.json", "/llms.txt")


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    yield from build_harness(monkeypatch)


class Clocked:
    """A connection whose clock moves by what it sleeps."""

    def __init__(self, harness: Harness, transport: httpx.BaseTransport | None = None, key: str | None = None,
                 cache: Path | None = None) -> None:
        self.now = 0.0
        self.slept: list[float] = []
        self.connection = Connection(Config(url=URL, api_key=key or harness.key, cache_dir=cache),
                                     transport=transport or harness.transport, clock=lambda: self.now,
                                     sleep=self._sleep)

    def _sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds

    def run(self, *args: str) -> Any:
        return CliRunner().invoke(app, list(args), obj=self.connection)


class Rewrite(httpx.BaseTransport):
    """Hands every request to the app, and lets a test change an answer."""

    def __init__(self, inner: AppTransport, change: Any) -> None:
        self.inner = inner
        self.change = change
        self.requests: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        answer: httpx.Response = self.change(request, self.inner.handle_request(request))
        return answer


# 1

def test_resolve_wait_answered_202_forever_stops_at_its_timeout(harness: Harness) -> None:
    resolves = [0]

    def always_pending(request: httpx.Request, answer: httpx.Response) -> httpx.Response:
        if request.url.path.endswith("/resolve"):
            resolves[0] += 1
            # Without the fix the loop never ends: fail it here instead of hanging the run.
            assert resolves[0] < 50, "resolve --wait never stopped"
            return httpx.Response(202, headers={"Location": f"/v1/job/{CATALOG_JOB_B}"},
                                  json={"_id": CATALOG_JOB_B, "status": "queued"}, request=request)
        return answer

    harness.jobs.add(harness.jobs.jobs.get(CATALOG_JOB_B) or _done_job(harness), "done")
    rewrite = Rewrite(harness.transport, always_pending)
    clocked = Clocked(harness, rewrite)
    result = clocked.run("resolve", PACK_A, "--wait", "--timeout", "5")
    assert result.exit_code == Exit.TIMEOUT, result.output
    assert 1 <= resolves[0] <= 4 and clocked.now <= 5.0


def _done_job(harness: Harness) -> Any:
    from beanie import PydanticObjectId

    from src.model.jobs import Job
    from tests.test_api_keys_service import NOW
    return Job(id=PydanticObjectId(CATALOG_JOB_B), kind="catalog_refresh", key=f"catalog:{PACK_B}", created_at=NOW)


# 2

def test_the_key_is_never_sent_to_another_host() -> None:
    sent: list[httpx.Request] = []

    def answer(request: httpx.Request) -> httpx.Response:
        sent.append(request)
        return httpx.Response(200)

    client = Client(Config(url=URL, api_key="mpc_secret"), transport=httpx.MockTransport(answer))
    for url in ("https://evil.example/v1/x", "http://testserver/v1/x", "https://testserver:8443/v1/x"):
        with pytest.raises(CliError) as caught:
            client.send(client.build("GET", url))
        assert caught.value.exit == Exit.USAGE and "mpc_secret" not in caught.value.message
    assert sent == []
    client.send(client.build("GET", "/v1/x"))
    assert [r.headers["Authorization"] for r in sent] == ["Bearer mpc_secret"]


def test_a_cache_file_others_may_write_is_not_read(harness: Harness, tmp_path: Path) -> None:
    assert Clocked(harness, cache=tmp_path).run("ops").exit_code == 0
    [file] = tmp_path.iterdir()
    os.chmod(file, 0o666)
    before = sum(1 for r in harness.transport.requests if r.url.path == "/openapi.json")
    assert Clocked(harness, cache=tmp_path).run("ops").exit_code == 0
    assert sum(1 for r in harness.transport.requests if r.url.path == "/openapi.json") == before + 1


# 3

@pytest.mark.parametrize("value", [".", ".."])
def test_a_dot_segment_is_no_path_value(harness: Harness, value: str) -> None:
    result = Clocked(harness).run("call", "build_create", f"id={value}", "--dry-run")
    assert result.exit_code == Exit.USAGE and "id" in result.stderr


# 4

def test_modpack_with_a_key_that_does_not_read_servers_leaves_them_out(harness: Harness) -> None:
    result = Clocked(harness, key=harness.modpacks_key).run("modpack", PACK_A)
    assert result.exit_code == 0, result.output
    shown = json.loads(result.stdout)
    assert shown["name"] == "Survival" and shown["servers"] is None
    warning = json.loads(result.stderr)
    assert warning["code"] == "forbidden" and "Servers" in warning["warning"]


def test_modpack_with_a_key_that_reads_servers_lists_them(harness: Harness) -> None:
    shown = json.loads(Clocked(harness).run("modpack", PACK_A).stdout)
    assert sorted(s["_id"] for s in shown["servers"]) == sorted(SERVERS_OF_A)


# 5

def _busy(retry_after: str, times: int = 1) -> Any:
    refused = [0]

    def change(request: httpx.Request, answer: httpx.Response) -> httpx.Response:
        if request.url.path not in DOCS and refused[0] < times:
            refused[0] += 1
            return httpx.Response(429, headers={"Retry-After": retry_after},
                                  json={"detail": "Slow down", "code": "rate_limited"}, request=request)
        return answer
    return change


def test_retry_after_is_capped(harness: Harness) -> None:
    clocked = Clocked(harness, Rewrite(harness.transport, _busy("3600")))
    assert clocked.run("call", "bundle_get", f"id={PACK_A}").exit_code == 0
    assert clocked.slept == [sending.RETRY_AFTER_CAP]


def test_a_wait_never_sleeps_past_its_deadline_for_a_429(harness: Harness) -> None:
    clocked = Clocked(harness, Rewrite(harness.transport, _busy("10", times=10)))
    harness.jobs.add(_done_job(harness), "running")
    result = clocked.run("job", CATALOG_JOB_B, "--wait", "--timeout", "5")
    assert result.exit_code == Exit.TIMEOUT, result.output
    assert clocked.now <= 5.0


# 6

class Broken(httpx.SyncByteStream):
    def __iter__(self) -> Iterator[bytes]:
        yield b"PK"
        raise httpx.ReadError("connection reset")


def _broken_body(request: httpx.Request, answer: httpx.Response) -> httpx.Response:
    if request.url.path in DOCS:
        return answer
    return httpx.Response(200, headers={"Content-Type": answer.headers.get("Content-Type", "")}, stream=Broken(),
                          request=request)


@pytest.mark.parametrize("args", [("call", "bundle_get", f"id={PACK_A}"),
                                  ("call", "build_mrpack", f"id={PACK_A}", "number=1")], ids=["json", "binary"])
def test_a_body_that_breaks_while_read_ends_with_9(harness: Harness, args: tuple[str, ...]) -> None:
    result = Clocked(harness, Rewrite(harness.transport, _broken_body)).run(*args)
    assert result.exit_code == Exit.SERVER, result.output
    assert not isinstance(result.exception, httpx.HTTPError)
    assert json.loads(result.stderr)["code"] == "server"


def test_a_broken_download_leaves_no_partial_file(harness: Harness, tmp_path: Path) -> None:
    target = tmp_path / "out.mrpack"
    result = Clocked(harness, Rewrite(harness.transport, _broken_body)).run(
        "call", "build_mrpack", f"id={PACK_A}", "number=1", "-o", str(target))
    assert result.exit_code == Exit.SERVER
    assert not target.exists()


def test_a_schema_that_is_not_json_ends_with_9(harness: Harness) -> None:
    def html(request: httpx.Request, answer: httpx.Response) -> httpx.Response:
        if request.url.path == "/openapi.json":
            return httpx.Response(200, headers={"Content-Type": "text/html"}, text="<html>proxy</html>",
                                  request=request)
        return answer

    result = Clocked(harness, Rewrite(harness.transport, html)).run("ops")
    assert result.exit_code == Exit.SERVER, result.output
    assert "not JSON" in json.loads(result.stderr)["detail"]


# 7

def test_control_characters_never_reach_a_terminal(capsys: pytest.CaptureFixture[str]) -> None:
    hostile = "Sodium\x1b]0;owned\x07 \x9b31m fast"
    terminal = Printer(terminal=True, color=False)
    terminal.emit([{"name": hostile}])
    terminal.emit({"name": hostile})
    terminal.text(f"# Page\n{hostile}\n\tindented\n")
    out = capsys.readouterr().out
    assert not re.search(r"[\x00-\x08\x0b-\x1f\x7f-\x9f]", out), repr(out)
    assert "Sodium" in out and "\tindented\n" in out
    Printer(terminal=False).emit({"name": hostile})
    assert json.loads(capsys.readouterr().out) == {"name": hostile}


# 9

def _operation_of(schema: dict[str, Any], request: httpx.Request) -> str:
    for path, item in schema["paths"].items():
        pattern = "^" + re.sub(r"\{[^}]+\}", "[^/]+", path) + "$"
        if re.match(pattern, request.url.path) and request.method.lower() in item:
            return str(item[request.method.lower()]["operationId"])
    raise AssertionError(request.url.path)


@pytest.mark.parametrize(("command", "args"), [
    ("modpacks", ()), ("modpack", (PACK_A,)), ("mods", (PACK_A,)), ("resolve", (PACK_B, "--wait")),
    ("add", (PACK_A, "sodium")), ("build", (PACK_A, "--wait")), ("job", (BUILD_JOB_A,)), ("servers", ()),
])
def test_each_shortcut_calls_only_the_operations_it_names(harness: Harness, command: str,
                                                          args: tuple[str, ...]) -> None:
    schema = harness.client.request("GET", "/openapi.json").json()
    if command == "job":
        Clocked(harness).run("build", PACK_A)
    start = len(harness.transport.requests)
    result = Clocked(harness).run(command, *args)
    assert result.exit_code == 0, result.output
    called = [_operation_of(schema, r) for r in harness.transport.requests[start:] if r.url.path not in DOCS]
    assert called and called[0] == SHORTCUTS[command][0]
    assert set(called) <= set(SHORTCUTS[command]), (command, called)


# 10

def test_call_wait_with_a_foreign_location_reads_the_job_here(harness: Harness) -> None:
    def foreign(request: httpx.Request, answer: httpx.Response) -> httpx.Response:
        if answer.status_code == 202:
            headers = {**answer.headers, "Location": f"https://elsewhere.example/v1/job/{BUILD_JOB_A}"}
            return httpx.Response(202, headers=headers, content=answer.content, request=request)
        return answer

    rewrite = Rewrite(harness.transport, foreign)
    result = Clocked(harness, rewrite).run("call", "build_create", f"id={PACK_A}", "--wait")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["status"] == "done"
    assert {r.url.host for r in rewrite.requests} == {httpx.URL(URL).host}


# 11

def test_body_from_a_terminal_stdin_is_a_usage_error(harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sending, "stdin_is_terminal", lambda: True)
    result = Clocked(harness).run("call", "project_add", f"id={PACK_A}", "--body", "-")
    assert result.exit_code == Exit.USAGE and "stdin" in result.stderr


def test_the_mrpack_bytes_still_go_to_a_pipe(harness: Harness) -> None:
    result = Clocked(harness).run("call", "build_mrpack", f"id={PACK_A}", "number=1")
    assert result.exit_code == 0 and result.stdout_bytes == MRPACK
    assert output.is_terminal() is False


# R1

def test_o_never_deletes_a_file_it_could_not_open(harness: Harness, tmp_path: Path) -> None:
    kept = tmp_path / "kept.bin"
    kept.write_bytes(b"mine")
    kept.chmod(0o444)
    result = Clocked(harness).run("call", "build_mrpack", f"id={PACK_A}", "number=1", "-o", str(kept))
    assert result.exit_code == Exit.ERROR, result.output
    assert kept.read_bytes() == b"mine"


def test_o_a_directory_is_an_error_not_a_traceback(harness: Harness, tmp_path: Path) -> None:
    result = Clocked(harness).run("call", "build_mrpack", f"id={PACK_A}", "number=1", "-o", str(tmp_path))
    assert result.exit_code == Exit.ERROR and tmp_path.is_dir()
    assert json.loads(result.stderr)["code"] == "error"


def test_o_a_device_with_a_broken_stream_ends_with_9(harness: Harness) -> None:
    result = Clocked(harness, Rewrite(harness.transport, _broken_body)).run(
        "call", "build_mrpack", f"id={PACK_A}", "number=1", "-o", os.devnull)
    assert result.exit_code == Exit.SERVER, result.output
    assert Path(os.devnull).exists()


# R2

def test_without_user_ids_the_cache_is_still_used(harness: Harness, tmp_path: Path,
                                                  monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delattr(os, "getuid")
    assert Clocked(harness, cache=tmp_path).run("ops").exit_code == 0
    assert Clocked(harness, cache=tmp_path).run("ops").exit_code == 0
    assert sum(1 for r in harness.transport.requests if r.url.path == "/openapi.json") == 1


# R3

def test_control_characters_never_reach_a_terminal_from_errors_keys_or_columns(
        capsys: pytest.CaptureFixture[str]) -> None:
    hostile = "x\x1b[2J\u202eevil"
    terminal = Printer(terminal=True, color=False)
    terminal.emit({hostile: 1})
    terminal.emit([{hostile: 1}])
    terminal.error(CliError(Exit.NOT_FOUND, f"not_found: {hostile}"))
    captured = capsys.readouterr()
    for text in (captured.out, captured.err):
        assert "\x1b" not in text and "\u202e" not in text, repr(text)
        assert "xevil" in text.replace("[2J", "")


# R6

@pytest.mark.parametrize("value", [".", ".."])
def test_job_refuses_a_dot_segment(harness: Harness, value: str) -> None:
    result = Clocked(harness).run("job", value)
    assert result.exit_code == Exit.USAGE
    assert not any(r.url.path.startswith("/v1/job") or r.url.path == "/v1/" for r in harness.transport.requests)
