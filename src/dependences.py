from authlib.integrations.starlette_client import OAuth, OAuthError
from dependency_injector import containers, providers
from dependency_injector.wiring import Provide, inject
from typing import Optional
from fastapi import HTTPException, Request, Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from src.library.api.client import (
    Downloader,
    LoaderMetaAPI,
    ModrinthAPI,
    PterodactylAPI,
)
from src.database import (
    ApiKeyDatabase,
    AuditDatabase,
    DiagnosticsDatabase,
    HealthDatabase,
    JobDatabase,
    UsersDatabase,
    ModpackDatabase,
    KnowledgeDatabase,
    ModrinthDatabase,
    NoteDatabase,
    PterodactylDatabase,
    UpdateCheckDatabase,
)
from src.services.audit import TargetNames
from src.services.jobs import WorkerBeat
from src.library.diagnostics import RECORDER
from src.services.notify import Notifier
from src.services.update import UpdateService
from src.services.modpack_import import ModpackImportService
from src.library.api.client.curseforge import CurseForgeAPI
from src.library.api.limiter import CURRENT_USER, RateLimiter, quota_user
from src.services import (
    ApiKeyService,
    AuditService,
    DiagnosticsService,
    HealthService,
    JobService,
    UsersService,
    ModpackService,
    KnowledgeService,
    ModrinthService,
    NoteService,
    PterodactylService,
    UpdateCheckService,
)
from src.model.users import (
    Actor,
    UsersInternal
)
from src.library.auth.roles import actor_from_session
from src.services.users import OIDC_OPERATOR_GROUPS
from src.library.utils import getenv, getenv_opt
from src.exceptions import *

class Dependences(containers.DeclarativeContainer):
    authlib_oauth: providers.Singleton[OAuth] = providers.Singleton(OAuth)
    downloader = providers.Singleton(Downloader)
    # E4: 240 requests a minute for the whole app (Modrinth cuts at 300 per IP) and 60 per user.
    modrinthLimiter = providers.Singleton(RateLimiter, per_minute=240, per_user=60)
    modrinthAPI = providers.Singleton(ModrinthAPI, limiter=modrinthLimiter)
    # Optional (C1): the owner's own key; without it CurseForge is off and nothing calls it.
    curseforgeAPI = providers.Singleton(CurseForgeAPI, api_key=getenv_opt("CURSEFORGE_API_KEY"))
    pterodactylAPI = providers.Singleton(PterodactylAPI)
    loaderAPI = providers.Singleton(LoaderMetaAPI)

    healthDatabase = providers.Singleton(HealthDatabase)
    jobDatabase = providers.Singleton(JobDatabase)
    auditDatabase = providers.Singleton(AuditDatabase)
    diagnosticsDatabase = providers.Singleton(DiagnosticsDatabase)
    notifier = providers.Singleton(Notifier, jobDatabase)
    usersDatabase = providers.Singleton(UsersDatabase)
    modpackDatabase = providers.Singleton(ModpackDatabase)
    modrinthDatabase = providers.Singleton(ModrinthDatabase)
    pterodactylDatabase = providers.Singleton(PterodactylDatabase)
    updateCheckDatabase = providers.Singleton(UpdateCheckDatabase)
    noteDatabase = providers.Singleton(NoteDatabase)
    knowledgeDatabase = providers.Singleton(KnowledgeDatabase)
    apiKeyDatabase = providers.Singleton(ApiKeyDatabase)

    workerBeat = providers.Singleton(WorkerBeat)
    healthService = providers.Singleton(HealthService, healthDatabase, workerBeat)
    usersService = providers.Singleton(UsersService, usersDatabase)
    modrinthService = providers.Singleton(ModrinthService, modrinthAPI, modrinthDatabase)
    targetNames = providers.Singleton(TargetNames, modpackDatabase, pterodactylDatabase, modrinthDatabase)
    auditService = providers.Singleton(AuditService, auditDatabase, targetNames)
    # API keys (d-7985ee-36a9c9): created, listed, revoked and resolved; the switch is API_KEYS. Before the services
    # whose jobs a key can queue: a build or an import runs as that key again (task 8).
    apiKeyService = providers.Singleton(ApiKeyService, apiKeyDatabase, usersService, auditService)
    # O7: the file of usage and errors; the version is the one the image was built with.
    diagnosticsService = providers.Singleton(DiagnosticsService, diagnosticsDatabase, version=getenv("VERSION", "dev"), recorder=providers.Object(RECORDER), audit=auditService)
    pterodactylService = providers.Singleton(PterodactylService, pterodactylAPI, pterodactylDatabase, modrinthAPI, modrinthDatabase, modpackDatabase, auditService, jobDB=jobDatabase, keys=apiKeyService)
    modpackService = providers.Singleton(ModpackService, modpackDatabase, modrinthDatabase, modrinthAPI, loaderAPI, auditService, notifier, pterodactylDatabase, jobDB=jobDatabase, keys=apiKeyService)
    jobService = providers.Singleton(JobService, jobDatabase, pterodactylService, pterodactylDatabase, auditService, notifier, keys=apiKeyService)
    updateService = providers.Singleton(UpdateService, pterodactylAPI, pterodactylService, pterodactylDatabase, modpackDatabase, downloader, jobDatabase, auditService, notifier, keys=apiKeyService)
    modpackImportService = providers.Singleton(ModpackImportService, modpackService, modpackDatabase, modrinthDatabase, modrinthAPI, downloader, auditService, jobDB=jobDatabase, curseforge=curseforgeAPI, keys=apiKeyService)
    updateCheckService = providers.Singleton(UpdateCheckService, modpackDatabase, modrinthAPI, modrinthDatabase, updateCheckDatabase, jobDatabase, auditService, notifier)
    # O8 tanda 2: notes on builds and mods' versions.
    noteService = providers.Singleton(NoteService, noteDatabase, auditService, pterodactylDatabase, modpackDatabase)
    # O8 tanda 3: the knowledge base.
    knowledgeService = providers.Singleton(KnowledgeService, knowledgeDatabase, modrinthDatabase, modrinthAPI, auditService, modpackDatabase, noteDatabase)

async def close_clients(container: Dependences) -> None:
    """Close the HTTP session each client keeps (i-7985ee-57034c); the lifespan calls it on shutdown."""
    for client in (container.downloader(), container.modrinthAPI(), container.pterodactylAPI(), container.loaderAPI()):
        await client.close()
    await container.notifier().close()

@inject
def configure_oauth2(
        authlib_oauth: OAuth = Depends(Provide[Dependences.authlib_oauth])
        ) -> None:
    authlib_oauth.register(
        name='oauth2',
        client_id=getenv("OIDC_CLIENT_ID"),
        client_secret=getenv("OIDC_CLIENT_SECRET"),
        server_metadata_url=getenv("OIDC_METADATA_URL"),
        client_kwargs={'scope': 'openid email profile'},
    ) # type: ignore

# API keys travel only in `Authorization: Bearer` (API keys plan, task 4): never a cookie or the query, which end up
# in logs and in a browser's hands. auto_error=False: no header falls through to the session, and the 401s are ours.
bearer_scheme = HTTPBearer(auto_error=False, description=(
    # The schema's `securityScheme` (T16): what the key is, and how a 403 names what it lacks.
    "A personal API key (`mpc_…`), created in the panel and sent as `Authorization: Bearer <key>`. It does only what "
    "its owner gave it, area by area (`modpacks`, `builds`, `notes`, `knowledge`, `replacements`, `import`, "
    "`servers`, each none, read or edit; `servers` only none or read), and may be limited to some modpacks. A 403 `insufficient_scope` names the "
    "permission it lacks in `WWW-Authenticate`, as `Bearer error=\"insufficient_scope\", scope=\"modpacks:edit\"`; "
    "without a `scope`, the refusal does not come down to one permission (a choice between areas, a key limited to "
    "some modpacks, or what no key does)."))

# RFC 6750 §3: a 401 without credentials names the scheme, with no error code.
BEARER_CHALLENGE = {"WWW-Authenticate": "Bearer"}


async def _key_actor(request: Request, credentials: Optional[HTTPAuthorizationCredentials],
                     keys: ApiKeyService) -> Optional[Actor]:
    """The Actor of a request's API key, or None when it brings no `Authorization` header. The header decides over
    the session cookie (d-7985ee-9118ec): one that is not a usable `Bearer` is the same 401 as a bad key."""
    if request.headers.get("authorization") is None:
        return None
    if credentials is None:
        raise InvalidToken()
    actor = await keys.key_resolve(credentials.credentials)
    # The key's own Modrinth quota, never its owner's in the panel (task 8).
    CURRENT_USER.set(quota_user(actor.iss, actor.sub, actor.key.id if actor.key else None))
    return actor


def _session_actor(request: Request) -> Actor:
    try:
        return actor_from_session(request.session, OIDC_OPERATOR_GROUPS)
    except HTTPException as error:
        if error.status_code == 401:
            raise HTTP_401_UNAUTHORIZED("Not authenticated", headers=BEARER_CHALLENGE) from error
        raise


@inject
async def get_current_user(
        request: Request,
        credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
        users: UsersService = Depends(Provide[Dependences.usersService]),
        keys: ApiKeyService = Depends(Provide[Dependences.apiKeyService]),
        ) -> UsersInternal:
    keyed = await _key_actor(request, credentials, keys)
    if keyed is not None:
        # The key's owner, as stored; `key_resolve` has just found them, so a miss is a race with a deletion.
        owner = await users.user_find(keyed.iss, keyed.sub)
        if owner is None:
            raise InvalidToken()
        return owner
    user = request.session.get('user')
    if not user:
        raise HTTP_401_UNAUTHORIZED("Not authenticated", headers=BEARER_CHALLENGE)
    # The requests to Modrinth this request makes count against this user's quota (E4); a session
    # without an identity (legacy) is left unnamed, as before.
    try:
        actor = actor_from_session(request.session, OIDC_OPERATOR_GROUPS)
        CURRENT_USER.set(f"{actor.iss}|{actor.sub}")
    except HTTPException:
        pass
    return UsersInternal.model_validate_json(user)

@inject
async def get_current_actor(
        request: Request,
        credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
        keys: ApiKeyService = Depends(Provide[Dependences.apiKeyService]),
        ) -> Actor:
    """The caller of a /v1 request: its API key when it brings `Authorization`, otherwise its session. The panel uses
    `get_web_actor`, which reads only the session. Left on `request.state.actor`, where the error handlers read
    whether the caller may see an error's `debug` (d-7985ee-4a7337)."""
    keyed = await _key_actor(request, credentials, keys)
    if keyed is not None:
        request.state.actor = keyed
        return keyed
    actor = _session_actor(request)
    # The requests to Modrinth this request makes count against this user's quota (E4).
    CURRENT_USER.set(f"{actor.iss}|{actor.sub}")
    request.state.actor = actor
    return actor
