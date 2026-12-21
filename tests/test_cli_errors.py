"""The CLI's side of errors that say what happened (i-7985ee-5ccf45, E5; d-7985ee-4a7337):

- an error in a terminal adds the request's id to its line, and the redacted traceback when the API sent `debug`
  (only an operator's key gets it); in JSON, the API's body as it came, `debug` included;
- `modpack error <id>` shows what was recorded under an id, for a key marked as operator; any other key gets 403.
"""
import asyncio
import json
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any, cast

import pytest
from dependency_injector import providers
from typer.testing import CliRunner

from modpack_cli.app import app
from modpack_cli.config import Config
from modpack_cli.errors import CliError, Exit
from modpack_cli.output import Printer
from modpack_cli.shortcuts import SHORTCUTS
from modpack_cli.transport import Connection
from src.library.diagnostics import DiagnosticsRecorder
from src.services.diagnostics import DiagnosticsService
from tests._actors import OPERATOR
from tests.cli_harness import FRESH, PERMISSIONS, URL, Harness, build_harness
from tests.test_api_keys_service import stored_user

RID = "3f2a9c0d4e5b4a6f8e7d6c5b4a392817"


class Events:
    async def by_request(self, request_id: str) -> list[dict[str, Any]]:
        if request_id != RID:
            return []
        return [{"at": datetime(2026, 12, 21, tzinfo=timezone.utc), "kind": "error", "request_id": RID,
                 "error_type": "KeyError", "message": "'x'", "traceback": "Traceback (most recent call last): boom"}]


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    import main

    main.container.diagnosticsService.override(providers.Object(
        DiagnosticsService(cast(Any, Events()), recorder=DiagnosticsRecorder(b"k" * 32))))
    try:
        yield from build_harness(monkeypatch)
    finally:
        main.container.diagnosticsService.reset_override()


def operator_key(harness: Harness) -> str:
    import main

    keys = main.container.apiKeyService()
    cast(Any, keys.users.usersDB).users.append(stored_user(OPERATOR, groups=("modpack-admins", "modpack-operators")))
    return str(asyncio.run(keys.key_create(OPERATOR, name="op", permissions=PERMISSIONS, login_at=FRESH,
                                           all_packs=True, operator=True)).secret)


def run(harness: Harness, key: str, *args: str) -> Any:
    connection = Connection(Config(url=URL, api_key=key), transport=harness.transport, sleep=lambda seconds: None)
    return CliRunner().invoke(app, list(args), obj=connection)


def test_error_is_a_shortcut_of_the_lookup() -> None:
    assert SHORTCUTS["error"] == ("error_find",)


def test_an_operator_key_finds_an_error_by_its_id(harness: Harness) -> None:
    result = run(harness, operator_key(harness), "error", RID, "--json")
    assert result.exit_code == 0, result.output
    found = json.loads(result.stdout)
    assert found["request_id"] == RID and found["events"][0]["error_type"] == "KeyError"


def test_another_key_is_refused(harness: Harness) -> None:
    assert run(harness, harness.key, "error", RID).exit_code == Exit.FORBIDDEN


def test_an_unknown_id_is_not_found(harness: Harness) -> None:
    assert run(harness, operator_key(harness), "error", "0" * 32).exit_code == Exit.NOT_FOUND


BODY = {"detail": "Unexpected error: KeyError", "code": "internal_error", "error_type": "KeyError",
        "request_id": RID, "debug": {"traceback": "Traceback (most recent call last):\n  boom\nKeyError: 'x'"}}


def test_a_terminal_error_says_its_request_id_and_an_operator_s_trace(capsys: pytest.CaptureFixture[str]) -> None:
    printer = Printer(force_json=False, terminal=True, color=False)
    printer.error(CliError(Exit.SERVER, "internal_error: Unexpected error: KeyError", body=BODY, status=500))
    err = capsys.readouterr().err
    assert "internal_error: Unexpected error: KeyError" in err and f"request id: {RID}" in err
    assert "Traceback (most recent call last)" in err


def test_without_debug_a_terminal_error_has_only_its_id(capsys: pytest.CaptureFixture[str]) -> None:
    body = {k: v for k, v in BODY.items() if k != "debug"}
    Printer(force_json=False, terminal=True, color=False).error(CliError(Exit.SERVER, "internal_error: Unexpected error: KeyError", body=body,
                                             status=500))
    err = capsys.readouterr().err
    assert f"request id: {RID}" in err and "Traceback" not in err


def test_in_json_the_error_is_the_api_s_body_with_its_debug(capsys: pytest.CaptureFixture[str]) -> None:
    Printer(force_json=True).error(CliError(Exit.SERVER, "x", body=BODY, status=500))
    assert json.loads(capsys.readouterr().err) == BODY
