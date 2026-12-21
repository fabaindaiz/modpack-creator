from fastapi import APIRouter, Response
from src.model.jobs import Job
from src.routers.v1.examples import JOB_DONE
from src.routers.v1.openapi import errors, succeeds
from src.routers.v1.params import JobId
from src.dependences import *

router = APIRouter(
    tags=["jobs"],
)


def accepted(job: Job, response: Response) -> Job:
    """The 202 of a route that queued `job` points at where to follow it (RFC 9110 §15.3.3): `Location` is its
    `job_get`, relative to the host, as `/v1` is mounted. Every route that answers a job with 202 goes through
    here (tests/test_openapi.py); `openapi.accepted` documents the header."""
    response.headers["Location"] = f"/v1/job/{job.id}"
    # The job may be an active one waiting to retry, with its traceback: that is an operator's, read with `job_get`
    # (d-7985ee-4a7337, review of M2).
    return job.model_copy(update={"traceback": None}) if job.traceback is not None else job

@router.get("/job/{id}", response_model=Job, responses={**succeeds(JOB_DONE), **errors(403, 404, 422, described={
    404: "No such job (`not_found`), or a job an API key may not see: one of an area it does not read, or of a "
         "modpack or server outside its modpacks. The two answers are the same.",
})})
@inject
async def job_get(
        id: JobId,
        jobs: JobService = Depends(Provide[Dependences.jobService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """A job the worker runs (a build, a catalog check, an import, a scan, an update): its status, attempts, progress,
    the steps it finished and its error, if any. Needs a session, or an API key with read in at least one of
    Modpacks, Publish builds, Notes, Knowledge, Global replacements, Import or Servers; the job then answers only to a
    key that reads the area of its kind (Modpacks for builds and catalog checks, Import for imports, Servers for a
    server's jobs) and reaches its modpack. It only reads: a job is queued by the route that starts its work, and
    none is cancelled here."""
    return await jobs.get(id, actor=actor)
