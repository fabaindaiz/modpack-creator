"""The panel's side of errors that say what happened (i-7985ee-5ccf45, E4; d-7985ee-4a7337). Texts «sin ver».

- An unexpected error answers a notice with its type and the request's id, with «Copiar id»; an operator also gets
  «Ver detalle» with the redacted traceback. No secret in any of it.
- A failed job says its type and request id; its traceback opens only for an operator (the service hides it from
  anyone else).
- An operator finds an error by its id in Auditoría.
"""
import re
from datetime import datetime, timezone
from typing import Any, Optional

import pytest
from fastapi import Depends, FastAPI, Request
from fastapi.testclient import TestClient

from src.library.logging import RequestIdMiddleware
from src.model.jobs import Job
from src.model.users.actor import Actor
from tests._actors import EDITOR, OPERATOR, session_for
from tests._session import session_cookie

SECRET = "hunter2-SECRET-xyz"
RID = "3f2a9c0d4e5b4a6f8e7d6c5b4a392817"


def crashing(actor: Optional[Actor]) -> TestClient:
    from main import error_response

    app = FastAPI()

    async def who(request: Request) -> Optional[Actor]:
        request.state.actor = actor  # what get_web_actor does
        return actor

    @app.get("/packs/boom")
    async def boom(caller: Optional[Actor] = Depends(who)) -> None:
        raise RuntimeError(f"failed with token={SECRET}")

    app.add_middleware(RequestIdMiddleware, error_response=error_response)
    return TestClient(app, base_url="https://testserver", raise_server_exceptions=False)


HTMX = {"HX-Request": "true"}


@pytest.mark.parametrize("headers", [HTMX, {}], ids=["htmx", "page"])
def test_an_unexpected_panel_error_says_its_type_and_id_with_a_copy_button(headers: dict[str, str]) -> None:
    response = crashing(EDITOR).get("/packs/boom", headers=headers)
    assert response.status_code == 500 and "text/html" in response.headers["content-type"]
    rid = response.headers["X-Request-ID"]
    assert "RuntimeError" in response.text and rid in response.text
    assert re.search(rf'<input[^>]*id="request-id-{rid}"[^>]*value="{rid}"[^>]*readonly', response.text)
    assert f'data-copy="request-id-{rid}"' in response.text
    assert "Traceback" not in response.text and SECRET not in response.text


def test_an_operator_also_gets_the_redacted_traceback() -> None:
    response = crashing(OPERATOR).get("/packs/boom", headers=HTMX)
    assert "Traceback" in response.text and "boom" in response.text
    assert SECRET not in response.text


def test_without_an_actor_the_panel_error_stays_plain_text() -> None:
    response = crashing(None).get("/packs/boom")
    assert response.status_code == 500 and response.text == "Internal Server Error"


def render_row(job: Job, actor: Actor) -> str:
    from src.web import templates

    return templates.env.get_template("activity/_job_row.html").render(job=job, actor=actor)


def failed(traceback: Optional[str]) -> Job:
    return Job.model_construct(id="j" * 24, kind="server_scan", payload={}, status="failed", active=False,
                               created_at=datetime(2026, 12, 21, tzinfo=timezone.utc), attempts=3, max_attempts=3,
                               error="RuntimeError: boom", error_type="RuntimeError", traceback=traceback,
                               request_id=RID, requested_by=None, progress=None)


def test_a_failed_job_says_its_type_and_request_id() -> None:
    text = render_row(failed(None), EDITOR)
    assert "RuntimeError" in text and RID in text and "Traceback" not in text


def test_an_editor_never_opens_a_traceback_the_job_holds() -> None:
    """Review of M2: a job sent back for another try keeps its traceback and is listed unstripped (a server's page,
    the updates page); the row shows it to an operator only."""
    text = render_row(failed('Traceback (most recent call last):\n  File "x.py"'), EDITOR)
    assert "Traceback" not in text and "Ver la traza" not in text


def test_an_operator_opens_a_failed_job_s_traceback() -> None:
    text = render_row(failed('Traceback (most recent call last):\n  File "x.py"'), OPERATOR)
    assert "Traceback (most recent call last)" in text


class Trail:
    def __init__(self) -> None:
        self.asked: list[str] = []

    async def error_find(self, request_id: str, actor: Actor) -> Any:
        from src.exceptions import HTTP_403_FORBIDDEN
        from src.model.diagnostics import ErrorTrail

        if not actor.is_operator:
            raise HTTP_403_FORBIDDEN("This action requires the operator role")
        self.asked.append(request_id)
        return ErrorTrail(request_id=request_id, events=[
            {"at": datetime(2026, 12, 21, tzinfo=timezone.utc), "kind": "error", "error_type": "KeyError",
             "message": "'x'", "traceback": "Traceback (most recent call last): boom"},
            {"at": datetime(2026, 12, 21, 0, 1, tzinfo=timezone.utc), "kind": "job", "job_kind": "server_scan",
             "outcome": "retry"}])


def audit_client(actor: Actor) -> Any:
    import main
    from dependency_injector import providers

    trail = Trail()
    main.container.diagnosticsService.override(providers.Object(trail))
    client = TestClient(main.app, base_url="https://testserver", follow_redirects=False)
    client.cookies.set("session", session_cookie(session_for(actor)))
    return client, trail


def test_an_operator_finds_an_error_by_its_id_in_the_audit_page() -> None:
    import main

    client, trail = audit_client(OPERATOR)
    try:
        page = client.get(f"/audit/error?id={RID}")
        assert page.status_code == 200 and trail.asked == [RID]
        assert "KeyError" in page.text and "Traceback (most recent call last): boom" in page.text
        assert "Trabajo" in page.text and "se reintenta" in page.text and "server_scan" not in page.text
    finally:
        main.container.diagnosticsService.reset_override()


def test_the_search_page_offers_the_form_to_an_operator_and_refuses_an_editor() -> None:
    import main

    client, trail = audit_client(OPERATOR)
    try:
        form = client.get("/audit/error")
        assert form.status_code == 200 and 'action="/audit/error"' in form.text and trail.asked == []
        client, trail = audit_client(EDITOR)
        assert client.get(f"/audit/error?id={RID}").status_code == 403
    finally:
        main.container.diagnosticsService.reset_override()


class Exploding(Trail):
    async def error_find(self, request_id: str, actor: Actor) -> Any:
        raise RuntimeError(f"failed with token={SECRET}")


def test_a_panel_500_through_the_real_app_carries_the_csp_and_marks_its_notice() -> None:
    """Review of M2: the answer `RequestIdMiddleware` sends never passed through `SecurityHeadersMiddleware`. The
    notice is marked, so app.js swaps only the panel's own (never a proxy's HTML page)."""
    import main
    from dependency_injector import providers
    from src.library.web_security import CSP

    main.container.diagnosticsService.override(providers.Object(Exploding()))
    try:
        client = TestClient(main.app, base_url="https://testserver", follow_redirects=False,
                            raise_server_exceptions=False)
        client.cookies.set("session", session_cookie(session_for(OPERATOR)))
        for headers in (HTMX, {}):
            response = client.get(f"/audit/error?id={RID}", headers=headers)
            assert response.status_code == 500 and "RuntimeError" in response.text
            assert response.headers["Content-Security-Policy"] == CSP
            assert response.headers["Referrer-Policy"] == "same-origin"
            assert response.headers["X-Panel-Notice"] == "unexpected"
            assert SECRET not in response.text
    finally:
        main.container.diagnosticsService.reset_override()


def test_app_js_swaps_a_5xx_only_when_the_panel_marked_it() -> None:
    from pathlib import Path

    script = Path("src/web/static/app.js").read_text(encoding="utf-8")
    assert "getResponseHeader('X-Panel-Notice')" in script


def test_a_queued_job_s_answer_never_carries_a_traceback() -> None:
    """Review of M2: every 202 with a job goes through `accepted` (a catalog refresh answers the active job, which
    may be waiting to retry with its traceback); the traceback is read with `job_get`, by an operator."""
    from fastapi import Response

    from src.routers.v1.jobs import accepted

    job = accepted(failed("Traceback (most recent call last): boom"), Response())
    assert job.traceback is None and job.error_type == "RuntimeError"


class Resolving:
    """The modpack service at `modpack_resolve`: a catalog job waiting to retry, or a bug."""

    def __init__(self, raised: Exception) -> None:
        self.raised = raised

    async def resolve(self, bundle_id: str, actor: Actor) -> Any:
        raise self.raised


def v1_client(service: Any) -> Any:
    """/v1 as the lifespan mounts it, with its error handlers and the request id's 500, signed in as an editor."""
    import main
    from dependency_injector import providers
    from src.dependences import get_current_actor
    from src.exceptions import add_error_handlers
    from src.routers.v1 import include_routers_v1

    main.container.modpackService.override(providers.Object(service))
    app = FastAPI()
    add_error_handlers(app)
    include_routers_v1(app)
    app.dependency_overrides[get_current_actor] = lambda: EDITOR
    app.add_middleware(RequestIdMiddleware, error_response=main.error_response)
    return TestClient(app, base_url="https://testserver", follow_redirects=False, raise_server_exceptions=False)


PACK = "a" * 24


def test_resolve_s_202_never_carries_the_catalog_job_s_traceback() -> None:
    """Second review of M2: the route encoded the job before `accepted` stripped it."""
    import main
    from src.exceptions import CatalogPending

    job = failed("Traceback (most recent call last): boom").model_copy(update={"status": "queued", "active": True})
    try:
        response = v1_client(Resolving(CatalogPending(job=job))).post(f"/v1/modpack/{PACK}/resolve")
    finally:
        main.container.modpackService.reset_override()
    assert response.status_code == 202, response.text
    assert response.json()["traceback"] is None and response.headers["Location"] == f"/v1/job/{job.id}"


def test_a_v1_500_through_the_real_app_carries_the_csp() -> None:
    import main
    from src.library.web_security import CSP

    try:
        response = v1_client(Resolving(RuntimeError(f"token={SECRET}"))).post(f"/v1/modpack/{PACK}/resolve")
    finally:
        main.container.modpackService.reset_override()
    assert response.status_code == 500 and response.json()["error_type"] == "RuntimeError"
    assert response.headers["Content-Security-Policy"] == CSP and SECRET not in response.text


def test_the_plain_500_without_an_actor_carries_the_csp_too() -> None:
    from src.library.web_security import CSP

    response = crashing(None).get("/packs/boom")
    assert response.text == "Internal Server Error" and response.headers["Content-Security-Policy"] == CSP


def test_the_middleware_s_own_fallback_carries_the_csp() -> None:
    """When building the answer fails too, `RequestIdMiddleware` answers plain text: with the headers all the same."""
    from src.library.web_security import CSP

    app = FastAPI()

    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("boom")

    def broken(scope: Any, error: BaseException) -> Any:
        raise ValueError("the answer failed too")

    app.add_middleware(RequestIdMiddleware, error_response=broken)
    response = TestClient(app, raise_server_exceptions=False).get("/boom")
    assert response.status_code == 500 and response.headers["Content-Security-Policy"] == CSP
