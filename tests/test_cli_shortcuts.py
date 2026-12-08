"""The shortcuts (task 8 of `docs/superpowers/plans/2026-12-07-cli.md`; the design's «Los atajos»): the flow of
`/llms.txt` in a few words. Each calls the same operations as `call`, through the same guards, and a test here keeps
their operationIds in the real schema. A modpack can be on several servers (the owner, 2026-12-07): `modpack <id>`
and `servers --modpack <id>` list all of them."""
import json
from collections.abc import Iterator
from typing import Any

import pytest
from typer.testing import CliRunner

from modpack_cli.app import app
from modpack_cli.config import Config
from modpack_cli.errors import Exit
from modpack_cli.shortcuts import SHORTCUTS
from modpack_cli.transport import Connection
from tests.cli_harness import (
    BUILD_JOB_A, CATALOG_JOB_B, PACK_A, PACK_B, SERVER_OF_B, SERVERS_OF_A, UNKNOWN_PACK, URL, Harness, build_harness,
)


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    yield from build_harness(monkeypatch)


def run(harness: Harness, *args: str) -> Any:
    connection = Connection(Config(url=URL, api_key=harness.key), transport=harness.transport,
                            sleep=lambda seconds: None)
    return CliRunner().invoke(app, list(args), obj=connection)


def ok(result: Any) -> Any:
    assert result.exit_code == 0, result.output
    return json.loads(result.stdout)


def test_every_shortcut_calls_an_operation_of_the_schema_and_is_a_command(harness: Harness) -> None:
    schema = harness.client.request("GET", "/openapi.json").json()
    known = {op["operationId"] for item in schema["paths"].values() for op in item.values()}
    for command, operation_ids in SHORTCUTS.items():
        assert operation_ids and set(operation_ids) <= known, (command, set(operation_ids) - known)
    commands = {c["name"] for c in json.loads(CliRunner().invoke(app, ["help", "--json"]).stdout)["commands"]}
    assert set(SHORTCUTS) <= commands
    assert set(SHORTCUTS) == {"modpacks", "modpack", "mods", "resolve", "add", "build", "job", "servers"}


def test_modpacks_lists_them(harness: Harness) -> None:
    assert [m["name"] for m in ok(run(harness, "modpacks"))] == ["Survival", "Creative"]


def test_modpack_shows_one_with_all_its_servers(harness: Harness) -> None:
    modpack = ok(run(harness, "modpack", PACK_A))
    assert modpack["name"] == "Survival"
    assert sorted(s["_id"] for s in modpack["servers"]) == sorted(SERVERS_OF_A)
    assert [s["_id"] for s in ok(run(harness, "modpack", PACK_B))["servers"]] == [SERVER_OF_B]


def test_an_unknown_modpack_is_not_found(harness: Harness) -> None:
    assert run(harness, "modpack", UNKNOWN_PACK).exit_code == Exit.NOT_FOUND


def test_mods_lists_the_mods(harness: Harness) -> None:
    assert ok(run(harness, "mods", PACK_A))["rows"] == []
    assert harness.modpacks.calls[-1] == ("mod_list", PACK_A)


def test_resolve_answers_the_lock(harness: Harness) -> None:
    lock = ok(run(harness, "resolve", PACK_A))
    assert lock["entries"] == [] and lock["problems"] == []


def test_resolve_without_wait_answers_the_catalog_job(harness: Harness) -> None:
    job = ok(run(harness, "resolve", PACK_B))
    assert (job["_id"], job["status"]) == (CATALOG_JOB_B, "queued")


def test_resolve_wait_follows_the_catalog_and_resolves_again(harness: Harness) -> None:
    lock = ok(run(harness, "resolve", PACK_B, "--wait"))
    assert lock["entries"] == []
    assert [c for c in harness.modpacks.calls if c[0] == "resolve"] == [("resolve", PACK_B)] * 2
    assert harness.jobs.status(CATALOG_JOB_B) == "done"


def test_add_adds_projects_by_ref(harness: Harness) -> None:
    projects = ok(run(harness, "add", PACK_A, "sodium", "lithium"))
    assert {"sodium", "lithium"} <= {p["project_id"] for p in projects}
    assert harness.modpacks.calls[-1][0] == "project_add"
    assert harness.modpacks.calls[-1][1][:2] == (PACK_A, ["sodium", "lithium"])


def test_add_needs_a_ref(harness: Harness) -> None:
    assert run(harness, "add", PACK_A).exit_code == Exit.USAGE


def test_build_queues_and_wait_follows_it(harness: Harness) -> None:
    assert ok(run(harness, "build", PACK_A))["status"] == "queued"
    job = ok(run(harness, "build", PACK_A, "--wait"))
    assert (job["_id"], job["status"]) == (BUILD_JOB_A, "done")
    assert run(harness, "build", PACK_B, "--wait").exit_code == Exit.JOB_FAILED


def test_servers_lists_every_server_or_every_one_a_modpack_is_on(harness: Harness) -> None:
    assert len(ok(run(harness, "servers"))) == 3
    assert sorted(s["_id"] for s in ok(run(harness, "servers", "--modpack", PACK_A))) == sorted(SERVERS_OF_A)
    assert [s["_id"] for s in ok(run(harness, "servers", "--modpack", PACK_B))] == [SERVER_OF_B]
    assert ok(run(harness, "servers", "--modpack", UNKNOWN_PACK)) == []


def test_a_shortcut_takes_json_and_fields(harness: Harness) -> None:
    assert ok(run(harness, "modpacks", "--fields", "name")) == [{"name": "Survival"}, {"name": "Creative"}]
