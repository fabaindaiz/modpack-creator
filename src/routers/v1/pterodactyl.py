from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Query, Response
from typing import Optional
from src.library.scan import Comparison, LocalFile
from src.model.modpack import PackProject
from src.model.jobs import Job
from src.model.pterodactyl import PterodactylServer, ServerScan
from src.model.pterodactyl.server import PterodactylFile
from src.routers.v1.jobs import accepted
from src.routers.v1.openapi import CLOSED_403, OPERATOR_403, accepted as accepted_202, errors
from src.routers.v1.params import ServerId
from src.dependences import *

router = APIRouter(
    tags=["pterodactyl"],
)

# A server's job: one at a time per server.
ACTIVE_JOB_409 = "The server already has an active job (`conflict`)."

@router.get("/server/external", response_model=list[PterodactylServer], responses=errors(403, 429, 502))
@inject
async def server_external(
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """
    Every server the Pterodactyl panel's key can see, asked of the panel now, registered here or not. Needs a session,
    or an API key with read in Servers; a key limited to some modpacks gets only the registered servers linked to
    them. It only reads the panel: registering a server is `server_create`.
    """
    response = await pterodactylService.server_external(actor=actor)
    return response

@router.get("/server", response_model=list[PterodactylServer], responses=errors(403))
@inject
async def server_find(
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The servers registered here, each with the modpack it is linked to (`bundle_id`). Needs a session, or an API
    key with read in Servers; a key limited to some modpacks gets only the servers linked to them. It reads the base,
    not the panel: `server_external` asks the panel."""
    return await pterodactylService.server_find(actor=actor)

@router.post("/server", response_model=PterodactylServer, responses=errors(403, 409, 422, 429, 502, described={
    403: CLOSED_403,
}))
@inject
async def server_create(
        uuid: str = Query(..., description="The server's uuid in the Pterodactyl panel, as `server_external` lists it."),
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """
    Register a server of the Pterodactyl panel here, by its uuid, as the panel describes it now. Needs a session or
    an API key marked as operator: no other API key does it, whatever its permissions (403 `insufficient_scope`). It reads the panel and writes nothing to the
    server; linking it to a modpack is `server_link_bundle`. Not safe to repeat: each request registers the server
    again, so after a lost answer look for it with `server_find` first.
    """
    response = await pterodactylService.server_create(uuid=uuid, actor=actor)
    return response

@router.patch("/server", response_model=PterodactylServer, responses=errors(403, 404, 422, 429, 502, described={
    403: CLOSED_403,
}))
@inject
async def server_update(
        server_id: str = Query(..., description="The registered server's id here, its `_id` as `server_find` "
                                                "lists it."),
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """
    Refresh a registered server with what the Pterodactyl panel says of it now, keeping the modpack it is linked to.
    Needs a session or an API key marked as operator: no other API key does it, whatever its permissions (403
    `insufficient_scope`). It reads the panel and
    writes nothing to the server.
    """
    response = await pterodactylService.server_update(server_id=server_id, actor=actor)
    return response

@router.get("/server/{id}", response_model=PterodactylServer, responses=errors(403, 404, 422))
@inject
async def server_get_id(
        id: ServerId,
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """One registered server and the modpack it is linked to (`bundle_id`). Needs a session, or an API key with read in
    Servers; for a key limited to some modpacks, a server not linked to them is a 404, as one that does not exist. It
    reads the base, not the panel."""
    response = await pterodactylService.server_get(id, actor=actor)
    return response

@router.get("/server/{id}/files", response_model=list[PterodactylFile], responses=errors(403, 404, 422, 429, 502,
                                                                                         described={403: CLOSED_403}))
@inject
async def server_files_get_id(
        id: ServerId,
        directory: str = Query("/", description="The server directory to list, from its root."),
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The files of a directory of the server, asked of the Pterodactyl panel now. Needs a session or an API key
    marked as operator: no other API key lists a server's files, whatever its permissions (403 `insufficient_scope`, d-7985ee-658aa9). It lists only: it reads no
    file's content and changes none."""
    response = await pterodactylService.server_files(id, directory, actor=actor)
    return response

@router.put("/server/{id}/bundle", response_model=PterodactylServer, responses=errors(403, 404, 409, 422, described={
    403: OPERATOR_403,
}))
@inject
async def server_link_bundle(
        id: ServerId,
        bundle_id: Optional[str] = Query(None, description="The bundle this server runs; empty unlinks it"),
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Link the server to the modpack it runs, or unlink it with an empty `bundle_id`: scans are compared with it by
    default, and its versions become floors of that modpack. Needs the operator role: a session's, or an API key marked as operator
    (d-7985ee-734fba). Nothing is installed on the server."""
    return await pterodactylService.server_link_bundle(id, bundle_id, actor=actor)

@router.post("/server/{id}/import", response_model=Job, status_code=202, responses={**accepted_202(), **errors(
    403, 404, 409, 422, described={
    403: OPERATOR_403,
    409: ACTIVE_JOB_409,
})})
@inject
async def server_import(
        id: ServerId,
        response: Response,
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """
    Queue the server's import (T1, U5/S7): it scans, then brings into its modpack the jars the modpack does not
    explain, by hash as the admin's, by metadata as candidates to confirm, the rest as local files. Needs the operator role: a session's, or an API key marked as operator
    (d-7985ee-734fba). Nothing is written to the
    server. Not safe to repeat: while its job is active, asking again answers that job, but once it ended asking again
    queues another import; read the job first.
    """
    return accepted(await pterodactylService.import_request(id, actor=actor), response)

@router.post("/server/{id}/import/confirm", response_model=list[PackProject],
             responses=errors(403, 404, 422, described={403: OPERATOR_403}))
@inject
async def server_import_confirm(
        id: ServerId,
        path: str = Query(..., description="The jar's path on the server, as the latest scan lists it."),
        project_id: str = Query(..., description="The Modrinth project id the jar is, not its slug: the claim keeps "
                                                 "it as sent."),
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Confirm that a jar of the server, found by an import, is this Modrinth project, and answer the modpack's mods.
    Needs the operator role: a session's, or an API key marked as operator (d-7985ee-734fba). It changes the
    modpack, never the server. Safe to repeat: a project or jar the modpack already has is not added twice."""
    return await pterodactylService.import_confirm(id, path, project_id, actor=actor)

@router.post("/server/{id}/import/local", response_model=list[LocalFile],
             responses=errors(403, 404, 422, described={403: OPERATOR_403}))
@inject
async def server_import_local(
        id: ServerId,
        path: str = Query(..., description="The jar's path on the server, as the latest scan lists it."),
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Keep a jar of the server as a local file of its modpack (a jar not on Modrinth, known by its hash), and answer
    the modpack's local files. Needs the operator role: a session's, or an API key marked as operator
    (d-7985ee-734fba). A local file stays on the server and never goes into a .mrpack. Safe to repeat: a jar the modpack
    already keeps, by its hash, is not added twice."""
    return await pterodactylService.import_local(id, path, actor=actor)

@router.post("/server/{id}/update", response_model=Job, status_code=202, responses={**accepted_202(), **errors(
    403, 404, 409, 422, described={
    403: OPERATOR_403,
    409: "The server already has an active job, is linked to no modpack, or its modpack has no build (`conflict`).",
})})
@inject
async def server_update_build(
        id: ServerId,
        response: Response,
        build: Optional[int] = Query(None, description="Build number; by default the recommended, else the latest"),
        dry_run: bool = Query(True, description="Read and verify everything, write nothing; false to really update"),
        updates: UpdateService = Depends(Provide[Dependences.updateService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """
    Queue an update of the server to a build of its modpack; follow it with `job_get`. Needs the operator role: a session's, or an API key marked as operator
    (d-7985ee-734fba). It is a dry run unless `dry_run=false`,
    and even then nothing is written unless the installation enables Pterodactyl writes (`PTERODACTYL_WRITES`). Not
    safe to repeat: while the server has an active job asking again is a 409, but once it ended each request runs
    another update, so follow the first with `job_get`.
    """
    return accepted(await updates.enqueue_update(id, actor=actor, build=build, dry_run=dry_run), response)

@router.post("/server/{id}/rollback", response_model=Job, status_code=202, responses={**accepted_202(), **errors(
    403, 404, 409, 422, described={
    403: OPERATOR_403,
    409: "The job is not the latest failed update of this server, was a dry run, or the server already has an active "
         "job (`conflict`).",
})})
@inject
async def server_rollback(
        id: ServerId,
        response: Response,
        update: str = Query(..., description="The id of the failed update job"),
        mode: str = Query(..., description="A: bring the old jars back. B: restore the pre-update backup (loses what was played since)"),
        updates: UpdateService = Depends(Provide[Dependences.updateService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Queue undoing a failed update: `A` brings the old jars back, `B` restores the backup taken before it (losing
    what was played since). Needs the operator role: a session's, or an API key marked as operator
    (d-7985ee-734fba). It is never automatic, and it writes only if Pterodactyl writes are enabled. Not safe to repeat: while
    the server has an active job asking again is a 409, but once it ended each request rolls back again, so follow
    the first with `job_get`."""
    return accepted(await updates.enqueue_rollback(id, update, mode, actor=actor), response)

@router.post("/server/{id}/scan", response_model=Job, status_code=202, responses={**accepted_202(), **errors(
    403, 404, 409, 422, described={
    403: CLOSED_403,
    409: ACTIVE_JOB_409,
})})
@inject
async def server_scan(
        id: ServerId,
        response: Response,
        directory: str = Query("/mods", description="The server directory to scan, from its root."),
        full: bool = Query(False, description="Hash every jar again, trusting no cached hash"),
        jobs: JobService = Depends(Provide[Dependences.jobService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """
    Queue a scan of a directory of the server (which jars it has, and which Modrinth version each is), as
    `server_scan_job` does: 202 with the `server_scan` job; poll `job_get`, then `server_scan_latest` for the result.
    Needs a session or an API key marked as operator: no other API key queues a scan, whatever its permissions (403
    `insufficient_scope`). It only reads the server; it once answered the scan itself, made inside the request (O6). Safe to repeat: while the
    server has an active job asking again is a 409, and a later scan reads the server again and is kept as the
    newest of its scans.
    """
    return accepted(await jobs.enqueue_scan(id, actor=actor, full=full, directory=directory), response)

@router.post("/server/{id}/scan/job", response_model=Job, status_code=202, responses={**accepted_202(), **errors(
    403, 404, 409, 422, described={
    403: CLOSED_403,
    409: ACTIVE_JOB_409,
})})
@inject
async def server_scan_job(
        id: ServerId,
        response: Response,
        full: bool = Query(False, description="Hash every jar again, trusting no cached hash"),
        jobs: JobService = Depends(Provide[Dependences.jobService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """
    Queue a scan of the server's mods, run by the job worker: 202 with the `server_scan` job; poll `job_get`. Needs a
    session or an API key marked as operator: no other API key queues a scan, whatever its permissions (403
    `insufficient_scope`). It only reads the server.
    Safe to repeat: while the server has an active job asking again is a 409, and a later scan reads the server
    again and is kept as the newest of its scans.
    """
    return accepted(await jobs.enqueue_scan(id, actor=actor, full=full), response)

@router.get("/server/{id}/scan", response_model=ServerScan, responses=errors(403, 404, 422))
@inject
async def server_scan_latest(
        id: ServerId,
        directory: str = Query("/mods", description="The directory whose latest scan is read."),
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The server's latest scan of a directory: each jar and the Modrinth version it is, if known. Needs a session, or
    an API key with read in Servers; for a key limited to some modpacks, a server not linked to them is a 404. It
    reads the stored scan and does not scan again."""
    return await pterodactylService.scan_latest(id, directory=directory, actor=actor)

@router.get("/server/{id}/compare", response_model=Comparison, responses=errors(403, 404, 422))
@inject
async def server_compare(
        id: ServerId,
        bundle_id: Optional[str] = Query(None, description="By default, the bundle the server is linked to"),
        build: Optional[int] = Query(None, description="Build number; by default the recommended, else the latest"),
        directory: str = Query("/mods", description="The directory whose latest scan is compared."),
        pterodactylService: PterodactylService = Depends(Provide[Dependences.pterodactylService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """
    Compare the server's latest scan with a build of a modpack: what matches, what is missing, extra or of another
    version. Needs a session, or an API key with read in Servers that reaches the server and `bundle_id`'s modpack.
    It reads the stored scan and the build; it neither scans nor changes the server.
    """
    return await pterodactylService.compare(id, bundle_id, build=build, directory=directory, actor=actor)
