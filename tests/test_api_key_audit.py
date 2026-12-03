"""The audit names the API key that acted, and so do the jobs a key starts (task 8 of the API keys plan; point 5 of
task 16, d-7985ee-658aa9).

- An event made with a key keeps the key's id and name next to its owner (`ActorRef.key_id`, `key_name`), never the
  secret; the panel's audit view reads «con la clave «…»». The events outlive a deleted key (d-7985ee-170188).
- A job a key queues stores the same reference in `requested_by`. When the job runs, the key is resolved again by its
  id: revoked, expired, deleted, of an owner no longer let in, or with `API_KEYS` off, the job fails before it does
  anything. Otherwise it runs as that key, so the audit names it and the key's refusals hold in the job too: an
  import into an existing pack never removes a mod the build in force, a linked server or an active bridge uses.
- Events and jobs stored before the key existed still read, and run as before (no-simultaneous-deploy).

The key service is the real one over the base double of `tests/test_api_keys_service.py`; the pack's base and floors
are the doubles of `tests/test_api_key_dangerous.py`.
"""
import asyncio
from dataclasses import asdict, dataclass
from datetime import timedelta
from types import SimpleNamespace
from typing import Any, Optional, cast

import pytest
from beanie import PydanticObjectId

from src.library.auth import api_key as api_key_module
from src.library.mrpack_import import IndexFile, MrpackContent
from src.model.audit import AuditEvent, AuditTarget
from src.model.jobs import Job
from src.model.users import ApiKeyPermissions
from src.model.users.actor import Actor, ActorRef
from src.services.audit import AuditService
from src.services.jobs import JobFailed
from src.services.modpack import ModpackService, PackPins
from src.services.modpack_import import ModpackImportService
from tests._actors import EDITOR, RecordingAudit
from tests.test_api_key_dangerous import A, CONNECTOR, J, N, Base, pack, service as pack_service
from tests.test_api_key_scopes import key
from tests.test_api_keys_service import NOW, create, make, offline_documents, stored_user

ALL = ApiKeyPermissions.model_validate({"modpacks": "edit", "builds": "edit", "import": "edit"})


@pytest.fixture(autouse=True)
def keys_on(monkeypatch: pytest.MonkeyPatch) -> None:
    offline_documents(monkeypatch)
    for document in (AuditEvent, Job):
        monkeypatch.setattr(document, "get_pymongo_collection", classmethod(lambda cls: None))
    monkeypatch.setattr(api_key_module, "API_KEYS", True)


def run(coroutine: Any) -> Any:
    return asyncio.run(coroutine)


class KeyWorld:
    """A key of the editor's, created and resolved as a request would: its secret and the Actor it gives."""

    def __init__(self) -> None:
        self.owner = stored_user(EDITOR)
        self.service, self.keys, _, self.clock = make(self.owner)
        created = run(create(self.service, name="ci", permissions=ALL))
        self.secret: str = created.secret
        self.key_id = str(created.key.id)
        self.actor: Actor = run(self.service.key_resolve(self.secret))


class Context:
    """A job's context that runs each step and remembers what it was told."""

    def __init__(self) -> None:
        self.progressed: list[str] = []

    async def step(self, name: str, action: Any) -> dict[str, Any]:
        done: dict[str, Any] = await action()
        return done

    async def progress(self, label: str, done: int, total: int) -> None:
        self.progressed.append(label)


def job(kind: str, payload: dict[str, Any], requested_by: Optional[ActorRef]) -> Job:
    return Job.model_construct(id=PydanticObjectId(), kind=kind, key=f"{kind}:x", payload=payload, checkpoint={},
                               requested_by=requested_by, created_at=NOW)


class FakeAuditDB:
    def __init__(self) -> None:
        self.inserted: list[AuditEvent] = []

    async def insert(self, event: AuditEvent) -> AuditEvent:
        self.inserted.append(event)
        return event


class FakeJobDB:
    def __init__(self) -> None:
        self.enqueued: list[dict[str, Any]] = []

    async def enqueue(self, kind: str, key: Optional[str] = None, payload: Optional[dict[str, Any]] = None,
                      requested_by: Optional[ActorRef] = None, **_: Any) -> Job:
        self.enqueued.append({"kind": kind, "requested_by": requested_by})
        return job(kind, payload or {}, requested_by)


# ── The audit ───────────────────────────────────────────────────────────────────────────────────────────────


def test_an_edit_by_a_key_is_audited_with_the_key_never_the_secret() -> None:
    world = KeyWorld()
    base = FakeAuditDB()
    run(AuditService(cast(Any, base)).record(world.actor, "bundle.update", AuditTarget(kind="bundle", id=A, name="p")))
    [event] = base.inserted
    assert (event.actor.iss, event.actor.sub, event.actor.name) == (EDITOR.iss, EDITOR.sub, EDITOR.name)
    assert (event.actor.key_id, event.actor.key_name) == (world.key_id, "ci")
    assert world.secret not in event.model_dump_json()
    assert world.secret[:12] not in event.model_dump_json(), "not even a long piece of the secret"


def test_a_session_s_event_names_no_key() -> None:
    assert (EDITOR.ref().key_id, EDITOR.ref().key_name) == (None, None)


def test_events_and_jobs_stored_before_keys_still_read() -> None:
    stored = {"iss": "i", "sub": "s", "name": "Ana"}
    ref = ActorRef.model_validate(stored)
    assert (ref.key_id, ref.key_name) == (None, None)
    # And the old version reads the new shape: a field it does not know is ignored.
    assert ActorRef.model_validate({**stored, "key_id": "k1", "key_name": "ci", "later": 1}).key_name == "ci"


def test_the_audit_page_names_the_key_an_event_was_made_with() -> None:
    from tests.test_web_activity import event, setup

    client, _, audit, _ = setup()
    by_key = event(name="Eddie Editor")
    by_key.actor = ActorRef(iss="i", sub="s", name="Eddie Editor", key_id="k1", key_name="Mi <script>")
    audit.events = [by_key, event(name="Ana")]
    text = client.get("/audit").text
    assert "Eddie Editor con la clave «Mi &lt;script&gt;»" in text
    assert "Ana con la clave" not in text


# ── The jobs a key starts ───────────────────────────────────────────────────────────────────────────────────


def importer(modpacks: Any = None, keys: Any = None, jobDB: Any = None, base: Any = None) -> ModpackImportService:
    return ModpackImportService(cast(Any, modpacks), cast(Any, base), cast(Any, None), cast(Any, None),
                                cast(Any, None), cast(Any, RecordingAudit()), jobDB=jobDB, keys=keys)


def test_a_job_a_key_queues_carries_the_key() -> None:
    jobs = FakeJobDB()
    service = importer(jobDB=jobs)
    run(service.import_modrinth("https://modrinth.com/modpack/abc", key(import_="edit")))
    [queued] = jobs.enqueued
    assert (queued["requested_by"].key_id, queued["requested_by"].key_name) == ("k1", "ci")
    [(action, _, _, _, ref)] = cast(RecordingAudit, service.audit).events
    assert action == "bundle.import.request" and ref.key_id == "k1"


def builder(keys: Any) -> tuple[ModpackService, list[Actor]]:
    service = ModpackService(cast(Any, None), cast(Any, None), cast(Any, None), cast(Any, None),
                             cast(Any, RecordingAudit()), keys=keys)
    seen: list[Actor] = []

    async def build_create(bundle_id: str, actor: Actor, **_: Any) -> Any:
        seen.append(actor)
        return SimpleNamespace(number=3)

    cast(Any, service).build_create = build_create
    return service, seen


@dataclass
class Imported:
    """What an import's run gives back (the job stores it with `asdict`)."""
    done: bool = True


def running_importer(keys: Any) -> tuple[ModpackImportService, list[Actor]]:
    service = importer(keys=keys)
    seen: list[Actor] = []

    async def run_modrinth(ref: str, actor: Actor, into: Optional[str]) -> Any:
        seen.append(actor)
        return Imported()

    cast(Any, service).run_modrinth = run_modrinth
    return service, seen


def run_build(service: ModpackService, ref: Optional[ActorRef]) -> None:
    run(service._build_run(job("build_create", {"bundle_id": A}, ref), cast(Any, Context())))


def run_import(service: ModpackImportService, ref: Optional[ActorRef]) -> None:
    run(service._run(job("modpack_import", {"ref": "abc", "into": None}, ref), cast(Any, Context())))


def test_a_build_queued_by_a_key_runs_as_that_key() -> None:
    world = KeyWorld()
    service, seen = builder(world.service)
    run_build(service, world.actor.ref())
    [actor] = seen
    assert actor.key is not None and actor.key.id == world.key_id and not actor.is_operator
    assert actor.ref() == world.actor.ref()


def test_an_import_queued_by_a_key_runs_as_that_key() -> None:
    world = KeyWorld()
    service, seen = running_importer(world.service)
    run_import(service, world.actor.ref())
    [actor] = seen
    assert actor.key is not None and actor.key.id == world.key_id and actor.key.permissions == ALL


def _revoked(world: KeyWorld) -> None:
    run(world.service.key_revoke(EDITOR, world.key_id))


def _expired(world: KeyWorld) -> None:
    world.clock.now = NOW + timedelta(days=31)


def _deleted(world: KeyWorld) -> None:
    del world.keys.keys[world.key_id]


def _owner_unauthorized(world: KeyWorld) -> None:
    world.owner.groups = ["players"]


def _keys_off(world: KeyWorld) -> None:
    api_key_module.API_KEYS = False


SPENT = [_revoked, _expired, _deleted, _owner_unauthorized, _keys_off]


@pytest.mark.parametrize("spend", SPENT, ids=lambda f: f.__name__.strip("_"))
def test_a_key_spent_between_queueing_and_running_fails_the_build_before_it_starts(spend: Any) -> None:
    world = KeyWorld()
    service, seen = builder(world.service)
    spend(world)
    with pytest.raises(JobFailed) as failed:
        run_build(service, world.actor.ref())
    assert seen == [] and "clave de API" in str(failed.value)


@pytest.mark.parametrize("spend", SPENT, ids=lambda f: f.__name__.strip("_"))
def test_a_key_spent_between_queueing_and_running_fails_the_import_before_it_starts(spend: Any) -> None:
    world = KeyWorld()
    service, seen = running_importer(world.service)
    spend(world)
    with pytest.raises(JobFailed):
        run_import(service, world.actor.ref())
    assert seen == []


def test_a_job_naming_a_key_fails_closed_without_the_key_service() -> None:
    world = KeyWorld()
    build, built = builder(None)
    imports, imported = running_importer(None)
    with pytest.raises(JobFailed):
        run_build(build, world.actor.ref())
    with pytest.raises(JobFailed):
        run_import(imports, world.actor.ref())
    assert built == [] and imported == []


def test_a_job_queued_without_a_key_runs_as_before() -> None:
    old = ActorRef.model_validate({"iss": EDITOR.iss, "sub": EDITOR.sub, "name": EDITOR.name})
    build, built = builder(None)
    imports, imported = running_importer(None)
    run_build(build, old)
    run_import(imports, old)
    for actor in (*built, *imported):
        assert actor.key is None and not actor.is_operator and actor.ref() == old


# ── Point 5: an import a key queued never removes what runs (d-7985ee-658aa9) ────────────────────────────────


class ImportBase(Base):
    """The pack's base, with what an import writes after replacing the pack's mods."""

    async def bundle_keys_set_missing(self, bundle_id: str, field: str, values: dict[str, Any]) -> dict[str, Any]:
        self.writes.append("bundle_keys_set_missing")
        return {}


def pack_importer(keys: Any) -> tuple[ModpackImportService, ImportBase]:
    modpacks, _ = pack_service()
    base = ImportBase(pack())
    modpacks.modpackDB = cast(Any, base)

    async def pins_from_pack(*args: Any, **kwargs: Any) -> PackPins:
        return PackPins()

    cast(Any, modpacks).pins_from_pack = pins_from_pack
    service = importer(modpacks=modpacks, keys=keys, base=base)

    async def identify(hashes: list[str], remote: bool = True) -> dict[str, Any]:
        # The file is the mod never built, N: importing it alone would drop JEI and the bridge.
        return {"n" * 128: SimpleNamespace(project_id=N, version_id="nnnn0001",
                                           version_type=SimpleNamespace(value="release"))}

    async def hinted(version_ids: list[str]) -> list[Any]:
        return []

    cast(Any, service)._identify = identify
    cast(Any, service)._hinted = hinted
    return service, base


def content_job(ref: ActorRef) -> Job:
    content = MrpackContent(name="p", version_id="1", game_version="1.21.1", loader="neoforge",
                            loader_version="21.1.77",
                            files=[IndexFile(path="mods/n.jar", sha1="n" * 40, sha512="n" * 128, server="required")])
    return job("modpack_import", {"content": asdict(content), "into": A, "source": "p.mrpack"}, ref)


def test_an_import_a_key_queued_never_removes_an_installed_mod_or_a_bridge() -> None:
    world = KeyWorld()
    service, base = pack_importer(world.service)
    with pytest.raises(JobFailed) as failed:
        run(service._run(content_job(world.actor.ref()), cast(Any, Context())))
    assert J in str(failed.value) and CONNECTOR in str(failed.value) and "do it in the panel" in str(failed.value)
    assert base.writes == [], "nothing of the pack is written"


def test_the_same_import_by_a_session_replaces_the_pack_s_mods() -> None:
    service, base = pack_importer(None)
    run(service._run(content_job(EDITOR.ref()), cast(Any, Context())))
    assert base.writes[0] == "bundle_pack_replace"
