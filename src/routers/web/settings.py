"""«Ajustes» (owner, 2026-12-01): what a person sets for their own browser. Three settings, each in
its own cookie: the accent colour, indigo (the default), green, violet or fuchsia; «Fechas» (D17), relative (the
default) or absolute; and «Detalles técnicos» (D16), off (the default) or on.

The choice is a cookie, not a service write: it changes nothing stored, so any signed-in role may
make it, and it reaches no method of `## Acciones y roles` (tests/test_routes_roles.py lists the
route in UNCLASSIFIED_WRITE_ROUTES with that reason). The POST passes the same-origin check like
every other write (SameOriginMiddleware)."""
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response

from src.library.utils import getenv, strToBool
from src.model.users import Actor
from src.web import (ACCENT_COOKIE, ACCENTS, DATES, DATES_COOKIE, TECH, TECH_COOKIE, WebRoute, accent_of, dates_of,
                     get_web_actor, render, tech_of)

router = APIRouter(route_class=WebRoute, default_response_class=HTMLResponse)

# A year: the choice outlives the session (hours), as a browser setting should.
SETTING_MAX_AGE = 365 * 24 * 60 * 60
INVALID_ACCENT = "Elige Índigo, Verde, Violeta o Fucsia."
INVALID_DATES = "Elige Relativas o Fecha y hora."
INVALID_TECH = "Elige Ocultos o Visibles."

# Each setting: its form field and cookie, the values it takes, and what its field says when refused.
SETTINGS = (
    (ACCENT_COOKIE, ACCENTS, INVALID_ACCENT),
    (DATES_COOKIE, DATES, INVALID_DATES),
    (TECH_COOKIE, TECH, INVALID_TECH),
)


def _page(request: Request, actor: Actor, saved: bool = False, errors: Optional[dict[str, str]] = None,
          status_code: int = 200) -> HTMLResponse:
    chosen = {ACCENT_COOKIE: accent_of(request), DATES_COOKIE: dates_of(request), TECH_COOKIE: tech_of(request)}
    response = render(request, "settings.html", actor, nav_active="settings", chosen=chosen,
                      saved=saved, errors=errors or {})
    response.status_code = status_code
    return response


@router.get("/ajustes")
async def settings_page(request: Request, actor: Actor = Depends(get_web_actor), guardado: Optional[str] = None):
    """The settings page; after a save (`?guardado=1`) the section says so, next to what changed (D5)."""
    return _page(request, actor, saved=guardado == "1")


@router.post("/ajustes")
async def settings_save(request: Request, accent: Annotated[Optional[str], Form()] = None,
                        dates: Annotated[Optional[str], Form()] = None,
                        tech: Annotated[Optional[str], Form()] = None,
                        actor: Actor = Depends(get_web_actor)) -> Response:
    """Keep each setting the form sent in this browser's cookie and come back to the page (303). Every
    choice is kept, the default too: a chosen default holds if the default ever changes. A value out
    of its list is refused by its own field (422), and then nothing is set."""
    sent = {ACCENT_COOKIE: accent, DATES_COOKIE: dates, TECH_COOKIE: tech}
    errors = {name: invalid for name, values, invalid in SETTINGS
              if sent[name] is not None and sent[name] not in values}
    if errors:
        return _page(request, actor, errors=errors, status_code=422)
    response = RedirectResponse("/ajustes?guardado=1", status_code=303)
    # Secure as the session cookie is (main.py, SESSION_HTTPS_ONLY); HttpOnly: no script reads it.
    secure = strToBool(getenv("SESSION_HTTPS_ONLY", "true"))
    for name, _, _ in SETTINGS:
        value = sent[name]
        if value is not None:
            response.set_cookie(name, value, max_age=SETTING_MAX_AGE, path="/", secure=secure,
                                httponly=True, samesite="lax")
    return response
