"""The API's documentation behind authentication, and a schema written for code and AI tools (API keys plan, tasks 9
and 10; d-7985ee-747e35, d-7985ee-176d33, d-7985ee-e4db22).

FastAPI's own `/docs`, `/redoc` and `/openapi.json` are public; here they are off, and routes of `src/routers/v1/docs.py`
serve the docs page, its OAuth2 redirect, ReDoc (when `REDOCS_PATH` is set), the schema and `/llms.txt` only to a
session or an API key. Without a credential the JSON and the text answer 401 and a page goes to the login; with the
`API_KEYS` switch off, a key opens none of them (risk 4 of the plan). The schema's `operationId`s are short and unique,
it declares `HTTPBearer`, and every `operationId` that `/llms.txt` names exists in it."""
import re
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.middleware.sessions import SessionMiddleware

from src.exceptions import add_error_handlers
from src.library.auth import api_key as api_key_module
from src.routers.v1 import include_routers_v1
from src.routers.v1 import docs
from tests._actors import EDITOR, session_for
from tests._session import session_cookie
from tests.test_api_key_auth import INVALID, UNKNOWN_KEY, World, bearer, build_world

SECRET = "test-session-secret"
DOCS, REDOCS = "/docs", "/redoc"
PAGES = (DOCS, f"{DOCS}/oauth2-redirect", REDOCS)
TEXTS = ("/openapi.json", "/llms.txt")
ALL = (*PAGES, *TEXTS)
NOT_AUTHENTICATED = {"detail": "Not authenticated", "code": "not_authenticated"}
# The seven areas of a key (d-7985ee-949803, d-7985ee-8b8143), as `/llms.txt` names them.
AREAS = ("Modpacks", "Publish builds", "Notes", "Knowledge", "Global replacements", "Import", "Servers")
# A link to one operation in the docs page: Swagger UI's deep link, `#/<tag>/<operationId>`.
OPERATION_LINK = re.compile(r"\[([a-z0-9_]+)\]\(/docs#/([a-z]+)/([a-z0-9_]+)\)")


def build_app(redocs: str | None = REDOCS) -> FastAPI:
    """The app as `main` composes it, without the lifespan (MongoDB, OIDC): /v1, the docs and the session."""
    import main  # wires the dependency container

    app = FastAPI(title=main.app.title, docs_url=None, redoc_url=None, openapi_url=None,
                  generate_unique_id_function=docs.operation_id)
    add_error_handlers(app)
    app.add_middleware(SessionMiddleware, secret_key=SECRET)
    include_routers_v1(app)
    docs.include_docs(app, DOCS, redocs)
    return app


def client(app: FastAPI | None = None) -> TestClient:
    return TestClient(app or build_app(), base_url="https://testserver", follow_redirects=False)


def with_session(c: TestClient) -> TestClient:
    c.cookies.set("session", session_cookie(session_for(EDITOR), SECRET))
    return c


@pytest.fixture
def world(monkeypatch: pytest.MonkeyPatch) -> Iterator[World]:
    """Keys on, with the key service and users of `tests/test_api_key_auth.py` in the container."""
    yield from build_world(monkeypatch)


def schema() -> dict[str, Any]:
    return build_app().openapi()


def operations(spec: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    return [(method, path, op) for path, item in spec["paths"].items() for method, op in item.items()]


# Off in FastAPI, on in our routes.

def test_main_turns_off_fastapis_own_docs_and_names_operations_with_ours() -> None:
    import main

    assert (main.app.docs_url, main.app.redoc_url, main.app.openapi_url) == (None, None, None)
    assert main.app.router.generate_unique_id_function is docs.operation_id


def test_main_serves_the_docs_only_to_a_credential() -> None:
    """The real app, without its lifespan: the docs routes are mounted at import, like the panel."""
    import main

    c = client(main.app)
    page = c.get(main.DOCS_PATH)
    assert page.status_code == 303 and page.headers["location"] == f"/v1/login?redirect={main.DOCS_PATH}"
    for path in TEXTS:
        answer = c.get(path)
        assert (answer.status_code, answer.json()) == (401, NOT_AUTHENTICATED), path
    # REDOCS_PATH is not set in the tests: there is no ReDoc at all, not even FastAPI's.
    assert c.get(REDOCS).status_code == 404
    with_session(c)
    for path in (main.DOCS_PATH, *TEXTS):
        assert c.get(path).status_code == 200, path


# Without a credential.

@pytest.mark.parametrize("path", TEXTS)
def test_without_a_credential_the_schema_and_llms_txt_are_401(path: str) -> None:
    answer = client().get(path)
    assert (answer.status_code, answer.json()) == (401, NOT_AUTHENTICATED)
    assert answer.headers["WWW-Authenticate"] == "Bearer"


@pytest.mark.parametrize("path", PAGES)
def test_without_a_credential_a_docs_page_goes_to_the_login_and_comes_back(path: str) -> None:
    answer = client().get(path)
    assert answer.status_code == 303 and answer.headers["location"] == f"/v1/login?redirect={path}"
    # htmx cannot follow a redirect to another page: the panel's own 401 with HX-Redirect.
    htmx = client().get(path, headers={"HX-Request": "true"})
    assert htmx.status_code == 401 and htmx.headers["HX-Redirect"].startswith("/v1/login?redirect=")


def test_without_redocs_path_there_is_no_redoc() -> None:
    c = with_session(client(build_app(redocs=None)))
    assert c.get(REDOCS).status_code == 404
    assert c.get(DOCS).status_code == 200


# With a session or a key.

def test_with_a_session_every_doc_opens() -> None:
    c = with_session(client())
    answers = {path: c.get(path) for path in ALL}
    assert {path: a.status_code for path, a in answers.items()} == {path: 200 for path in ALL}
    page = answers[DOCS].text
    assert "/openapi.json" in page and f"{DOCS}/oauth2-redirect" in page
    assert "/openapi.json" in answers[REDOCS].text
    assert "/v1/modpack" in answers["/openapi.json"].json()["paths"]
    assert answers["/llms.txt"].headers["content-type"].startswith("text/plain")
    assert answers["/llms.txt"].text.startswith("# ")


def test_with_a_key_every_doc_opens(world: World) -> None:
    c = client()
    for path in ALL:
        assert c.get(path, headers=bearer(world.editor_key)).status_code == 200, path


def test_a_bad_key_is_401_also_on_a_page_even_with_a_session(world: World) -> None:
    """The header decides (d-7985ee-9118ec): a page does not send a bad key to the login, nor let the cookie win."""
    c = with_session(client())
    for path in ALL:
        answer = c.get(path, headers=bearer(UNKNOWN_KEY))
        assert (answer.status_code, answer.json()) == (401, INVALID), path


def test_with_keys_off_a_valid_key_opens_none_of_them(world: World, monkeypatch: pytest.MonkeyPatch) -> None:
    """Risk 4 of the plan (kill-switch-reaches-every-path): the key that opened them a moment ago is 401 on each."""
    c = client()
    assert c.get("/openapi.json", headers=bearer(world.editor_key)).status_code == 200
    monkeypatch.setattr(api_key_module, "API_KEYS", False)
    world.keys.lookups = 0
    for path in ALL:
        answer = c.get(path, headers=bearer(world.editor_key))
        assert (answer.status_code, answer.json()) == (401, INVALID), path
    assert world.keys.lookups == 0


# The schema.

def test_operation_ids_are_short_unique_and_readable() -> None:
    ids = [op["operationId"] for _, _, op in operations(schema())]
    assert len(ids) > 40
    assert len(ids) == len(set(ids)), sorted(i for i in ids if ids.count(i) > 1)
    long_or_odd = [i for i in ids if not re.fullmatch(r"[a-z][a-z0-9_]{2,39}", i) or "v1" in i.split("_")]
    assert long_or_odd == []


def test_an_operation_id_is_its_function_name_unless_renamed_to_tell_two_apart() -> None:
    """The rule is `route.name`; `OPERATION_IDS` renames only a name two routes share, and names existing routes."""
    spec = schema()
    ids = {op["operationId"] for _, _, op in operations(spec)}
    assert set(docs.OPERATION_IDS.values()) <= ids
    by_path = {(method.upper(), path): op["operationId"] for method, path, op in operations(spec)}
    assert by_path[("GET", "/v1/modpack")] == "bundle_find"
    assert by_path[("GET", "/v1/modpack/{id}/project")] == "project_find"
    assert by_path[("GET", "/v1/modrinth/project")] == "modrinth_project_find"


def test_the_schema_declares_http_bearer_on_every_operation() -> None:
    spec = schema()
    assert spec["components"]["securitySchemes"] == {"HTTPBearer": {"type": "http", "scheme": "bearer"}}
    unsecured = [(m, p) for m, p, op in operations(spec) if {"HTTPBearer": []} not in op.get("security", [])]
    assert unsecured == []


def test_the_schema_holds_only_v1_and_not_the_login_the_panel_or_the_docs() -> None:
    paths = set(schema()["paths"])
    assert paths and all(p.startswith("/v1/") for p in paths)
    assert not paths & {"/v1/login", "/v1/login/callback", "/v1/logout", *ALL}


# /llms.txt (llmstxt.org: an H1, a blockquote summary, then H2 sections of link lists).

def llms_text() -> str:
    return with_session(client()).get("/llms.txt").text


def test_llms_txt_follows_the_llmstxt_format() -> None:
    lines = llms_text().splitlines()
    assert lines[0].startswith("# ") and not lines[1].strip()
    assert lines[2].startswith("> ")
    sections = [line[3:] for line in lines if line.startswith("## ")]
    assert "Workflow" in sections and "Only in the panel" in sections
    # H1 is used once; H2 sections hold lists of links.
    assert sum(line.startswith("# ") for line in lines) == 1
    assert len(OPERATION_LINK.findall(llms_text())) >= 20


def test_llms_txt_names_the_workflow_and_the_seven_areas() -> None:
    text = llms_text()
    for area in AREAS:
        assert re.search(rf"^### {re.escape(area)}\b", text, re.MULTILINE), area
    for step in ("bundle_find", "bundle_get", "modpack_resolve", "project_add", "build_create", "job_get"):
        workflow = text.split("## Workflow", 1)[1].split("\n## ", 1)[0]
        assert f"[{step}]" in workflow, step
    assert "Authorization: Bearer" in text and '"code"' in text


def test_every_operation_llms_txt_names_exists_with_its_tag() -> None:
    by_id = {op["operationId"]: op["tags"][0] for _, _, op in operations(schema())}
    links = OPERATION_LINK.findall(llms_text())
    assert links
    wrong = [(name, tag, op) for name, tag, op in links if name != op or by_id.get(op) != tag]
    assert wrong == []


def test_llms_txt_links_follow_docs_path() -> None:
    """A different DOCS_PATH moves the links with it: they point where the docs page is."""
    app = FastAPI(generate_unique_id_function=docs.operation_id)
    add_error_handlers(app)
    app.add_middleware(SessionMiddleware, secret_key=SECRET)
    docs.include_docs(app, "/api-docs", None)
    text = with_session(client(app)).get("/llms.txt").text
    assert "](/api-docs#/modpack/bundle_find)" in text and "](/docs#" not in text


def test_the_csp_exemption_names_exactly_the_docs_routes() -> None:
    assert docs.csp_exempt_paths("/docs", None) == ("/docs", "/docs/oauth2-redirect", "/openapi.json")
    assert docs.csp_exempt_paths("/docs", "/redoc") == ("/docs", "/docs/oauth2-redirect", "/openapi.json", "/redoc")
