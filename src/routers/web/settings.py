"""«Ajustes» (owner, 2026-12-01): what a person sets for their own browser. Today one setting, the
accent colour: indigo (the default) or green.

The choice is a cookie, not a service write: it changes nothing stored, so any signed-in role may
make it, and it reaches no method of `## Acciones y roles` (tests/test_routes_roles.py lists the
route in UNCLASSIFIED_WRITE_ROUTES with that reason). The POST passes the same-origin check like
every other write (SameOriginMiddleware)."""
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from src.library.utils import getenv, strToBool
from src.model.users import Actor
from src.web import ACCENT_COOKIE, ACCENTS, DEFAULT_ACCENT, WebRoute, accent_of, get_web_actor, render

router = APIRouter(route_class=WebRoute, default_response_class=HTMLResponse)

# A year: the choice outlives the session (hours), as a browser setting should.
ACCENT_MAX_AGE = 365 * 24 * 60 * 60
INVALID_ACCENT = "Elige Índigo o Verde."


def _page(request: Request, actor: Actor, chosen: str, saved: bool = False, error: Optional[str] = None,
          status_code: int = 200) -> HTMLResponse:
    response = render(request, "settings.html", actor, nav_active="settings", chosen=chosen,
                      saved=saved, error=error)
    response.status_code = status_code
    return response


@router.get("/ajustes")
async def settings_page(request: Request, actor: Actor = Depends(get_web_actor), guardado: Optional[str] = None):
    """The settings page; after a save (`?guardado=1`) the section says so, next to what changed (D5)."""
    return _page(request, actor, accent_of(request), saved=guardado == "1")


@router.post("/ajustes")
async def settings_save(request: Request, accent: Annotated[str, Form()],
                        actor: Actor = Depends(get_web_actor)) -> Response:
    """Keep the accent in this browser's cookie and come back to the page (303). Indigo, the default,
    deletes the cookie; a value that is not an accent is refused by its field (422), nothing set."""
    if accent not in ACCENTS:
        return _page(request, actor, accent_of(request), error=INVALID_ACCENT, status_code=422)
    response = RedirectResponse("/ajustes?guardado=1", status_code=303)
    # Secure as the session cookie is (main.py, SESSION_HTTPS_ONLY); HttpOnly: no script reads it.
    secure = strToBool(getenv("SESSION_HTTPS_ONLY", "true"))
    if accent == DEFAULT_ACCENT:
        response.delete_cookie(ACCENT_COOKIE, path="/", secure=secure, httponly=True, samesite="lax")
    else:
        response.set_cookie(ACCENT_COOKIE, accent, max_age=ACCENT_MAX_AGE, path="/", secure=secure,
                            httponly=True, samesite="lax")
    return response
