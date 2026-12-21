from fastapi import APIRouter, Path
from typing import Annotated
from src.model.diagnostics import ErrorTrail
from src.routers.v1.openapi import OPERATOR_403, errors
from src.dependences import *

router = APIRouter(
    tags=["diagnostics"],
)

RequestId = Annotated[str, Path(description="The request id an error answered (`request_id`, or its "
                                            "`X-Request-ID` header).", examples=["3f2a9c0d4e5b4a6f8e7d6c5b4a392817"])]


@router.get('/diagnostics/errors/{request_id}', response_model=ErrorTrail,
            responses=errors(403, 404, 422, described={403: OPERATOR_403}))
@inject
async def error_find(
        request_id: RequestId,
        diagnostics: DiagnosticsService = Depends(Provide[Dependences.diagnosticsService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """What was recorded under a request id that an error answered: the request, its error with the redacted
    traceback, and the jobs it queued, oldest first. Needs the operator role: a session's, or an API key marked as
    operator. Events are kept 30 days; past that, or for an id never seen, it is a 404. It only reads."""
    return await diagnostics.error_find(request_id, actor=actor)
