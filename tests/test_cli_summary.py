"""`modpack resolve --summary`: a resolution an agent or a person can read without crossing ids by hand. The lock names
every problem, suggestion and undecided mod by its Modrinth project id only; the summary adds each one's title, from
`mod_list`'s `titles` (one more read), and says whether the modpack is ready to build."""
import json
from datetime import datetime, timezone
from collections.abc import Iterator
from typing import Any

import pytest
from typer.testing import CliRunner

from modpack_cli.app import app
from modpack_cli.config import Config
from modpack_cli.summary import summarize
from modpack_cli.transport import Connection
from src.library.resolution import Alternative, Lock, LockEntry, Problem, Suggestion
from src.services.modpack import ModList
from tests.cli_harness import PACK_A, URL, Harness, build_harness

TITLES = {"AAAA": "Alpha", "BBBB": "Beta Lib", "CCCC": "Gamma", "DDDD": "Delta", "EEEE": "Epsilon"}


def lock_body() -> dict[str, Any]:
    return {
        "entries": [
            {"project_id": "AAAA", "origin": "admin", "environment": "client_and_server", "server": "include",
             "requested_by": []},
            {"project_id": "BBBB", "origin": None, "environment": "client_or_server", "server": "admin",
             "requested_by": ["AAAA"]},
        ],
        "problems": [{"kind": "unresolvable", "project_id": "CCCC", "detail": "sin versión", "requested_by": ["AAAA"],
                      "alternative": {"version_id": "v1", "version_number": "1.0-beta", "channel": "beta",  # privacy-allow: versión inventada de un test (d-7985ee-9fe86d)
                                      "published": "2026-01-01T00:00:00Z"}, "conflict_with": None}],
        "suggestions": [{"project_id": "DDDD", "requested_by": ["AAAA", "ZZZZ"]}],
        "needs_projects": [], "needs_types": [], "needs_versions": [],
    }


def test_the_summary_names_each_problem_undecided_mod_and_suggestion() -> None:
    summary = summarize(lock_body(), TITLES)
    assert summary["ready"] is False
    assert summary["entries"] == 2
    assert summary["problems"] == [{
        "project_id": "CCCC", "title": "Gamma", "kind": "unresolvable", "detail": "sin versión",
        "requested_by": [{"project_id": "AAAA", "title": "Alpha"}],
        "alternative": {"version_id": "v1", "version_number": "1.0-beta", "channel": "beta"}}]  # privacy-allow: versión inventada de un test (d-7985ee-9fe86d)
    assert summary["undecided"] == [{"project_id": "BBBB", "title": "Beta Lib", "environment": "client_or_server",
                                     "requested_by": [{"project_id": "AAAA", "title": "Alpha"}]}]
    # An id `titles` lacks keeps a null title rather than a guess.
    assert summary["suggestions"] == [{"project_id": "DDDD", "title": "Delta",
                                       "requested_by": [{"project_id": "AAAA", "title": "Alpha"},
                                                        {"project_id": "ZZZZ", "title": None}]}]


def test_a_resolution_without_problems_undecided_or_pending_catalog_is_ready() -> None:
    body = lock_body()
    body["problems"], body["entries"][1]["server"] = [], "include"
    assert summarize(body, TITLES)["ready"] is True
    body["needs_versions"] = ["x"]
    summary = summarize(body, TITLES)
    assert summary["ready"] is False and summary["pending"] == {"projects": 0, "types": 0, "versions": 1, "bridged": 0}


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    yield from build_harness(monkeypatch)


def test_resolve_summary_reads_the_titles_from_mod_list(harness: Harness) -> None:
    async def resolve(*, bundle_id: str, actor: Any) -> Lock:
        harness.modpacks.calls.append(("resolve", bundle_id))
        return Lock(entries=[LockEntry(project_id="AAAA", origin="admin", version_id="v", version_number="1",
                                       environment="client_and_server", server="include", file=None,
                                       reason="pedido", requested_by=[])],
                    problems=[Problem(kind="unresolvable", project_id="CCCC", detail="sin versión",
                                      alternative=Alternative(version_id="v1", version_number="1.0-beta",
                                                              channel="beta", published=datetime(2026, 1, 1, tzinfo=timezone.utc)))],
                    suggestions=[Suggestion(project_id="DDDD", requested_by=["AAAA"])],
                    needs_projects=set(), needs_types=set(), needs_versions=set())

    async def mod_list(bundle_id: str, check: Any, *, actor: Any) -> ModList:
        harness.modpacks.calls.append(("mod_list", bundle_id))
        return ModList(rows=[], resolution=None, stale=False, icons_missing=0, titles=TITLES)

    harness.modpacks.resolve = resolve  # type: ignore[method-assign]
    harness.modpacks.mod_list = mod_list  # type: ignore[method-assign]
    connection = Connection(Config(url=URL, api_key=harness.key), transport=harness.transport,
                            sleep=lambda seconds: None)
    result = CliRunner().invoke(app, ["resolve", PACK_A, "--summary"], obj=connection)
    assert result.exit_code == 0, result.output
    summary = json.loads(result.stdout)
    assert [c[0] for c in harness.modpacks.calls] == ["resolve", "mod_list"]
    assert summary["ready"] is False
    assert summary["problems"][0]["title"] == "Gamma"
    assert summary["suggestions"][0]["requested_by"] == [{"project_id": "AAAA", "title": "Alpha"}]


def test_the_summary_shows_what_was_left_out_and_it_does_not_block() -> None:
    # d-7985ee-91fca5: a required dependency for no accepted loader is left out with a notice, not a problem.
    body = lock_body()
    body["problems"], body["entries"][1]["server"] = [], "include"
    body["omitted"] = [{"project_id": "EEEE", "requested_by": ["AAAA"], "detail": "no existe para fabric; se omitió"}]
    summary = summarize(body, TITLES)
    assert summary["ready"] is True
    assert summary["omitted"] == [{"project_id": "EEEE", "title": "Epsilon", "detail": "no existe para fabric; se omitió",
                                   "requested_by": [{"project_id": "AAAA", "title": "Alpha"}]}]
    # A server older than the omission answers no `omitted`: the summary says none.
    assert summarize(lock_body(), TITLES)["omitted"] == []


def test_a_lock_that_still_waits_for_bridged_versions_is_not_ready() -> None:
    # Finding 3 of the branch's review: `Lock.complete` counts `needs_bridged`, and a build refuses on it.
    body = lock_body()
    body["problems"], body["entries"][1]["server"] = [], "include"
    body["needs_bridged"] = ["x"]
    summary = summarize(body, TITLES)
    assert summary["ready"] is False and summary["pending"]["bridged"] == 1
