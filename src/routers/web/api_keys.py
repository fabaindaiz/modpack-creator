"""«Claves de API», `/ajustes/claves` (d-7985ee-309db6; task 7 of docs/superpowers/plans/2026-12-02-api-keys.md).

A person creates, lists, revokes and deletes their own API keys here; an operator sees everyone's and revokes or
deletes any (d-7985ee-195bf5). Every rule is `ApiKeyService`'s, never this module's: who may revoke whose key, the
cap of 10 counting every key (d-7985ee-170188), the expiry, and the recent login.

The recent login is the IdP's (d-7985ee-bc0725, `src.library.auth.recent`): the moment the person last typed their
credentials, from the ID token's `auth_time`, kept in the session by the login callback. It is what this page hands
the service as `login_at`, not the panel's own login time, which single sign-on can renew without asking anything.
Without a recent one, creating sends the person to `/v1/login?recent=1` (which asks the IdP for `max_age=600`) and
back here with `?reautenticado=1`; if the IdP still did not confirm one, the page says so instead of sending them
round again.

The secret exists only in the answer to creating: it is never stored, never put in a URL or the session, and that
answer is `Cache-Control: no-store`. Reloading the page is a GET, which never has it.

Every write is a POST under the same-origin check (SameOriginMiddleware) and reaches its row of «Acciones y
roles»: `key_create`, `key_revoke`, `key_delete` (tests/test_routes_roles.py). The copy button is `data-copy`,
handled by static/app.js: nothing inline (the CSP, d-7985ee-491c83).
"""
from datetime import date, datetime
from typing import Annotated, Any, Literal, Optional
from urllib.parse import quote

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from src.dependences import ApiKeyService, Dependences, ModpackService
from src.exceptions import error_code
from src.library.auth.api_key import api_keys_enabled
from src.library.auth.recent import auth_time_of
from src.library.utils import as_utc
from src.model.users import ApiKey, ApiKeyPermissions
from src.model.users.api_key import AreaLevel, ServersLevel
from src.model.users.actor import Actor
from src.services.api_keys import KEY_CAP, NewApiKey
from src.web import WebRoute, get_web_actor, login_url, render

router = APIRouter(route_class=WebRoute, default_response_class=HTMLResponse)

PAGE = "/ajustes/claves"
# Where a login that the IdP made recent comes back to.
RETURN = PAGE + "?reautenticado=1"
RELOGIN = login_url(RETURN) + "&recent=1"

# The seven areas (d-7985ee-949803, d-7985ee-8b8143): the form's field, the model's field, the label, the hint.
AREAS = (
    ("perm_modpacks", "modpacks", "Modpacks", "Mods, versiones fijadas y builds sin aprobar."),
    ("perm_builds", "builds", "Publicar builds", "Aprobar un build, marcarlo estable o recomendarlo."),
    ("perm_notes", "notes", "Notas", None),
    ("perm_knowledge", "knowledge", "Conocimiento", None),
    ("perm_replacements", "replacements", "Reemplazos globales", None),
    ("perm_import", "import_", "Importar", None),
    ("perm_servers", "servers", "Servidores", "Solo lectura: una clave nunca escribe en un servidor."),
)
LEVELS = {"none": "Ninguno", "read": "Leer", "edit": "Editar"}
# The spans offered (d-7985ee-4f1e3f): 30 days is the default; «date» uses the date field.
EXPIRIES = (("30", "30 días"), ("7", "7 días"), ("90", "90 días"), ("365", "1 año"), ("date", "Una fecha"))
STATES = {"active": ("Activa", "success"), "revoked": ("Revocada", "inactive"), "expired": ("Caducada", "warning")}


def _state(key: ApiKey, now: datetime) -> str:
    if key.revoked_at is not None:
        return "revoked"
    return "expired" if as_utc(key.expires_at) <= now else "active"


def _is_htmx(request: Request) -> bool:
    return bool(request.headers.get("HX-Request"))


async def _page(request: Request, actor: Actor, keys: ApiKeyService, modpacks: ModpackService, *,
                new_key: Optional[NewApiKey] = None, notice: Optional[str] = None, status_code: int = 200) -> Response:
    """The page, or only its section for htmx (`#api-keys`, the target of every write)."""
    listed = await (keys.key_list_all(actor) if actor.is_operator else keys.key_list(actor))
    owners = await keys.key_owner_names(actor, listed) if actor.is_operator else {}
    bundles = {str(bundle.id): bundle.name for bundle in await modpacks.bundle_find(actor=actor)}
    now = keys.clock()
    rows = [{"key": key, "state": _state(key, now), "owner": owners.get((key.iss, key.sub)),
             "mine": (key.iss, key.sub) == (actor.iss, actor.sub),
             "permissions": [(label, LEVELS[getattr(key.permissions, field)]) for _, field, label, _ in AREAS
                             if getattr(key.permissions, field) != "none"],
             "packs": None if key.all_packs else [bundles.get(b, "Un modpack borrado") for b in key.bundle_ids]}
            for key in sorted(listed, key=lambda k: as_utc(k.created_at), reverse=True)]
    recent = keys.login_is_recent(auth_time_of(request.session))
    context: dict[str, Any] = {
        "rows": rows, "enabled": api_keys_enabled(), "recent": recent,
        "relogin_failed": request.query_params.get("reautenticado") == "1" and not recent,
        "at_cap": sum((k.iss, k.sub) == (actor.iss, actor.sub) for k in listed) >= KEY_CAP, "cap": KEY_CAP, "relogin_url": RELOGIN,
        "areas": AREAS, "levels": LEVELS, "expiries": EXPIRIES, "states": STATES, "bundles": bundles,
        "new_key": new_key, "notice": notice, "today": now.date().isoformat()}
    name = "settings/_api_keys.html" if _is_htmx(request) else "settings/api_keys.html"
    response = render(request, name, actor, nav_active="settings", **context)
    response.status_code = status_code
    if new_key is not None:
        # The one answer that carries the secret: no cache, no back button that brings it again.
        response.headers["Cache-Control"] = "no-store"
    return response


def _back(request: Request) -> Optional[Response]:
    """Without htmx, a write comes back to the page (303), which then shows the list as it is."""
    return None if _is_htmx(request) else RedirectResponse(PAGE, status_code=303)


def _relogin(request: Request) -> Response:
    """To the IdP for a login from the last 10 minutes, and back to this page."""
    if _is_htmx(request):
        return Response(status_code=403, headers={"HX-Redirect": RELOGIN})
    return RedirectResponse(RELOGIN, status_code=303)


@router.get(PAGE)
@inject
async def api_keys_page(
        request: Request,
        actor: Actor = Depends(get_web_actor),
        apiKeyService: ApiKeyService = Depends(Provide[Dependences.apiKeyService]),
        modpackService: ModpackService = Depends(Provide[Dependences.modpackService])):
    """The keys: the person's own, or everyone's for an operator; and the form to create one, or the login that
    lets them."""
    return await _page(request, actor, apiKeyService, modpackService)


@router.post(PAGE)
@inject
async def api_key_create(
        request: Request,
        name: Annotated[str, Form(max_length=200)],
        perm_modpacks: Annotated[AreaLevel, Form()] = "none",
        perm_builds: Annotated[AreaLevel, Form()] = "none",
        perm_notes: Annotated[AreaLevel, Form()] = "none",
        perm_knowledge: Annotated[AreaLevel, Form()] = "none",
        perm_replacements: Annotated[AreaLevel, Form()] = "none",
        perm_import: Annotated[AreaLevel, Form()] = "none",
        perm_servers: Annotated[ServersLevel, Form()] = "none",
        scope: Annotated[Literal["all", "some"], Form()] = "all",
        bundle_ids: Annotated[Optional[list[str]], Form()] = None,
        expires: Annotated[Literal["7", "30", "90", "365", "date"], Form()] = "30",
        expires_on: Annotated[Optional[date], Form()] = None,
        operator: Annotated[bool, Form()] = False,
        actor: Actor = Depends(get_web_actor),
        apiKeyService: ApiKeyService = Depends(Provide[Dependences.apiKeyService]),
        modpackService: ModpackService = Depends(Provide[Dependences.modpackService])):
    """Create a key and show its secret, once. Without a recent login, to the login and back."""
    permissions = ApiKeyPermissions.model_validate({
        "modpacks": perm_modpacks, "builds": perm_builds, "notes": perm_notes, "knowledge": perm_knowledge,
        "replacements": perm_replacements, "import": perm_import, "servers": perm_servers})
    try:
        created = await apiKeyService.key_create(
            actor, name=name, permissions=permissions, login_at=auth_time_of(request.session),
            all_packs=scope == "all", bundle_ids=bundle_ids or (),
            expires_in_days=None if expires == "date" else int(expires),
            expires_on=expires_on if expires == "date" else None, operator=operator)
    except HTTPException as error:
        if error_code(error) == "recent_login_required":
            return _relogin(request)
        raise
    return await _page(request, actor, apiKeyService, modpackService, new_key=created)


@router.post(PAGE + "/{key_id}/revocar")
@inject
async def api_key_revoke(
        request: Request,
        key_id: str,
        actor: Actor = Depends(get_web_actor),
        apiKeyService: ApiKeyService = Depends(Provide[Dependences.apiKeyService]),
        modpackService: ModpackService = Depends(Provide[Dependences.modpackService])):
    """Revoke a key, at once: the person's own, or anyone's for an operator."""
    await apiKeyService.key_revoke(actor, key_id)
    return _back(request) or await _page(request, actor, apiKeyService, modpackService, notice="Clave revocada.")


@router.post(PAGE + "/{key_id}/borrar")
@inject
async def api_key_delete(
        request: Request,
        key_id: str,
        actor: Actor = Depends(get_web_actor),
        apiKeyService: ApiKeyService = Depends(Provide[Dependences.apiKeyService]),
        modpackService: ModpackService = Depends(Provide[Dependences.modpackService])):
    """Delete a revoked or expired key, to make room under the cap."""
    await apiKeyService.key_delete(actor, key_id)
    return _back(request) or await _page(request, actor, apiKeyService, modpackService, notice="Clave borrada.")
