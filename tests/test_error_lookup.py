"""Finding a past error by its request id (i-7985ee-5ccf45, E3; d-7985ee-4a7337): the id a user quotes leads an
operator to what was recorded under it, the request, its error and the jobs it queued, kept `RETENTION_DAYS`; the
events not yet written are found too. Only an operator (a session's, or a key marked as operator); an id past its
retention, or never seen, is a 404 that says how long events are kept."""
import asyncio
from datetime import datetime, timedelta, timezone
from typing import Any, cast

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from src.library.diagnostics import RETENTION_DAYS, DiagnosticsRecorder
from src.model.users import ApiKeyPermissions
from src.model.users.actor import Actor, ActorKey
from src.services.diagnostics import DiagnosticsService
from tests._actors import EDITOR, OPERATOR

T0 = datetime(2026, 12, 21, 12, 0, tzinfo=timezone.utc)
RID = "3f2a9c0d4e5b4a6f8e7d6c5b4a392817"


class Events:
    def __init__(self, *events: dict[str, Any]) -> None:
        self.events = list(events)
        self.asked: list[str] = []

    async def by_request(self, request_id: str) -> list[dict[str, Any]]:
        self.asked.append(request_id)
        return [e for e in self.events if e.get("request_id") == request_id]


def service(events: Events, recorder: Any = None) -> DiagnosticsService:
    return DiagnosticsService(cast(Any, events), clock=lambda: T0, recorder=recorder or DiagnosticsRecorder(b"k" * 32))


STORED = (
    {"at": T0, "kind": "request", "request_id": RID, "route": "/v1/modpack/{id}", "method": "GET", "status": 500},
    {"at": T0 - timedelta(seconds=1), "kind": "error", "request_id": RID, "error_type": "KeyError",
     "message": "'x'", "traceback": "Traceback …"},
    {"at": T0, "kind": "error", "request_id": "other", "error_type": "ValueError"},
)


def marked_key(marked: bool) -> Actor:
    return Actor(iss=OPERATOR.iss, sub=OPERATOR.sub, name=OPERATOR.name, groups=OPERATOR.groups, is_operator=True,
                 key=ActorKey(id="k9", name="op", permissions=ApiKeyPermissions(), all_packs=True,
                              bundle_ids=frozenset(), operator=marked))


@pytest.mark.parametrize("actor", [OPERATOR, marked_key(True)], ids=["session", "operator-key"])
def test_an_operator_finds_what_was_recorded_under_the_id_oldest_first(actor: Actor) -> None:
    found = asyncio.run(service(Events(*STORED)).error_find(RID, actor=actor))
    assert found.request_id == RID
    assert [e["kind"] for e in found.events] == ["error", "request"]
    assert found.events[0]["traceback"] == "Traceback …"


def test_an_event_not_yet_written_is_found_too() -> None:
    recorder = DiagnosticsRecorder(b"k" * 32)
    recorder.add({"at": T0, "kind": "job", "request_id": RID, "job_id": "j1", "outcome": "failed"})
    found = asyncio.run(service(Events(), recorder).error_find(RID, actor=OPERATOR))
    assert [e["kind"] for e in found.events] == ["job"]
    assert len(recorder.drain(10)) == 1, "finding does not take the event from the buffer"


@pytest.mark.parametrize("actor", [EDITOR, marked_key(False)], ids=["editor", "unmarked-key"])
def test_nobody_else_finds_an_error(actor: Actor) -> None:
    events = Events(*STORED)
    with pytest.raises(HTTPException) as refused:
        asyncio.run(service(events).error_find(RID, actor=actor))
    assert refused.value.status_code == 403 and events.asked == []


def test_an_unknown_or_expired_id_is_a_404_that_says_the_retention() -> None:
    with pytest.raises(HTTPException) as missing:
        asyncio.run(service(Events(*STORED)).error_find("0" * 32, actor=OPERATOR))
    assert missing.value.status_code == 404 and f"{RETENTION_DAYS} days" in str(missing.value.detail)


@pytest.mark.parametrize("bad", ["", "x" * 200, "id with spaces", "../etc"])
def test_an_id_that_is_not_a_request_id_is_a_422(bad: str) -> None:
    events = Events()
    with pytest.raises(HTTPException) as refused:
        asyncio.run(service(events).error_find(bad, actor=OPERATOR))
    assert refused.value.status_code == 422 and events.asked == []


def test_the_v1_route_answers_the_events_to_an_operator_and_403_to_an_editor() -> None:
    from dependency_injector import providers
    from fastapi import FastAPI

    import main  # noqa: F401  wires the container
    from src.dependences import get_current_actor
    from src.routers.v1 import include_routers_v1

    app = FastAPI()
    include_routers_v1(app)
    main.container.diagnosticsService.override(providers.Object(service(Events(*STORED))))
    try:
        app.dependency_overrides[get_current_actor] = lambda: OPERATOR
        client = TestClient(app, base_url="https://testserver")
        answer = client.get(f"/v1/diagnostics/errors/{RID}")
        assert answer.status_code == 200
        assert answer.json()["request_id"] == RID and len(answer.json()["events"]) == 2
        app.dependency_overrides[get_current_actor] = lambda: EDITOR
        assert client.get(f"/v1/diagnostics/errors/{RID}").status_code == 403
    finally:
        main.container.diagnosticsService.reset_override()
