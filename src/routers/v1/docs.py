"""The API's documentation, only for a session or an API key (d-7985ee-747e35, d-7985ee-176d33): the Swagger UI page
and its OAuth2 redirect, ReDoc when `REDOCS_PATH` is set, the OpenAPI schema and `/llms.txt`. FastAPI's own
`docs_url`, `redoc_url` and `openapi_url` are off in `main.py`; these routes replace them, outside the schema.

Without a credential, the schema and `/llms.txt` answer 401; a page sends a browser to the login, as the panel does.
A request with `Authorization` is judged by its key alone (d-7985ee-9118ec), so with `API_KEYS` off a key opens
none of them."""
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html, get_swagger_ui_oauth2_redirect_html
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.routing import APIRoute

from src.dependences import get_current_actor
from src.exceptions import HTTP_404_NOT_FOUND
from src.routers.v1.llm_docs import operation_page, tag_schema
from src.routers.v1.marks import install_marks
from src.routers.v1.openapi import install_shared_errors
from src.web import LoginRequired, get_web_actor, login_required_handler

OPENAPI_PATH = "/openapi.json"
LLMS_PATH = "/llms.txt"
LLMS_SOURCE = Path(__file__).resolve().parents[2] / "web" / "llms.md"
# The docs path `llms.md` is written against; served, its links (`/docs/op/<operationId>.md`) follow DOCS_PATH.
LLMS_DOCS_PATH = "/docs"

# An operation's id is its function's name (d-7985ee-e4db22: short, for code and AI tools). A name two routes share
# is renamed here, by module and function, so the ids stay unique; tests/test_openapi.py fails on a duplicate.
OPERATION_IDS = {
    "src.routers.v1.modrinth.project_find": "modrinth_project_find",
}


def operation_id(route: APIRoute) -> str:
    """`generate_unique_id_function` of the app: `bundle_find`, not `bundle_find_v1_modpack_get`."""
    return OPERATION_IDS.get(f"{route.endpoint.__module__}.{route.endpoint.__name__}", route.name)


def csp_exempt_paths(docs_path: str, redocs_path: Optional[str]) -> tuple[str, ...]:
    """The routes the CSP leaves out: Swagger UI and ReDoc load their scripts from a CDN. Not `/llms.txt`."""
    return (docs_path, f"{docs_path}/oauth2-redirect", OPENAPI_PATH, *([redocs_path] if redocs_path else []))


async def _page_reader(request: Request) -> None:
    """A page without `Authorization` asks the panel's question first: no session sends a browser to the login. With
    the header, `get_current_actor` alone decides, and a bad or switched-off key is its 401."""
    if request.headers.get("authorization") is None:
        await get_web_actor(request)


PAGE = [Depends(_page_reader), Depends(get_current_actor)]
READER = [Depends(get_current_actor)]


def _llms_text(docs_path: str) -> str:
    return LLMS_SOURCE.read_text(encoding="utf-8").replace(f"]({LLMS_DOCS_PATH}/", f"]({docs_path}/")


def docs_router(docs_path: str, redocs_path: Optional[str]) -> APIRouter:
    router = APIRouter(include_in_schema=False)
    oauth2_redirect = f"{docs_path}/oauth2-redirect"
    llms = _llms_text(docs_path)

    @router.get(OPENAPI_PATH, dependencies=READER)
    async def openapi_schema(request: Request, tag: Optional[str] = None,
                             operation: Optional[str] = None) -> JSONResponse:
        """The whole schema; with `?tag=` only that tag's operations, with `?operation=` only that one, each with the
        components it uses (T11, d-7985ee-20ac69)."""
        whole = request.app.openapi()
        if tag is None and operation is None:
            return JSONResponse(whole)
        part = tag_schema(whole, tag, operation)
        if part is None:
            raise HTTP_404_NOT_FOUND(f"No operation for tag '{tag}' and operation '{operation}'")
        return JSONResponse(part)

    @router.get(f"{docs_path}/op/{{operation_id}}.md", dependencies=READER)
    async def operation_markdown(request: Request, operation_id: str) -> PlainTextResponse:
        """One operation as markdown, where each link of `/llms.txt` points (T11, d-7985ee-20ac69)."""
        page = operation_page(request.app.openapi(), operation_id, request.scope.get("root_path", "") + OPENAPI_PATH)
        if page is None:
            raise HTTP_404_NOT_FOUND(f"Operation '{operation_id}' not found")
        return PlainTextResponse(page, media_type="text/markdown; charset=utf-8")

    @router.get(docs_path, dependencies=PAGE)
    async def swagger_ui(request: Request) -> HTMLResponse:
        root = request.scope.get("root_path", "")
        return get_swagger_ui_html(openapi_url=root + OPENAPI_PATH, title=f"{request.app.title} - Swagger UI",
                                   oauth2_redirect_url=root + oauth2_redirect)

    @router.get(oauth2_redirect, dependencies=PAGE)
    async def swagger_ui_redirect() -> HTMLResponse:
        return get_swagger_ui_oauth2_redirect_html()

    if redocs_path:
        @router.get(redocs_path, dependencies=PAGE)
        async def redoc(request: Request) -> HTMLResponse:
            root = request.scope.get("root_path", "")
            return get_redoc_html(openapi_url=root + OPENAPI_PATH, title=f"{request.app.title} - ReDoc")

    @router.get(LLMS_PATH, dependencies=READER)
    async def llms_txt() -> PlainTextResponse:
        return PlainTextResponse(llms)

    return router


def include_docs(app: FastAPI, docs_path: str, redocs_path: Optional[str]) -> None:
    """Mount the docs routes, and the panel's handler that sends a page without a session to the login."""
    app.add_exception_handler(LoginRequired, login_required_handler)
    app.include_router(docs_router(docs_path, redocs_path))
    # The marks of each operation (T7), on whatever schema the app builds.
    install_marks(app, operation_id)
    # Then the error answers repeated word for word, written once (i-7985ee-661163); the marks read no error answer.
    install_shared_errors(app)
