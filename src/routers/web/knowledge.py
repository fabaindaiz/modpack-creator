"""The knowledge base in the panel (O8 tanda 3, d-7985ee-a99db7 D6–D10; d-7985ee-57d185): «Marcar como sospechoso»
from a comparison of builds, joining an entry already there, and the base's pages."""
import secrets
from datetime import datetime
from typing import Annotated, Literal, Optional

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Form, Query, Request, Response

from src.dependences import Dependences, KnowledgeService, ModpackService, ModrinthService, NoteService
from src.model.users import Actor
from src.routers.web.modpacks import _titles
from src.library.knowledge import warning_of
from src.model.modpack.known_issue import IssueSide, KnownIssue
from src.services.knowledge import IssueExists, SideInput
from src.web import get_web_actor, render

router = APIRouter()

# The base's pages show 20 entries at a time; «Ver más» asks for the older ones.
PAGE = 20
STATUSES = {"suspected": "Sospecha", "confirmed": "Confirmada", "rejected": "Descartada"}
# What a mark answers, by the state of the entry it made: a form sent again may meet it decided since (review B3).
MARKED = {"suspected": ("Marcada como sospecha. Un operador la confirma o la descarta en «Conocimiento».", None),
          "confirmed": ("Esta marca ya se había enviado y un operador la confirmó.", "info"),
          "rejected": ("Esta marca ya se había enviado y después se descartó: no se volvió a marcar.", "warning")}


def _mine(issue: KnownIssue, actor: Actor) -> bool:
    return (issue.author.iss, issue.author.sub) == (actor.iss, actor.sub)


def _can_edit(issue: KnownIssue, actor: Actor) -> bool:
    """As the service decides it (issue_edit): a suspicion by its author, anything by an operator."""
    return actor.is_operator or (issue.status == "suspected" and _mine(issue, actor))


@router.get("/conocimiento")
@inject
async def knowledge_list(
        request: Request,
        mod: Optional[str] = None,
        estado: Optional[Literal["suspected", "confirmed", "rejected"]] = None,
        mc: Optional[str] = None,
        antes: Optional[datetime] = None,
        antes_id: Optional[str] = None,
        actor: Actor = Depends(get_web_actor),
        knowledgeService: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        ):
    """The knowledge base (K-Q5): every entry, newest first, by mod, state and Minecraft version, 20 at a time;
    «Ver más» starts after the last one shown, by moment and id (review B5)."""
    entries = await knowledgeService.find(project=mod or None, status=estado, game_version=mc or None, before=antes,
                                          before_id=antes_id or None, limit=PAGE, actor=actor)
    named = {s.project_id: s.title for e in entries for s in ([e.a] + ([e.b] if e.b else []))}
    filters = {"mod": mod or "", "estado": estado or "", "mc": mc or ""}
    return render(request, "knowledge/list.html", actor, entries=[(e, warning_of(e)) for e in entries],
                  filters=filters, mod_title=named.get(mod or "", mod), statuses=STATUSES,
                  more=(entries[-1].updated_at.isoformat(), str(entries[-1].id)) if len(entries) == PAGE else None,
                  nav_active="knowledge")


@router.get("/conocimiento/{issue_id}")
@inject
async def knowledge_entry(
        issue_id: str,
        request: Request,
        actor: Actor = Depends(get_web_actor),
        knowledgeService: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        modpackService: ModpackService = Depends(Provide[Dependences.modpackService]),
        noteService: NoteService = Depends(Provide[Dependences.noteService]),
        ):
    """One entry: each side's range, where it was seen and the notes behind it (verdict and text, never the
    pasted error: the base is read from every pack, user-walk K21), with the actions the person's role allows."""
    issue = await knowledgeService.get(issue_id, actor=actor)
    names = {str(b.id): b.name for b in await modpackService.bundle_find(actor=actor)}
    notes = await noteService.find_by_ids(issue.note_ids)
    return render(request, "knowledge/entry.html", actor, issue=issue, warning=warning_of(issue), names=names,
                  notes=notes, statuses=STATUSES, mine=_mine(issue, actor), can_edit=_can_edit(issue, actor),
                  nav_active="knowledge")


@router.get("/conocimiento/{issue_id}/editar")
@inject
async def edit_dialog(
        issue_id: str,
        request: Request,
        actor: Actor = Depends(get_web_actor),
        knowledgeService: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        ):
    """The dialog to edit an entry: its summary, where it was seen, and «Arreglado en» chosen among the
    catalog's versions of each mod after its start, on its branch (K-Q2)."""
    issue = await knowledgeService.get(issue_id, actor=actor)
    sides = [issue.a] + ([issue.b] if issue.b is not None else [])
    return render(request, "knowledge/_edit_dialog.html", actor, issue=issue, sides=sides,
                  choices=await knowledgeService.range_choices(issue))


@router.post("/conocimiento/{issue_id}/editar")
@inject
async def edit(
        issue_id: str,
        request: Request,
        rev: Annotated[int, Form(ge=0)],
        summary: Annotated[str, Form()] = "",
        mc: Annotated[str, Form()] = "",
        loader: Annotated[str, Form()] = "",
        actor: Actor = Depends(get_web_actor),
        knowledgeService: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        ):
    """Save the dialog: each side keeps its mod and its «Rota desde»; «Arreglado en» is the one chosen."""
    # A malformed revision is a 422 (typed above); the «Arreglado en» fields are named by project.
    form = await request.form()
    issue = await knowledgeService.get(issue_id, actor=actor)

    def side(found: IssueSide) -> SideInput:
        return SideInput(project_id=found.project_id,
                         broken_from=found.broken_from.version_id if found.broken_from else None,
                         fixed_in=str(form.get(f"fixed_{found.project_id}") or "") or None)

    await knowledgeService.issue_edit(issue_id, rev, side(issue.a), side(issue.b) if issue.b is not None else None,
                                      mc or None, loader or None, summary, actor,
                                      also_game_versions=[str(v) for v in form.getlist("also_mc")])
    return Response(status_code=200, headers={"HX-Refresh": "true"})


@router.post("/conocimiento/{issue_id}/estado")
@inject
async def status(
        issue_id: str,
        status: Annotated[Literal["suspected", "confirmed", "rejected"], Form()],
        rev: Annotated[int, Form(ge=0)],
        actor: Actor = Depends(get_web_actor),
        knowledgeService: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        ):
    """Confirm, reject or send back to suspicion (an operator: the service checks it, D10)."""
    await knowledgeService.issue_status(issue_id, rev, status, actor)
    return Response(status_code=200, headers={"HX-Refresh": "true"})


@router.post("/conocimiento/{issue_id}/retirar")
@inject
async def withdraw(
        issue_id: str,
        request: Request,
        actor: Actor = Depends(get_web_actor),
        knowledgeService: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        ):
    """Its author takes back their own suspicion (user-walk K23)."""
    await knowledgeService.issue_withdraw(issue_id, actor)
    return Response(status_code=200, headers={"HX-Refresh": "true"})


@router.get("/modpacks/{bundle_id}/conocimiento/marcar")
@inject
async def mark_dialog(
        bundle_id: str,
        request: Request,
        de: Annotated[int, Query(ge=1)],
        a: Annotated[int, Query(ge=1)],
        mod: str,
        actor: Actor = Depends(get_web_actor),
        modpackService: ModpackService = Depends(Provide[Dependences.modpackService]),
        modrinthService: ModrinthService = Depends(Provide[Dependences.modrinthService]),
        noteService: NoteService = Depends(Provide[Dependences.noteService]),
        ):
    """The dialog to mark `mod` as suspect, from the comparison of build `de` with build `a` (the one that failed):
    the other mod is chosen among build `a`'s (user-walk K17), with the notes of both builds."""
    failing = await modpackService.build_get(bundle_id, a, actor=actor)
    entries = {e.project_id: e for e in failing.lock.entries}
    titles = await _titles(modrinthService, sorted(entries | {mod: None}))
    others = sorted(({"project_id": e.project_id, "title": titles.get(e.project_id, e.project_id),
                      "version_number": e.version_number} for p, e in entries.items() if p != mod),
                    key=lambda o: str(o["title"]).lower())
    notes = [n for number in sorted({de, a}) for n in await noteService.find(bundle_id, build_number=number, actor=actor)]
    arrived = entries[mod].version_number if mod in entries else None
    target = failing.request.target
    return render(request, "knowledge/_mark_dialog.html", actor, bundle_id=bundle_id, de=de, a=a, mod=mod,
                  title=titles.get(mod, mod), arrived=arrived, others=others, notes=notes,
                  game_version=target.game_version, loader=target.loader, key=secrets.token_urlsafe(16),
                  draft=f"{bundle_id}:mark-{a}-{mod}")


@router.post("/modpacks/{bundle_id}/conocimiento")
@inject
async def mark(
        bundle_id: str,
        request: Request,
        a: Annotated[int, Form(ge=1)],
        mod: Annotated[str, Form()],
        summary: Annotated[str, Form()] = "",
        b: Annotated[str, Form()] = "",
        a_desde: Annotated[str, Form()] = "",
        b_desde: Annotated[str, Form()] = "",
        mc: Annotated[str, Form()] = "",
        loader: Annotated[str, Form()] = "",
        notes: Annotated[Optional[list[str]], Form()] = None,
        key: Annotated[str, Form()] = "",
        actor: Actor = Depends(get_web_actor),
        modpackService: ModpackService = Depends(Provide[Dependences.modpackService]),
        knowledgeService: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        ):
    """Mark the suspicion; «la que trae el build» is the version in the build that failed. A pair already in the
    base answers the dialog that offers to join it."""
    failing = await modpackService.build_get(bundle_id, a, actor=actor)
    versions = {e.project_id: e.version_id for e in failing.lock.entries}

    def side(project_id: str, since: str) -> SideInput:
        return SideInput(project_id=project_id, broken_from=versions.get(project_id) if since == "build" else None)

    note_ids = list(notes or [])
    try:
        issue = await knowledgeService.issue_mark(
            bundle_id, side(mod, a_desde), side(b, b_desde) if b else None, mc or None, loader or None, summary,
            note_ids, key or secrets.token_urlsafe(16), actor)
    except IssueExists as exists:
        found = await knowledgeService.get(exists.issue_id, actor=actor)
        # From another Minecraft version, joining may widen the entry: offered unticked, with how likely (K10).
        widen = await knowledgeService.widen_hint(found, failing.request.target.game_version)
        return render(request, "knowledge/_exists.html", actor, issue=found, bundle_id=bundle_id, note_ids=note_ids,
                      widen=widen, can_widen=_can_edit(found, actor))
    message, tone = MARKED[issue.status]
    return render(request, "knowledge/_marked.html", actor, message=message, tone=tone, issue=issue)


@router.post("/conocimiento/{issue_id}/sumarse")
@inject
async def join(
        issue_id: str,
        request: Request,
        bundle: Annotated[str, Form()] = "",
        notes: Annotated[Optional[list[str]], Form()] = None,
        mc: Annotated[str, Form()] = "",
        actor: Actor = Depends(get_web_actor),
        knowledgeService: KnowledgeService = Depends(Provide[Dependences.knowledgeService]),
        ):
    """Join an entry with this pack and these notes; «También en Minecraft …» ticked widens it (K10)."""
    issue = await knowledgeService.issue_join(issue_id, bundle, list(notes or []), actor, also_game_version=mc or None)
    return render(request, "knowledge/_marked.html", actor, message="Sumado a la entrada existente.", issue=issue)
