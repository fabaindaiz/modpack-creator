"""`modpack call` (task 5 of `docs/superpowers/plans/2026-12-07-cli.md`): any operation of the schema, by its
operationId.

- `name=value` goes to the path or the query as the operation declares; a name it lacks, a path parameter missing or
  a required query missing is a usage error (2) before anything is sent.
- `--body` takes JSON, `@file` or `-` (stdin); `--file field=@path` uploads multipart; `-o path` writes a binary
  answer, which never goes to a terminal.
- What the schema marks `operator` is sent and refused by the server (4) to a key not marked as operator;
  `destructive` without `--yes` is refused with 2, unsent.
- `--dry-run` prints the request without the key and sends nothing.
- A read answered 429 waits `Retry-After` and tries again, three times at most; a write never tries again."""
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from modpack_cli import output
from modpack_cli.app import app
from modpack_cli.config import Config
from modpack_cli.errors import Exit
from modpack_cli.transport import Connection
from tests.cli_harness import MRPACK, PACK_A, UNKNOWN_PACK, URL, AppTransport, Harness, build_harness

DOCS = ("/openapi.json", "/llms.txt")


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    yield from build_harness(monkeypatch)


class Calls:
    """The connection a test runs with: what it slept, and the requests that were not the schema's."""

    def __init__(self, harness: Harness, transport: httpx.BaseTransport | None = None) -> None:
        self.harness = harness
        self.slept: list[float] = []
        self.connection = Connection(Config(url=URL, api_key=harness.key), transport=transport or harness.transport,
                                     sleep=self.slept.append)

    def run(self, *args: str, input: str | None = None) -> Any:
        result = CliRunner().invoke(app, ["call", *args], obj=self.connection, input=input)
        # Typer's own usage errors also end with 2; a test of `call`'s must see `call`'s message, not "Usage:".
        if "--help" not in args:
            assert "Usage:" not in result.stderr, result.stderr
        return result

    @property
    def sent(self) -> list[httpx.Request]:
        return [r for r in self.harness.transport.requests if r.url.path not in DOCS]


@pytest.fixture
def calls(harness: Harness) -> Calls:
    return Calls(harness)


def operations(harness: Harness) -> list[tuple[str, str, dict[str, Any]]]:
    schema = harness.client.request("GET", "/openapi.json").json()
    return [(path, method, op) for path, item in schema["paths"].items() for method, op in item.items()]


def filled(op: dict[str, Any]) -> list[str]:
    """Every path parameter and required query of `op`, with a value."""
    return [f"{p['name']}={PACK_A}" for p in op.get("parameters", [])
            if p["in"] == "path" or (p["in"] == "query" and p.get("required"))]


# Parameters

def test_a_path_parameter_goes_into_the_path(calls: Calls) -> None:
    result = calls.run("bundle_get", f"id={PACK_A}")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["name"] == "Survival"
    [sent] = calls.sent
    assert (sent.method, sent.url.path) == ("GET", f"/v1/modpack/{PACK_A}")


def test_query_parameters_go_into_the_query_and_a_repeated_one_is_a_list(calls: Calls) -> None:
    result = calls.run("project_add", f"id={PACK_A}", "origin=pack", "--body", '["sodium"]')
    assert result.exit_code == 0, result.output
    [sent] = calls.sent
    assert sent.url.params.get_list("origin") == ["pack"]
    assert calls.harness.modpacks.calls[-1][1][2] == "pack"
    result = calls.run("modpack_import_modrinth", "ref=a", "ref=b", "--dry-run")
    assert result.exit_code == 0, result.output
    assert httpx.URL(json.loads(result.stdout)["url"]).params.get_list("ref") == ["a", "b"]


@pytest.mark.parametrize("args", [
    ("bundle_get", f"id={PACK_A}", "nope=1"),
    ("bundle_get",),
    ("bundle_get", "id"),
    ("modpack_import_modrinth", "into=x"),
], ids=["unknown-name", "missing-path", "no-equals", "missing-required-query"])
def test_a_parameter_the_operation_does_not_take_or_needs_is_a_usage_error(calls: Calls,
                                                                           args: tuple[str, ...]) -> None:
    result = calls.run(*args)
    assert result.exit_code == Exit.USAGE, result.output
    assert result.stdout == "" and result.stderr
    assert calls.sent == []


def test_a_path_value_is_quoted(calls: Calls) -> None:
    result = calls.run("bundle_get", "id=a/../b c", "--dry-run")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["url"] == f"{URL}/v1/modpack/a%2F..%2Fb%20c"


# The body

def test_a_json_body_is_sent(calls: Calls) -> None:
    result = calls.run("project_add", f"id={PACK_A}", "--body", '["sodium", "lithium"]')
    assert result.exit_code == 0, result.output
    assert json.loads(calls.sent[0].content) == ["sodium", "lithium"]
    assert {p["project_id"] for p in json.loads(result.stdout)} >= {"sodium", "lithium"}


def test_a_body_from_a_file_and_from_stdin(calls: Calls, tmp_path: Path) -> None:
    body = tmp_path / "body.json"
    body.write_text('["iris"]')
    assert calls.run("project_add", f"id={PACK_A}", "--body", f"@{body}").exit_code == 0
    assert calls.run("project_add", f"id={PACK_A}", "--body", "-", input='["indium"]').exit_code == 0
    assert [json.loads(r.content) for r in calls.sent] == [["iris"], ["indium"]]


@pytest.mark.parametrize("args", [
    ("project_add", f"id={PACK_A}", "--body", "[not json"),
    ("project_add", f"id={PACK_A}", "--body", "@/no/such/file.json"),
    ("project_add", f"id={PACK_A}"),
    ("bundle_get", f"id={PACK_A}", "--body", "{}"),
], ids=["not-json", "no-file", "body-missing", "body-not-taken"])
def test_a_body_that_cannot_go_is_a_usage_error(calls: Calls, args: tuple[str, ...]) -> None:
    result = calls.run(*args)
    assert result.exit_code == Exit.USAGE, result.output
    assert calls.sent == []


def test_a_relative_body_file_that_is_missing_names_where_it_was_looked_for(calls: Calls, tmp_path: Path,
                                                                           monkeypatch: pytest.MonkeyPatch) -> None:
    # The owner ran a command with `@.scratch/body.json` from another directory: the error named the path as given,
    # and not the directory it was read against.
    monkeypatch.chdir(tmp_path)
    result = calls.run("project_add", f"id={PACK_A}", "--body", "@missing/body.json")
    assert result.exit_code == Exit.USAGE
    assert str(tmp_path.resolve() / "missing" / "body.json") in result.stderr


# Files: an upload and a binary answer

def test_a_file_is_uploaded_multipart(calls: Calls, tmp_path: Path) -> None:
    pack = tmp_path / "pack.mrpack"
    pack.write_bytes(MRPACK)
    result = calls.run("modpack_import_mrpack", "--file", f"archivo=@{pack}")
    assert result.exit_code == 0, result.output
    assert calls.harness.imports.uploads == [(MRPACK, "pack.mrpack", None)]
    assert json.loads(result.stdout)["kind"] == "modpack_import"


@pytest.mark.parametrize("args", [
    ("modpack_import_mrpack", "--file", "other=@{pack}"),
    ("modpack_import_mrpack", "--file", "archivo=@/no/such/pack.mrpack"),
    ("modpack_import_mrpack", "--file", "archivo={pack}"),
    ("modpack_import_mrpack",),
    ("project_add", f"id={PACK_A}", "--body", "[]", "--file", "archivo=@{pack}"),
], ids=["unknown-field", "no-file", "no-at", "field-missing", "not-multipart"])
def test_a_file_that_cannot_go_is_a_usage_error(calls: Calls, tmp_path: Path, args: tuple[str, ...]) -> None:
    pack = tmp_path / "pack.mrpack"
    pack.write_bytes(MRPACK)
    result = calls.run(*(a.replace("{pack}", str(pack)) for a in args))
    assert result.exit_code == Exit.USAGE, result.output
    assert calls.sent == []


def test_a_binary_answer_goes_to_the_file_o_names(calls: Calls, tmp_path: Path) -> None:
    target = tmp_path / "out.mrpack"
    result = calls.run("build_mrpack", f"id={PACK_A}", "number=1", "-o", str(target))
    assert result.exit_code == 0, result.output
    assert target.read_bytes() == MRPACK
    assert json.loads(result.stdout) == {"file": str(target), "bytes": len(MRPACK)}


def test_a_binary_answer_goes_to_a_pipe(calls: Calls) -> None:
    result = calls.run("build_mrpack", f"id={PACK_A}", "number=1")
    assert result.exit_code == 0, result.output
    assert result.stdout_bytes == MRPACK


def test_a_binary_answer_never_goes_to_a_terminal(calls: Calls, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(output, "is_terminal", lambda: True)
    result = calls.run("build_mrpack", f"id={PACK_A}", "number=1")
    assert result.exit_code == Exit.USAGE
    assert "-o" in result.stderr and calls.sent == []


# What the schema guards

def test_an_operator_s_operation_is_sent_and_refused_by_the_server_to_another_key(calls: Calls) -> None:
    """d-7985ee-734fba: only a key marked as operator reaches it, so the CLI sends it and the server answers 403."""
    operator = [(op, filled(op)) for _, _, op in operations(calls.harness) if op["x-access"] == "operator"]
    assert operator
    refused = 0
    for op, args in operator:
        result = calls.run(op["operationId"], *args, "--yes")
        # The server answers: 403 for the role, or 422 first when the placeholder arguments do not validate.
        assert result.exit_code in (Exit.FORBIDDEN, Exit.INVALID), (op["operationId"], result.output)
        refused += result.exit_code == Exit.FORBIDDEN
    assert len(calls.sent) == len(operator) and refused >= len(operator) // 2


def test_every_destructive_operation_needs_yes_and_is_unsent_without_it(calls: Calls) -> None:
    destructive = [op for _, _, op in operations(calls.harness)
                   if "destructive" in op["x-safety"] and op["x-access"] != "operator"]
    assert any(op["operationId"] == "pack_replace" for op in destructive)
    for op in destructive:
        body = ["--body", "[]"] if "application/json" in op.get("requestBody", {}).get("content", {}) else []
        result = calls.run(op["operationId"], *filled(op), *body)
        assert result.exit_code == Exit.USAGE, (op["operationId"], result.output)
        assert "--yes" in result.stderr
    assert calls.sent == []


def test_a_destructive_operation_with_yes_is_sent(calls: Calls) -> None:
    result = calls.run("pack_replace", f"id={PACK_A}", "--body", '["sodium"]', "--yes")
    assert result.exit_code == 0, result.output
    assert calls.harness.modpacks.calls[-1] == ("pack_replace", (PACK_A, ["sodium"]))


# --dry-run

def test_dry_run_prints_the_request_and_sends_nothing(calls: Calls) -> None:
    result = calls.run("pack_replace", f"id={PACK_A}", "--body", '["sodium"]', "--dry-run")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == {"method": "PUT", "url": f"{URL}/v1/modpack/{PACK_A}/project",
                                         "body": ["sodium"]}
    assert calls.sent == []


def test_dry_run_of_an_upload_names_the_file_not_its_content(calls: Calls, tmp_path: Path) -> None:
    pack = tmp_path / "pack.mrpack"
    pack.write_bytes(MRPACK)
    result = calls.run("modpack_import_mrpack", "--file", f"archivo=@{pack}", "--dry-run")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["files"] == {"archivo": {"name": "pack.mrpack", "bytes": len(MRPACK)}}
    assert calls.sent == [] and calls.harness.imports.uploads == []


@pytest.mark.parametrize("args", [
    ("pack_replace", f"id={PACK_A}", "--body", '["x"]', "--dry-run"),
    ("bundle_get", f"id={UNKNOWN_PACK}"),
    ("bundle_get", "nope=1"),
    ("--help",),
], ids=["dry-run", "api-error", "usage-error", "help"])
def test_the_key_is_never_in_the_output(calls: Calls, args: tuple[str, ...]) -> None:
    result = calls.run(*args)
    assert calls.harness.key not in result.stdout and calls.harness.key not in result.stderr


# Answers and retries

def test_an_api_error_keeps_its_code(calls: Calls) -> None:
    result = calls.run("bundle_get", f"id={UNKNOWN_PACK}")
    assert result.exit_code == Exit.NOT_FOUND and result.stdout == ""
    assert json.loads(result.stderr)["code"] == "not_found"


class Busy(httpx.BaseTransport):
    """Answers 429 to the first `times` requests that are not the schema's, then hands them to the app."""

    def __init__(self, inner: AppTransport, times: int, retry_after: str | None = "2") -> None:
        self.inner = inner
        self.times = times
        self.retry_after = retry_after
        self.refused = 0

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if request.url.path in DOCS or self.refused >= self.times:
            return self.inner.handle_request(request)
        self.refused += 1
        headers = {"Retry-After": self.retry_after} if self.retry_after is not None else {}
        return httpx.Response(429, headers=headers, json={"detail": "Slow down", "code": "rate_limited"},
                              request=request)


def test_a_read_answered_429_waits_and_tries_again(harness: Harness) -> None:
    busy = Busy(harness.transport, times=2)
    calls = Calls(harness, busy)
    result = calls.run("bundle_get", f"id={PACK_A}")
    assert result.exit_code == 0, result.output
    assert busy.refused == 2 and calls.slept == [2.0, 2.0]


def test_a_read_tries_three_times_more_at_most(harness: Harness) -> None:
    busy = Busy(harness.transport, times=10, retry_after=None)
    calls = Calls(harness, busy)
    result = calls.run("bundle_get", f"id={PACK_A}")
    assert result.exit_code == Exit.RATE_LIMITED
    assert busy.refused == 4 and calls.slept == [1.0, 1.0, 1.0]


@pytest.mark.parametrize("args", [
    ("project_add", f"id={PACK_A}", "--body", '["sodium"]'),
    ("modpack_import_mrpack", "--file", "archivo=@{pack}"),
], ids=["write", "upload"])
def test_a_write_answered_429_is_never_tried_again(harness: Harness, tmp_path: Path, args: tuple[str, ...]) -> None:
    pack = tmp_path / "pack.mrpack"
    pack.write_bytes(MRPACK)
    busy = Busy(harness.transport, times=10)
    calls = Calls(harness, busy)
    result = calls.run(*(a.replace("{pack}", str(pack)) for a in args))
    assert result.exit_code == Exit.RATE_LIMITED
    assert busy.refused == 1 and calls.slept == []
    assert harness.modpacks.calls == [] and harness.imports.uploads == []


def test_an_answer_without_content_prints_nothing(harness: Harness) -> None:
    class NoContent(httpx.BaseTransport):
        def handle_request(self, request: httpx.Request) -> httpx.Response:
            if request.url.path in DOCS:
                return harness.transport.handle_request(request)
            return httpx.Response(204, request=request)

    result = Calls(harness, NoContent()).run("bundle_get", f"id={PACK_A}")
    assert result.exit_code == 0 and result.stdout == ""
