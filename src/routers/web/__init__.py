from fastapi import FastAPI
import src.routers.web.activity as activity
import src.routers.web.api_keys as api_keys
import src.routers.web.home as home
import src.routers.web.knowledge as knowledge
import src.routers.web.modpacks as modpacks
import src.routers.web.mods as mods
import src.routers.web.notes as notes
import src.routers.web.servers as servers
import src.routers.web.settings as settings
from src.web import LoginRequired, login_required_handler

WEB_MODULES = [
    home,
    knowledge,
    modpacks,
    mods,
    notes,
    servers,
    activity,
    settings,
    api_keys,
]

def include_routers_web(app: FastAPI) -> None:
    """Mount the panel's pages, outside the API schema, and the handler that sends a request
    without a session to the login. Usable on a bare app: the route sweeps call it directly."""
    app.add_exception_handler(LoginRequired, login_required_handler)
    for module in WEB_MODULES:
        app.include_router(module.router, include_in_schema=False)
