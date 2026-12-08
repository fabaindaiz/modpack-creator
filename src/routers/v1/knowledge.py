from typing import Literal, Optional

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Body, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict

from src.dependences import Dependences, KnowledgeService, get_current_actor
from src.model.modpack.known_issue import KnownIssue
from src.model.users import Actor
from src.routers.v1.openapi import OPERATOR_403, Examples, errors
from src.library.paging import DEFAULT_LIMIT
from src.routers.v1.pagination import next_link
from src.routers.v1.params import KnownIssueId, PageBefore, PageLimit
from src.services.knowledge import SideInput

router = APIRouter(
    tags=["knowledge"],
)


class IssueMark(BaseModel):
    """Two mods that fail together, or one version alone (`b` empty), seen in the pack `bundle_id` (O8 tanda 3,
    D13). It is always a suspicion: a `status` sent here is a 422, like any field it does not know (T5 of
    d-7985ee-f3ccd6). `key` makes a request sent twice one entry."""
    model_config = ConfigDict(extra="forbid")
    bundle_id: str
    a: SideInput
    b: Optional[SideInput] = None
    game_version: Optional[str] = None
    loader: Optional[str] = None
    summary: str
    note_ids: list[str] = []
    key: str


class IssueJoin(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bundle_id: str
    # Notes of that pack only (422 otherwise).
    note_ids: list[str] = []
    # Widen an entry limited to one Minecraft version to this one too (K10): the rights of an edit.
    also_game_version: Optional[str] = None


class IssueEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    a: SideInput
    b: Optional[SideInput] = None
    game_version: Optional[str] = None
    # The widened versions to keep (K10); omitted keeps them.
    also_game_versions: Optional[list[str]] = None
    loader: Optional[str] = None
    summary: str = ""
    # The revision read: an edit from an older one is a 409.
    rev: int


# Mod and version ids are real Modrinth ids (Sodium, Iris).
MARK_EXAMPLES: Examples = {
    "pair": {"summary": "Two mods that fail together on one Minecraft version",
             "value": {"bundle_id": "65f0c0ffee0000000000abcd", "a": {"project_id": "AANobbMI"},
                       "b": {"project_id": "YL57xq9U", "broken_from": "kuOV4Ece"}, "game_version": "1.21.1",
                       "loader": "fabric", "summary": "Black screen when shaders are on",
                       "key": "issue-2026-12-03-001"}},
    "alone": {"summary": "One version that fails alone, with a note of the modpack",
              "value": {"bundle_id": "65f0c0ffee0000000000abcd", "a": {"project_id": "AANobbMI",
                                                                         "broken_from": "Yp8wLY1P"},
                        "summary": "Crashes on start", "note_ids": ["65f0c0ffee0000000000beef"],
                        "key": "issue-2026-12-03-002"}},
}
JOIN_EXAMPLES: Examples = {
    "join": {"summary": "Seen in another modpack too, with its note",
             "value": {"bundle_id": "65f0c0ffee0000000000abcd", "note_ids": ["65f0c0ffee0000000000beef"]}},
    "widen": {"summary": "Seen on another Minecraft version", "value": {"bundle_id": "65f0c0ffee0000000000abcd",
                                                                         "also_game_version": "1.21.4"}},
}
EDIT_EXAMPLES: Examples = {
    "range": {"summary": "Say where it was fixed, from the revision read",
              "value": {"a": {"project_id": "AANobbMI", "fixed_in": "Yp8wLY1P"}, "b": {"project_id": "YL57xq9U"},
                        "game_version": "1.21.1", "summary": "Black screen when shaders are on", "rev": 2}},
}
BUSY_409 = "The entry changed since the revision sent (`conflict`): read it again."
AUTHOR_403 = ("Not the entry's author nor an operator where one is needed (`forbidden`), an API key without edit in "
              "Knowledge (`insufficient_scope`), or a write sent from another origin (`cross_origin`).")


@router.post("/knowledge", response_model=KnownIssue, status_code=201, responses=errors(403, 404, 409, 422, described={
    409: "The pair is already in the base (`conflict`): the detail names its id, to join it with `knowledge_join`; or "
         "the `key` belongs to another entry.",
}))
@inject
async def knowledge_mark(
        issue: IssueMark = Body(openapi_examples=MARK_EXAMPLES),
        knowledge: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Mark a suspicion: two mods that fail together, or one version alone, seen in a modpack, with its notes. Needs a
    session, or an API key with edit in Knowledge that reaches that modpack. It is always a suspicion (an operator
    confirms it), a pair already in the base is a 409 that names it, and it only warns: no resolution changes. Safe to
    repeat: the same `key` from the same person, pair and modpack is the same entry, answered again; a `key` another
    entry holds is a 409."""
    return await knowledge.issue_mark(issue.bundle_id, issue.a, issue.b, issue.game_version, issue.loader,
                                      issue.summary, issue.note_ids, issue.key, actor)


@router.get("/knowledge", response_model=list[KnownIssue], responses=errors(403, 422))
@inject
async def knowledge_find(
        request: Request,
        response: Response,
        project: Optional[str] = Query(None, description="the entries of this mod, on either side"),
        status: Optional[Literal["suspected", "confirmed", "rejected"]] = Query(None, description="only the entries "
                                                                                             "in this status, or in any"),
        game_version: Optional[str] = Query(None, description="seen on this Minecraft version, or on any"),
        limit: PageLimit = DEFAULT_LIMIT,
        before: PageBefore = None,
        knowledge: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """The knowledge base, newest created first, by pages, optionally of one mod, status or Minecraft version; while
    more remain, a `Link` header names the next page. Needs a session, or an API key with read in Knowledge. The
    base is global, so a key limited to some modpacks reads every entry, without the modpacks and notes outside its
    own."""
    page = await knowledge.page(project, status, game_version, before, limit, actor=actor)
    return next_link(request, response, page, limit)


@router.get("/knowledge/{issue_id}", response_model=KnownIssue, responses=errors(403, 404, 422))
@inject
async def knowledge_get(
        issue_id: KnownIssueId,
        knowledge: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """One entry of the knowledge base: its mods and version ranges, status, summary, notes and the modpacks it was
    seen in. Needs a session, or an API key with read in Knowledge. A key limited to some modpacks reads it without
    the modpacks and notes outside its own, and nothing is written."""
    return await knowledge.get(issue_id, actor=actor)


@router.post("/knowledge/{issue_id}/join", response_model=KnownIssue,
             responses=errors(403, 404, 409, 422, described={403: AUTHOR_403, 409: BUSY_409}))
@inject
async def knowledge_join(
        issue_id: KnownIssueId,
        join: IssueJoin = Body(openapi_examples=JOIN_EXAMPLES),
        knowledge: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Add a modpack it was seen in, with that modpack's notes, to an entry; `also_game_version` widens it to another
    Minecraft version too. Needs a session, or an API key with edit in Knowledge that reaches that modpack. Widening
    takes the rights of an edit, and a note of another modpack is a 422. Safe to repeat: a modpack or note the entry
    already has is not added twice."""
    return await knowledge.issue_join(issue_id, join.bundle_id, join.note_ids, actor, also_game_version=join.also_game_version)


@router.patch("/knowledge/{issue_id}", response_model=KnownIssue,
              responses=errors(403, 404, 409, 422, described={403: AUTHOR_403, 409: BUSY_409}))
@inject
async def knowledge_edit(
        issue_id: KnownIssueId,
        edit: IssueEdit = Body(openapi_examples=EDIT_EXAMPLES),
        knowledge: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Edit an entry's mods, version ranges, Minecraft versions and summary, from the revision read (`rev`). Needs a
    session, or an API key with edit in Knowledge. A suspicion is its author's to edit and a confirmed or another's
    entry an operator's, so a key edits only its owner's suspicions; an older revision is a 409."""
    return await knowledge.issue_edit(issue_id, edit.rev, edit.a, edit.b, edit.game_version, edit.loader,
                                      edit.summary, actor, also_game_versions=edit.also_game_versions)


@router.post("/knowledge/{issue_id}/status", response_model=KnownIssue,
             responses=errors(403, 404, 409, 422, described={403: OPERATOR_403, 409: BUSY_409}))
@inject
async def knowledge_status(
        issue_id: KnownIssueId,
        status: Literal["suspected", "confirmed", "rejected"] = Query(..., description="the entry's new status; "
                                                                                       "`suspected` sends it back"),
        rev: int = Query(..., description="the revision read: an older one is a 409"),
        knowledge: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Confirm or reject an entry, or send it back to suspicion, from the revision read (`rev`). Needs a session with
    the operator role; no API key reaches it, since a key is never an operator. It only changes how the entry warns:
    no modpack or resolution changes. Safe to repeat: the first request changes the revision, so a second with the
    same `rev` is a 409 that writes nothing."""
    return await knowledge.issue_status(issue_id, rev, status, actor)


@router.post("/knowledge/{issue_id}/withdraw", response_model=KnownIssue,
             responses=errors(403, 404, 409, 422, described={
                 403: AUTHOR_403,
                 409: "The entry is no longer a suspicion, or it changed meanwhile (`conflict`).",
             }))
@inject
async def knowledge_withdraw(
        issue_id: KnownIssueId,
        knowledge: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Take back one's own suspicion. Needs a session, or an API key with edit in Knowledge, and only the suspicion's
    author does it. A confirmed or rejected entry is an operator's and is a 409 here. Safe to repeat: once withdrawn,
    the entry is rejected, and asking again is that 409, which writes nothing."""
    return await knowledge.issue_withdraw(issue_id, actor)
