"""What an API key may do, by area, level and pack, checked in the services (tasks 5 and 15 of the API keys plan,
and the scope part of 16: points 8, 9 and 10 of d-7985ee-658aa9).

`key_area` itself; the rules each marked method carries, against the inventory's «Área» and «Con API key»
columns (`docs/research/2026-12-02-inventario-acciones-api.md`); and what a route's sweep cannot see without the
base: the reads that find their pack through a note, a server, a job or an entry of the knowledge base, and the
lists a limited key reads. Doubles stand for the databases; the import through `_import` runs against MongoDB.
"""
import asyncio
from types import SimpleNamespace
from datetime import datetime, timezone
from typing import Any, Optional, cast

import pytest
from fastapi import HTTPException

from src.library.auth.scopes import KEY_METHODS, Area, KeyRule, key_area, key_closed
from src.model.jobs import Job
from src.model.modpack import ModpackBundle, ModpackBundleCreate
from src.model.modpack.known_issue import IssueSide, KnownIssue
from src.model.modpack.note import VersionNote
from src.model.pterodactyl import PterodactylServer, ServerScan
from src.model.users.actor import Actor, ActorKey, ActorRef
from src.model.users.api_key import ApiKeyPermissions
from tests._actors import EDITOR, RecordingAudit

A = "a" * 24
B = "b" * 24
NOW = datetime(2026, 12, 3, tzinfo=timezone.utc)


def key(*, all_packs: bool = True, packs: frozenset[str] = frozenset(), **levels: str) -> Actor:
    permissions = ApiKeyPermissions.model_validate({("import" if k == "import_" else k): v for k, v in levels.items()})
    return Actor(iss=EDITOR.iss, sub=EDITOR.sub, name=EDITOR.name, groups=EDITOR.groups, is_operator=False,
                 key=ActorKey(id="k1", name="ci", permissions=permissions, all_packs=all_packs, bundle_ids=packs))


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


def refused(coroutine: Any) -> tuple[int, str]:
    with pytest.raises(HTTPException) as error:
        asyncio.run(coroutine)
    return error.value.status_code, getattr(error.value, "code", "")


# The decorator.

class Dummy:
    def __init__(self) -> None:
        self.ran: list[str] = []

    @key_area(Area.NOTES, "edit", pack="bundle_id")
    async def write(self, bundle_id: Optional[str], actor: Optional[Actor]) -> str:
        self.ran.append("write")
        return "done"

    @key_area(Area.NOTES, "read")
    async def read(self, *, actor: Optional[Actor]) -> str:
        self.ran.append("read")
        return "read"

    @key_area(Area.MODPACKS, "edit", all_packs=True)
    async def create(self, actor: Actor) -> str:
        self.ran.append("create")
        return "created"

    @key_area(Area.IMPORT, "edit", pack="into", new_pack_if_none=True)
    async def import_(self, actor: Actor, into: Optional[str] = None) -> str:
        self.ran.append("import")
        return "imported"

    @key_area((Area.MODPACKS, Area.BUILDS), "edit")
    async def either(self, actor: Actor) -> str:
        return "either"

    @key_closed("never by a key")
    async def closed(self, actor: Optional[Actor]) -> str:
        self.ran.append("closed")
        return "closed"


def test_a_session_and_an_internal_call_always_pass() -> None:
    dummy = Dummy()
    assert run(dummy.write(B, EDITOR)) == "done"
    assert run(dummy.write(B, None)) == "done"
    assert run(dummy.closed(EDITOR)) == "closed"
    assert run(dummy.create(EDITOR)) == "created"


def test_a_key_without_the_level_is_403_insufficient_scope_before_the_body() -> None:
    dummy = Dummy()
    assert refused(dummy.write(B, key())) == (403, "insufficient_scope")
    assert refused(dummy.write(B, key(notes="read"))) == (403, "insufficient_scope")
    assert refused(dummy.read(actor=key(modpacks="edit"))) == (403, "insufficient_scope")
    assert dummy.ran == []
    assert run(dummy.read(actor=key(notes="read"))) == "read"
    assert run(dummy.write(B, key(notes="edit"))) == "done"


def test_the_refusal_names_the_area_and_answers_the_bearer_header() -> None:
    with pytest.raises(HTTPException) as error:
        run(Dummy().write(B, key(notes="read")))
    assert error.value.detail == "This API key cannot edit in the area Notes"
    # RFC 6750 §3.1: the scope necessary, as the key's permission names it (T16).
    assert error.value.headers == {"WWW-Authenticate": 'Bearer error="insufficient_scope", scope="notes:edit"'}


def test_a_refusal_no_single_permission_cures_names_no_scope() -> None:
    """T16: `scope` is the permission that would let the request through. A choice between areas, a key limited to
    some modpacks and a method closed to every key have none, so the header carries only the error."""
    bare = {"WWW-Authenticate": 'Bearer error="insufficient_scope"'}
    for coroutine in (Dummy().either(key(modpacks="read", builds="read")),
                      Dummy().create(key(modpacks="edit", all_packs=False, packs=frozenset({A}))),
                      Dummy().closed(key(modpacks="edit"))):
        with pytest.raises(HTTPException) as error:
            run(coroutine)
        assert error.value.headers == bare


def test_the_scope_of_the_import_area_is_its_permission_name() -> None:
    """`import` is a Python keyword: the field is `import_`, and the key's permissions say `import`."""
    with pytest.raises(HTTPException) as error:
        run(Dummy().import_(key(modpacks="edit")))
    assert error.value.headers == {"WWW-Authenticate": 'Bearer error="insufficient_scope", scope="import:edit"'}


def test_a_pack_out_of_a_limited_key_is_404_as_one_that_does_not_exist() -> None:
    dummy = Dummy()
    limited = key(notes="edit", all_packs=False, packs=frozenset({A}))
    assert refused(dummy.write(B, limited)) == (404, "not_found")
    assert run(dummy.write(A, limited)) == "done"
    # The area comes first: a limited key without the level gets its 403, not the 404.
    assert refused(dummy.write(B, key(all_packs=False, packs=frozenset({A})))) == (403, "insufficient_scope")


def test_creating_a_pack_or_reaching_every_pack_is_403_for_a_limited_key() -> None:
    dummy = Dummy()
    limited = key(modpacks="edit", import_="edit", all_packs=False, packs=frozenset({A}))
    assert refused(dummy.create(limited)) == (403, "insufficient_scope")
    assert run(dummy.create(key(modpacks="edit"))) == "created"
    # An import without `into` makes a new pack; into one of its packs, it may.
    assert refused(dummy.import_(limited)) == (403, "insufficient_scope")
    assert refused(dummy.import_(limited, into=B)) == (404, "not_found")
    assert run(dummy.import_(limited, into=A)) == "imported"
    assert run(dummy.import_(key(import_="edit"))) == "imported"


def test_a_tuple_of_areas_lets_any_one_of_them_through() -> None:
    dummy = Dummy()
    assert run(dummy.either(key(builds="edit"))) == "either"
    assert run(dummy.either(key(modpacks="edit"))) == "either"
    assert refused(dummy.either(key(modpacks="read", builds="read"))) == (403, "insufficient_scope")


def test_a_closed_method_refuses_every_key_whatever_its_permissions() -> None:
    dummy = Dummy()
    everything = key(modpacks="edit", builds="edit", notes="edit", knowledge="edit", replacements="edit",
                     import_="edit", servers="read")
    assert refused(dummy.closed(everything)) == (403, "insufficient_scope")
    assert dummy.ran == []


def test_something_that_is_not_a_caller_never_passes_as_one() -> None:
    assert refused(Dummy().write(B, cast(Any, "op-1"))) == (403, "insufficient_scope")


def test_a_method_without_actor_or_its_pack_parameter_fails_when_decorated() -> None:
    with pytest.raises(TypeError, match="no 'actor'"):
        @key_area(Area.NOTES, "read")
        async def no_actor() -> None: ...
    with pytest.raises(TypeError, match="pack='bundle_id'"):
        @key_area(Area.NOTES, "read", pack="bundle_id")
        async def no_pack(actor: Actor) -> None: ...
    with pytest.raises(TypeError, match="not an async function"):
        @key_area(Area.NOTES, "read")  # type: ignore[arg-type]
        def not_async(actor: Actor) -> None: ...


# The rules, against the inventory: «Área» and «Con API key», row by row.

M, BU, N, K, R, I, S = (Area.MODPACKS, Area.BUILDS, Area.NOTES, Area.KNOWLEDGE, Area.REPLACEMENTS, Area.IMPORT,
                        Area.SERVERS)
INVENTORY: dict[str, tuple[tuple[Area, ...], Optional[str], Optional[str], bool]] = {
    # method: (areas, level (None: closed), the pack argument, all packs). The rows of the inventory in comments.
    "ModpackService.bundle_find": ((M,), "read", None, False),  # 1
    "ModpackService.bundle_page": ((M,), "read", None, False),  # 1, by pages (T12)
    "ModpackService.bundle_create": ((M,), "edit", None, True),  # 2 (A6)
    "ModpackService.bundle_get": ((M,), "read", "bundle_id", False),  # 3
    "ModpackService.bundle_update": ((M,), "edit", "bundle_id", False),  # 4 to 15 (the dangerous ones: task 6)
    "ModpackService.via_set": ((M,), "edit", "bundle_id", False),  # 16, 17
    "ModpackService.required_dependency_set": ((M,), "edit", "bundle_id", False),  # 0.4.2, as bundle_update
    "ModpackService.bundle_replacement_delete": ((M,), "edit", "bundle_id", False),  # 18
    "ModpackService.project_find": ((M,), "read", "bundle_id", False),  # 19
    "ModpackService.project_add": ((M,), "edit", "bundle_id", False),  # 20, 21
    "ModpackService.pack_replace": ((M,), "edit", "bundle_id", False),  # 22
    "ModpackService.project_remove": ((M,), "edit", "bundle_id", False),  # 23
    "ModpackService.resolve": ((M,), "edit", "bundle_id", False),  # 24
    "ModpackService.catalog_refresh": ((M,), "edit", "bundle_id", False),  # 25
    "ModpackService.build_request": ((BU,), "edit", "bundle_id", False),  # 26, 27 (d-7985ee-9d3845)
    "ModpackService.build_find": ((M,), "read", "bundle_id", False),  # 28
    "ModpackService.build_page": ((M,), "read", "bundle_id", False),  # 28, by pages (T12)
    "ModpackService.build_get": ((M,), "read", "bundle_id", False),  # 29
    "ModpackService.build_mrpack": ((M,), "read", "bundle_id", False),  # 30
    "ModpackService.build_approve": ((BU,), "edit", "bundle_id", False),  # 31, 32
    "ModpackService.build_patch": ((M, BU), "edit", "bundle_id", False),  # 33 to 35, each field its own area
    "ModpackService.build_name": ((M,), "edit", "bundle_id", False),  # 33 (A2)
    "ModpackService.build_star": ((M,), "edit", "bundle_id", False),  # 34 (A2)
    "ModpackService.build_stable": ((BU,), "edit", "bundle_id", False),  # 35
    "ModpackService.build_recommend": ((BU,), "edit", "bundle_id", False),  # 36, 37
    "ModpackImportService.import_allowed": ((I,), "edit", "into", False),  # 40, 41 (asked before the upload)
    "ModpackImportService.import_modrinth": ((I,), "edit", "into", False),  # 38, 39
    "ModpackImportService.import_upload": ((I,), "edit", "into", False),  # 40, 41
    "ModpackImportService.import_curseforge_code": ((I,), "edit", "into", False),  # 42, 43
    "ModpackService.replacement_find": ((R,), "read", None, False),  # 44
    "ModpackService.replacement_set": ((R,), "edit", None, True),  # 45 (A6)
    "ModpackService.replacement_delete": ((R,), "edit", None, True),  # 46 (A6)
    "ModrinthService.project_find": ((M,), "read", None, False),  # 47 (A1)
    "ModrinthService.project_page": ((M,), "read", None, False),  # 47, by pages (T12)
    "ModrinthService.project_get": ((M,), "read", None, False),  # 48
    "ModrinthService.project_create_many": ((M,), "edit", None, False),  # 49
    "ModrinthService.project_update_many": ((M,), "edit", None, False),  # 50
    "NoteService.create": ((N,), "edit", "bundle_id", False),  # 51
    "NoteService.find": ((N,), "read", "bundle_id", False),  # 52
    "NoteService.page": ((N,), "read", "bundle_id", False),  # 52, by pages (T12)
    "NoteService.get": ((N,), "read", None, False),  # 53: its pack through the note
    "NoteService.edit": ((N,), "edit", None, False),  # 54
    "NoteService.archive": ((N,), "edit", None, False),  # 55, 56 (another's: the operator's check)
    "KnowledgeService.issue_mark": ((K,), "edit", "bundle_id", False),  # 57 (point 10)
    "KnowledgeService.find": ((K,), "read", None, False),  # 58
    "KnowledgeService.page": ((K,), "read", None, False),  # 58, by pages (T12)
    "KnowledgeService.get": ((K,), "read", None, False),  # 59
    "KnowledgeService.issue_join": ((K,), "edit", "bundle_id", False),  # 60 to 62
    "KnowledgeService.issue_edit": ((K,), "edit", None, False),  # 63, 64
    "KnowledgeService.issue_withdraw": ((K,), "edit", None, False),  # 66 (65 is operator_only)
    "JobService.get": (tuple(Area), "read", None, False),  # 67: the area of its kind (point 9)
    "PterodactylService.server_find": ((S,), "read", None, False),  # 69 (point 8)
    "PterodactylService.server_get": ((S,), "read", None, False),  # 70
    "PterodactylService.scan_latest": ((S,), "read", None, False),  # 71
    "PterodactylService.compare": ((S,), "read", "bundle_id", False),  # 72
    "PterodactylService.server_external": ((S,), "read", None, False),  # 73 (point 7)
    "PterodactylService.server_files": ((), None, None, False),  # 74: 403 (point 7)
    "PterodactylService.server_create": ((), None, None, False),  # 75: 403 (8b8143)
    "PterodactylService.server_update": ((), None, None, False),  # 76
    "JobService.enqueue_scan": ((), None, None, False),  # 77, 78
    "ModpackService.mod_list": ((M,), "read", "bundle_id", False),  # N1 (task 11)
    "UpdateCheckService.latest": ((M,), "read", "bundle_id", False),  # N1, N4
    "ModpackService.project_versions": ((M,), "read", "bundle_id", False),  # N2
    "ModpackService.resolution": ((M,), "read", "bundle_id", False),  # N3
    "AuditService.bundle_page": ((M,), "read", "bundle_id", False),  # N5
    "ModpackService.pin_set": ((M,), "edit", "bundle_id", False),  # N6, N7 (the downgrade: key_dangerous)
    "ModpackService.pin_unset": ((M,), "edit", "bundle_id", False),  # N8
}


def test_every_marked_method_carries_the_rule_of_its_inventory_rows() -> None:
    import main  # noqa: F401  importing the services registers their methods

    found = {name: (rule.areas, rule.level, rule.pack, rule.all_packs)
             for name, rule in KEY_METHODS.items() if not name.startswith(("Dummy.", "InnerModpack.", "test_"))}
    assert found == INVENTORY


def test_the_inventorys_operator_rows_stay_operator_only() -> None:
    """#56, #62, #64, #65, #79 to #86: a key is never an operator (d-7985ee-4c05dc); the routes reach these."""
    import main  # noqa: F401
    from src.library.auth.roles import OPERATOR_METHODS

    assert {"KnowledgeService.issue_status", "PterodactylService.server_link_bundle", "PterodactylService.import_request",
            "PterodactylService.import_confirm", "PterodactylService.import_local", "UpdateService.enqueue_update",
            "UpdateService.enqueue_rollback"} <= OPERATOR_METHODS


# Doubles: only what the reads under test call. `model_construct` builds a document without the base.

def server(server_id: str, bundle_id: Optional[str], uuid: Optional[str] = None) -> PterodactylServer:
    return PterodactylServer.model_construct(id=server_id, identifier=server_id[:8], internal_id=1,
                                             uuid=uuid or f"uuid-{server_id}", name=server_id, node="n",
                                             description="", status=None, is_suspended=False, is_installing=False,
                                             is_transferring=False, bundle_id=bundle_id)


class Listed:
    def __init__(self, items: list[Any]) -> None:
        self.items = items

    async def to_list(self) -> list[Any]:
        return list(self.items)


class FakeServers:
    def __init__(self, *servers: PterodactylServer) -> None:
        self.servers = {str(s.id): s for s in servers}

    def server_find(self) -> Listed:
        return Listed(list(self.servers.values()))

    async def server_get(self, server_id: str) -> PterodactylServer:
        if server_id not in self.servers:
            raise HTTPException(status_code=404, detail=f"Server '{server_id}' not found")
        return self.servers[server_id]

    async def scan_latest(self, server_id: str, directory: str) -> ServerScan:
        return cast(ServerScan, ("scan", server_id))


class FakePanel:
    def __init__(self, *servers: PterodactylServer) -> None:
        self.servers = list(servers)
        self.files_asked = 0

    async def server_get_many(self) -> list[PterodactylServer]:
        return self.servers

    async def server_files(self, identifier: str, directory: str) -> list[Any]:
        self.files_asked += 1
        return []


def pterodactyl(db: FakeServers, panel: Optional[FakePanel] = None) -> Any:
    from src.services.pterodactyl import PterodactylService

    return PterodactylService(cast(Any, panel or FakePanel()), cast(Any, db), cast(Any, None), cast(Any, None),
                              cast(Any, None), cast(Any, RecordingAudit()), jobDB=cast(Any, object()))


LINKED_A = server("s" * 24, A)
LINKED_B = server("t" * 24, B)
UNLINKED = server("u" * 24, None)
LIMITED_SERVERS = key(servers="read", all_packs=False, packs=frozenset({A}))


def test_a_limited_key_lists_only_the_servers_linked_to_its_packs() -> None:
    service = pterodactyl(FakeServers(LINKED_A, LINKED_B, UNLINKED))
    assert [s.id for s in run(service.server_find(actor=LIMITED_SERVERS))] == [LINKED_A.id]
    assert len(run(service.server_find(actor=key(servers="read")))) == 3
    assert len(run(service.server_find(actor=EDITOR))) == 3


def test_a_limited_key_gets_404_on_a_server_of_another_pack_or_of_none() -> None:
    service = pterodactyl(FakeServers(LINKED_A, LINKED_B, UNLINKED))
    assert run(service.server_get(str(LINKED_A.id), actor=LIMITED_SERVERS)).id == LINKED_A.id
    for other in (LINKED_B, UNLINKED):
        assert refused(service.server_get(str(other.id), actor=LIMITED_SERVERS)) == (404, "not_found")
        assert refused(service.scan_latest(str(other.id), actor=LIMITED_SERVERS)) == (404, "not_found")
        assert refused(service.compare(str(other.id), actor=LIMITED_SERVERS)) == (404, "not_found")
    # compare with a pack out of its scope, on its own server: 404 (task 15).
    assert refused(service.compare(str(LINKED_A.id), B, actor=LIMITED_SERVERS)) == (404, "not_found")
    assert run(service.scan_latest(str(LINKED_A.id), actor=LIMITED_SERVERS)) == ("scan", str(LINKED_A.id))


def test_servers_read_reads_what_is_stored_and_the_panels_list_but_never_a_servers_files() -> None:
    panel = FakePanel(LINKED_A, LINKED_B, server("v" * 24, None, uuid="not-registered"))
    service = pterodactyl(FakeServers(LINKED_A, LINKED_B), panel)
    assert len(run(service.server_external(actor=key(servers="read")))) == 3
    # A limited key sees only the registered servers of its packs in the panel's list too.
    assert [s.uuid for s in run(service.server_external(actor=LIMITED_SERVERS))] == [LINKED_A.uuid]
    assert refused(service.server_external(actor=key(modpacks="edit"))) == (403, "insufficient_scope")
    assert refused(service.server_files(str(LINKED_A.id), "/", actor=key(servers="read"))) == (403, "insufficient_scope")
    assert panel.files_asked == 0
    assert run(service.server_files(str(LINKED_A.id), "/", actor=EDITOR)) == []


# Jobs (point 9).

def job(kind: str, **payload: Any) -> Job:
    return Job.model_construct(id="j" * 24, kind=kind, payload=payload, status="done", created_at=NOW)


class FakeJobs:
    def __init__(self, found: Job) -> None:
        self.found = found

    async def get(self, job_id: str) -> Job:
        return self.found


def jobs(found: Job) -> Any:
    from src.services.jobs import JobService

    return JobService(cast(Any, FakeJobs(found)), cast(Any, None), cast(Any, FakeServers(LINKED_A, LINKED_B, UNLINKED)),
                      cast(Any, RecordingAudit()))


@pytest.mark.parametrize("found, reader, seen", [
    (job("build_create", bundle_id=A), key(modpacks="read", all_packs=False, packs=frozenset({A})), True),
    (job("build_create", bundle_id=B), key(modpacks="read", all_packs=False, packs=frozenset({A})), False),
    (job("catalog_refresh", bundle_id=A), key(notes="read"), False),
    (job("update_check", bundle_id=B), key(modpacks="read"), True),
    (job("modpack_import", bundle_id=A, into=A), key(import_="read", all_packs=False, packs=frozenset({A})), True),
    (job("modpack_import", into=None), key(import_="read", all_packs=False, packs=frozenset({A})), False),
    (job("modpack_import", into=None), key(import_="read"), True),
    (job("modpack_import", into=None), key(modpacks="read"), False),
    (job("server_scan", server_id=str(LINKED_A.id)), LIMITED_SERVERS, True),
    (job("server_update", server_id=str(LINKED_B.id), bundle_id=A), LIMITED_SERVERS, False),
    (job("server_rollback", server_id=str(UNLINKED.id)), LIMITED_SERVERS, False),
    (job("server_import", server_id="gone"), key(servers="read", all_packs=False, packs=frozenset({A})), False),
    (job("server_scan", server_id=str(LINKED_A.id)), key(modpacks="read"), False),
    (job("notify", text="x"), key(modpacks="read", servers="read", notes="read"), False),
])
def test_a_key_sees_a_job_if_it_reads_its_kinds_area_and_its_pack_or_server_is_in_scope(
        found: Job, reader: Actor, seen: bool) -> None:
    service = jobs(found)
    if seen:
        assert run(service.get("j", actor=reader)) is found
    else:
        assert refused(service.get("j", actor=reader)) == (404, "not_found")
    # The panel sees every job.
    assert run(service.get("j", actor=EDITOR)) is found


def test_a_key_with_no_read_at_all_gets_403_on_a_job_before_it_is_read() -> None:
    assert refused(jobs(job("build_create", bundle_id=A)).get("j", actor=key())) == (403, "insufficient_scope")


# Notes: a note's pack is in the note.

def note(note_id: str, bundle_id: str) -> VersionNote:
    return VersionNote.model_construct(id=note_id, bundle_id=bundle_id, build_number=1, verdict="works", text="",
                                       author=EDITOR.ref(), at=NOW, rev=0, key=note_id, archived=False, previous=[])


class FakeNotes:
    def __init__(self, *notes: VersionNote) -> None:
        self.notes = {str(n.id): n for n in notes}
        self.writes = 0

    async def get(self, note_id: str) -> VersionNote:
        return self.notes[note_id]

    async def find_by_ids(self, note_ids: list[str], archived_too: bool = False) -> list[VersionNote]:
        return [self.notes[n] for n in note_ids if n in self.notes]

    async def update(self, *args: Any) -> bool:
        self.writes += 1
        return True


def test_a_limited_key_gets_404_on_a_note_of_another_pack_and_writes_nothing() -> None:
    from src.services.notes import NoteService

    db = FakeNotes(note("n-a", A), note("n-b", B))
    service = NoteService(cast(Any, db), cast(Any, RecordingAudit()))
    limited = key(notes="edit", all_packs=False, packs=frozenset({A}))
    assert run(service.get("n-a", actor=limited)).bundle_id == A
    assert refused(service.get("n-b", actor=limited)) == (404, "not_found")
    assert refused(service.edit("n-b", "works", "", None, 0, limited)) == (404, "not_found")
    assert refused(service.archive("n-b", limited)) == (404, "not_found")
    assert db.writes == 0
    assert refused(service.find(B, actor=limited)) == (404, "not_found")


# The knowledge base with a limited key (point 10).

def issue(seen_in: list[str], note_ids: list[str]) -> KnownIssue:
    return KnownIssue.model_construct(id="i" * 24, a=IssueSide(project_id="AANobbMI", title="Sodium"), b=None,
                                      status="suspected", summary="x", note_ids=note_ids, seen_in=seen_in,
                                      also_game_versions=[], author=ActorRef(iss=EDITOR.iss, sub=EDITOR.sub, name="E"),
                                      at=NOW, updated_at=NOW, rev=0, key="k", game_version=None, loader=None)


class FakeKnowledge:
    def __init__(self, *issues: KnownIssue) -> None:
        self.issues = list(issues)

    async def get(self, issue_id: str) -> KnownIssue:
        return self.issues[0]

    async def find(self, **_: Any) -> list[KnownIssue]:
        return list(self.issues)


def knowledge(*issues: KnownIssue) -> Any:
    from src.services.knowledge import KnowledgeService

    notes = FakeNotes(note("n-a", A), note("n-b", B))
    return KnowledgeService(cast(Any, FakeKnowledge(*issues)), cast(Any, None), cast(Any, None),
                            cast(Any, RecordingAudit()), cast(Any, None), cast(Any, notes))


def test_a_limited_key_reads_the_entries_without_other_packs_or_their_notes() -> None:
    service = knowledge(issue([A, B], ["n-a", "n-b"]))
    limited = key(knowledge="read", all_packs=False, packs=frozenset({A}))
    for read in (run(service.get("i", actor=limited)), run(service.find(actor=limited))[0]):
        assert (read.seen_in, read.note_ids) == ([A], ["n-a"])
    # A key for every pack, and the panel, read the entry whole.
    for reader in (key(knowledge="read"), EDITOR):
        assert run(service.get("i", actor=reader)).seen_in == [A, B]
        assert run(service.find(actor=reader))[0].note_ids == ["n-a", "n-b"]


def test_a_limited_key_marks_and_joins_only_from_its_own_packs() -> None:
    service = knowledge(issue([A], []))
    limited = key(knowledge="edit", all_packs=False, packs=frozenset({A}))
    side: Any = {"project_id": "AANobbMI"}
    assert refused(service.issue_mark(B, side, None, None, None, "x", [], "k", limited)) == (404, "not_found")
    assert refused(service.issue_join("i", B, [], limited)) == (404, "not_found")
    assert refused(service.issue_mark(A, side, None, None, None, "x", [], "k", key(knowledge="read"))) == \
        (403, "insufficient_scope")


# Packs: the list, and the builds' areas (d-7985ee-9d3845).

class FakeModpackDB:
    def __init__(self) -> None:
        self.bundles = [ModpackBundle.model_construct(id=A, name="A"), ModpackBundle.model_construct(id=B, name="B")]
        self.writes: list[Any] = []

    def bundle_find(self) -> Listed:
        return Listed(self.bundles)

    async def build_set(self, bundle_id: str, number: int, fields: dict[str, Any]) -> Any:
        self.writes.append((bundle_id, number, fields))
        return SimpleNamespace(fields=fields, name=fields.get("name"))

    async def bundle_get(self, bundle_id: str) -> Any:
        raise AssertionError("the key's check comes before the base")


def modpack(db: FakeModpackDB) -> Any:
    from src.services.modpack import ModpackService

    return ModpackService(cast(Any, db), cast(Any, None), cast(Any, None), cast(Any, None), cast(Any, RecordingAudit()),
                          pterodactylDB=cast(Any, object()), jobDB=cast(Any, object()), noteDB=cast(Any, object()),
                          auditDB=cast(Any, object()), knowledgeDB=cast(Any, object()))


def test_a_limited_key_lists_only_its_packs() -> None:
    service = modpack(FakeModpackDB())
    assert [b.id for b in run(service.bundle_find(actor=key(modpacks="read", all_packs=False, packs=frozenset({A}))))] == [A]
    assert len(run(service.bundle_find(actor=key(modpacks="read")))) == 2
    assert len(run(service.bundle_find(actor=EDITOR))) == 2


def test_any_build_a_test_one_too_needs_publish_builds() -> None:
    service = modpack(FakeModpackDB())
    for test in (False, True):
        assert refused(service.build_request(A, key(modpacks="edit"), test=test)) == (403, "insufficient_scope")


def test_a_build_patch_asks_every_area_its_fields_need_before_writing_anything() -> None:
    """A key that names (Modpacks) but may not mark stable (Publicar builds) changes nothing (task 5)."""
    db = FakeModpackDB()
    service = modpack(db)
    names = key(modpacks="edit")
    assert refused(service.build_patch(A, 2, {"name": "x", "stable": True}, names)) == (403, "insufficient_scope")
    assert refused(service.build_patch(A, 2, {"stable": False}, names)) == (403, "insufficient_scope")
    assert refused(service.build_patch(A, 2, {"starred": True}, key(builds="edit"))) == (403, "insufficient_scope")
    assert db.writes == []
    assert run(service.build_patch(A, 2, {"name": "x", "starred": True}, names)).fields == {"starred": True}
    assert run(service.build_patch(A, 2, {"stable": False}, key(builds="edit"))).fields == {"stable": False}
    assert [w[2] for w in db.writes] == [{"name": "x"}, {"starred": True}, {"stable": False}]
    assert refused(service.build_patch(B, 2, {"name": "x"}, key(modpacks="edit", all_packs=False,
                                                                 packs=frozenset({A})))) == (404, "not_found")


def test_a_pack_is_created_from_the_requests_model_only_after_the_check() -> None:
    service = modpack(FakeModpackDB())
    create = ModpackBundleCreate.model_construct(name="x")
    assert refused(service.bundle_create(create, key(modpacks="edit", all_packs=False, packs=frozenset({A})))) == \
        (403, "insufficient_scope")


# Calls between services: an import with only Import creates its pack and replaces its content.

IMPORT_ONLY = key(import_="edit")


@pytest.mark.network
def test_importing_with_only_import_creates_and_replaces_without_modpacks(mongo: Any) -> None:
    from tests.test_modpack_import import LITHIUM, SODIUM, Scenario, mrpack

    async def scenario() -> tuple[Any, ...]:
        s = Scenario()
        created = await s.service.run_mrpack(mrpack(), IMPORT_ONLY)
        bundle_id = await s.bundle()
        limited = key(import_="edit", all_packs=False, packs=frozenset({bundle_id}))
        replaced = await s.service.run_mrpack(mrpack(), limited, into=bundle_id)
        bundle = await s.modpackDB.bundle_get(bundle_id)
        return created.created, replaced.bundle_id == bundle_id, {p.project_id for p in bundle.projects}

    created, replaced, projects = mongo(scenario)
    assert created and replaced
    assert {SODIUM[0], LITHIUM[0], "ADMIN001"} <= projects and "OLDPACK1" not in projects


class InnerModpack:
    """`ModpackService` as the import sees it: the private implementations work, the public ones refuse a key without
    Modpacks as the real ones do, so a call through them is the 403 the test looks for."""
    def __init__(self) -> None:
        self.calls: list[str] = []

    async def _bundle_create(self, bundle: Any, actor: Actor) -> Any:
        self.calls.append("_bundle_create")
        return SimpleNamespace(id=A, channels=["release"])

    async def _pack_replace(self, bundle_id: str, refs: list[str], actor: Actor) -> list[Any]:
        self.calls.append("_pack_replace")
        return []

    @key_area(Area.MODPACKS, "edit", all_packs=True)
    async def bundle_create(self, bundle: Any, actor: Actor) -> Any:
        raise AssertionError("unreachable for this key")

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def pack_replace(self, bundle_id: str, refs: list[str], actor: Actor) -> list[Any]:
        raise AssertionError("unreachable for this key")

    async def pins_from_pack(self, *args: Any) -> Any:
        from src.services.modpack import PackPins

        return PackPins()


class InnerModpackDB:
    async def bundle_get(self, bundle_id: str) -> Any:
        from src.model.utils import MinecraftLoaders

        return SimpleNamespace(id=bundle_id, version="1.20.1", loader=MinecraftLoaders.fabric, channels=["release"])

    async def bundle_keys_set_missing(self, *args: Any) -> dict[str, Any]:
        return {}


def test_an_import_creates_and_replaces_through_the_private_implementations(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without MongoDB, the same as the test above: `_import` never asks a key for Modpacks."""
    import src.services.modpack_import as module
    from src.library.mrpack_import import MrpackContent
    from src.services.modpack_import import ModpackImportService

    monkeypatch.setattr(module, "ModpackBundle", SimpleNamespace)  # a document needs the base

    inner = InnerModpack()
    service = ModpackImportService(cast(Any, inner), cast(Any, InnerModpackDB()), *(cast(Any, None) for _ in range(4)))

    service._identify = lambda *a, **k: asyncio.sleep(0, {})  # type: ignore[method-assign]
    service._hinted = lambda *a, **k: asyncio.sleep(0, [])  # type: ignore[method-assign]
    content = MrpackContent(name="P", version_id="1", game_version="1.20.1", loader="fabric", loader_version="0.16",
                            files=[])
    for into in (None, A):
        run(service._import(content, IMPORT_ONLY, into, "x"))
    assert inner.calls == ["_bundle_create", "_pack_replace", "_pack_replace"]


def test_the_upload_route_asks_import_before_it_reserves_the_disk() -> None:
    """`import/mrpack` reserves its upload (d-7985ee-4c3f11) only after `import_allowed`: a key without Import is
    refused with the reservation untouched (task 6 pins the counter)."""
    from src.services.modpack_import import ModpackImportService

    service = ModpackImportService(*(cast(Any, None) for _ in range(6)))
    assert refused(service.import_allowed(key(modpacks="edit"))) == (403, "insufficient_scope")
    assert refused(service.import_allowed(key(import_="edit", all_packs=False, packs=frozenset({A})))) == \
        (403, "insufficient_scope")
    assert refused(service.import_allowed(key(import_="edit", all_packs=False, packs=frozenset({A})), into=B)) == \
        (404, "not_found")
    assert run(service.import_allowed(key(import_="edit"))) is None
    assert run(service.import_allowed(EDITOR)) is None
