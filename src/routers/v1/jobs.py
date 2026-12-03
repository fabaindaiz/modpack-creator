from fastapi import APIRouter
from src.model.jobs import Job
from src.dependences import *

router = APIRouter(
    tags=["jobs"],
)

@router.get("/job/{id}", response_model=Job)
@inject
async def job_get(
        id: str,
        jobs: JobService = Depends(Provide[Dependences.jobService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """A job: its status, attempts, the steps it finished and its error, if any."""
    return await jobs.get(id, actor=actor)
