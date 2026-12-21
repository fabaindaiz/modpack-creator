"""The shortcuts (task 8 of `docs/superpowers/plans/2026-12-07-cli.md`; the design's «Los atajos»): the flow of
`/llms.txt` in a few words. Each calls the same operations as `call`, through the same guards, and a test here keeps
their operationIds in the real schema. A modpack can be on several servers (the owner, 2026-12-07): `modpack <id>`
and `servers --modpack <id>` list all of them."""
import json
from collections.abc import Iterator
from typing import Any

import httpx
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
    assert set(SHORTCUTS) == {"modpacks", "modpack", "mods", "resolve", "add", "build", "job", "servers", "error"}


def test_modpacks_lists_them(harness: Harness) -> None:
    assert [m["name"] for m in ok(run(harness, "modpacks"))] == ["Creative", "Survival"]  # newest first by _id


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
    assert ok(run(harness, "modpacks", "--fields", "name")) == [{"name": "Creative"}, {"name": "Survival"}]


# T12 (d-7985ee-3560bf): a list that grows answers by pages, with `Link: <…>; rel="next"` while more remain.

def many_modpacks(harness: Harness, count: int) -> list[str]:
    """`count` more modpacks after the harness's two; every id, in the order the list answers them."""
    from tests.cli_harness import _bundle

    for n in range(count):
        bundle_id = f"{n + 1:024x}"
        harness.modpacks.bundles[bundle_id] = _bundle(bundle_id, f"Pack {n}")
    return sorted(harness.modpacks.bundles, reverse=True)


def list_requests(harness: Harness, path: str) -> list[Any]:
    return [r for r in harness.transport.requests if r.method == "GET" and r.url.path == path]


def test_modpacks_follows_each_next_page_until_the_last(harness: Harness) -> None:
    every = many_modpacks(harness, 250)
    listed = ok(run(harness, "modpacks"))
    assert [m["_id"] for m in listed] == every and len(every) == 252
    asked = list_requests(harness, "/v1/modpack")
    assert len(asked) == 3
    assert "before" not in asked[0].url.params
    assert [r.url.params.get("before") for r in asked[1:]] == [every[99], every[199]]
    assert all(r.url.params.get("limit") == "100" for r in asked[1:])


def test_modpacks_fields_apply_to_every_page(harness: Harness) -> None:
    many_modpacks(harness, 120)
    listed = ok(run(harness, "modpacks", "--fields", "name"))
    assert len(listed) == 122 and listed[-1] == {"name": "Pack 0"}


def test_call_answers_one_page_raw(harness: Harness) -> None:
    every = many_modpacks(harness, 150)
    assert [m["_id"] for m in ok(run(harness, "call", "bundle_find"))] == every[:100]
    assert [m["_id"] for m in ok(run(harness, "call", "bundle_find", "limit=1"))] == every[:1]
    assert [m["_id"] for m in ok(run(harness, "call", "bundle_find", f"before={every[100]}"))] == every[101:]
    assert len(list_requests(harness, "/v1/modpack")) == 3


def test_the_help_of_call_says_it_answers_one_page() -> None:
    result = CliRunner().invoke(app, ["call", "--help"], terminal_width=200)
    assert result.exit_code == 0
    assert "one page" in " ".join(result.output.split())


@pytest.mark.parametrize("link,why", [
    ('<https://elsewhere.example/v1/modpack?limit=100&before=' + "1" * 24 + '>; rel="next"', "another server"),
    ('</v1/server?limit=100&before=' + "1" * 24 + '>; rel="next"', "another list"),
    ('</v1/modpack?limit=100>; rel="next"', "no cursor"),
])
def test_a_next_link_that_leaves_the_list_is_refused(link: str, why: str) -> None:
    from modpack_cli.errors import CliError
    from modpack_cli.paging import next_query

    with pytest.raises(CliError):
        next_query(httpx.Headers({"Link": link}), "/v1/modpack", None)


def test_a_next_link_that_repeats_the_cursor_is_refused() -> None:
    from modpack_cli.errors import CliError
    from modpack_cli.paging import next_query

    cursor = "1" * 24
    link = httpx.Headers({"Link": f'</v1/modpack?limit=100&before={cursor}>; rel="next"'})
    assert next_query(link, "/v1/modpack", None) == {"limit": ["100"], "before": [cursor]}
    with pytest.raises(CliError):
        next_query(link, "/v1/modpack", cursor)


def test_a_next_link_whose_cursor_does_not_go_down_is_refused() -> None:
    """Newest first by `_id`: each cursor is lower than the last. A server whose cursors cycle (A, B, A…) would keep
    the walk going for ever if only the cursor just read were refused (review of T12)."""
    from modpack_cli.errors import CliError
    from modpack_cli.paging import next_query

    def link(cursor: str) -> httpx.Headers:
        return httpx.Headers({"Link": f'</v1/modpack?limit=100&before={cursor}>; rel="next"'})

    assert next_query(link("1" * 24), "/v1/modpack", "2" * 24) is not None
    for cursor in ("3" * 24, "not-an-object-id"):
        with pytest.raises(CliError):
            next_query(link(cursor), "/v1/modpack", "2" * 24)


def test_no_link_or_another_rel_is_the_last_page() -> None:
    from modpack_cli.paging import next_query

    assert next_query(httpx.Headers({}), "/v1/modpack", None) is None
    assert next_query(httpx.Headers({"Link": '</v1/modpack?before=x>; rel="prev"'}), "/v1/modpack", None) is None


def test_add_splits_a_ref_that_holds_several(harness: Harness) -> None:
    # A shell that does not split a variable (zsh) hands the whole list as one argument.
    ok(run(harness, "add", PACK_A, "sodium lithium", "iris,  modmenu"))
    assert harness.modpacks.calls[-1][1][:2] == (PACK_A, ["sodium", "lithium", "iris", "modmenu"])


def test_add_of_blank_refs_is_a_usage_error_before_anything_is_sent(harness: Harness) -> None:
    sent = len(harness.transport.requests)
    assert run(harness, "add", PACK_A, " ", ",").exit_code == Exit.USAGE
    assert len(harness.transport.requests) == sent
