from typing import Any
from src.library.utils import load_env, getenv, getenv_opt, strToBool
load_env(".env.yaml")

# JSON logs with the request id (i-7985ee-90f944), before anything logs.
from src.library.logging import RequestIdMiddleware, configure_logging
configure_logging(getenv("LOG_LEVEL", "INFO"))
# Usage and error diagnostics (O7, d-7985ee-ea4185): users hashed under a key derived from the session
# secret; errors logged with their traceback become events too.
import logging
from src.library.diagnostics import RECORDER, DiagnosticsLogHandler, derive_key
RECORDER.configure(derive_key(getenv("SESSION_SECRET")))
logging.getLogger().addHandler(DiagnosticsLogHandler(RECORDER))

import src.routers.health as health
from src.routers.v1 import MODULES_V1, include_routers_v1, tags_metadata
from src.routers.web import WEB_MODULES, include_routers_web
import src.dependences as dependences
container = dependences.Dependences()
container.wire(
    modules=[
        health,
        *MODULES_V1,
        *WEB_MODULES,
        dependences
    ])

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

import src.model as model
import asyncio
from datetime import timedelta
from src.services.jobs import FULL_SCAN_DEFAULT_DAYS, Handler, JobWorker
from src.dependences import Dependences
from src.services.update_check import schedule_from_env
from src.services.diagnostics import observed
from src.library.api.client import pterodactyl as pterodactyl_client

def job_handlers(container: Dependences) -> dict[str, Handler]:
    """Every kind of job a service queues, with its handler: the worker runs these."""
    return {**container.jobService().handlers(), **container.updateService().handlers(),
            **container.updateCheckService().handlers(), **container.modpackService().handlers(),
            **container.modpackImportService().handlers(), **container.pterodactylService().handlers()}

@asynccontextmanager
async def lifespan(app: FastAPI):
    # A PTERODACTYL_TOKEN that is not a Client API key (ptlc_) is logged, never stops the start
    # (owner, d-7985ee-fd8f66: «avisar sin bloquear»); the servers page warns too.
    pterodactyl_client.warn_unless_client_key(pterodactyl_client.PTERODACTYL_TOKEN)
    # Then: a bad UPDATE_CHECK_AT or UPDATE_CHECK_TZ stops the start, before anything is opened.
    update_schedule = schedule_from_env()
    dependences.configure_oauth2()
    await model.configure_beanie()
    include_routers_v1(app)
    # The job worker (i-7985ee-0ec295), unless JOBS_WORKER is "off". Several processes may run
    # one each: claims are atomic and leases expire.
    stop = asyncio.Event()
    worker = None
    if getenv("JOBS_WORKER", "on").strip().lower() != "off":
        handlers = observed(job_handlers(container), RECORDER)
        container.workerBeat().expect()
        worker = asyncio.create_task(JobWorker(container.jobDatabase(), handlers,
                                               beat=container.workerBeat()).run_forever(stop))
        worker.add_done_callback(lambda _: container.workerBeat().stop())
    # The uploaded import files no active job holds (a restart, a job that died; O6): removed at
    # start and every hour. A file a job holds stays, whichever process runs that job.
    sweeper = asyncio.create_task(container.modpackImportService().run_sweeper(stop))
    # Periodic scans, only if SCAN_EVERY_HOURS is set; a full one every SCAN_FULL_EVERY_DAYS.
    scheduler = None
    scan_every = getenv_opt("SCAN_EVERY_HOURS")
    if scan_every:
        scheduler = asyncio.create_task(container.jobService().run_scheduler(
            stop, every=timedelta(hours=float(scan_every)),
            full_every=timedelta(days=float(getenv("SCAN_FULL_EVERY_DAYS", str(FULL_SCAN_DEFAULT_DAYS))))))
    # The daily check of each modpack's recommended build, only if UPDATE_CHECK_AT is set.
    update_scheduler = None
    if update_schedule is not None:
        at, tz = update_schedule
        update_scheduler = asyncio.create_task(container.updateCheckService().run_scheduler(stop, at, tz))
    # The diagnostics' writer: every 2 s, and once more on the way out.
    diagnostics = asyncio.create_task(RECORDER.run(container.diagnosticsDatabase().insert_many, stop))
    yield
    stop.set()
    for task in (worker, scheduler, update_scheduler, diagnostics, sweeper):
        if task is not None:
            await task
    await dependences.close_clients(container)

DOCS_PATH = getenv("DOCS_PATH", "/docs")
REDOCS_PATH = getenv_opt("REDOCS_PATH")
# FastAPI's own docs, ReDoc and schema are public: off here, and served by src/routers/v1/docs.py only to a session
# or an API key (d-7985ee-747e35). Operations are named by their function (d-7985ee-e4db22).
from src.routers.v1.docs import csp_exempt_paths, include_docs, operation_id
app = FastAPI(title="Modpack Creator API",
              version=getenv("VERSION", "dev"),
              docs_url=None,
              redoc_url=None,
              openapi_url=None,
              generate_unique_id_function=operation_id,
              openapi_tags=tags_metadata,
              lifespan=lifespan)
# Every error answers {detail, code} (d-7985ee-ca8f3c). At import: the handlers are fixed when the app first
# starts, before the lifespan mounts /v1.
from src.exceptions import add_error_handlers, unexpected_error_response
add_error_handlers(app)
# Mounted at import: it needs nothing the lifespan sets up, and has no session (i-7985ee-90f944).
app.include_router(health.router)
# The panel, also at import: its pages need only the session, and its handler for requests without
# one. /static serves app.js and the built assets; without `npm run build` dist/ is missing and the
# panel renders unstyled, but the app starts (check_dir=False).
from fastapi.staticfiles import StaticFiles
from src.web import STATIC_DIR
include_routers_web(app)
# The docs, the schema and /llms.txt, at import like the panel: they need only the session or a key.
include_docs(app, DOCS_PATH, REDOCS_PATH)
app.mount("/static", StaticFiles(directory=STATIC_DIR, check_dir=False), name="static")

# CORS only for origins named explicitly: with credentials, a wildcard makes Starlette echo any
# Origin back (d-7985ee-4e4aee). Without CORS_ALLOW_ORIGINS there is no cross-origin access.
from src.library.auth import parse_allowlist
CORS_ALLOW_ORIGINS = parse_allowlist(getenv_opt("CORS_ALLOW_ORIGINS"))
if CORS_ALLOW_ORIGINS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(CORS_ALLOW_ORIGINS),
        allow_methods=["*"],
        allow_headers=["*"],
        # A list's next page travels in `Link` (d-7985ee-3560bf); CORS hides it from a browser unless exposed.
        expose_headers=["Link"],
        allow_credentials=True)

# The session cookie is HTTPS-only unless SESSION_HTTPS_ONLY says otherwise, and lasts hours, not
# Starlette's default of 14 days. same_site stays "lax": "strict" breaks the OIDC callback.
app.add_middleware(
    SessionMiddleware,
    secret_key=getenv("SESSION_SECRET"),
    https_only=strToBool(getenv("SESSION_HTTPS_ONLY", "true")),
    max_age=int(getenv("SESSION_MAX_AGE", "43200")),
    same_site="lax")

# Unsafe requests must come from this origin, and responses carry a strict CSP (the docs routes are
# exempt: they load their assets from a CDN). Both sit inside RequestIdMiddleware.
from src.library.web_security import SameOriginMiddleware, SecurityHeadersMiddleware
# SecurityHeadersMiddleware is outside SameOriginMiddleware, so its 403 carries the headers too.
app.add_middleware(SameOriginMiddleware)
app.add_middleware(SecurityHeadersMiddleware, exempt_prefixes=csp_exempt_paths(DOCS_PATH, REDOCS_PATH))

# Added last, so it runs first: every request, including the session's 401s, gets an id and a line.
def error_response(scope: Any, error: BaseException) -> Any:
    """The answer to an exception no handler answered (d-7985ee-4a7337): JSON on /v1, a notice in the panel."""
    from src.web import panel_error_response

    if str(scope.get("path", "")).startswith("/v1"):
        return unexpected_error_response(scope, error)
    return panel_error_response(scope, error)


app.add_middleware(RequestIdMiddleware, on_finish=RECORDER.observe_request, error_response=error_response)
