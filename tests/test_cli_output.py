"""What the CLI writes (task 6 of `docs/superpowers/plans/2026-12-07-cli.md`; the design's «Salida»).

- JSON when stdout is not a terminal, or with `--json`: the answer's body as it came.
- In a terminal, for a person: a table for a list, `key: value` lines for an object.
- `--fields a,b.c`: only those fields (dots for nesting), in both.
- Colour only in a terminal, and never with `NO_COLOR`.
- Errors on stderr: in JSON the API's error body as it came (the CLI's own as `{detail, code}`); in a terminal
  `code: detail`. The API's `code` is never translated."""
import json
from collections.abc import Iterator
from typing import Any

import pytest
from typer.testing import CliRunner

from modpack_cli import output
from modpack_cli.app import app
from modpack_cli.config import Config
from modpack_cli.errors import CliError, Exit
from modpack_cli.output import Printer, pick
from modpack_cli.transport import Connection
from tests.cli_harness import PACK_A, UNKNOWN_PACK, URL, Harness, build_harness

ESC = "\x1b["


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    yield from build_harness(monkeypatch)


def run(harness: Harness, *args: str, env: dict[str, str] | None = None) -> Any:
    connection = Connection(Config(url=URL, api_key=harness.key), transport=harness.transport)
    return CliRunner().invoke(app, list(args), obj=connection, env=env)


@pytest.fixture
def terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(output, "is_terminal", lambda: True)
    monkeypatch.delenv("NO_COLOR", raising=False)


# --fields

def test_pick_keeps_only_the_fields_named_with_dots_for_nesting() -> None:
    data = {"name": "Survival", "loader": "fabric", "projects": [{"project_id": "P1", "origin": "pack"},
                                                                {"project_id": "P2", "origin": "admin"}],
            "meta": {"a": 1, "b": 2}}
    assert pick(data, ["name", "meta.b"]) == {"name": "Survival", "meta": {"b": 2}}
    assert pick(data, ["projects.project_id"]) == {"projects": [{"project_id": "P1"}, {"project_id": "P2"}]}
    assert pick([data, {"name": "Other"}], ["name", "loader"]) == [{"name": "Survival", "loader": "fabric"},
                                                                   {"name": "Other"}]
    assert pick(data, ["missing"]) == {}


def test_fields_cut_the_json(harness: Harness) -> None:
    result = run(harness, "call", "bundle_find", "--fields", "_id,name")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout) == [{"_id": PACK_A, "name": "Survival"}, {"_id": "b" * 24, "name": "Creative"}]


def test_fields_cut_the_operations_list(harness: Harness) -> None:
    result = run(harness, "ops", "--fields", "operationId")
    assert result.exit_code == 0, result.output
    assert all(set(op) == {"operationId"} for op in json.loads(result.stdout))


# A terminal

def test_a_list_is_a_table_in_a_terminal(harness: Harness, terminal: None) -> None:
    result = run(harness, "call", "bundle_find", "--fields", "_id,name", env={"NO_COLOR": "1"})
    assert result.exit_code == 0, result.output
    lines = result.stdout.splitlines()
    assert lines[0].split() == ["_id", "name"]
    assert lines[1].split() == [PACK_A, "Survival"] and lines[2].split() == ["b" * 24, "Creative"]
    assert len(lines) == 3


def test_an_object_is_key_value_lines_in_a_terminal(harness: Harness, terminal: None) -> None:
    result = run(harness, "call", "bundle_get", f"id={PACK_A}", env={"NO_COLOR": "1"})
    assert result.exit_code == 0, result.output
    assert any(line.split(":", 1)[0].strip() == "name" and line.split(":", 1)[1].strip() == "Survival"
               for line in result.stdout.splitlines())
    with pytest.raises(ValueError):
        json.loads(result.stdout)


def test_json_forces_json_in_a_terminal(harness: Harness, terminal: None) -> None:
    result = run(harness, "call", "bundle_get", f"id={PACK_A}", "--json")
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)["name"] == "Survival"
    result = run(harness, "ops", "--json")
    assert isinstance(json.loads(result.stdout), list)


def test_colour_only_in_a_terminal_and_never_with_no_color(harness: Harness, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("NO_COLOR", raising=False)
    assert ESC not in run(harness, "ops").stdout
    monkeypatch.setattr(output, "is_terminal", lambda: True)
    assert ESC in run(harness, "ops").stdout
    assert ESC not in run(harness, "ops", env={"NO_COLOR": "1"}).stdout


def test_an_empty_list_says_so_in_a_terminal(capsys: pytest.CaptureFixture[str]) -> None:
    Printer(terminal=True, color=False).emit([])
    assert capsys.readouterr().out == "(none)\n"
    Printer(terminal=False).emit([])
    assert capsys.readouterr().out == "[]\n"


def test_a_long_or_nested_cell_is_cut_to_one_line(capsys: pytest.CaptureFixture[str]) -> None:
    Printer(terminal=True, color=False).emit([{"a": "x" * 200, "b": {"c": [1, 2]}, "c": "two\nlines"}])
    lines = capsys.readouterr().out.splitlines()
    assert len(lines) == 2
    assert "…" in lines[1] and '{"c":[1,2]}' in lines[1] and "two lines" in lines[1]


# Errors

def test_an_api_error_is_its_body_on_stderr_as_json(harness: Harness) -> None:
    result = run(harness, "call", "bundle_get", f"id={UNKNOWN_PACK}")
    assert result.exit_code == Exit.NOT_FOUND and result.stdout == ""
    body = json.loads(result.stderr)
    assert body["code"] == "not_found" and UNKNOWN_PACK in body["detail"]


def test_an_api_error_is_code_and_detail_in_a_terminal(harness: Harness, terminal: None) -> None:
    result = run(harness, "call", "bundle_get", f"id={UNKNOWN_PACK}")
    assert result.exit_code == Exit.NOT_FOUND
    assert result.stderr.startswith("not_found: ") and result.stderr.count("\n") == 1


def test_a_cli_error_in_json_has_its_detail_and_a_code(harness: Harness) -> None:
    result = run(harness, "call", "bundle_get", "nope=1")
    assert result.exit_code == Exit.USAGE
    assert json.loads(result.stderr) == {"detail": "bundle_get has no parameter 'nope' (it takes: id)",
                                         "code": "usage"}


def test_json_forces_json_errors_in_a_terminal(harness: Harness, terminal: None) -> None:
    result = run(harness, "call", "bundle_get", f"id={UNKNOWN_PACK}", "--json")
    assert json.loads(result.stderr)["code"] == "not_found"


def test_every_exit_code_has_a_json_code() -> None:
    names = {Printer.error_code(CliError(exit, "x")) for exit in Exit if exit != Exit.OK}
    assert len(names) == len(Exit) - 1 and all(name.isidentifier() for name in names)
