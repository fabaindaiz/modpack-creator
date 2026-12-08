from typing import Optional

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Body, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict

from src.dependences import Dependences, NoteService, get_current_actor
from src.model.modpack.note import NoteTarget, Verdict, VersionNote
from src.model.users import Actor
from src.routers.v1.openapi import Examples, errors
from src.library.paging import DEFAULT_LIMIT
from src.routers.v1.pagination import next_link
from src.routers.v1.params import ModpackId, NoteId, PageBefore, PageLimit

router = APIRouter(
    tags=["notes"],
)


class NoteTargetInput(NoteTarget):
    """`NoteTarget` as a body takes it: a field it does not know is a 422 (T5 of d-7985ee-f3ccd6). `NoteTarget` itself
    keeps ignoring one, because a stored note may carry a field an older version wrote."""
    model_config = ConfigDict(extra="forbid")


class NoteCreate(BaseModel):
    """A note on a build (`build_number`) or a mod's version (`project_id` and `version_id`) of the pack
    (O8 tanda 2, D13). `key` makes a request sent twice one note."""
    model_config = ConfigDict(extra="forbid")
    target: NoteTargetInput
    verdict: Verdict
    text: str = ""
    error: Optional[str] = None
    server_id: Optional[str] = None
    key: str


class NoteEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    verdict: Verdict
    text: str = ""
    error: Optional[str] = None
    # The revision read: an edit from an older one is a 409.
    rev: int


NOTE_CREATE_EXAMPLES: Examples = {
    "build": {"summary": "A build that fails, with the error pasted",
              "value": {"target": {"build_number": 3}, "verdict": "fails", "text": "Crashes when joining",
                        "error": "java.lang.NullPointerException: ...", "key": "note-2026-12-03-001"}},
    "version": {"summary": "A mod's version that works",
                "value": {"target": {"project_id": "AANobbMI", "version_id": "Yp8wLY1P", "version_number": "0.6.0"},
                          "verdict": "works", "key": "note-2026-12-03-002"}},
}
NOTE_EDIT_EXAMPLES: Examples = {
    "edit": {"summary": "Change the verdict, from the revision read",
             "value": {"verdict": "issues", "text": "Works, but the minimap flickers", "rev": 0}},
}
CONFLICT_409 = "The note was edited since the revision sent (`conflict`): read it again."


@router.post("/modpack/{id}/notes", response_model=VersionNote, status_code=201, responses=errors(403, 404, 409, 422,
                                                                                                 described={
    409: "The `key` is already another note's, of another person or modpack (`conflict`): open the form again.",
}))
@inject
async def note_create(
        id: ModpackId,
        note: NoteCreate = Body(openapi_examples=NOTE_CREATE_EXAMPLES),
        notes: NoteService = Depends(Provide[Dependences.noteService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Write a note on a build or on a mod's version of the modpack: its verdict, a comment and an error pasted,
    which is masked and cut as in the panel. Needs a session, or an API key with edit in Notes that reaches this
    modpack. A note changes nothing in the modpack or its builds. Safe to repeat: the same `key` sent twice is one
    note, answered again; a `key` another note holds is a 409."""
    # Stored as the plain `NoteTarget`, not the body's subclass.
    target = NoteTarget.model_validate(note.target.model_dump())
    return await notes.create(id, target, note.verdict, note.text, note.error, note.server_id, note.key, actor)


@router.get("/modpack/{id}/notes", response_model=list[VersionNote], response_model_exclude={"__all__": {"error"}},
            responses=errors(403, 404, 422))
@inject
async def note_find(
        id: ModpackId,
        request: Request,
        response: Response,
        build: Optional[int] = Query(None, description="the notes of this build"),
        project: Optional[str] = Query(None, description="the notes of this mod's versions"),
        archived: bool = Query(False, description="true lists the archived notes instead of the current ones"),
        limit: PageLimit = DEFAULT_LIMIT,
        before: PageBefore = None,
        notes: NoteService = Depends(Provide[Dependences.noteService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """A modpack's notes, newest first, of a build or of a mod's versions if asked. Needs a session, or an API key with
    read in Notes that reaches this modpack. The error of each note is left out (user-walk N21): `note_get` has it."""
    page = await notes.page(id, actor=actor, build_number=build, project_id=project, archived=archived,
                            before=before, limit=limit)
    return next_link(request, response, page, limit)


@router.get("/note/{note_id}", response_model=VersionNote, responses=errors(403, 404, 422))
@inject
async def note_get(
        note_id: NoteId,
        notes: NoteService = Depends(Provide[Dependences.noteService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """One note with its error and its earlier versions. Needs a session, or an API key with read in Notes that reaches
    the note's modpack; outside it, the note is a 404 as one that does not exist. It only reads."""
    return await notes.get(note_id, actor=actor)


@router.patch("/note/{note_id}", response_model=VersionNote, responses=errors(403, 404, 409, 422, described={
    403: "Not the note's author (`forbidden`), an API key without edit in Notes (`insufficient_scope`), or a write sent "
         "from another origin (`cross_origin`).",
    409: CONFLICT_409,
}))
@inject
async def note_edit(
        note_id: NoteId,
        edit: NoteEdit = Body(openapi_examples=NOTE_EDIT_EXAMPLES),
        notes: NoteService = Depends(Provide[Dependences.noteService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Edit a note: its verdict, comment and error, from the revision read (`rev`); the version before is kept. Needs a
    session, or an API key with edit in Notes that reaches the note's modpack. Only its author edits it, and an edit
    from an older revision is a 409 that writes nothing."""
    return await notes.edit(note_id, edit.verdict, edit.text, edit.error, edit.rev, actor)


@router.delete("/note/{note_id}", response_model=VersionNote, responses=errors(403, 404, 409, 422, described={
    409: "The note changed meanwhile (`conflict`): read it again.",
    403: "Neither the note's author nor an operator (`forbidden`), an API key without edit in Notes "
         "(`insufficient_scope`), or a write sent from another origin (`cross_origin`).",
}))
@inject
async def note_archive(
        note_id: NoteId,
        notes: NoteService = Depends(Provide[Dependences.noteService]),
        actor: Actor = Depends(get_current_actor)
        ):
    """Archive a note, which is how a note is deleted, and answer it archived. Needs a session, or an API key with edit
    in Notes that reaches the note's modpack. Only its author or an operator archives it, and nothing is erased: it
    stays readable with `archived=true`."""
    return await notes.archive(note_id, actor)
