"""The API's documentation behind authentication, and a schema written for code and AI tools (API keys plan, tasks 9
and 10; d-7985ee-747e35, d-7985ee-176d33, d-7985ee-e4db22).

FastAPI's own `/docs`, `/redoc` and `/openapi.json` are public; here they are off, and routes of `src/routers/v1/docs.py`
serve the docs page, its OAuth2 redirect, ReDoc (when `REDOCS_PATH` is set), the schema and `/llms.txt` only to a
session or an API key. Without a credential the JSON and the text answer 401 and a page goes to the login; with the
`API_KEYS` switch off, a key opens none of them (risk 4 of the plan). The schema's `operationId`s are short and unique,
it declares `HTTPBearer`, and every `operationId` that `/llms.txt` names exists in it.

Every operation of `/v1` is documented for whoever writes a client (task 9, second half): a description of several
sentences whose «Needs …» sentence names the area and level a key needs, read from `KEY_METHODS` and not from a list
here; a success schema; each error it documents with the `{detail, code}` body (d-7985ee-ca8f3c); an example on every
JSON body, which the route itself accepts; and every tag described. A `response_model` filters what it does not
declare, so one route per area is sent through a double and must answer exactly what it answered without one."""
import json
import re
from pathlib import Path
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

import pytest
from beanie import PydanticObjectId
from dependency_injector import providers
from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.routing import APIRoute, RouteContext, iter_route_contexts
from fastapi.testclient import TestClient
from pydantic import BaseModel, TypeAdapter
from starlette.middleware.sessions import SessionMiddleware

from src.exceptions import add_error_handlers
from src.library.auth import api_key as api_key_module
from src.routers.v1 import include_routers_v1
from src.routers.v1 import docs
from tests._actors import EDITOR, session_for
from tests._session import session_cookie
from tests.test_api_key_auth import INVALID, UNKNOWN_KEY, World, bearer, build_world
from tests.test_routes_key_scopes import service_calls

SECRET = "test-session-secret"
DOCS, REDOCS = "/docs", "/redoc"
PAGES = (DOCS, f"{DOCS}/oauth2-redirect", REDOCS)
TEXTS = ("/openapi.json", "/llms.txt")
ALL = (*PAGES, *TEXTS)
NOT_AUTHENTICATED = {"detail": "Not authenticated", "code": "not_authenticated"}
# The seven areas of a key (d-7985ee-949803, d-7985ee-8b8143), as `/llms.txt` names them.
AREAS = ("Modpacks", "Publish builds", "Notes", "Knowledge", "Global replacements", "Import", "Servers")
# A link to one operation: its markdown page, `/docs/op/<operationId>.md` (T11, d-7985ee-20ac69).
OPERATION_LINK = re.compile(r"\[([a-z0-9_]+)\]\(/docs/op/([a-z0-9_]+)\.md\)")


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
        # With main's middleware the body also carries the request id (d-7985ee-4a7337).
        body = answer.json()
        assert (answer.status_code, body.pop("request_id", None)) == (401, answer.headers["X-Request-ID"]), path
        assert body == NOT_AUTHENTICATED, path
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
    schemes = spec["components"]["securitySchemes"]
    assert set(schemes) == {"HTTPBearer"}
    assert {k: v for k, v in schemes["HTTPBearer"].items() if k != "description"} == {"type": "http",
                                                                                      "scheme": "bearer"}
    # T16: the scheme says what the key is, and how a 403 names what it lacks.
    described = " ".join(schemes["HTTPBearer"].get("description", "").split())
    for said in ("Authorization: Bearer", "insufficient_scope", "WWW-Authenticate", 'scope="modpacks:edit"'):
        assert said in described, said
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


def test_llms_txt_names_the_reads_and_pins_of_task_11_under_modpacks() -> None:
    """N1 to N8 of the inventory: a tool learns of them from `/llms.txt`, in the area they need."""
    modpacks = llms_text().split("### Modpacks", 1)[1].split("\n### ", 1)[0]
    for op in ("mod_list", "project_versions", "resolution_get", "update_check_latest", "bundle_audit", "pin_set",
               "pin_unset"):
        assert f"[{op}](/docs/op/{op}.md)" in modpacks, op


def test_every_operation_llms_txt_names_exists_with_its_tag() -> None:
    by_id = {op["operationId"]: op["tags"][0] for _, _, op in operations(schema())}
    links = OPERATION_LINK.findall(llms_text())
    assert links
    wrong = [(name, op) for name, op in links if name != op or op not in by_id]
    assert wrong == []


def test_llms_txt_links_follow_docs_path() -> None:
    """A different DOCS_PATH moves the links with it: they point where the docs page is."""
    app = FastAPI(generate_unique_id_function=docs.operation_id)
    add_error_handlers(app)
    app.add_middleware(SessionMiddleware, secret_key=SECRET)
    docs.include_docs(app, "/api-docs", None)
    text = with_session(client(app)).get("/llms.txt").text
    assert "](/api-docs/op/bundle_find.md)" in text and "](/docs/" not in text


def test_the_csp_exemption_names_exactly_the_docs_routes() -> None:
    assert docs.csp_exempt_paths("/docs", None) == ("/docs", "/docs/oauth2-redirect", "/openapi.json")
    assert docs.csp_exempt_paths("/docs", "/redoc") == ("/docs", "/docs/oauth2-redirect", "/openapi.json", "/redoc")


# Each operation documented (task 9, second half).

SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z`«(])")
# The sentence of a description that says what a caller needs: a session, or a key with an area and a level.
NEEDS = re.compile(r"\bNeeds\b[^.]*\.")


def sentences(text: str) -> list[str]:
    return [s for s in SENTENCE_END.split(" ".join(text.split())) if s.strip()]


def by_operation_id() -> dict[str, dict[str, Any]]:
    return {op["operationId"]: op for _, _, op in operations(schema())}


def route_contexts() -> dict[str, RouteContext]:
    """Each operation of the schema with its route, to read what its endpoint calls and what its body takes."""
    ids = set(by_operation_id())
    found = {}
    for context in iter_route_contexts(build_app().routes):
        route = context.original_route
        if isinstance(route, APIRoute) and docs.operation_id(route) in ids:
            found[docs.operation_id(route)] = context
    assert set(found) == ids
    return found


def resolve(spec: dict[str, Any], node: dict[str, Any]) -> dict[str, Any]:
    while "$ref" in node:
        node = spec["components"]["schemas"][node["$ref"].rsplit("/", 1)[1]]
    return node


RESPONSE_REF = "#/components/responses/"


def answers(spec: dict[str, Any], op: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """An operation's responses, each shared one (`$ref` to `components/responses`) read where it lives."""
    return {status: spec["components"]["responses"][answer["$ref"].removeprefix(RESPONSE_REF)]
            if "$ref" in answer else answer for status, answer in op["responses"].items()}


# i-7985ee-661163: an error answer several operations give word for word is written once.

def test_an_error_answer_repeated_word_for_word_is_one_shared_response() -> None:
    """Each error answer that two operations or more give the same lives once in `components/responses`, and they
    point to it; one that only its operation gives (its own description of a 403, say) stays in place. Every
    reference resolves, and no shared answer is left unused."""
    spec = schema()
    shared = spec["components"].get("responses", {})
    inline: dict[str, list[str]] = {}
    used: set[str] = set()
    for _, _, op in operations(spec):
        for status, answer in op["responses"].items():
            if "$ref" in answer:
                assert answer["$ref"].startswith(RESPONSE_REF) and set(answer) == {"$ref"}, answer
                name = answer["$ref"].removeprefix(RESPONSE_REF)
                assert name in shared, name
                used.add(name)
            elif status[0] in "45":
                inline.setdefault(json.dumps(answer, sort_keys=True), []).append(f"{op['operationId']} {status}")
    assert {key: ops for key, ops in inline.items() if len(ops) > 1} == {}
    assert used == set(shared)
    assert {"Unauthorized", "RateLimited", "NotFound"} <= used
    assert all(re.fullmatch(r"[A-Z][A-Za-z]+[0-9]*", name) for name in shared), sorted(shared)
    # Each kept as FastAPI declared it, its description first, not with its keys sorted (review of e99665c).
    assert all(next(iter(answer)) == "description" for answer in shared.values())


def test_two_statuses_with_the_same_words_are_two_shared_answers() -> None:
    from src.routers.v1.openapi import share_errors

    same = {"description": "Same words.", "content": {"application/json": {"example": {"code": "x"}}}}
    spec = {"paths": {f"/{n}": {"get": {"responses": {"403": dict(same), "404": dict(same)}}} for n in "ab"}}
    share_errors(spec)
    assert len(spec["components"]["responses"]) == 2
    refs = spec["paths"]["/a"]["get"]["responses"]
    assert refs["403"] != refs["404"]


def test_every_operation_has_a_description_of_several_sentences() -> None:
    ops = by_operation_id()
    # T18: three sentences at least (what it does, what a key needs, what it does not change or how to repeat it).
    short = {i: op.get("description", "") for i, op in ops.items() if len(sentences(op.get("description", ""))) < 3}
    assert short == {}, sorted(short)
    assert len(ops) > 40


def test_every_operation_declares_what_it_answers_on_success() -> None:
    """A JSON success with a schema (a `response_model`), a non-JSON content declared with its own schema (the
    .mrpack), or a 204 without a body: never FastAPI's empty `{}` of a route that returns whatever it returns."""
    undeclared = []
    for op_id, op in by_operation_id().items():
        ok = False
        for status, response in op["responses"].items():
            if not status.startswith("2"):
                continue
            content = response.get("content", {})
            ok |= status == "204" and not content
            ok |= any(media.get("schema") not in (None, {}) for media in content.values())
        if not ok:
            undeclared.append(op_id)
    assert undeclared == []


def test_every_documented_error_answers_detail_and_code() -> None:
    """d-7985ee-ca8f3c: also the 422 of a request FastAPI refuses (`invalid_request`), which FastAPI's default
    `HTTPValidationError` would document without `code`. Every operation documents its 401."""
    spec = schema()
    wrong, without_401 = [], []
    for _, _, op in operations(spec):
        errors = {s: r for s, r in answers(spec, op).items() if s[0] in "45"}
        if "401" not in errors:
            without_401.append(op["operationId"])
        for status, response in errors.items():
            body = response.get("content", {}).get("application/json", {}).get("schema")
            shape = resolve(spec, body) if body else {}
            if not {"detail", "code"} <= set(shape.get("properties", {})) or \
                    not {"detail", "code"} <= set(shape.get("required", [])):
                wrong.append((op["operationId"], status))
    assert wrong == []
    assert without_401 == []


def test_every_tag_in_use_is_described_and_none_is_stale() -> None:
    import main
    from src.routers.v1 import tags_metadata

    names = [tag["name"] for tag in tags_metadata]
    assert len(names) == len(set(names))
    used = {tag for _, _, op in operations(schema()) for tag in op.get("tags", [])}
    assert used == set(names)
    assert all(len(sentences(tag["description"])) >= 2 for tag in tags_metadata), names
    assert main.app.openapi_tags is tags_metadata


def test_each_description_names_the_area_and_level_a_key_needs() -> None:
    """The «Needs …» sentence names exactly the areas `KEY_METHODS` gives the methods the endpoint calls, with the
    level; an operator's or a closed action says that only a key marked as operator reaches it (d-7985ee-734fba); a
    route no method marks takes any key."""
    from src.library.auth.roles import OPERATOR_METHODS
    from src.library.auth.scopes import AREA_NAMES, KEY_METHODS

    ops = by_operation_id()
    wrong: dict[str, str] = {}
    for op_id, context in route_contexts().items():
        found = NEEDS.findall(" ".join(ops[op_id].get("description", "").split()))
        if len(found) != 1:
            wrong[op_id] = f"{len(found)} «Needs» sentences"
            continue
        needs = found[0]
        named = {name for name in AREA_NAMES.values() if name in needs}
        calls = service_calls(context.endpoint)
        rules = [KEY_METHODS[c] for c in calls if c in KEY_METHODS]
        if any(c in OPERATOR_METHODS for c in calls):
            if "operator role" not in needs or "marked as operator" not in needs or named:
                wrong[op_id] = needs
        elif any(rule.level is None for rule in rules):
            if "marked as operator" not in needs or "no other API key" not in needs or named:
                wrong[op_id] = needs
        elif rules:
            areas = {AREA_NAMES[a] for rule in rules for a in rule.areas}
            levels = {rule.level for rule in rules if rule.level}
            if named != areas or not all(re.search(rf"\b{level}\b", needs) for level in levels):
                wrong[op_id] = f"{needs} (expected {sorted(areas)} at {sorted(levels)})"
        elif "any API key" not in needs or named:
            wrong[op_id] = needs
    assert wrong == {}


def test_every_json_body_has_an_example_the_route_accepts() -> None:
    """An example is what a reader copies: it must validate against the body the route takes, and a model's example
    names only fields the model has (an unknown one is ignored, so a typo in it would still validate)."""
    ops = by_operation_id()
    examined, wrong = 0, []
    for op_id, context in route_contexts().items():
        bodies = context.dependant.body_params
        if not bodies:
            continue
        assert len(bodies) == 1, op_id
        annotation = bodies[0].field_info.annotation
        examined += 1
        examples = ops[op_id]["requestBody"]["content"]["application/json"].get("examples", {})
        if not examples:
            wrong.append((op_id, "no example"))
        for name, example in examples.items():
            value = example["value"]
            try:
                TypeAdapter(annotation).validate_python(value)
            except ValueError as error:
                wrong.append((op_id, f"{name}: {error}"))
            if isinstance(annotation, type) and issubclass(annotation, BaseModel):
                known = {field.alias or field_name for field_name, field in annotation.model_fields.items()}
                if set(value) - known:
                    wrong.append((op_id, f"{name}: unknown fields {sorted(set(value) - known)}"))
    assert wrong == []
    assert examined >= 13


# A response_model filters what it does not declare: the body of one route per area, through a double, is the one
# FastAPI wrote without a model (`jsonable_encoder` of what the service returned).

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)


def _samples() -> list[tuple[str, str, str, str, Any]]:
    """(area, provider, method, path, what the service returns), with every field the models have filled."""
    from src.library.paging import Page
    from src.library.scan import LocalFile
    from src.model.jobs import Job
    from src.model.modpack import ModpackBundle, PackProject, ProjectOrigin
    from src.model.modpack.known_issue import IssueSide, KnownIssue
    from src.model.modpack.note import VersionNote
    from src.model.pterodactyl import PterodactylServer
    from src.model.users.internal import UsersInternal, UsersProviderAuthentik
    from src.model.utils import MinecraftLoaders

    bundle = ModpackBundle.model_construct(
        id=PydanticObjectId("a" * 24), name="Survival", description="Our server", version="1.21.1",
        loader=MinecraftLoaders.fabric, loader_version="0.16.9",
        projects=[PackProject(project_id="AANobbMI", origin=ProjectOrigin.admin)],
        local_files=[LocalFile(filename="private.jar", sha512="f" * 128, sha1="e" * 40, size=1024)],
        pins={"AANobbMI": "Yp8wLY1P"}, replacements={"P7dR8mSH": None}, server_decisions={"AANobbMI": True},
        channel_exceptions={"AANobbMI": "beta"}, secondary_loaders=["connector"], latest_build=3,
        recommended_build=2, modrinth_checked_at=NOW)
    job = Job.model_construct(id=PydanticObjectId("b" * 24), kind="build_create", key="build:" + "a" * 24,
                              payload={"bundle_id": "a" * 24}, status="queued", created_at=NOW, updated_at=NOW)
    note = VersionNote.model_construct(id=PydanticObjectId("c" * 24), bundle_id="a" * 24, build_number=2,
                                       verdict="fails", text="Crashes on start", error="[masked]",
                                       author=EDITOR.ref(), at=NOW, rev=1, key="n1", archived=False, previous=[])
    issue = KnownIssue.model_construct(id=PydanticObjectId("d" * 24), a=IssueSide(project_id="AANobbMI", title="Sodium"),
                                       b=None, status="suspected", summary="Black screen", note_ids=["c" * 24],
                                       seen_in=["a" * 24], also_game_versions=[], author=EDITOR.ref(), at=NOW,
                                       updated_at=NOW, rev=0, key="k1", game_version="1.21.1", loader="fabric")
    server = PterodactylServer.model_construct(id=PydanticObjectId("e" * 24), identifier="1a2b3c4d", internal_id=7,
                                               uuid="1a2b3c4d-0000", name="Survival", node="node-1", description="",
                                               status=None, is_suspended=False, is_installing=False,
                                               is_transferring=False, bundle_id="a" * 24)
    user = UsersInternal.model_construct(id=PydanticObjectId("f" * 24), email="ed@idp.test", name="Eddie",
                                         provider=UsersProviderAuthentik(iss=EDITOR.iss, sub=EDITOR.sub, name="Eddie",
                                                                         email="ed@idp.test", email_verified=True),
                                         groups=["modpack-admins"], last_login_at=NOW)
    pack = "a" * 24
    return [
        ("Modpacks", "modpackService", "GET", f"/v1/modpack/{pack}", bundle),
        # A list that grows answers a page (T12): the list of its items, as JSON.
        ("Modpacks", "modpackService", "GET", "/v1/modpack", Page([bundle])),
        ("Publish builds", "modpackService", "POST", f"/v1/modpack/{pack}/build", job),
        ("Notes", "noteService", "GET", f"/v1/note/{'c' * 24}", note),
        ("Knowledge", "knowledgeService", "GET", f"/v1/knowledge/{'d' * 24}", issue),
        ("Global replacements", "modpackService", "DELETE", "/v1/replacement/P7dR8mSH", True),
        ("Import", "modpackImportService", "POST", "/v1/modpack/import/modrinth?ref=fabulously-optimized", job),
        ("Servers", "pterodactylService", "GET", f"/v1/server/{'e' * 24}", server),
        ("Servers", "pterodactylService", "GET", "/v1/server", [server]),
        ("any", "usersService", "GET", "/v1/users/me", user),
    ]


class Returns:
    """A service whose every method answers `value`."""

    def __init__(self, value: Any) -> None:
        self.value = value

    def __getattr__(self, name: str) -> Any:
        async def method(*args: Any, **kwargs: Any) -> Any:
            return self.value
        return method


@pytest.mark.parametrize("area,provider,method,path,value", _samples(), ids=lambda v: v if isinstance(v, str) else "")
def test_a_response_model_leaves_the_body_unchanged(area: str, provider: str, method: str, path: str,
                                                   value: Any) -> None:
    import main
    from src.dependences import get_current_actor, get_current_user

    app = FastAPI()
    include_routers_v1(app)
    app.dependency_overrides[get_current_actor] = lambda: EDITOR
    app.dependency_overrides[get_current_user] = lambda: value
    getattr(main.container, provider).override(providers.Object(Returns(value)))
    try:
        answer = TestClient(app, base_url="https://testserver").request(method, path)
    finally:
        getattr(main.container, provider).reset_override()
    assert answer.status_code < 300, answer.text
    assert answer.json() == jsonable_encoder(value)


def test_llms_txt_names_the_dangerous_actions_code() -> None:
    """A dangerous action with a key answers 403 `dangerous_action` (d-7985ee-f37029), and `/llms.txt` says so: it
    said `insufficient_scope`, and a client branching on it would have asked for a wider key that does not help."""
    text = (Path(__file__).resolve().parent.parent / "src" / "web" / "llms.md").read_text()
    assert "Those answer 403 `dangerous_action`" in text


# An unknown field in a body is refused, never ignored (T5 of d-7985ee-f3ccd6): `{"pinz": …}` sent to a PATCH answered
# 200 with nothing changed, and the client believed the pin was set.

def _objects(spec: dict[str, Any], node: Any, where: str, seen: set[str]) -> Iterator[tuple[str, dict[str, Any]]]:
    """Every object schema with named properties under `node`, nested ones included, each component once."""
    if not isinstance(node, dict):
        return
    if "$ref" in node:
        name = node["$ref"].rsplit("/", 1)[1]
        if name in seen:
            return
        seen.add(name)
        yield from _objects(spec, spec["components"]["schemas"][name], name, seen)
        return
    if "properties" in node:
        yield where, node
        for field, child in node["properties"].items():
            yield from _objects(spec, child, f"{where}.{field}", seen)
    for key in ("items", "additionalProperties"):
        yield from _objects(spec, node.get(key), where, seen)
    for key in ("anyOf", "oneOf", "allOf"):
        for child in node.get(key, []):
            yield from _objects(spec, child, where, seen)


def test_every_json_body_declares_additional_properties_false() -> None:
    """Each object a JSON body takes, nested ones included, says `additionalProperties: false`: the schema tells a
    client what the route does with a field it does not know (refuse it)."""
    spec = schema()
    bodies, objects, wrong = 0, 0, []
    for op_id, op in by_operation_id().items():
        body = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
        if body is None:
            continue
        bodies += 1
        for where, node in _objects(spec, body, op_id, set()):
            objects += 1
            if node.get("additionalProperties") is not False:
                wrong.append(where)
    assert wrong == []
    assert bodies >= 14 and objects >= 13  # the 10 body models, SideInput and the body's NoteTarget; 4 lists of ids


def test_every_body_model_refuses_an_unknown_field_by_name() -> None:
    """The model of each JSON body refuses its own example with one field more, and the error names that field."""
    from pydantic import ValidationError

    examined, wrong = 0, list[tuple[str, Any]]()
    for op_id, context in route_contexts().items():
        bodies = context.dependant.body_params
        annotation = bodies[0].field_info.annotation if bodies else None
        if not (isinstance(annotation, type) and issubclass(annotation, BaseModel)):
            continue
        examined += 1
        example = next(iter(by_operation_id()[op_id]["requestBody"]["content"]["application/json"]["examples"].values()))
        try:
            annotation.model_validate({**example["value"], "pinz": {"AANobbMI": "mc1.21.1-0.6.0"}})
        except ValidationError as error:
            found = [(e["type"], e["loc"]) for e in error.errors()]
            if found != [("extra_forbidden", ("pinz",))]:
                wrong.append((op_id, found))
        else:
            wrong.append((op_id, "accepted"))
    assert wrong == []
    assert examined == 10


# The limit of a key, documented everywhere it applies (T3 of the AI-ready research, d-7985ee-bba5b4).

def test_every_operation_documents_429_rate_limited_with_retry_after() -> None:
    """A key's 120 requests a minute hold on every operation, so every operation says what its 429 is and declares
    the header that says how long to wait: a client reads the schema, not the limiter."""
    missing = []
    spec = schema()
    for _, _, op in operations(spec):
        answer = answers(spec, op).get("429")
        if answer is None:
            missing.append((op["operationId"], "no 429"))
            continue
        if "`rate_limited`" not in answer["description"] or "Retry-After" not in answer["description"]:
            missing.append((op["operationId"], "429 does not name rate_limited and Retry-After"))
        header = answer.get("headers", {}).get("Retry-After")
        if not header or header.get("schema") != {"type": "integer", "minimum": 1} or not header.get("description"):
            missing.append((op["operationId"], f"Retry-After header: {header}"))
    assert missing == []


# Long work: the 202, where to follow it, and the job's states (T4).

JOB_ID = "b" * 24
PACK, SERVER = "a" * 24, "e" * 24
# Every operation that answers 202 with a job: (operationId, service provider, path, multipart upload).
ACCEPTED: list[tuple[str, str, str, bool]] = [
    ("server_import", "pterodactylService", f"/v1/server/{SERVER}/import", False),
    ("server_update_build", "updateService", f"/v1/server/{SERVER}/update", False),
    ("server_rollback", "updateService", f"/v1/server/{SERVER}/rollback?update={JOB_ID}&mode=A", False),
    ("server_scan", "jobService", f"/v1/server/{SERVER}/scan", False),
    ("server_scan_job", "jobService", f"/v1/server/{SERVER}/scan/job", False),
    ("build_create", "modpackService", f"/v1/modpack/{PACK}/build", False),
    ("modpack_catalog", "modpackService", f"/v1/modpack/{PACK}/catalog", False),
    ("modpack_resolve", "modpackService", f"/v1/modpack/{PACK}/resolve", False),
    ("modpack_import_modrinth", "modpackImportService", "/v1/modpack/import/modrinth?ref=fabulously-optimized", False),
    ("modpack_import_mrpack", "modpackImportService", "/v1/modpack/import/mrpack", True),
    ("modpack_import_curseforge_code", "modpackImportService", "/v1/modpack/import/curseforge?code=AbCdEfGh", False),
]


def queued_job() -> Any:
    from src.model.jobs import Job

    return Job.model_construct(id=PydanticObjectId(JOB_ID), kind="build_create", key=f"build:{PACK}",
                               payload={"bundle_id": PACK}, status="queued", created_at=NOW, updated_at=NOW)


class PendsOnTheCatalog(Returns):
    """`resolve` raises `CatalogPending` with the catalog job, as the service does when the catalog lacks something."""

    def __getattr__(self, name: str) -> Any:
        from src.exceptions import CatalogPending

        async def method(*args: Any, **kwargs: Any) -> Any:
            raise CatalogPending(self.value)
        return method


def test_the_operations_that_answer_202_are_these_and_declare_location() -> None:
    """The list below is every 202 of the schema, so a new one cannot skip the route test; each documents the
    `Location` header that names its job."""
    spec = schema()
    accepted = {op["operationId"]: op["responses"]["202"] for _, _, op in operations(spec) if "202" in op["responses"]}
    assert sorted(accepted) == sorted(op_id for op_id, *_ in ACCEPTED)
    wrong = {}
    for op_id, answer in accepted.items():
        location = answer.get("headers", {}).get("Location", {})
        if location.get("schema", {}).get("type") != "string" or "/v1/job/" not in location.get("description", ""):
            wrong[op_id] = location
        body = answer.get("content", {}).get("application/json", {}).get("schema", {})
        if resolve(spec, body).get("title") != "Job":
            wrong[op_id] = body
    assert wrong == {}


@pytest.mark.parametrize("op_id,provider,path,upload", ACCEPTED, ids=[a[0] for a in ACCEPTED])
def test_a_202_says_where_to_follow_its_job(op_id: str, provider: str, path: str, upload: bool) -> None:
    """RFC 9110 §15.3.3: the 202 points at a status monitor. `Location: /v1/job/{id}`, the `job_get` of the job in
    the body, so a client follows it without building the path."""
    import main
    from src.dependences import get_current_actor

    job = queued_job()
    app = FastAPI()
    add_error_handlers(app)
    include_routers_v1(app)
    app.dependency_overrides[get_current_actor] = lambda: EDITOR
    double = PendsOnTheCatalog(job) if op_id == "modpack_resolve" else Returns(job)
    getattr(main.container, provider).override(providers.Object(double))
    try:
        files = {"archivo": ("pack.mrpack", b"PK data", "application/zip")} if upload else None
        answer = TestClient(app, base_url="https://testserver").post(path, files=files)
    finally:
        getattr(main.container, provider).reset_override()
    assert answer.status_code == 202, answer.text
    assert answer.headers.get("Location") == f"/v1/job/{JOB_ID}"
    assert answer.json()["_id"] == JOB_ID


JOB_STATES = ["queued", "running", "done", "failed"]


def test_a_jobs_status_is_an_enum_of_its_four_states() -> None:
    """The values `src/database/jobs.py` writes: queued when asked, running while claimed, done or failed when it
    ends (a retry puts it back to queued). An enum, so a client knows the final states without reading prose."""
    from src.model.jobs import JOB_FINAL_STATES, Job

    status = resolve(schema(), schema()["components"]["schemas"]["Job"])["properties"]["status"]
    assert status.get("enum") == JOB_STATES
    assert Job.model_fields["status"].default == "queued"
    assert JOB_FINAL_STATES == ("done", "failed")


# /llms.txt tells a client what the schema cannot: the workflow around errors, limits and jobs (T1, T17).

def llms_section(title: str) -> str:
    """One H2 section of `/llms.txt`, its lines joined: a phrase may wrap."""
    text = llms_text()
    assert f"\n## {title}\n" in text, title
    return " ".join(text.split(f"\n## {title}\n", 1)[1].split("\n## ", 1)[0].split())


def error_codes() -> set[str]:
    """Every `code` the API can answer: each status's, each error class's own in `src/exceptions.py` and of the
    error classes elsewhere (the key limit), a refused validation's, and the same-origin check's."""
    import src.exceptions as exceptions
    from src.library.auth.rate import KeyRateLimited

    codes = set(exceptions.STATUS_CODES.values()) | {exceptions.INVALID_REQUEST, "cross_origin"}
    for value in [*vars(exceptions).values(), KeyRateLimited]:
        own = getattr(value, "code", None) if isinstance(value, type) and issubclass(value, exceptions.HTTPException) \
            else None
        if isinstance(own, str) and own != "error":
            codes.add(own)
    return codes


def test_llms_txt_says_what_to_do_for_every_error_code() -> None:
    errors_section = llms_section("Errors")
    codes = error_codes()
    assert {"build_blocked", "catalog_pending", "rate_limited", "dangerous_action", "upstream_error"} <= codes
    missing = sorted(code for code in codes if f"`{code}`" not in errors_section)
    assert missing == []


def test_llms_txt_names_the_id_field_as_the_api_writes_it() -> None:
    """Every document answers its id as `_id` (`test_a_202_says_where_to_follow_its_job` reads it); the guide said
    `id`, and a client looking for it found nothing."""
    text = llms_text()
    assert "`_id`" in text
    assert not re.search(r"(?<![_\w])`id`", text)


def test_llms_txt_tells_how_to_follow_a_job() -> None:
    jobs = llms_section("Jobs")
    for state in JOB_STATES:
        assert f"`{state}`" in jobs, state
    assert "Location" in jobs and "/v1/job/" in jobs
    assert re.search(r"every \d+ (to \d+ )?seconds", jobs)


def test_llms_txt_states_the_rate_limit() -> None:
    from src.library.auth.rate import KEY_REQUESTS_PER_MINUTE

    limits = llms_section("Limits")
    assert f"{KEY_REQUESTS_PER_MINUTE} requests a minute" in limits
    assert "`rate_limited`" in limits and "Retry-After" in limits


# T12 (d-7985ee-3560bf): the lists that grow, read by pages; and the small, bounded ones, answered whole. A new GET
# that answers a list goes in one of the two, so none grows without pages unnoticed (tests/test_v1_pagination.py).
PAGINATED_LISTS = {"bundle_find", "build_find", "note_find", "knowledge_find", "modrinth_project_find"}
WHOLE_LISTS = {
    "project_find",  # a modpack's own mods: as many as it has, and `mod_list` reads them all anyway
    "project_versions",  # one mod's versions for the modpack's target
    "replacement_find",  # the global replacement rules, written by hand
    "server_find", "server_external",  # the servers registered here, and those the game panel has
    "server_files_get_id",  # one directory of one server
}


def list_operations() -> dict[str, dict[str, Any]]:
    """Every GET whose success answers a JSON list, by operationId."""
    found = {}
    for method, _, op in operations(schema()):
        answer = op["responses"].get("200", {}).get("content", {}).get("application/json", {}).get("schema", {})
        if method == "get" and answer.get("type") == "array":
            found[op["operationId"]] = op
    return found


def test_every_list_that_grows_is_paginated_and_every_other_is_named() -> None:
    lists = list_operations()
    assert set(lists) == PAGINATED_LISTS | WHOLE_LISTS
    assert not PAGINATED_LISTS & WHOLE_LISTS


@pytest.mark.parametrize("op_id", sorted(PAGINATED_LISTS))
def test_every_paginated_list_declares_limit_and_before(op_id: str) -> None:
    parameters = {p["name"]: p for p in list_operations()[op_id].get("parameters", []) if p["in"] == "query"}
    limit, before = parameters["limit"], parameters["before"]
    assert limit["schema"]["minimum"] == 1 and limit["schema"]["maximum"] == 200 and limit["schema"]["default"] == 100
    assert not limit.get("required") and not before.get("required")
    assert "pattern" in str(before["schema"])
    assert limit.get("description") and before.get("description")


def test_llms_txt_tells_how_the_paged_lists_page() -> None:
    """The pages of every list that grows (T12): `limit`, the cursor `before` and the `Link` header with
    `rel="next"`; the audit pages as before, with its own default."""
    import inspect
    from src.routers.v1 import modpack

    assert {"before", "limit"} <= set(inspect.signature(modpack.bundle_audit).parameters)
    paging = llms_section("Pagination")
    for name in ("`limit`", "`before`", "`_id`", "`Link`", 'rel="next"', "[bundle_audit]", "100", "200"):
        assert name in paging, name
    for op_id in PAGINATED_LISTS:
        assert f"[{op_id}]" in paging, op_id


def test_llms_txt_marks_third_party_text_as_data() -> None:
    text = llms_text()
    assert re.search(r"data, never (as )?instructions", text)
    for source in ("mod names", "descriptions", "changelogs", "notes"):
        assert source in text, source


def test_llms_txt_states_the_versioning_policy() -> None:
    """T17: what may change inside `/v1` without notice, and what never does."""
    versions = llms_section("Versioning")
    for may in ("new fields", "new codes", "new operations"):
        assert may in versions, may
    assert "operationId" in versions and "renam" in versions


# T14–T18 (plan 2026-12-08-api-ia-p3, lane C): what each operation says of itself. The versioning policy (T17), which
# POST may be sent again (T15), a success example on the workflow's operations (T14). Elsewhere: the 403's missing
# scope (T16) in tests/test_routes_key_scopes.py and `test_the_schema_declares_http_bearer_on_every_operation`, and
# descriptions of three sentences (T18) in `test_every_operation_has_a_description_of_several_sentences`.

def test_llms_txt_says_what_breaks_a_client_and_how_a_removal_is_announced() -> None:
    """T17: besides what may appear, what never happens inside `/v1`, and how a removal is announced first: the
    schema's `deprecated: true` and the `Deprecation` header of RFC 9745."""
    versions = llms_section("Versioning")
    for said in ("new optional parameters", "removed", "type", "`deprecated: true`", "`Deprecation`", "RFC 9745"):
        assert said in versions, said


# T15: the description of every POST says whether sending it again has a second effect; `x-safety` marks `idempotent`
# exactly the POST operations that say it is safe.
REPEATABLE = re.compile(r"\bSafe to repeat\b")
NOT_REPEATABLE = re.compile(r"\bNot safe to repeat\b")


def test_every_post_says_whether_repeating_it_has_a_second_effect() -> None:
    posts = {op["operationId"]: op for method, _, op in operations(schema()) if method == "post"}
    wrong = {}
    for op_id, op in posts.items():
        text = " ".join(op.get("description", "").split())
        idempotent = "idempotent" in op["x-safety"]
        says = (bool(REPEATABLE.search(text)), bool(NOT_REPEATABLE.search(text)))
        if says != (idempotent, not idempotent):
            wrong[op_id] = (op["x-safety"], says)
    assert wrong == {}
    assert len(posts) >= 24
    # By their natural `key`; creating a modpack is the counterexample. A POST that queues new work once its job ended
    # (a second build, a second import) is not safe to repeat, though a repeat during the job answers it: an agent
    # retrying after a lost answer may find the job already done (review of T15).
    repeatable = {op_id for op_id, op in posts.items() if "idempotent" in op["x-safety"]}
    assert {"note_create", "knowledge_mark"} <= repeatable
    assert not {"bundle_create", "build_create", "server_import"} & repeatable


def test_llms_txt_says_which_post_may_be_repeated() -> None:
    section = llms_section("Idempotency")
    for said in ("`x-safety`", "`idempotent`", "Safe to repeat", "Not safe to repeat", "`key`", "[note_create]",
                 "[knowledge_mark]", "[build_create]", "Idempotency-Key", "a unique `key`"):
        assert said in section, said


# T14: a success example on the operations of the workflow, which their own model accepts and gives back unchanged.
EXAMPLED = ("bundle_find", "bundle_get", "modpack_resolve", "build_create", "job_get", "mod_list")


def _beyond(example: Any, dumped: Any, where: str = "") -> list[str]:
    """Where `example` says what its model's dump does not: a field the model lacks, or a value it changes."""
    if isinstance(example, dict):
        if not isinstance(dumped, dict):
            return [where]
        return [w for k, v in example.items()
                for w in ([f"{where}.{k}"] if k not in dumped else _beyond(v, dumped[k], f"{where}.{k}"))]
    if isinstance(example, list):
        if not isinstance(dumped, list) or len(example) != len(dumped):
            return [where]
        return [w for i, (a, b) in enumerate(zip(example, dumped)) for w in _beyond(a, b, f"{where}[{i}]")]
    return [] if example == dumped else [where]


def _off_enum(example: Any, node: dict[str, Any], components: dict[str, Any], where: str = "") -> list[str]:
    """Where `example` holds a value its published schema's `enum` does not list. The models take a plain `str` where
    the schema publishes the enum (`Job.kind`), so validating against the model alone lets a made-up value through
    (review of T14: a job example of a kind that does not exist)."""
    while "$ref" in node:
        node = components[node["$ref"].rsplit("/", 1)[-1]]
    for part in node.get("allOf", []):
        if found := _off_enum(example, part, components, where):
            return found
    options = node.get("anyOf", []) + node.get("oneOf", [])
    if options:
        live = [o for o in options if o.get("type") != "null"]
        if example is None or any(not _off_enum(example, o, components, where) for o in live):
            return []
        return [f"{where}={example!r}"]
    if "const" in node and example != node["const"]:
        return [f"{where}={example!r}"]
    if "enum" in node and example not in node["enum"]:
        return [f"{where}={example!r}"]
    if isinstance(example, dict):
        properties = node.get("properties", {})
        extra = node.get("additionalProperties")
        return [w for key, value in example.items()
                for w in _off_enum(value, properties.get(key, extra if isinstance(extra, dict) else {}), components,
                                   f"{where}.{key}")]
    if isinstance(example, list) and isinstance(node.get("items"), dict):
        return [w for n, value in enumerate(example) for w in _off_enum(value, node["items"], components, f"{where}[{n}]")]
    return []


def test_the_workflow_operations_show_a_success_example_their_model_accepts(monkeypatch: pytest.MonkeyPatch) -> None:
    from beanie import Document

    # A Beanie Document asks for its collection as it is built; here the examples are only validated.
    monkeypatch.setattr(Document, "get_pymongo_collection", classmethod(lambda cls: None))
    ops, contexts = by_operation_id(), route_contexts()
    examined, wrong = 0, []
    for op_id in EXAMPLED:
        route = contexts[op_id].original_route
        assert isinstance(route, APIRoute)
        found = 0
        for status, response in ops[op_id]["responses"].items():
            example = response.get("content", {}).get("application/json", {}).get("example")
            if not status.startswith("2") or example is None:
                continue
            found += 1
            model = route.responses.get(int(status), {}).get("model") or route.response_model
            adapter: TypeAdapter[Any] = TypeAdapter(model)
            try:
                dumped = adapter.dump_python(adapter.validate_python(example), mode="json", by_alias=True)
            except ValueError as error:
                wrong.append((op_id, status, str(error)))
                continue
            wrong += [(op_id, status, w) for w in _beyond(example, dumped)]
            schema_of = response["content"]["application/json"].get("schema", {})
            wrong += [(op_id, status, w) for w in _off_enum(example, schema_of, schema()["components"]["schemas"])]
        examined += found
        if not found:
            wrong.append((op_id, "no 2xx example", ""))
    assert wrong == []
    assert examined >= len(EXAMPLED)
# T13: every property of an answer says what it means, and `_id` is always there where the base wrote it
# (plan 2026-12-08-api-ia-p3, d-7985ee-dd4415).

# Properties left without a description, as "Schema.property": this list only shrinks, and each entry says why.
UNDESCRIBED: set[str] = set()
# The documents a `/v1` answer reads from the base: their `_id` is always set. `PterodactylServer` is not among them:
# `server_external` answers the panel's servers, registered here or not, and one not registered has no `_id`.
READ_FROM_THE_BASE = ("AuditEvent", "Job", "KnownIssue", "ModpackBuild", "ModpackBundle", "ModpackReplacement",
                      "ModpackResolution", "ModrinthProject", "ServerScan", "UpdateCheck", "UsersInternal",
                      "VersionNote")
ID_DESCRIPTION = "The document id, a 24-hex ObjectId."


def _refs(node: Any) -> Iterator[str]:
    if isinstance(node, dict):
        if isinstance(node.get("$ref"), str):
            yield node["$ref"].rsplit("/", 1)[1]
        for value in node.values():
            yield from _refs(value)
    elif isinstance(node, list):
        for value in node:
            yield from _refs(value)


def answered_schemas(spec: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every component schema a `/v1` response reaches, directly or through another schema."""
    components = spec["components"]["schemas"]
    todo = [ref for _, _, op in operations(spec) for ref in _refs(answers(spec, op))]
    seen: set[str] = set()
    while todo:
        name = todo.pop()
        if name not in seen:
            seen.add(name)
            todo.extend(_refs(components[name]))
    return {name: components[name] for name in sorted(seen)}


def test_every_property_of_an_answer_has_a_description() -> None:
    answered = answered_schemas(schema())
    assert {"Job", "Lock", "LockEntry", "Problem", "ModRow", "ModpackBundle"} <= set(answered)
    properties = {f"{name}.{prop}": value for name, s in answered.items()
                  for prop, value in s.get("properties", {}).items()}
    assert len(properties) > 350
    undescribed = sorted(p for p, value in properties.items() if not value.get("description", "").strip())
    assert sorted(set(undescribed) - UNDESCRIBED) == []
    # The exceptions only shrink: one that got its description leaves the list.
    assert sorted(UNDESCRIBED - set(undescribed)) == []


def test_a_document_read_from_the_base_always_answers_its_id() -> None:
    """d-7985ee-dd4415: a client reads `_id` without checking that it is there."""
    answered = answered_schemas(schema())
    for name in READ_FROM_THE_BASE:
        assert "_id" in answered[name].get("required", []), name
        assert answered[name]["properties"]["_id"]["description"] == ID_DESCRIPTION, name
        # Required and never null (review of T13): `anyOf [ObjectId, null]` would still tell a client to check.
        assert "null" not in str(answered[name]["properties"]["_id"]), name
    # Not where it can be missing: a panel server not registered here, and a body sent to the API.
    assert "_id" not in answered["PterodactylServer"].get("required", [])
    bodies = [ref for _, _, op in operations(schema()) for ref in _refs(op.get("requestBody", {}))]
    assert [b for b in bodies if b in READ_FROM_THE_BASE] == []


def test_a_replacement_is_described_as_acting_on_dependencies() -> None:
    """d-7985ee-1187f0: a null replacement does not take out a mod the pack asked for; the descriptions said it «drops
    the mod». They say what it does, and send a mod of the pack to `project_remove`."""
    ops = by_operation_id()
    for op_id in ("bundle_update", "bundle_replacement_delete"):
        description = ops[op_id]["description"]
        assert "drop the mod" not in description, op_id
        assert "dependenc" in description and "project_remove" in description, op_id
    field = schema()["components"]["schemas"]["ModpackBundle"]["properties"]["replacements"]["description"]
    assert "dependenc" in field
