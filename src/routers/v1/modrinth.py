from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Body, Depends, Path, Query, Request, Response
from typing import Optional
from src.model.modrinth import ModrinthProject
from src.model.utils import MinecraftLoaders
from src.library.paging import DEFAULT_LIMIT
from src.routers.v1.openapi import Examples, errors
from src.routers.v1.pagination import next_link
from src.routers.v1.params import PageBefore, PageLimit
from src.dependences import *

router = APIRouter(
    tags=["modrinth"],
)

SLUGS_EXAMPLES: Examples = {
    "slugs": {"summary": "By slug or by Modrinth project id", "value": ["sodium", "P7dR8mSH"]},
}
IDS_EXAMPLES: Examples = {
    "ids": {"summary": "By the catalog's own id (the `_id` a read answers)", "value": ["65f0c0ffee0000000000abcd"]},
}

@router.get(
    path="/modrinth/project",
    response_model=list[ModrinthProject],
    responses=errors(403, 422),
)
@inject
async def project_find(
        request: Request,
        response: Response,
        game_version: Optional[str] = Query(None, description="Filter by game versions"),
        loader: Optional[MinecraftLoaders] = Query(None, description="Filter by loaders"),
        limit: PageLimit = DEFAULT_LIMIT,
        before: PageBefore = None,
        modrinth: ModrinthService = Depends(Provide[Dependences.modrinthService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The Modrinth projects this installation keeps in its catalog, optionally those for a Minecraft version or a
    loader. Needs a session, or an API key with read in Modpacks, also one limited to some modpacks: the catalog names
    none. It reads only the catalog and never asks Modrinth."""
    page = await modrinth.project_page(game_version=game_version, loader=loader, actor=actor, before=before,
                                       limit=limit)
    return next_link(request, response, page, limit)

@router.post(
    path="/modrinth/project",
    response_model=list[ModrinthProject],
    responses=errors(403, 422, 429, 502),
)
@inject
async def project_create_many(
        slugs: list[str] = Body(openapi_examples=SLUGS_EXAMPLES),
        modrinth: ModrinthService = Depends(Provide[Dependences.modrinthService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Bring these projects from Modrinth into the catalog, by slug or id, refreshing those already in it. Needs a
    session, or an API key with edit in Modpacks. It adds nothing to any modpack: `project_add` does that. Safe to
    repeat: a project already in the catalog is refreshed, never added twice."""
    response = await modrinth.project_create_many(slugs=slugs, actor=actor)
    return response

@router.patch(
    path="/modrinth/project",
    response_model=list[ModrinthProject],
    responses=errors(403, 422, 429, 502),
)
@inject
async def project_update_many(
        ids: list[str] = Body(openapi_examples=IDS_EXAMPLES),
        modrinth: ModrinthService = Depends(Provide[Dependences.modrinthService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Refresh catalog projects with what Modrinth says now, by the catalog's own ids; an id not in the catalog is left
    out. Needs a session, or an API key with edit in Modpacks. It changes no modpack nor build: the next resolution
    reads the refreshed catalog."""
    response = await modrinth.project_update_many(project_ids=ids, actor=actor)
    return response

@router.get(
    path="/modrinth/project/{id}",
    response_model=ModrinthProject,
    responses=errors(403, 404, 422),
)
@inject
async def project_get(
        id: str = Path(description="The catalog's own id for the project, its `_id`, not the Modrinth project id."),
        modrinth: ModrinthService = Depends(Provide[Dependences.modrinthService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """One project of the catalog, by the catalog's own id (not the Modrinth project id). Needs a session, or an API
    key with read in Modpacks. It reads only the catalog and never asks Modrinth."""
    response = await modrinth.project_get(project_id=id, actor=actor)
    return response
