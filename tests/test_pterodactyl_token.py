"""The panel's credential (i-7985ee-b3f343; owner, d-7985ee-fd8f66: «avisar sin bloquear»).

A `PTERODACTYL_TOKEN` that is not a Client API key (`ptlc_`, `ApiKey::getPrefixForType` in the panel;
the Client API rejects application keys, `RequireClientApiKey`) leaves an error in the log that names
the variable, and a notice on the servers page; the API starts anyway. A 401 or 403 from the panel is a
rejected credential, not an outage: the servers list says so instead of «vuelve a intentarlo».
"""
import asyncio
import logging
from datetime import datetime, timezone
from typing import Any, Optional, cast

import pytest

from src.exceptions import UpstreamError
from src.library.api.client import pterodactyl as client_module
from src.library.api.client.pterodactyl import warn_unless_client_key
from src.model.pterodactyl import PterodactylServer
from src.services.pterodactyl import PterodactylService
from tests._actors import RecordingAudit

LOGGER = "modpack.pterodactyl"


def test_an_application_key_logs_an_error_naming_the_variable_and_does_not_raise(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.ERROR, logger=LOGGER):
        assert warn_unless_client_key("ptla_x1234secret") is True
    [record] = [r for r in caplog.records if r.levelno >= logging.ERROR]
    assert "PTERODACTYL_TOKEN" in record.getMessage() and "ptlc_" in record.getMessage()
    # Never the token, nor any part of it.
    assert "ptla_" not in caplog.text and "x1234secret" not in caplog.text


@pytest.mark.parametrize("token", ["ptlc_x", None, ""])
def test_a_client_key_or_no_key_logs_nothing(caplog: pytest.LogCaptureFixture, token: Optional[str]) -> None:
    with caplog.at_level(logging.DEBUG, logger=LOGGER):
        assert warn_unless_client_key(token) is False
    assert not [r for r in caplog.records if r.levelno >= logging.WARNING]


class Stop(Exception):
    """Ends the lifespan right after the checks this test is about, before anything is opened."""


def test_the_start_logs_the_wrong_kind_of_key_and_goes_on(caplog: pytest.LogCaptureFixture,
                                                         monkeypatch: pytest.MonkeyPatch) -> None:
    import main

    def stop() -> None:
        raise Stop()

    monkeypatch.setattr(client_module, "PTERODACTYL_TOKEN", "ptla_x")
    # The next step of the start: reaching it means the key check did not stop the start.
    monkeypatch.setattr(main, "schedule_from_env", stop)

    async def start() -> None:
        async with main.lifespan(main.app):
            pass

    # Importing main the first time replaces the root's handlers (configure_logging), caplog's too:
    # listen on the client's logger itself.
    logger = logging.getLogger(LOGGER)
    logger.addHandler(caplog.handler)
    try:
        with caplog.at_level(logging.ERROR, logger=LOGGER), pytest.raises(Stop):
            asyncio.run(start())
    finally:
        logger.removeHandler(caplog.handler)
    assert "PTERODACTYL_TOKEN" in caplog.text and "ptla_x" not in caplog.text


# The service: the panel's answer becomes what the list shows.

class Kept:
    """A PterodactylDatabase with nothing kept yet."""
    async def panel_list_get(self) -> None:
        return None

    async def panel_list_save(self, servers: list[dict[str, Any]], at: datetime) -> None:
        return None


class Panel:
    def __init__(self, error: Optional[Exception] = None, client_key: bool = True) -> None:
        self.error = error
        self.client_key = client_key

    def not_client_key(self) -> bool:
        return not self.client_key

    async def server_get_many(self) -> list[PterodactylServer]:
        if self.error is not None:
            raise self.error
        return []


def service(panel: Panel) -> PterodactylService:
    nothing = cast(Any, None)
    return PterodactylService(pterodactylAPI=cast(Any, panel), PterodactylDB=cast(Any, Kept()), modrinthAPI=nothing,
                              modrinthDB=nothing, modpackDB=nothing, audit=RecordingAudit(),
                              clock=lambda: datetime(2026, 12, 1, tzinfo=timezone.utc))


@pytest.mark.parametrize("status", [401, 403])
def test_a_rejected_credential_is_told_apart(status: int) -> None:
    panel = asyncio.run(service(Panel(UpstreamError("Pterodactyl", status, raw="denied"))).panel_servers())
    assert panel.failed and panel.rejected


def test_an_outage_is_not_a_rejected_credential() -> None:
    panel = asyncio.run(service(Panel(UpstreamError("Pterodactyl", 503, raw="down"))).panel_servers())
    assert panel.failed and not panel.rejected


@pytest.mark.parametrize("client_key", [True, False])
def test_the_list_says_whether_the_key_is_a_client_key(client_key: bool) -> None:
    panel = asyncio.run(service(Panel(client_key=client_key)).panel_servers())
    assert panel.not_client_key is (not client_key)


def test_the_client_says_whether_its_key_is_a_client_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(client_module, "PTERODACTYL_TOKEN", "ptla_x")
    assert client_module.PterodactylAPI().not_client_key() is True
    monkeypatch.setattr(client_module, "PTERODACTYL_TOKEN", "ptlc_x")
    assert client_module.PterodactylAPI().not_client_key() is False
    monkeypatch.setattr(client_module, "PTERODACTYL_TOKEN", None)
    assert client_module.PterodactylAPI().not_client_key() is False
