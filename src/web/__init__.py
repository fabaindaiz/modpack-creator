"""The web panel's plumbing: templates, asset URLs, the login redirect and how errors render.

Pages are server-rendered with Jinja2 and enhanced with htmx. Under the CSP (`web_security.CSP`)
nothing inline runs: no `<script>` without `src`, no `style=`, no `hx-on`.
"""
import hashlib
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Coroutine, Optional
from urllib.parse import quote, urlsplit

import jinja2
from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.routing import APIRoute
from fastapi.templating import Jinja2Templates
from markupsafe import Markup, escape

from src.exceptions import CatalogPending, QuotaExceeded, UpstreamError
from src.library.api.limiter import CURRENT_USER
from src.library.bridges import Bridge, bridges_for
from src.library.utils import as_utc
from src.library.auth.redirect import is_local_path
from src.library.auth.roles import actor_from_session
from src.library.logging import request_id as current_request_id
from src.model.users import Actor
from src.services.users import OIDC_OPERATOR_GROUPS
from src.web import audit_labels
from src.web.help import HELP
from src.web.messages import GENERIC, job_error_text, translate, upstream_text
from src.web.text import (ABSOLUTE_DATES, TECH_DETAILS, dates_absolute, plural, tech_shown, when_day, when_iso,
                          when_utc)

WEB_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = WEB_DIR / "templates"
STATIC_DIR = WEB_DIR / "static"
DIST_DIR = STATIC_DIR / "dist"

# Errors a page shows as a notice: htmx swaps these into #notices (static/app.js). 429 and 5xx
# are the upstream's (Modrinth, Pterodactyl) passed through by the clients: not a bug of ours.
# The event a page hears when an action left a job: the pack's banner and the bar reload on it.
JOB_STARTED = "job-started"
NOTICE_STATUSES = frozenset({403, 404, 409, 422, 429, 502, 503, 504})
UPSTREAM_STATUSES = frozenset({429, 502, 503, 504})
UPSTREAM_DOWN = "Un servicio externo no respondió; intenta de nuevo."
DETAIL_LIMIT = 500
_URL_QUERY = re.compile(r"(https?://[^\s?]+)\?[^\s]*")
# What a request that fails validation is told. Never FastAPI's error list: it echoes the input.
INVALID_FORM = "Revisa los datos del formulario."


class AssetVersions:
    """The URL of a built asset under `directory`, with a short hash of its content so a browser
    never keeps a stale copy. Each file is hashed once and cached; a file that is missing (a
    checkout without `npm run build`) gets its plain path, and the page renders unstyled."""

    def __init__(self, directory: Path, prefix: str = "/static/dist/") -> None:
        self.directory = directory
        self.prefix = prefix
        self._urls: dict[str, str] = {}

    def url(self, name: str) -> str:
        if name not in self._urls:
            path = self.directory / name
            url = self.prefix + name
            if path.is_file():
                url += "?v=" + hashlib.sha256(path.read_bytes()).hexdigest()[:12]
            self._urls[name] = url
        return self._urls[name]


ASSETS = AssetVersions(DIST_DIR)
# The panel's own files under static/ (app.js), versioned in the repo: hashed the same way.
STATIC = AssetVersions(STATIC_DIR, prefix="/static/")


def asset_url(name: str) -> str:
    """`/static/dist/<name>?v=<sha256[:12]>`, or the path without `?v` when the file is missing."""
    return ASSETS.url(name)


def static_url(name: str) -> str:
    """`/static/<name>?v=<sha256[:12]>`: a file of static/ that is not built (app.js)."""
    return STATIC.url(name)


# The accent colours a person can choose in «Ajustes» (owner, 2026-12-01): indigo is the default, and
# the choice lives in the browser's `accent` cookie, indigo included. No cookie, or anything that is not
# an accent, means DEFAULT_ACCENT. Violet (305°) and fuchsia (330°) since d-7985ee-2e2be0. Each but the default
# has its `:root[data-accent="<name>"]` block in app.css, in light and dark (tests/test_redesign_visual.py).
ACCENT_COOKIE = "accent"
from src.library.accents import ACCENTS, DEFAULT_ACCENT  # noqa: E402  (src/library/accents.py: the sweep reads it too)


def accent_of(request: Request) -> str:
    """The accent this browser chose: its `accent` cookie when it names one of ACCENTS, else
    DEFAULT_ACCENT (read at call time, so a chosen indigo is told apart from no choice)."""
    value = request.cookies.get(ACCENT_COOKIE)
    return value if value in ACCENTS else DEFAULT_ACCENT


# How dates read («Fechas» in Ajustes, D17): relative by default; the `dates` cookie set to
# `absolute` asks for the date and time. No cookie, or anything else, means relative.
DATES_COOKIE = "dates"
ABSOLUTE = "absolute"
RELATIVE = "relative"
DATES = (RELATIVE, ABSOLUTE)


def dates_of(request: Request) -> str:
    """`absolute` when this browser asked for absolute dates, else `relative`."""
    return ABSOLUTE if request.cookies.get(DATES_COOKIE) == ABSOLUTE else RELATIVE


# «Detalles técnicos» (D16): off by default; the `tech` cookie set to `on` shows ids, slugs, sha512 and
# the loader's exact version in their line (`<html data-tech="on">`, the `tech-on:` variant, `ui.more`).
TECH_COOKIE = "tech"
TECH_ON = "on"
TECH_OFF = "off"
TECH = (TECH_OFF, TECH_ON)


def tech_of(request: Request) -> str:
    """`on` when this browser asked for the technical details, else `off`."""
    return TECH_ON if request.cookies.get(TECH_COOKIE) == TECH_ON else TECH_OFF


def request_context(request: Request) -> dict[str, Any]:
    """What every template rendered for a request reads besides its own context: the accent and the
    technical details, so base.html marks `<html data-accent>` and `<html data-tech>` on the server (no
    flash, no inline script), and how dates read. `ui.when` and `ui.more` are imported without the
    page's context, so both choices also go to `src.web.text` (ABSOLUTE_DATES, TECH_DETAILS) for this
    request, set on every render so none inherits another's."""
    dates = dates_of(request)
    tech = tech_of(request)
    ABSOLUTE_DATES.set(dates == ABSOLUTE)
    TECH_DETAILS.set(tech == TECH_ON)
    return {"accent": accent_of(request), "dates": dates, "tech": tech}


templates = Jinja2Templates(env=jinja2.Environment(
    loader=jinja2.FileSystemLoader(TEMPLATES_DIR),
    autoescape=True,
    undefined=jinja2.StrictUndefined,
    trim_blocks=True,
    lstrip_blocks=True,
), context_processors=[request_context])
# What a Modrinth project id or slug may look like; the routes and the templates share it.
MODRINTH_REF = r"^[A-Za-z0-9_\-]+$"
templates.env.tests["modrinth_ref"] = lambda value: (
    isinstance(value, str) and len(value) <= 200 and re.fullmatch(MODRINTH_REF, value) is not None)
# A bundle's id (a MongoDB ObjectId): what `?pack=` may carry to a mod's card.
BUNDLE_REF = r"^[0-9a-fA-F]{24}$"
templates.env.tests["bundle_ref"] = lambda value: isinstance(value, str) and re.fullmatch(BUNDLE_REF, value) is not None
templates.env.globals["asset_url"] = asset_url
templates.env.globals["static_url"] = static_url


def when_html(value: Optional[datetime], absolute: bool = False, article: bool | str = True) -> Markup:
    """`ui.when` for Python (a notice built by a route): the same markup, from the macro itself. A
    route that builds it before rendering passes `absolute=dates_of(request) == ABSOLUTE`; `article`
    as the macro's («el», `"del"` after «de», False in a column)."""
    return Markup(templates.env.get_template("_macros.html").module.when(value, absolute, article))  # type: ignore[attr-defined]


def seconds_until(value: Optional[datetime]) -> int:
    """Whole seconds from now until `value`; 0 when it is past."""
    if value is None:
        return 0
    return max(0, math.ceil((as_utc(value) - datetime.now(timezone.utc)).total_seconds()))


_URL = re.compile(r"https?://[^\s<>\"'`]+")
# What usually ends a sentence or a Markdown link around a URL, not the URL itself.
_URL_TAIL = ".,;:!?'\")]}"


def linkify(text: str) -> Markup:
    """A changelog as plain text with its http(s) URLs as links (F29, d-7985ee-58228f): every piece
    is escaped, nothing else of the Markdown is rendered, and a link opens in another tab without
    the referrer nor a follow."""
    parts: list[str] = []
    last = 0
    for match in _URL.finditer(text):
        url = match.group(0)
        while url and url[-1] in _URL_TAIL and not (url[-1] == ")" and url.count("(") >= url.count(")")):
            url = url[:-1]
        end = match.start() + len(url)
        parts.append(str(escape(text[last:match.start()])))
        parts.append(f'<a href="{escape(url)}" rel="noopener noreferrer nofollow" target="_blank" '
                     f'class="text-link underline">{escape(url)}</a>')
        last = end
    parts.append(str(escape(text[last:])))
    return Markup("".join(parts))


def middle_ellipsis(value: str, limit: int = 18) -> str:
    """`value` cut to `limit` characters in the middle, with «…»: a version differs at its start and
    its end (`1.20.1-…1.20.1`), so neither is lost. A value that fits comes back unchanged."""
    if len(value) <= limit:
        return value
    head = limit // 2
    tail = limit - 1 - head
    return value[:head] + "…" + (value[-tail:] if tail > 0 else "")


LOADERS = {"fabric": "Fabric", "forge": "Forge", "neoforge": "NeoForge", "quilt": "Quilt"}


def loader_name(value: str) -> str:
    """A loader as the panel writes it: «NeoForge»; one Modrinth lists and `LOADERS` lacks, capitalised."""
    return LOADERS.get(value, str(value).capitalize())


# Pterodactyl's special states of a server (its `status`); none is «Sin estado especial».
SERVER_STATUS = {"installing": "Instalando", "install_failed": "Falló la instalación",
                 "reinstall_failed": "Falló la reinstalación", "restoring_backup": "Restaurando un respaldo",
                 "suspended": "Suspendido"}


def active_bridge(bundle: Any) -> Optional[Bridge]:
    """The bridge a pack has on and that works for its loader and Minecraft version (batch C), or
    None: a loader has at most one."""
    loader = str(bundle.loader.value)
    return next((b for b in bridges_for(loader, bundle.version) if b.key in bundle.secondary_loaders), None)


# Dates and counts (F2 task 1, D3, P12): what `ui.when` and `ui.count` are made of. The macros call
# globals, looked up when called, so _macros.html still compiles in a bare Environment (a test's);
# `plural` is a filter for the pages too, and `when_day` is the date of a <select>'s option.
templates.env.globals["dates_absolute"] = dates_absolute
templates.env.globals["tech_shown"] = tech_shown
templates.env.globals["when_iso"] = when_iso
templates.env.globals["when_utc"] = when_utc
templates.env.globals["plural"] = plural
templates.env.filters["plural"] = plural
templates.env.filters["when_day"] = when_day
templates.env.globals["active_bridge"] = active_bridge
# The loaders' names as the panel writes them (F2 cleanup): one dictionary for every template.
templates.env.globals["LOADERS"] = LOADERS
templates.env.filters["loader_name"] = loader_name
# Pterodactyl's status, one dictionary for the server's and the modpack's pages (review C).
templates.env.globals["SERVER_STATUS"] = SERVER_STATUS
templates.env.globals["AUDIT_ACTIONS"] = audit_labels.ACTIONS
# The «?» of each section (O3): its text and the anchor of «Cómo funciona».
templates.env.globals["HELP"] = HELP
templates.env.globals["AUDIT_AREAS"] = audit_labels.AREAS
templates.env.globals["AUDIT_DETAILS"] = audit_labels.DETAILS
templates.env.globals["audit_detail"] = audit_labels.detail_text
templates.env.globals["audit_target"] = audit_labels.target_label
templates.env.globals["audit_actor"] = audit_labels.actor_label
templates.env.globals["audit_target_option"] = audit_labels.target_option
templates.env.filters["seconds_until"] = seconds_until
templates.env.filters["linkify"] = linkify
templates.env.filters["middle_ellipsis"] = middle_ellipsis


class LoginRequired(Exception):
    """No session: the browser goes to the login, and comes back to `redirect`."""

    def __init__(self, redirect: str) -> None:
        super().__init__(redirect)
        self.redirect = redirect


def login_url(redirect: str) -> str:
    # The same rule as /v1/login (`is_local_path`): anything else goes back to "/".
    return "/v1/login?redirect=" + quote(redirect if is_local_path(redirect) else "/", safe="/")


async def login_required_handler(request: Request, exc: Exception) -> Response:
    """htmx cannot follow a redirect to another page: it gets a 401 with `HX-Redirect`. A
    browser gets a 303 to the login."""
    redirect = exc.redirect if isinstance(exc, LoginRequired) else "/"
    if request.headers.get("HX-Request"):
        return Response(status_code=401, headers={"HX-Redirect": login_url(redirect)})
    return RedirectResponse(login_url(redirect), status_code=303)


def _return_to(request: Request) -> str:
    """The page to come back to after the login: the one in the browser for htmx, this one for a
    GET, the dashboard otherwise (a form's POST cannot be replayed)."""
    if request.headers.get("HX-Request"):
        current = request.headers.get("HX-Current-URL")
        if current:
            parts = urlsplit(current)
            return parts.path + (f"?{parts.query}" if parts.query else "")
        return "/"
    if request.method == "GET":
        return request.url.path + (f"?{request.url.query}" if request.url.query else "")
    return "/"


async def get_web_actor(request: Request) -> Actor:
    """Like `get_current_actor`, but without a session it raises `LoginRequired`: a page
    redirects to the login instead of answering 401."""
    try:
        actor = actor_from_session(request.session, OIDC_OPERATOR_GROUPS)
    except HTTPException as error:
        if error.status_code != 401:
            raise
        raise LoginRequired(_return_to(request)) from error
    # The error page of WebRoute renders the layout with it.
    request.state.actor = actor
    # The requests to Modrinth this request makes count against this user's quota (E4).
    CURRENT_USER.set(f"{actor.iss}|{actor.sub}")
    return actor


def render(request: Request, name: str, actor: Actor, **context: Any) -> HTMLResponse:
    """Render a page (or a fragment) for `actor`; the layout reads the actor for the nav."""
    return templates.TemplateResponse(request, name, {"actor": actor, **context})


def upstream_message(service: str, status: int) -> str:
    """What the person reads when `service` failed with `status` (never the English detail)
    (src/web/messages.py)."""
    return upstream_text(service, status)


# The servers list says a rejected credential in the same words (i-7985ee-b3f343).
templates.env.globals["upstream_message"] = upstream_message
# A job's stored error, as text and detail: `{% set text, detail = job.error | job_error %}`.
templates.env.filters["job_error"] = job_error_text


# A credential written outside a URL: a bearer token, or a key=value / key: value whose key names one.
_BEARER = re.compile(r"(?i)\b(bearer)\s+[^\s,;]+")
_SECRET_PAIR = re.compile(r"(?i)\b((?:x-)?(?:api[-_]?key|token|secret|password|passwd|authorization)\s*[=:]\s*)(?!bearer\b)[^\s,;&]+")


def sanitize_detail(text: str) -> str:
    """The upstream's text without the query of any URL and without a credential written outside one
    (a bearer token, a `token=` or `api-key:` value), cut to 500 characters."""
    text = _URL_QUERY.sub(r"\1", text)
    text = _BEARER.sub(r"\1 [oculto]", text)
    return _SECRET_PAIR.sub(r"\1[oculto]", text)[:DETAIL_LIMIT]


def _notice_response(request: Request, message: str, status: int, detail: Optional[str] = None,
                     request_id: Optional[str] = None) -> Optional[Response]:
    # Marked, so app.js swaps a 502, 503 or 504 only when it is the panel's own notice, never a proxy's error page.
    headers = {"X-Panel-Notice": "notice"}
    if request.headers.get("HX-Request"):
        return templates.TemplateResponse(
            request, "_notice.html",
            {"message": message, "tone": "error", "detail": detail, "request_id": request_id},
            status_code=status, headers=headers)
    actor = getattr(request.state, "actor", None)
    if not isinstance(actor, Actor):
        return None
    return templates.TemplateResponse(request, "error.html",
                                      {"actor": actor, "message": message, "status": status,
                                       "detail": detail, "request_id": request_id},
                                      status_code=status, headers=headers)


# What an unexpected error says in the panel (d-7985ee-4a7337; text «sin ver»): its type, and the id to quote.
UNEXPECTED = "Error inesperado del servidor ({kind}). Si se repite, avisa con este identificador."


def panel_error_response(scope: Any, error: BaseException) -> Response:
    """The panel's answer to an exception no handler answered, for `RequestIdMiddleware`: a notice with the error's
    type and the request's id, and for an operator its redacted traceback under «Ver detalle» (d-7985ee-4a7337). An
    htmx request gets the fragment; a page, the error page. Without a signed-in actor (the session's dependency did not
    run, or failed) the plain text it always was."""
    from src.library.diagnostics import error_debug

    state = scope.get("state") if isinstance(scope, dict) else None
    actor = state.get("actor") if isinstance(state, dict) else None
    from src.library.web_security import SECURITY_HEADERS

    plain = Response("Internal Server Error", status_code=500, media_type="text/plain", headers=dict(SECURITY_HEADERS))
    if not isinstance(actor, Actor):
        return plain
    request = Request(scope)
    context = {"message": UNEXPECTED.format(kind=type(error).__name__), "tone": "error", "detail": None,
               "request_id": current_request_id(),
               "trace": error_debug(error, scope)["traceback"] if actor.is_operator else None}
    # Marked, so app.js swaps the panel's own notice and never a proxy's HTML error page.
    headers = {**SECURITY_HEADERS, "X-Panel-Notice": "unexpected"}
    if request.headers.get("HX-Request"):
        return templates.TemplateResponse(request, "_notice.html", context, status_code=500, headers=headers)
    return templates.TemplateResponse(request, "error.html", {**context, "actor": actor, "status": 500},
                                      status_code=500, headers=headers)


class WebRoute(APIRoute):
    """A panel route: a 403, 404, 409 or 422 from a service (or a 429/502/503/504 from upstream), or a request that fails validation
    (422, with a fixed message), is shown as a notice: a fragment for htmx (static/app.js swaps
    it into #notices), a page with the layout otherwise. A service's English message is shown
    through the catalog (src/web/messages.py), its original under «Ver detalle». A form that
    re-renders with its errors catches them in its route; INVALID_FORM is the fallback."""

    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        handler = super().get_route_handler()

        async def web_handler(request: Request) -> Response:
            try:
                return await handler(request)
            except UpstreamError as error:
                # An upstream's 400 or 500 is not ours to show as such: the panel answers 502.
                status = error.status_code if error.status_code in NOTICE_STATUSES else 502
                detail = f"{error.service} · HTTP {error.upstream_status} · {sanitize_detail(error.raw)}"
                response = _notice_response(request, upstream_message(error.service, error.upstream_status),
                                            status, detail, current_request_id())
                if response is None:
                    raise
                return response
            except CatalogPending as pending:
                # Not an error: the work is queued (E6). The notice says so, and the pack's banner
                # comes with the job, so even one that ends at once is seen ending.
                if not request.headers.get("HX-Request"):
                    raise
                actor = getattr(request.state, "actor", None)
                job = pending.job
                response = templates.TemplateResponse(request, "_notice_oob.html", {
                    "actor": actor, "message": translate(str(pending.detail))[0], "tone": "info", "banner_jobs": [job],
                    "bundle_id": job.payload.get("bundle_id")})
                response.headers["HX-Trigger"] = JOB_STARTED
                response.headers["HX-Reswap"] = "none"
                return response
            except HTTPException as error:
                if error.status_code not in NOTICE_STATUSES:
                    raise
                # A service speaks English for /v1: the catalog says it in Spanish, and the original
                # goes to «Ver detalle» with the request id (P10, P19, d-7985ee-9352c3).
                message, original = translate(str(error.detail) if error.detail else "")
                if error.status_code in UPSTREAM_STATUSES and not isinstance(error, QuotaExceeded):
                    if original is None and error.detail:
                        message = f"{UPSTREAM_DOWN} {message}"
                    elif message == GENERIC:
                        message = UPSTREAM_DOWN
                english = sanitize_detail(original) if original else None
                response = _notice_response(request, message, error.status_code, english, current_request_id())
                if response is None:
                    raise
                return response
            except RequestValidationError:
                response = _notice_response(request, INVALID_FORM, 422)
                if response is None:
                    raise
                return response

        return web_handler
