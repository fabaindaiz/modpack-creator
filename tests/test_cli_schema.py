"""The schema in cache and the CLI's introspection (task 4 of `docs/superpowers/plans/2026-12-07-cli.md`): `ops`,
`describe`, `guide`, `schema`, `refresh` and `help --json`.

The schema and `/llms.txt` are kept per server under the cache directory for an hour; `refresh` downloads them again,
and an operation the cache does not know downloads them once before it fails. Everything here answers from the real
app through `tests/cli_harness.py`, so the operations, their marks and their pages are the server's own."""
import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import httpx
import pytest
from typer.testing import CliRunner

from modpack_cli import schema as cli_schema
from modpack_cli.app import app
from modpack_cli.config import Config, load
from modpack_cli.errors import Exit
from modpack_cli.transport import Connection
from tests.cli_harness import URL, Harness, build_harness


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    yield from build_harness(monkeypatch)


class Clock:
    def __init__(self) -> None:
        self.now = 1_000_000.0

    def __call__(self) -> float:
        return self.now


def connect(harness: Harness, cache: Path | None, clock: Clock | None = None) -> Connection:
    return Connection(Config(url=URL, api_key=harness.key, cache_dir=cache), transport=harness.transport,
                      clock=clock or Clock())


def run(connection: Connection, *args: str) -> Any:
    return CliRunner().invoke(app, list(args), obj=connection)


def fetched(harness: Harness, path: str) -> int:
    return sum(1 for r in harness.transport.requests if r.url.path == path)


def server(harness: Harness, path: str, **params: str) -> Any:
    return harness.client.request("GET", path, params=params or None)


# ops

def test_ops_lists_every_operation_with_its_marks(harness: Harness, tmp_path: Path) -> None:
    result = run(connect(harness, tmp_path), "ops")
    assert result.exit_code == 0, result.output
    ops = {op["operationId"]: op for op in json.loads(result.stdout)}
    whole = server(harness, "/openapi.json").json()
    expected = {op["operationId"] for item in whole["paths"].values() for op in item.values()}
    assert set(ops) == expected
    find = ops["bundle_find"]
    assert (find["method"], find["path"]) == ("GET", "/v1/modpack")
    assert find["x-access"] == "read" and find["x-safety"] == ["read-only", "idempotent"]
    assert find["x-areas"] == {"Modpacks": "read"} and find["x-dangerous-for-key"] == []
    assert find["summary"] and find["tags"]
    assert all("destructive" in op["x-safety"] for op in ops.values() if op["method"] == "DELETE")


def test_ops_with_a_tag_lists_only_that_tags_operations(harness: Harness, tmp_path: Path) -> None:
    every = json.loads(run(connect(harness, tmp_path), "ops").stdout)
    tag = every[0]["tags"][0]
    result = run(connect(harness, tmp_path), "ops", "--tag", tag)
    assert result.exit_code == 0, result.output
    assert {op["operationId"] for op in json.loads(result.stdout)} == {
        op["operationId"] for op in every if tag in op["tags"]}


def test_ops_with_a_tag_no_operation_has_is_a_usage_error(harness: Harness, tmp_path: Path) -> None:
    result = run(connect(harness, tmp_path), "ops", "--tag", "nothing-has-this")
    assert result.exit_code == Exit.USAGE
    assert "nothing-has-this" in result.stderr and result.stdout == ""


# The cache

def test_the_schema_is_downloaded_once_and_kept_for_an_hour(harness: Harness, tmp_path: Path) -> None:
    clock = Clock()
    for _ in range(3):
        assert run(connect(harness, tmp_path, clock), "ops").exit_code == 0
    assert fetched(harness, "/openapi.json") == 1
    clock.now += 3599
    assert run(connect(harness, tmp_path, clock), "ops").exit_code == 0
    assert fetched(harness, "/openapi.json") == 1
    clock.now += 2
    assert run(connect(harness, tmp_path, clock), "ops").exit_code == 0
    assert fetched(harness, "/openapi.json") == 2


def test_refresh_downloads_again_however_fresh(harness: Harness, tmp_path: Path) -> None:
    clock = Clock()
    assert run(connect(harness, tmp_path, clock), "ops").exit_code == 0
    result = run(connect(harness, tmp_path, clock), "refresh")
    assert result.exit_code == 0, result.output
    assert fetched(harness, "/openapi.json") == 2 and fetched(harness, "/llms.txt") == 2
    answer = json.loads(result.stdout)
    assert answer["url"] == URL and answer["operations"] == len(json.loads(run(
        connect(harness, tmp_path, clock), "ops").stdout))


def test_each_server_has_its_own_cache_file_and_none_holds_the_key(harness: Harness, tmp_path: Path) -> None:
    assert run(connect(harness, tmp_path), "ops").exit_code == 0
    other = Connection(Config(url="https://other.example", api_key=harness.key, cache_dir=tmp_path),
                       transport=harness.transport, clock=Clock())
    assert run(other, "ops").exit_code == 0
    files = sorted(tmp_path.iterdir())
    assert len(files) == 2
    for file in files:
        assert harness.key not in file.read_text()
        assert (file.stat().st_mode & 0o077) == 0, oct(file.stat().st_mode)


def test_without_a_cache_directory_nothing_is_written(harness: Harness, tmp_path: Path) -> None:
    connection = connect(harness, None)
    assert run(connection, "ops").exit_code == 0
    assert run(connection, "ops").exit_code == 0
    assert fetched(harness, "/openapi.json") == 1
    assert list(tmp_path.iterdir()) == []


def test_a_damaged_cache_file_is_downloaded_again(harness: Harness, tmp_path: Path) -> None:
    assert run(connect(harness, tmp_path), "ops").exit_code == 0
    [file] = tmp_path.iterdir()
    file.write_text("{not json")
    result = run(connect(harness, tmp_path), "ops")
    assert result.exit_code == 0, result.output
    assert fetched(harness, "/openapi.json") == 2
    json.loads(file.read_text())


def test_an_operation_the_cache_lacks_downloads_the_schema_before_it_fails(harness: Harness, tmp_path: Path) -> None:
    assert run(connect(harness, tmp_path), "ops").exit_code == 0
    [file] = tmp_path.iterdir()
    cached = json.loads(file.read_text())
    del cached["schema"]["paths"]["/v1/modpack"]
    file.write_text(json.dumps(cached))
    result = run(connect(harness, tmp_path), "describe", "bundle_find")
    assert result.exit_code == 0, result.output
    assert fetched(harness, "/openapi.json") == 2


def test_an_operation_the_server_lacks_is_a_usage_error_after_one_download(harness: Harness, tmp_path: Path) -> None:
    assert run(connect(harness, tmp_path), "ops").exit_code == 0
    result = run(connect(harness, tmp_path), "describe", "no_such_operation")
    assert result.exit_code == Exit.USAGE
    assert "no_such_operation" in result.stderr and "modpack ops" in result.stderr
    assert fetched(harness, "/openapi.json") == 2
    assert fetched(harness, "/docs/op/no_such_operation.md") == 0


def test_the_cache_directory_follows_xdg(tmp_path: Path) -> None:
    assert load({"HOME": str(tmp_path)}).cache_dir == tmp_path / ".cache" / "modpack"
    assert load({"HOME": "/h", "XDG_CACHE_HOME": str(tmp_path)}).cache_dir == tmp_path / "modpack"
    # A relative XDG_CACHE_HOME is ignored, as the XDG Base Directory specification says.
    assert load({"HOME": str(tmp_path), "XDG_CACHE_HOME": "rel"}).cache_dir == tmp_path / ".cache" / "modpack"


# describe, guide, schema

def test_describe_prints_the_servers_page_as_it_is(harness: Harness, tmp_path: Path) -> None:
    result = run(connect(harness, tmp_path), "describe", "bundle_find")
    assert result.exit_code == 0, result.output
    assert result.stdout == server(harness, "/docs/op/bundle_find.md").text
    assert "x-dangerous-for-key" in result.stdout


def test_describe_finds_the_pages_where_llms_txt_links_them() -> None:
    assert cli_schema.docs_prefix("- [bundle_find](/api-docs/op/bundle_find.md): list") == "/api-docs"
    assert cli_schema.docs_prefix("- [bundle_find](/docs/op/bundle_find.md): list") == "/docs"
    assert cli_schema.docs_prefix("no links at all") == "/docs"


def test_guide_prints_llms_txt(harness: Harness, tmp_path: Path) -> None:
    result = run(connect(harness, tmp_path), "guide")
    assert result.exit_code == 0, result.output
    assert result.stdout == server(harness, "/llms.txt").text


def test_schema_prints_the_whole_schema(harness: Harness, tmp_path: Path) -> None:
    result = run(connect(harness, tmp_path), "schema")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == server(harness, "/openapi.json").json()


@pytest.mark.parametrize("cut", ["tag", "operation"])
def test_schema_cut_by_tag_or_operation_is_the_servers(harness: Harness, tmp_path: Path, cut: str) -> None:
    [find] = [op for item in server(harness, "/openapi.json").json()["paths"].values() for op in item.values()
              if op["operationId"] == "bundle_find"]
    value = find["tags"][0] if cut == "tag" else "bundle_find"
    result = run(connect(harness, tmp_path), "schema", f"--{cut}", value)
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == server(harness, "/openapi.json", **{cut: value}).json()


def test_schema_of_an_unknown_tag_is_not_found(harness: Harness, tmp_path: Path) -> None:
    result = run(connect(harness, tmp_path), "schema", "--tag", "nothing-has-this")
    assert result.exit_code == Exit.NOT_FOUND


def test_without_a_key_the_schema_is_an_auth_error(harness: Harness, tmp_path: Path) -> None:
    result = run(Connection(Config(url=URL, cache_dir=tmp_path), transport=harness.transport), "ops")
    assert result.exit_code == Exit.AUTH and result.stdout == ""


# help --json

def test_help_json_lists_every_command_with_its_arguments() -> None:
    result = CliRunner().invoke(app, ["help", "--json"])
    assert result.exit_code == 0, result.output
    answer = json.loads(result.stdout)
    commands = {c["name"]: c for c in answer["commands"]}
    assert {"ops", "describe", "guide", "schema", "refresh", "help"} <= set(commands)
    assert answer["name"] == "modpack" and answer["exit_codes"]["2"]
    describe = commands["describe"]
    assert describe["help"]
    [operation] = [p for p in describe["params"] if p["name"] == "operation_id"]
    assert operation["kind"] == "argument" and operation["required"] is True
    [tag] = [p for p in commands["ops"]["params"] if p["name"] == "tag"]
    assert tag["kind"] == "option" and "--tag" in tag["flags"] and tag["required"] is False
    assert not any(p["name"] == "help" for c in commands.values() for p in c["params"])


def test_help_without_json_is_the_help_text() -> None:
    result = CliRunner().invoke(app, ["help"])
    assert result.exit_code == 0
    assert "Usage" in result.stdout and "Exit codes" in result.stdout


def test_no_command_writes_outside_its_cache_directory(harness: Harness, tmp_path: Path,
                                                       monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.chdir(tmp_path)
    cache = tmp_path / "cache"
    for args in (("ops",), ("describe", "bundle_find"), ("guide",), ("schema",), ("refresh",)):
        assert run(connect(harness, cache), *args).exit_code == 0, args
    assert sorted(os.listdir(tmp_path)) == ["cache"]


# A server older than the CLI: no operation pages, and `/openapi.json` ignores `?tag=` and `?operation=`.

class OlderServer(httpx.BaseTransport):
    """The harness's app as an older server answered: `/docs/op/*` is a 404, and the schema comes whole whatever the
    query asks."""

    def __init__(self, inner: httpx.BaseTransport) -> None:
        self.inner = inner

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if "/op/" in request.url.path:
            return httpx.Response(404, json={"detail": "Not Found"}, request=request)
        if request.url.path == "/openapi.json":
            request = httpx.Request(request.method, request.url.copy_with(query=None), headers=request.headers)
        return self.inner.handle_request(request)


def older(harness: Harness, cache: Path) -> Connection:
    return Connection(Config(url=URL, api_key=harness.key, cache_dir=cache), transport=OlderServer(harness.transport),
                      clock=Clock())


@pytest.mark.parametrize("cut", ["tag", "operation"])
def test_schema_cut_on_a_server_that_does_not_cut_is_cut_as_the_server_would(harness: Harness, tmp_path: Path,
                                                                              cut: str) -> None:
    value = "modpack" if cut == "tag" else "bundle_find"
    result = run(older(harness, tmp_path), "schema", f"--{cut}", value)
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == server(harness, "/openapi.json", **{cut: value}).json()


def test_schema_of_an_unknown_tag_on_a_server_that_does_not_cut_is_not_found(harness: Harness,
                                                                              tmp_path: Path) -> None:
    result = run(older(harness, tmp_path), "schema", "--tag", "nothing-has-this")
    assert result.exit_code == Exit.NOT_FOUND


def test_describe_on_a_server_without_pages_prints_the_operations_schema_and_says_why(harness: Harness,
                                                                                      tmp_path: Path) -> None:
    result = run(older(harness, tmp_path), "describe", "bundle_find")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == server(harness, "/openapi.json", operation="bundle_find").json()
    assert "no page" in result.stderr and "bundle_find" in result.stderr


def test_the_clis_cut_is_the_servers_for_every_operation_and_tag(harness: Harness) -> None:
    from src.routers.v1.llm_docs import tag_schema
    whole = server(harness, "/openapi.json").json()
    ids = [op["operationId"] for item in whole["paths"].values() for op in item.values()]
    tags = {t for item in whole["paths"].values() for op in item.values() for t in op.get("tags", [])}
    for operation in ids:
        assert cli_schema.cut(whole, operation=operation) == tag_schema(whole, operation=operation), operation
    for tag in tags:
        assert cli_schema.cut(whole, tag=tag) == tag_schema(whole, tag=tag), tag
    assert cli_schema.cut(whole, tag="nothing-has-this") is None


def test_the_cut_keeps_one_operation_its_types_and_its_shared_answers_inline() -> None:
    # Finding 4 of the branch's review: the comparison with the server's cut needs the app, so the CLI's own gate
    # never ran it. This one does: a small schema, the cut checked by hand.
    whole = {
        "info": {"title": "t"}, "tags": [{"name": "a"}, {"name": "b"}],
        "paths": {"/x": {"get": {"operationId": "x_get", "tags": ["a"], "responses": {
                     "200": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/X"}}}},
                     "404": {"$ref": "#/components/responses/NotFound"}}}},
                  "/y": {"get": {"operationId": "y_get", "tags": ["b"], "responses": {}}}},
        "components": {"schemas": {"X": {"properties": {"y": {"$ref": "#/components/schemas/Y"}}}, "Y": {},
                                   "Z": {}},
                       "responses": {"NotFound": {"description": "gone"}}}}
    part = cli_schema.cut(whole, operation="x_get")
    assert part is not None
    assert list(part["paths"]) == ["/x"] and sorted(part["components"]["schemas"]) == ["X", "Y"]
    assert part["paths"]["/x"]["get"]["responses"]["404"] == {"description": "gone"}
    assert "responses" not in part["components"] and part["tags"] == [{"name": "a"}]
    tagged = cli_schema.cut(whole, tag="a")
    assert tagged is not None and tagged["components"]["responses"] == {"NotFound": {"description": "gone"}}
    assert cli_schema.cut(whole, operation="nothing") is None
