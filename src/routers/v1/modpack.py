import re
from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Body, Depends, Path, Query, Request
from starlette.datastructures import UploadFile
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
from fastapi import Response
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from src.exceptions import HTTP_422_UNPROCESSABLE_ENTITY, CatalogPending
from src.routers.v1.jobs import accepted
from src.routers.v1 import examples
from src.routers.v1.openapi import DANGEROUS_403, Examples, accepted as accepted_202, errors, succeeds
from src.routers.v1.pagination import next_link
from src.routers.v1.params import BuildNumber, ModpackId, ModProjectId, PageBefore, PageLimit
from src.library.paging import DEFAULT_LIMIT
from src.routers.web.modpacks import _copy_room, _upload_room
from src.web import BUNDLE_REF
from src.model.jobs import Job
from src.model.users import Actor
from src.library.resolution import Lock
from src.model.audit import AuditPage
from src.model.modpack import ModpackBuild, ModpackBundle, ModpackBundleCreate, ModpackBundlePatch, ModpackReplacement, ModpackResolution, PackProject, ProjectOrigin, UpdateCheck
from src.dependences import *
from src.services.modpack import ApproveResult, ModList, VersionOption

router = APIRouter(
    tags=["modpack"],
)

# Examples of the bodies (FastAPI's `openapi_examples`: shown by the docs page, and checked against the route's own
# model by tests/test_openapi.py). Mod ids are real Modrinth ids: Sodium, Fabric API, Lithium.
BUNDLE_CREATE_EXAMPLES: Examples = {
    "minimal": {"summary": "A Fabric modpack, stable versions only",
                "value": {"name": "Survival", "description": "Our survival server", "version": "1.21.1",
                          "loader": "fabric"}},
    "with_rules": {"summary": "With a pin, a replacement rule and betas allowed",
                   "value": {"name": "Survival", "description": "Our survival server", "version": "1.21.1",
                             "loader": "fabric", "loader_version": "0.16.9", "channels": ["release", "beta"],
                             "pins": {"AANobbMI": "Yp8wLY1P"}, "replacements": {"P7dR8mSH": None},
                             "server_decisions": {"AANobbMI": False}}},
}
BUNDLE_PATCH_EXAMPLES: Examples = {
    "rename": {"summary": "Rename it; everything else stays", "value": {"name": "Survival 2"}},
    "pins": {"summary": "Pin one mod and drop the pin of another (null removes the key)",
             "value": {"pins": {"AANobbMI": "Yp8wLY1P", "gvQqBUqZ": None}}},
    "client_only": {"summary": "Keep a mod off the server, allow betas",
                    "value": {"server_decisions": {"AANobbMI": False}, "channels": ["release", "beta"]}},
}
REFS_EXAMPLES: Examples = {
    "slugs_and_ids": {"summary": "By slug or by Modrinth project id", "value": ["sodium", "P7dR8mSH"]},
}
VIA_EXAMPLES: Examples = {
    "to_native": {"summary": "Move a bridged mod to its native versions",
                  "value": {"project_id": "AANobbMI", "native": True}},
}
PIN_EXAMPLES: Examples = {
    "version": {"summary": "Pin Sodium to one of its versions", "value": {"version_id": "Yp8wLY1P"}},
}
BUILD_PATCH_EXAMPLES: Examples = {
    "name_and_star": {"summary": "Name a build and star it", "value": {"name": "Before the 1.21 update", "starred": True}},
    "stable": {"summary": "Mark it stable (Publish builds)", "value": {"stable": True}},
    "unname": {"summary": "Take its name away", "value": {"name": None}},
}


@router.get("/modpack", response_model=list[ModpackBundle], responses={**succeeds([examples.BUNDLE]), **errors(403, 422)})
@inject
async def bundle_find(
        request: Request,
        response: Response,
        limit: PageLimit = DEFAULT_LIMIT,
        before: PageBefore = None,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Every modpack, by pages, with its settings, its mods by Modrinth id, its pins and its build pointers. Needs a
    session, or an API key with read in Modpacks. A key limited to some modpacks gets only those, and nothing is resolved or asked
    of Modrinth: `modpack_resolve` resolves one."""
    page = await modpack.bundle_page(actor=actor, before=before, limit=limit)
    return next_link(request, response, page, limit)

@router.post("/modpack", response_model=ModpackBundle, responses=errors(403, 422))
@inject
async def bundle_create(
        bundle: ModpackBundleCreate = Body(openapi_examples=BUNDLE_CREATE_EXAMPLES),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Create a modpack from its name, Minecraft version and loader, with its channels, pins and rules if sent. Needs
    a session, or an API key with edit in Modpacks that reaches every modpack (a key limited to some gets 403). It
    starts with no mods and no builds: add mods with `project_add` and build with `build_create`. Not safe to repeat:
    each request creates another modpack, so after a lost answer look for it with `bundle_find` first."""
    response = await modpack.bundle_create(bundle=bundle, actor=actor)
    return response

@router.get("/modpack/{id}", response_model=ModpackBundle,
            responses={**succeeds(examples.BUNDLE), **errors(403, 404, 422)})
@inject
async def bundle_get(
        id: ModpackId,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """One modpack: its settings, its mods by Modrinth id, its pins with their origins, its replacement rules and its
    build pointers. Needs a session, or an API key with read in Modpacks that reaches this modpack. It does not
    resolve: `modpack_resolve` gives every mod with its dependencies and versions, `build_find` its builds."""
    response = await modpack.bundle_get(bundle_id=id, actor=actor)
    return response

@router.patch("/modpack/{id}", response_model=ModpackBundle, responses=errors(403, 404, 409, 422, described={
    403: DANGEROUS_403,
    409: "A pin older than its mod's floor sent without `confirm_downgrade=true` (`downgrade_refused`): the detail "
         "names each step back, and nothing is written.",
}))
@inject
async def bundle_update(
        id: ModpackId,
        bundle: ModpackBundlePatch = Body(openapi_examples=BUNDLE_PATCH_EXAMPLES),
        confirm_downgrade: bool = Query(False, description="save a pin before its mod's floor (the build in force, "
                                                           "a linked server): without it, such a pin is a 409"),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Change the fields sent and leave the rest; in `pins` and `server_decisions` a null removes the key, and in
    `replacements` a null leaves that dependency out of the resolution; a replacement acts on dependencies only, so a
    mod the pack asked for is taken out with `project_remove`. Needs a session, or an API key with edit in Modpacks that reaches this
    modpack. A pin older than the mod's floor (the build in force, a linked server) is a 409 `downgrade_refused` unless
    `confirm_downgrade=true`. Unless marked as operator, no API key changes the loader, the Minecraft version, a loader version already set or the
    bridges, confirms a step back, or makes client-only a mod that runs: each is a 403 `dangerous_action`."""
    response = await modpack.bundle_update(bundle_id=id, patch=bundle, actor=actor, confirm_downgrade=confirm_downgrade)
    return response

class ViaChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: str
    # True: to its native versions; False: back through its bridge.
    native: bool

@router.post("/modpack/{id}/via", response_model=ModpackBundle, responses=errors(403, 404, 409, 422, described={
    403: DANGEROUS_403,
    409: "Sent without `confirm_via=true` (`via_change_refused`): the detail describes the change and its risk, and "
         "nothing is written.",
}))
@inject
async def bundle_via(
        id: ModpackId,
        change: ViaChange = Body(openapi_examples=VIA_EXAMPLES),
        confirm_via: bool = Query(False, description="move the mod's way (native or through its bridge): without it, "
                                                     "a 409 that describes the change and its risk"),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Move a mod between its native versions and those it runs through its bridge (batch C, d-7985ee-7e602f). Needs
    a session, or an API key with edit in Modpacks that reaches this modpack. Without `confirm_via=true` it is a 409
    `via_change_refused` that describes the change, and nothing is written. Unless marked as operator, no API key confirms it (403
    `dangerous_action`): a mod's config or the world's data may not carry over. Safe to repeat: it sets the mod's
    way, and setting the same way again changes nothing."""
    return await modpack.via_set(id, change.project_id, change.native, actor, confirm=confirm_via)

@router.delete("/modpack/{id}/replacement/{project_id}", response_model=ModpackBundle, responses=errors(403, 404, 422))
@inject
async def bundle_replacement_delete(
        id: ModpackId,
        project_id: str = Path(description="The Modrinth project id whose rule is removed, as the modpack's "
                                           "`replacements` keys it; a slug is not looked up."),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Remove the modpack's own replacement rule for one mod, so the global rule, if any, applies again. Needs a
    session, or an API key with edit in Modpacks that reaches this modpack. It does not touch the global rules; and in
    `bundle_update`, a null replacement means «leave this dependency out», not «remove the rule». A replacement acts on
    dependencies only: a mod the pack asked for is taken out with `project_remove`."""
    return await modpack.bundle_replacement_delete(bundle_id=id, project_id=project_id, actor=actor)

@router.get("/modpack/{id}/project", response_model=list[PackProject], responses=errors(403, 404, 422))
@inject
async def project_find(
        id: ModpackId,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The mods of the modpack by Modrinth project id, each with where it came from (`pack`: what the modpack brings;
    `admin`: added by hand). Needs a session, or an API key with read in Modpacks that reaches this modpack. It lists
    only what was added, without dependencies or versions: `modpack_resolve` gives those."""
    return await modpack.project_find(bundle_id=id, actor=actor)

@router.post("/modpack/{id}/project", response_model=list[PackProject], responses=errors(403, 404, 422, 429, 502))
@inject
async def project_add(
        id: ModpackId,
        refs: list[str] = Body(openapi_examples=REFS_EXAMPLES),
        origin: ProjectOrigin = Query(ProjectOrigin.admin, description="pack: what the pack brings; admin: added by hand"),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Add Modrinth projects to the modpack, by slug or id, and answer its mods. All or nothing: a project Modrinth
    does not know refuses the whole request. Needs a session, or an API key with edit in Modpacks that reaches this
    modpack. It pins no version and builds nothing: the resolver picks the versions, `build_create` freezes them.
    Safe to repeat: a project the modpack already has is not added twice."""
    return await modpack.project_add(bundle_id=id, refs=refs, origin=origin, actor=actor)

@router.put("/modpack/{id}/project", response_model=list[PackProject], responses=errors(403, 404, 422, 429, 502,
                                                                                      described={403: DANGEROUS_403}))
@inject
async def pack_replace(
        id: ModpackId,
        refs: list[str] = Body(openapi_examples=REFS_EXAMPLES),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Replace what the modpack brings (origin `pack`) with these projects, by slug or id; what the admin added by
    hand stays. Needs a session, or an API key with edit in Modpacks that reaches this modpack. Unless marked as operator, no API key removes this
    way a mod the build in force or a linked server runs, or one of an active bridge (403 `dangerous_action`)."""
    return await modpack.pack_replace(bundle_id=id, refs=refs, actor=actor)

@router.delete("/modpack/{id}/project/{project_id}", response_model=list[PackProject],
               responses=errors(403, 404, 422, described={403: DANGEROUS_403}))
@inject
async def project_remove(
        id: ModpackId,
        project_id: ModProjectId,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Remove one mod from the modpack and answer the mods that remain. Needs a session, or an API key with edit in
    Modpacks that reaches this modpack. Unless marked as operator, no API key removes a mod the build in force or a linked server runs, or one of
    an active bridge (403 `dangerous_action`); a mod never built is open to a key."""
    return (await modpack.project_remove(bundle_id=id, project_id=project_id, actor=actor)).projects

# The reads and the pins the panel had and /v1 lacked (d-7985ee-8a1be1; N1 to N8 of the API keys inventory §9): each
# calls the panel's own service method, so both answer the same.

class SavedResolution(BaseModel):
    """The modpack's last saved resolution and whether the modpack changed since (`stale`)."""
    resolution: ModpackResolution = Field(description="The last resolution saved for the modpack.")
    stale: bool = Field(description="Whether the modpack changed since: resolving again may give another result.")

class PinChoice(BaseModel):
    """The version a mod is pinned to: a Modrinth version id of that mod."""
    model_config = ConfigDict(extra="forbid")
    version_id: str

@router.get("/modpack/{id}/mods", response_model=ModList,
            responses={**succeeds(examples.MOD_LIST), **errors(403, 404, 422)})
@inject
async def mod_list(
        id: ModpackId,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        checks: UpdateCheckService = Depends(Provide[Dependences.updateCheckService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The modpack's mods as the panel lists them: its projects, then the dependencies of its last saved resolution,
    each with its version in the latest build, the newer one the last update check found, its pin and pin options, its
    way (native or through a bridge) and the resolution's problems and suggestions. Needs a session, or an API key with
    read in Modpacks that reaches this modpack. It does not resolve: `stale` says the modpack changed since the saved
    resolution, and `modpack_resolve` resolves again. Missing icons are asked of Modrinth once, best effort, and kept in
    the catalog; nothing of the modpack is written."""
    check = await checks.latest(id, actor=actor)
    return await modpack.mod_list(id, check, actor=actor)

@router.get("/modpack/{id}/mods/{project_id}/versions", response_model=list[VersionOption],
            responses=errors(403, 404, 422, 429, 502))
@inject
async def project_versions(
        id: ModpackId,
        project_id: ModProjectId,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The versions one mod can be pinned to: those for the modpack's Minecraft version and loaders, in its channels
    (and the mod's channel exception), newest first. Needs a session, or an API key with read in Modpacks that reaches
    this modpack. From the catalog when it has the mod's list; otherwise Modrinth is asked once and the list is kept.
    Pin one with `pin_set`."""
    return await modpack.project_versions(id, project_id, actor=actor)

@router.get("/modpack/{id}/resolution", response_model=Optional[SavedResolution], responses=errors(403, 404, 422))
@inject
async def resolution_get(
        id: ModpackId,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The modpack's last saved resolution, without resolving again: every mod with its dependencies and versions,
    the problems and the mods still undecided, and `stale` when the modpack changed since. Needs a session, or an API
    key with read in Modpacks that reaches this modpack. A modpack never resolved answers null; `modpack_resolve`
    resolves and saves a new one."""
    found = await modpack.resolution(id, actor=actor)
    return SavedResolution(resolution=found[0], stale=found[1]) if found is not None else None

@router.get("/modpack/{id}/updates", response_model=Optional[UpdateCheck], responses=errors(403, 404, 422))
@inject
async def update_check_latest(
        id: ModpackId,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        checks: UpdateCheckService = Depends(Provide[Dependences.updateCheckService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The latest update check of the modpack (the panel's «Buscar actualizaciones» and the daily check): the build it
    checked and each newer version Modrinth has for its mods, a pinned mod marked `pinned`. Needs a session, or an API
    key with read in Modpacks that reaches this modpack. A modpack never checked answers null. It asks Modrinth nothing:
    a check runs in the panel or on its schedule, and nothing older than the build's version is ever listed."""
    await modpack.bundle_get(id, actor=actor)
    return await checks.latest(id, actor=actor)

@router.get("/modpack/{id}/audit", response_model=AuditPage, responses=errors(403, 404, 422))
@inject
async def bundle_audit(
        id: ModpackId,
        before: Optional[str] = Query(None, description="the id of the last event of the previous page"),
        limit: int = Query(50, ge=1, le=200, description="how many events, 1 to 200"),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        audit: AuditService = Depends(Provide[Dependences.auditService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Who did what to the modpack, newest first: its events of the panel's audit log, with the people and actions
    among them counted. Needs a session, or an API key with read in Modpacks that reaches this modpack. Only this
    modpack's events: `targets` is always empty, and the next page starts `before` the last event's id."""
    await modpack.bundle_get(id, actor=actor)
    return await audit.bundle_page(id, actor=actor, before_id=before, limit=limit)

@router.put("/modpack/{id}/pins/{project_id}", response_model=ModpackBundle,
            responses=errors(403, 404, 409, 422, 429, 502, described={
                403: DANGEROUS_403,
                409: "A version older than the mod's floor (the build in force, a linked server) sent without "
                     "`confirm_downgrade=true` (`downgrade_refused`): the detail names the step back and its risk, and "
                     "nothing is written; or the pin changed meanwhile (`conflict`): try again.",
                422: "Not a Modrinth id, a mod neither in the modpack nor named by its resolution, a version of another "
                     "mod, or one that changes the mod's way (native or through a bridge) (`unprocessable`); nothing "
                     "is written.",
            }))
@inject
async def pin_set(
        id: ModpackId,
        project_id: ModProjectId,
        pin: PinChoice = Body(openapi_examples=PIN_EXAMPLES),
        confirm_downgrade: bool = Query(False, description="pin a version before the mod's floor (the build in force, "
                                                           "a linked server): without it, such a pin is a 409"),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Pin one mod of the modpack, or a dependency its resolution names, to a version of that mod, as the panel's
    «fijar» does: only that pin changes. Needs a session, or an API key with edit in Modpacks that reaches this
    modpack. A version older than the mod's floor is a 409 `downgrade_refused` unless `confirm_downgrade=true`, and no
    API key confirms it (403 `dangerous_action`): going back may break worlds and configs. A version of the other way
    is a 422: `bundle_via` moves a mod's way."""
    return await modpack.pin_set(id, project_id, pin.version_id, actor, confirm_downgrade=confirm_downgrade)

@router.delete("/modpack/{id}/pins/{project_id}", response_model=ModpackBundle,
               responses=errors(403, 404, 409, 422, described={
                   409: "The pin changed meanwhile (`conflict`): try again.",
               }))
@inject
async def pin_unset(
        id: ModpackId,
        project_id: ModProjectId,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Unpin one mod, as the panel's «desfijar» does: the resolver chooses its version again, and never one older than
    its floor. Needs a session, or an API key with edit in Modpacks that reaches this modpack. A pin with origins (an
    imported modpack's version, a server's) keeps them on offer in the panel, with «resolución» in use; a mod with no
    pin is left as it is."""
    return await modpack.pin_unset(id, project_id, actor)

@router.post("/modpack/{id}/build", response_model=Job, status_code=202, responses={
    **accepted_202(example=examples.JOB_QUEUED), **errors(
    403, 404, 409, 422, described={
    409: "The modpack, resolved from the catalog, has problems or undecided mods (`build_blocked`), or a build of the "
         "other kind (normal or test) is running (`conflict`).",
})})
@inject
async def build_create(
        id: ModpackId,
        response: Response,
        test: bool = Query(False, description="a test build (O8 B1): never the latest nor the recommended until approved"),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Queue the modpack's next build: 202 with its job, the panel's own; poll `job_get`. Needs a session, or an API
    key with edit in Publish builds that reaches this modpack. A modpack with problems or undecided mods is a 409
    `build_blocked` before anything is queued. A test build is never the latest nor the recommended until approved,
    and no build is installed on a server. Not safe to repeat: while its job is active, asking again answers that job
    (the other kind, normal or test, is a 409), but once it ended asking again queues another build; after a lost
    answer, read `build_find` or the job first."""
    return accepted(await modpack.build_request(bundle_id=id, actor=actor, test=test), response)

@router.get("/modpack/{id}/build", response_model=list[ModpackBuild], responses=errors(403, 404, 422))
@inject
async def build_find(
        id: ModpackId,
        request: Request,
        response: Response,
        limit: PageLimit = DEFAULT_LIMIT,
        before: PageBefore = None,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The modpack's builds, each frozen with the lock it resolved, its loader version and its marks (test, name, star,
    stable). Needs a session, or an API key with read in Modpacks that reaches this modpack. Nothing is resolved again:
    a build never changes what it froze."""
    page = await modpack.build_page(id, actor=actor, before=before, limit=limit)
    return next_link(request, response, page, limit)

@router.get("/modpack/{id}/build/{number}", response_model=ModpackBuild, responses=errors(403, 404, 422))
@inject
async def build_get(
        id: ModpackId,
        number: BuildNumber,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """One build of the modpack by its number: the request it resolved, the lock it froze, its loader version and its
    marks. Needs a session, or an API key with read in Modpacks that reaches this modpack. It installs nothing:
    updating a server with a build is the panel's."""
    return await modpack.build_get(bundle_id=id, number=number, actor=actor)

@router.get("/modpack/{id}/build/{number}/mrpack", response_class=Response, responses={
    200: {"description": "The .mrpack, as an attachment named after the modpack and the build.",
          "content": {"application/x-modrinth-modpack+zip": {"schema": {"type": "string", "format": "binary"}}}},
    **errors(403, 404, 422),
})
@inject
async def build_mrpack(
        id: ModpackId,
        number: BuildNumber,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The build as a .mrpack for players: the same files the server gets, by Modrinth URL. Needs a session, or an API
    key with read in Modpacks that reaches this modpack. Local files (jars not on Modrinth) are never in it."""
    filename, data = await modpack.build_mrpack(bundle_id=id, number=number, actor=actor)
    return Response(content=data, media_type="application/x-modrinth-modpack+zip",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})

@router.post("/modpack/{id}/build/{number}/approve", response_model=ApproveResult,
             responses=errors(403, 404, 422, described={403: DANGEROUS_403}))
@inject
async def build_approve(
        id: ModpackId,
        number: BuildNumber,
        recommend: bool = Query(False, description="recommend it too (H2: a test is never recommended unapproved)"),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Approve a test build (O8 B1): latest moves to it if it is the newest, and with `recommend=true` the recommended
    too; `recommended` says whether it is the recommended after the call. Needs a session, or an API key with edit in
    Publish builds that reaches this modpack. Unless marked as operator, no API key recommends a build older than the one in force (403
    `dangerous_action`). Safe to repeat: a second approval changes nothing and answers `approved` false."""
    return await modpack.build_approve(bundle_id=id, number=number, actor=actor, recommend=recommend)

class BuildPatch(BaseModel):
    """What changes in a build after it is made (O8 B2, B3): its name (empty or null takes it away)
    and its star. Nothing it froze."""
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = None
    starred: Optional[bool] = None
    stable: Optional[bool] = None

    @field_validator("starred", "stable")
    @classmethod
    def a_mark_is_true_or_false(cls, value: Optional[bool]) -> bool:
        """A mark sent as null is refused (422), never a 200 that does nothing (review of tanda 1)."""
        if value is None:
            raise ValueError("send true or false, or leave the field out")
        return value


@router.patch("/modpack/{id}/build/{number}", response_model=ModpackBuild, responses=errors(403, 404, 422))
@inject
async def build_patch(
        id: ModpackId,
        number: BuildNumber,
        patch: BuildPatch = Body(openapi_examples=BUILD_PATCH_EXAMPLES),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Name, star or mark a build stable; a field left out is left as it is, and an empty body is a 422. Needs a
    session, or an API key with edit in Modpacks for `name` and `starred` and in Publish builds for `stable`, that
    reaches this modpack. Every area the fields need is asked before anything is written, and nothing the build froze
    ever changes."""
    if not patch.model_fields_set:
        raise HTTP_422_UNPROCESSABLE_ENTITY("Send `name`, `starred`, `stable` or several")
    return await modpack.build_patch(id, number, patch.model_dump(include=patch.model_fields_set), actor)

@router.put("/modpack/{id}/recommended/{number}", response_model=ModpackBundle,
            responses=errors(403, 404, 409, 422, described={
                403: DANGEROUS_403,
                409: "The build is a test build not yet approved (`conflict`): approve it first.",
            }))
@inject
async def build_recommend(
        id: ModpackId,
        number: BuildNumber,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Point the modpack's recommended build at this one; going back is pointing at an older one. Needs a session, or
    an API key with edit in Publish builds that reaches this modpack. Unless marked as operator, no API key points it at a build older than the
    one in force (403 `dangerous_action`), and nothing is installed on a server."""
    return await modpack.build_recommend(bundle_id=id, number=number, actor=actor)

@router.post("/modpack/{id}/catalog", response_model=Job, status_code=202,
             responses={**accepted_202(), **errors(403, 404, 422)})
@inject
async def modpack_catalog(
        id: ModpackId,
        response: Response,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor),
        ):
    """Check the modpack's mods against Modrinth now (the panel's «Actualizar desde Modrinth», key `catalog:<id>`):
    202 with the catalog job; poll `job_get`. Needs a session, or an API key with edit in Modpacks that reaches this
    modpack. Once a minute per modpack; it changes none of the modpack's mods, pins or builds. Safe to repeat: while
    its job is active asking again answers that job, within the minute it is a 429 `quota_exceeded`, and later it
    only checks Modrinth again."""
    return accepted(await modpack.catalog_refresh(id, actor), response)

def _into(into: Optional[str]) -> Optional[str]:
    if into and not re.fullmatch(BUNDLE_REF, into):
        raise HTTP_422_UNPROCESSABLE_ENTITY("Ese modpack no existe")
    return into or None

@router.post("/modpack/import/modrinth", response_model=Job, status_code=202,
             responses={**accepted_202(), **errors(403, 404, 422)})
@inject
async def modpack_import_modrinth(
        response: Response,
        ref: str = Query(..., min_length=1, max_length=500, description="A Modrinth modpack: URL, slug or id"),
        into: Optional[str] = Query(None, description="A pack whose content it replaces; a new pack if empty"),
        importer: ModpackImportService = Depends(Provide[Dependences.modpackImportService]),
        actor: Actor = Depends(get_current_actor),
        ):
    """Import a modpack published on Modrinth, as the panel does: 202 with the `modpack_import` job, whose checkpoint
    holds the report; poll `job_get`. Needs a session, or an API key with edit in Import: a new modpack (no `into`)
    needs a key for every modpack, and `into` must be within the key's. With `into` it replaces what that modpack
    brings and keeps what the admin added; it never builds nor touches a server. Not safe to repeat: each request
    queues another import, and without `into` each makes another modpack."""
    return accepted(await importer.import_modrinth(ref.strip(), actor, into=_into(into)), response)

@router.post("/modpack/import/mrpack", response_model=Job, status_code=202,
             responses={**accepted_202(), **errors(403, 404, 413, 422, 429, described={
                 413: "The upload is past 1 GiB (`content_too_large`); nothing is written.",
                 429: "Or the temporary disk the uploads in flight and the files kept for their jobs may take is full "
                      "(`quota_exceeded`).",
             })},
             openapi_extra={"requestBody": {"content": {"multipart/form-data": {"schema": {
                 "type": "object", "required": ["archivo"],
                 "properties": {"archivo": {"type": "string", "format": "binary",
                                            "description": "A .mrpack (50 MiB at most) or a Prism instance zip (1 GiB)"}}}}}}})
@inject
async def modpack_import_mrpack(
        request: Request,
        response: Response,
        into: Optional[str] = Query(None, description="A pack whose content it replaces; a new pack if empty"),
        importer: ModpackImportService = Depends(Provide[Dependences.modpackImportService]),
        actor: Actor = Depends(get_current_actor),
        ):
    """Import an uploaded .mrpack, Prism instance zip or CurseForge zip (multipart field `archivo`; the last needs the
    owner's CurseForge key), as the panel does: 202 with the `modpack_import` job, which reads the kept file (O6), so a
    file that is not a pack, a .mrpack past 50 MiB or a pack for another target than `into` fails the job, naming why.
    Needs a session, or an API key with edit in Import (a new modpack needs a key for every modpack, and `into` must be
    within the key's), checked before anything is reserved. Any upload past 1 GiB is a 413, and past the temporary
    disk the uploads in flight and the kept files may take, a 429 (the form is read only after reserving it); nothing
    is built nor sent to a server. Not safe to repeat: each upload queues another import, and without `into` each
    makes another modpack."""
    await importer.import_allowed(actor, into=_into(into))
    async with _upload_room(request):
        form = await request.form(max_files=1, max_fields=1)
        archivo = form.get("archivo")
        if not isinstance(archivo, UploadFile):
            raise HTTP_422_UNPROCESSABLE_ENTITY("The file is missing (field 'archivo')")
        async with _copy_room(archivo):
            job = await importer.import_upload(archivo.file, archivo.filename or "", actor, into=_into(into))
            return accepted(job, response)

@router.post("/modpack/import/curseforge", response_model=Job, status_code=202,
             responses={**accepted_202(), **errors(403, 404, 422)})
@inject
async def modpack_import_curseforge_code(
        response: Response,
        code: str = Query(..., min_length=1, max_length=40, description="A CurseForge profile code (it lives 7 days)"),
        into: Optional[str] = Query(None, description="A pack whose content it replaces; a new pack if empty"),
        importer: ModpackImportService = Depends(Provide[Dependences.modpackImportService]),
        actor: Actor = Depends(get_current_actor),
        ):
    """Import a CurseForge profile code, as the panel does: 202 with the `modpack_import` job; poll `job_get`. Needs a
    session, or an API key with edit in Import: a new modpack (no `into`) needs a key for every modpack, and `into`
    must be within the key's. Only with the owner's CurseForge key (422 without it); it uses an undocumented
    CurseForge endpoint (C5), and nothing of CurseForge's is kept. Not safe to repeat: each request queues another
    import, and without `into` each makes another modpack."""
    return accepted(await importer.import_curseforge_code(code, actor, into=_into(into)), response)

@router.post("/modpack/{id}/resolve", response_model=Lock, responses={
    **succeeds(examples.LOCK),
    **accepted_202("The catalog lacks something: the catalog job that brings it. Poll `job_get` at `Location`, "
                   "then ask again.", model=Job, example=examples.CATALOG_JOB),
    **errors(403, 404, 422, 429, 502),
})
@inject
async def modpack_resolve(
        id: ModpackId,
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor),
        ):
    """
    Resolve the modpack from the catalog: every mod with its dependencies and versions, the replacement rules applied,
    and the problems found. Needs a session, or an API key with edit in Modpacks that reaches this modpack (the result
    is saved, to show it). When the catalog lacks something, 202 with the catalog job that brings it (spec
    2026-10-09-economia-de-requests); poll `job_get` and ask again. Nothing is installed and no build is made. Safe
    to repeat: it resolves again and saves the result in place of the last one.
    """
    try:
        return await modpack.resolve(bundle_id=id, actor=actor)
    except CatalogPending as pending:
        # The body is what `accepted` answers: an active catalog job may hold an operator's traceback (review of M2).
        located = Response()
        job = accepted(pending.job, located)
        return JSONResponse(status_code=202, content=jsonable_encoder(job),
                            headers={"Location": located.headers["Location"]})

@router.get("/replacement", response_model=list[ModpackReplacement], responses=errors(403))
@inject
async def replacement_find(
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The global replacement rules: wherever a dependency asks for `project_id`, its `replacement` instead, or
    nothing if it is null. Needs a session, or an API key with read in Global replacements. Each modpack can add or
    override them in its own `replacements`, which this does not list."""
    return await modpack.replacement_find(actor=actor)

@router.put("/replacement/{project_id}", response_model=ModpackReplacement, responses=errors(403, 422))
@inject
async def replacement_set(
        project_id: str = Path(description="The Modrinth project id a dependency asks for, not its slug: a rule "
                                           "keyed by a slug is saved but never applies."),
        replacement: Optional[str] = Query(None, description="The substitute project id; empty drops the dependency"),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Set the global rule for one project: its substitute, or none to drop that dependency in every modpack. Needs a
    session, or an API key with edit in Global replacements that reaches every modpack (a key limited to some gets
    403). It takes effect at each modpack's next resolution, and a modpack's own rule for the project wins over it."""
    return await modpack.replacement_set(project_id=project_id, replacement=replacement, actor=actor)

@router.delete("/replacement/{project_id}", response_model=bool, responses=errors(403, 404, 422))
@inject
async def replacement_delete(
        project_id: str = Path(description="The Modrinth project id whose global rule is removed, as "
                                           "`replacement_find` lists it; a slug is not looked up."),
        modpack: ModpackService = Depends(Provide[Dependences.modpackService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Remove the global rule for one project; it answers `true`, and a project without a rule is a 404. Needs a
    session, or an API key with edit in Global replacements that reaches every modpack (a key limited to some gets
    403). A modpack's own rule for that project stays."""
    return await modpack.replacement_delete(project_id=project_id, actor=actor)
