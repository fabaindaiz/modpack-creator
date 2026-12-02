"""La revisión de actualizaciones (N5): el build recomendado contra Modrinth, lo guardado y el aviso."""
from datetime import datetime, timedelta, timezone
from typing import Any, Sequence, cast

import pytest
from beanie import PydanticObjectId

from src.database.jobs import JobDatabase
from src.database.modpack import ModpackDatabase
from src.database.modrinth import ModrinthDatabase
from src.database.update_check import UpdateCheckDatabase
from src.exceptions import HTTP_404_NOT_FOUND, HTTP_409_CONFLICT
from src.library.resolution import CandidateFile, Lock, LockEntry, ResolveRequest, Target
from src.model.modpack import ModpackBuild, ModpackBundle
from src.model.modrinth import ModrinthVersion
from src.model.modpack.update_check import AvailableUpdate, UpdateCheck
from src.model.utils import MinecraftLoaders
from src.services.jobs import JobContext, JobWorker
from src.services.update_check import UpdateCheckService, digest_of
from tests._actors import EDITOR, RecordingAudit
from tests.conftest import MongoRunner


def version_doc(version_id: str, project_id: str, number: str, *, type: str = "release",
                date: str = "2020-01-01T00:00:00Z", changelog: str | None = None) -> ModrinthVersion:
    return ModrinthVersion.parse(
        id=version_id, project_id=project_id, author_id="a", name=number, version_number=number,
        version_type=type, status="listed", downloads=1, game_versions=["26.3"], loaders=["fabric"],
        featured=False, date_published=date, dependencies=[], files=[], changelog=changelog)


def entry(project_id: str, version_id: str, number: str, project_type: str = "mod") -> LockEntry:
    return LockEntry(project_id=project_id, origin="pack", project_type=project_type, version_id=version_id,
                     version_number=number, environment="client_and_server", server="include",
                     reason="en el pack", requested_by=[],
                     file=CandidateFile(filename=f"{project_id}.jar", url="https://cdn/x", sha1="s1",
                                        sha512=f"h-{project_id}", size=1))


class FakeModrinth:
    """`POST /version_files/update_individual`: por hash, la más nueva por fecha entre las de sus
    canales (como Modrinth), o nada; guarda lo que recibe. `versions` vale una o varias por hash."""

    def __init__(self, latest: dict[str, Any], failing: bool = False) -> None:
        self.latest: dict[str, list[ModrinthVersion]] = {
            h: (v if isinstance(v, list) else [v]) for h, v in latest.items()}
        self.failing = failing
        self.calls: list[list[dict[str, Any]]] = []
        self.fetched: list[list[str]] = []
        self.known: dict[str, ModrinthVersion] = {}

    async def files_update_individual(self, hashes: list[dict[str, Any]], algorithm: str = "sha512") -> dict[str, ModrinthVersion]:
        self.calls.append(sorted(hashes, key=lambda h: h["hash"]))
        if self.failing:
            raise RuntimeError("Modrinth down")
        found = {}
        for item in hashes:
            fitting = [v for v in self.latest.get(item["hash"], []) if v.version_type in item["version_types"]]
            if fitting:
                found[item["hash"]] = max(fitting, key=lambda v: v.date_published)
        return found

    async def version_get_many(self, ids: list[str]) -> list[ModrinthVersion]:
        self.fetched.append(sorted(ids))
        return [self.known[i] for i in ids if i in self.known]


class Recorder:
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def notify(self, text: str) -> None:
        self.sent.append(text)

    def handlers(self) -> dict[str, Any]:
        return {}


def make(api: FakeModrinth, audit: RecordingAudit | None = None, notifier: Recorder | None = None) -> UpdateCheckService:
    return UpdateCheckService(ModpackDatabase(), cast(Any, api), ModrinthDatabase(), UpdateCheckDatabase(), JobDatabase(),
                              audit or RecordingAudit(), notifier or Recorder())


LOCKED = "2019-01-01T00:00:00Z"


async def bundle_with(entries: list[LockEntry], pins: dict[str, str] | None = None,
                      channels: list[str] | None = None, recommended: int | None = 1,
                      exceptions: dict[str, str] | None = None, lock_types: dict[str, str] | None = None,
                      catalog: bool = True, version: str = "26.3", secondary: list[str] | None = None) -> str:
    """Un bundle con un build de estas entradas; sus versiones, en el catálogo con fecha LOCKED
    (`catalog=False` las deja fuera)."""
    if catalog:
        await ModrinthDatabase().version_upsert_many(
            version_doc(e.version_id, e.project_id, e.version_number, type=(lock_types or {}).get(e.project_id, "release"),
                        date=LOCKED) for e in entries)
    bundle = await ModpackDatabase().bundle_insert(ModpackBundle(
        name="Survival", description="", version=version, loader=MinecraftLoaders.fabric,
        pins=pins or {}, channels=channels or ["release", "beta"], latest_build=1, recommended_build=recommended,
        channel_exceptions=exceptions or {}, secondary_loaders=secondary or []))
    await ModpackBuild.insert(ModpackBuild(
        bundle_id=PydanticObjectId(str(bundle.id)), number=1, created_at=datetime(2026, 10, 1, tzinfo=timezone.utc),
        request=ResolveRequest(target=Target(game_version="26.3", loader="fabric"), projects=[]),
        lock=Lock(entries=entries, problems=[], suggestions=[], needs_projects=set(), needs_types=set(),
                  needs_versions=set())))
    return str(bundle.id)


async def run_check(service: UpdateCheckService, bundle_id: str) -> None:
    await service.enqueue(bundle_id, None)
    await JobWorker(JobDatabase(), service.handlers()).run_once()


def three_mods() -> list[LockEntry]:
    return [entry("A", "a1", "1.0"), entry("B", "b1", "1.0"), entry("C", "c1", "1.0")]


def newer() -> dict[str, ModrinthVersion]:
    # A tiene una nueva, B ya es la última, C (fijado) también tiene una más nueva.
    return {"h-A": version_doc("a2", "A", "2.0"), "h-B": version_doc("b1", "B", "1.0", date=LOCKED),
            "h-C": version_doc("c2", "C", "3.0")}


@pytest.mark.network
def test_a_build_of_three_mods_with_one_current_and_one_pinned_gives_two_updates(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[UpdateCheck, FakeModrinth]:
        api = FakeModrinth(newer())
        bundle_id = await bundle_with(three_mods(), pins={"C": "c1"})
        return await make(api).compute(bundle_id), api

    check, api = mongo(scenario)
    assert check.build_number == 1 and check.error is None
    assert check.updates == [AvailableUpdate(project_id="A", from_version="1.0", to_version="2.0", pinned=False, title="A",
                                            from_version_id="a1", to_version_id="a2"),
                             AvailableUpdate(project_id="C", from_version="1.0", to_version="3.0", pinned=True, title="C",
                                            from_version_id="c1", to_version_id="c2")]
    # Una sola llamada (M1), cada hash con sus loaders, la versión del juego y los canales del bundle.
    assert api.calls == [[{"hash": h, "loaders": ["fabric"], "game_versions": ["26.3"], "version_types": ["release", "beta"]}
                          for h in ("h-A", "h-B", "h-C")]]


@pytest.mark.network
def test_mods_shaders_and_resource_packs_go_in_one_call_each_with_its_loaders(mongo: MongoRunner) -> None:
    async def scenario() -> FakeModrinth:
        api = FakeModrinth({})
        bundle_id = await bundle_with([entry("A", "a1", "1", "mod"), entry("S", "s1", "1", "shader"),
                                       entry("R", "r1", "1", "resourcepack")])
        await make(api).compute(bundle_id)
        return api

    [call] = mongo(scenario).calls
    assert {item["hash"]: item["loaders"] for item in call} == {
        "h-A": ["fabric"], "h-S": ["canvas", "iris", "optifine", "vanilla"], "h-R": ["minecraft"]}


@pytest.mark.network
def test_a_version_older_than_the_build_is_never_announced(mongo: MongoRunner) -> None:
    # A mod never goes back (owner, 2026-10-12): Modrinth answers the newest by date among the
    # channels, which can be older than a version the build took from a wider channel.
    async def scenario() -> UpdateCheck:
        older = {"h-A": version_doc("a0", "A", "0.9", date="2018-06-01T00:00:00Z")}
        bundle_id = await bundle_with([entry("A", "a1", "1.0")])
        return await make(FakeModrinth(older)).compute(bundle_id)

    assert mongo(scenario).updates == []


@pytest.mark.network
def test_a_mod_on_a_beta_hears_of_a_newer_beta_and_of_the_stable_that_ends_its_exception(mongo: MongoRunner) -> None:
    # M1–M2: one call with each hash's channels (the exception's too), a second one only for the
    # excepted mods with the pack's channels: the stable that fits ends the beta.
    async def scenario(versions: list[ModrinthVersion]) -> tuple[UpdateCheck, FakeModrinth]:
        api = FakeModrinth({"h-I": versions, "h-A": version_doc("a2", "A", "2.0")})
        bundle_id = await bundle_with([entry("I", "i-b4", "1.8.0-beta.4"), entry("A", "a1", "1.0")], channels=["release"],
                                      exceptions={"I": "beta"}, lock_types={"I": "beta"})
        return await make(api).compute(bundle_id), api

    older_stable = version_doc("i-176", "I", "1.7.6", date="2018-01-01T00:00:00Z")
    beta_5 = version_doc("i-b5", "I", "1.8.0-beta.5", type="beta")
    check, api = mongo(lambda: scenario([older_stable, beta_5]))
    assert [(u.project_id, u.to_version, u.kind) for u in check.updates] == [("A", "2.0", ""), ("I", "1.8.0-beta.5", "beta")]
    first, second = api.calls
    assert {i["hash"]: i["version_types"] for i in first} == {"h-A": ["release"], "h-I": ["release", "beta"]}
    assert second == [{"hash": "h-I", "loaders": ["fabric"], "game_versions": ["26.3"], "version_types": ["release"]}]
    stable = version_doc("i-180", "I", "1.8.0", date="2021-01-01T00:00:00Z")
    check, _ = mongo(lambda: scenario([older_stable, beta_5, stable]))
    assert [(u.project_id, u.to_version, u.kind) for u in check.updates] == [("A", "2.0", ""), ("I", "1.8.0", "leaves_beta")]


@pytest.mark.network
def test_without_exceptions_there_is_one_call_and_what_arrives_is_kept_with_its_changelog(mongo: MongoRunner) -> None:
    # M6: the versions the check brings are stored, changelog included, so the updates page asks nothing.
    async def scenario() -> tuple[int, Any]:
        api = FakeModrinth({"h-A": version_doc("a2", "A", "2.0", changelog="Arreglos")})
        bundle_id = await bundle_with([entry("A", "a1", "1.0")])
        await make(api).compute(bundle_id)
        return len(api.calls), await ModrinthDatabase().version_find_by_version_id("a2")

    calls, stored = mongo(scenario)
    assert calls == 1 and stored is not None and stored.changelog == "Arreglos"


@pytest.mark.network
def test_a_build_version_the_catalog_lacks_is_read_in_one_batch_before_comparing(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[UpdateCheck, list[list[str]]]:
        api = FakeModrinth({"h-A": version_doc("a2", "A", "2.0"), "h-B": version_doc("b0", "B", "0.5", date="2018-01-01T00:00:00Z")})
        api.known = {"a1": version_doc("a1", "A", "1.0", date=LOCKED), "b1": version_doc("b1", "B", "1.0", date=LOCKED)}
        bundle_id = await bundle_with([entry("A", "a1", "1.0"), entry("B", "b1", "1.0")], catalog=False)
        return await make(api).compute(bundle_id), api.fetched

    check, fetched = mongo(scenario)
    assert fetched == [["a1", "b1"]] and [u.project_id for u in check.updates] == ["A"]


@pytest.mark.network
def test_the_notice_marks_a_beta_and_a_stable_that_ends_one(mongo: MongoRunner) -> None:
    async def scenario() -> list[str]:
        notifier = Recorder()
        api = FakeModrinth({"h-I": [version_doc("i-180", "I", "1.8.0", date="2021-01-01T00:00:00Z")],
                            "h-S": [version_doc("s-b2", "S", "2.0-beta.2", type="beta")]})
        bundle_id = await bundle_with([entry("I", "i-b4", "1.8.0-beta.4"), entry("S", "s-b1", "2.0-beta.1")],
                                      channels=["release"], exceptions={"I": "beta", "S": "beta"},
                                      lock_types={"I": "beta", "S": "beta"})
        await run_check(make(api, notifier=notifier), bundle_id)
        return notifier.sent

    [text] = mongo(scenario)
    assert "I 1.8.0-beta.4→1.8.0 (estable: deja la beta)" in text and "S 2.0-beta.1→2.0-beta.2 (beta)" in text


@pytest.mark.network
def test_a_bundle_without_a_recommended_build_checks_the_latest(mongo: MongoRunner) -> None:
    async def scenario() -> UpdateCheck:
        bundle_id = await bundle_with(three_mods(), recommended=None)
        return await make(FakeModrinth(newer())).compute(bundle_id)

    assert mongo(scenario).build_number == 1


def test_the_digest_ignores_pinned_updates_and_order() -> None:
    a = AvailableUpdate(project_id="A", from_version="1", to_version="2", pinned=False)
    b = AvailableUpdate(project_id="B", from_version="1", to_version="2", pinned=False)
    pinned = AvailableUpdate(project_id="C", from_version="1", to_version="2", pinned=True)
    assert digest_of([a, b, pinned]) == digest_of([b, a]) != digest_of([a])


@pytest.mark.network
def test_the_same_updates_are_notified_once_and_different_ones_again(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[list[str], list[str], list[str]]:
        api, notifier = FakeModrinth(newer()), Recorder()
        service = make(api, notifier=notifier)
        bundle_id = await bundle_with(three_mods(), pins={"C": "c1"})
        worker = JobWorker(JobDatabase(), service.handlers())
        for _ in range(2):
            await service.enqueue(bundle_id, None)
            assert await worker.run_once()
        after_two = list(notifier.sent)
        api.latest["h-B"] = [version_doc("b2", "B", "1.1")]
        await service.enqueue(bundle_id, None)
        await worker.run_once()
        return after_two, list(notifier.sent), [str(c.updates) for c in [await service.latest(bundle_id)] if c]  # type: ignore[misc]

    after_two, after_three, _ = mongo(scenario)
    assert after_two == ["🔎 Survival (build 1): 1 mods con actualización — A 1.0→2.0"]
    assert len(after_three) == 2 and "2 mods con actualización — A 1.0→2.0, B 1.0→1.1" in after_three[1]


@pytest.mark.network
def test_only_pinned_updates_notify_nothing_and_the_text_is_cut_to_2000(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[list[str], list[str]]:
        only_pinned, notifier = Recorder(), Recorder()
        bundle_id = await bundle_with(three_mods(), pins={"A": "a1", "B": "b1", "C": "c1"})
        service = make(FakeModrinth({"h-A": version_doc("a2", "A", "2"), "h-C": version_doc("c2", "C", "3")}), notifier=only_pinned)
        await service.enqueue(bundle_id, None)
        await JobWorker(JobDatabase(), service.handlers()).run_once()
        many = [entry(f"P{i:03}", f"v{i}", "1.0") for i in range(300)]
        big = await bundle_with(many)
        service = make(FakeModrinth({f"h-P{i:03}": version_doc(f"w{i}", f"P{i:03}", "2.0") for i in range(300)}), notifier=notifier)
        await service.enqueue(big, None)
        await JobWorker(JobDatabase(), service.handlers()).run_once()
        return only_pinned.sent, notifier.sent

    only_pinned, long = mongo(scenario)
    assert only_pinned == []
    assert len(long) == 1 and len(long[0]) == 2000 and "300 mods" in long[0]


@pytest.mark.network
def test_modrinth_down_stores_an_error_fails_the_job_and_sends_nothing(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[Any, Any, list[str]]:
        notifier = Recorder()
        service = make(FakeModrinth({}, failing=True), notifier=notifier)
        bundle_id = await bundle_with(three_mods())
        job = await service.enqueue(bundle_id, None)
        await JobWorker(JobDatabase(), service.handlers()).run_once()
        return await JobDatabase().get(str(job.id)), await service.latest(bundle_id), notifier.sent

    job, check, sent = mongo(scenario)
    assert (job.status, job.active) == ("failed", False)
    assert check is not None and check.updates == [] and "Modrinth down" in (check.error or "")
    assert sent == []


class FlakyChecks(UpdateCheckDatabase):
    """MongoDB failing once, where named: `last_notified` (what _should_notify reads) or the first
    `insert` (the result's)."""

    def __init__(self, where: str) -> None:
        self.where = where

    async def last_notified(self, bundle_id: PydanticObjectId) -> UpdateCheck | None:
        if self.where == "last_notified":
            self.where = ""
            raise RuntimeError("mongo hiccup")
        return await super().last_notified(bundle_id)

    async def insert(self, check: UpdateCheck) -> UpdateCheck:
        if self.where == "insert":
            self.where = ""
            raise RuntimeError("mongo hiccup")
        return await super().insert(check)


class BundleUnreadableAfterCompute(ModpackDatabase):
    """Reads the bundle for `enqueue` and `compute`, then fails: the read of the error branch."""

    def __init__(self) -> None:
        self.reads = 0

    async def bundle_get(self, bundle_id: str) -> ModpackBundle:
        self.reads += 1
        if self.reads > 2:
            raise RuntimeError("mongo hiccup")
        return await super().bundle_get(bundle_id)


@pytest.mark.network
@pytest.mark.parametrize("where", ["last_notified", "insert", "bundle_get"])
def test_a_failure_after_the_compute_still_stores_an_error_check(mongo: MongoRunner, where: str) -> None:
    """Whatever fails in the step (Modrinth, or MongoDB reading the last notice, storing the result
    or reading the bundle again), a failed check is stored: the scheduler counts it as today's and
    does not queue the modpack again every 5 minutes."""
    async def scenario() -> tuple[Any, Any]:
        modpacks = BundleUnreadableAfterCompute() if where == "bundle_get" else ModpackDatabase()
        api = FakeModrinth({}, failing=where == "bundle_get") if where == "bundle_get" else FakeModrinth(newer())
        checks = FlakyChecks(where) if where != "bundle_get" else UpdateCheckDatabase()
        service = UpdateCheckService(modpacks, cast(Any, api), ModrinthDatabase(), checks, JobDatabase(),
                                     RecordingAudit(), Recorder())
        bundle_id = await bundle_with(three_mods())
        job = await service.enqueue(bundle_id, None)
        await JobWorker(JobDatabase(), service.handlers()).run_once()
        return await JobDatabase().get(str(job.id)), await UpdateCheckDatabase().latest(PydanticObjectId(bundle_id))

    job, check = mongo(scenario)
    assert job.status == "failed"
    assert check is not None and check.error is not None and check.notified_digest is None
    assert ("Modrinth down" if where == "bundle_get" else "mongo hiccup") in check.error
    assert check.build_number == (0 if where == "bundle_get" else 1)


@pytest.mark.network
def test_a_second_check_of_the_same_modpack_gives_a_readable_409(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[Any, Any]:
        audit = RecordingAudit()
        service = make(FakeModrinth({}), audit=audit)
        bundle_id = await bundle_with(three_mods())
        first = await service.enqueue(bundle_id, EDITOR)
        with pytest.raises(HTTP_409_CONFLICT) as error:
            await service.enqueue(bundle_id, EDITOR)
        return first, (error.value.detail, audit.events)

    first, (detail, events) = mongo(scenario)
    assert first.key.startswith("bundle:") and first.requested_by.sub == EDITOR.sub
    assert "Ya hay una revisión en curso" in str(detail)
    assert [e[0] for e in events] == ["bundle.update_check"]


@pytest.mark.network
def test_a_modpack_without_a_build_is_refused_in_words_before_queueing(mongo: MongoRunner) -> None:
    async def scenario() -> tuple[Any, Any, Any]:
        audit = RecordingAudit()
        service = make(FakeModrinth({}), audit=audit)
        bundle = await ModpackDatabase().bundle_insert(ModpackBundle(
            name="Sin build", description="", version="26.3", loader=MinecraftLoaders.fabric))
        with pytest.raises(HTTP_409_CONFLICT) as error:
            await service.enqueue(str(bundle.id), EDITOR)
        return error.value.detail, audit.events, await JobDatabase().recent(10)

    detail, events, jobs = mongo(scenario)
    assert detail == "Este modpack todavía no tiene build: crea uno para poder buscar actualizaciones."
    assert events == [] and jobs == []


@pytest.mark.network
def test_latest_many_returns_the_newest_check_of_each_bundle(mongo: MongoRunner) -> None:
    async def scenario() -> Any:
        db = UpdateCheckDatabase()
        a, b = await bundle_with([]), await bundle_with([])
        from beanie import PydanticObjectId
        for bundle, day in ((a, 1), (a, 2), (b, 1)):
            await db.insert(UpdateCheck(bundle_id=PydanticObjectId(bundle), build_number=day,
                                        checked_at=datetime(2026, 10, day, tzinfo=timezone.utc), updates=[]))
        found = await db.latest_many([PydanticObjectId(a), PydanticObjectId(b)])
        return {str(k): v.build_number for k, v in found.items()}, a, b

    found, a, b = mongo(scenario)
    assert found == {a: 2, b: 1}


@pytest.mark.network
def test_the_notice_names_mods_by_title_and_falls_back_to_the_id(mongo: MongoRunner) -> None:
    async def scenario() -> list[str]:
        from tests._modrinth import RecordedModrinthAPI
        [sodium] = await RecordedModrinthAPI().project_get_many(["AANobbMI"])
        sodium.project_id, sodium.title = "A", "Sodium"
        await ModrinthDatabase().project_upsert_many([sodium])
        notifier = Recorder()
        service = make(FakeModrinth(newer()), notifier=notifier)
        bundle_id = await bundle_with(three_mods())
        await service.enqueue(bundle_id, None)
        await JobWorker(JobDatabase(), service.handlers()).run_once()
        return notifier.sent

    [text] = mongo(scenario)
    assert "Sodium 1.0→2.0" in text and "C 1.0→3.0" in text


@pytest.mark.network
def test_a_hash_answered_with_another_project_is_not_an_update(mongo: MongoRunner) -> None:
    async def scenario() -> UpdateCheck:
        bundle_id = await bundle_with([entry("A", "a1", "1.0")])
        return await make(FakeModrinth({"h-A": version_doc("x2", "OTHER", "2.0")})).compute(bundle_id)

    assert mongo(scenario).updates == []


@pytest.mark.network
def test_rerunning_the_step_after_the_insert_does_not_notify_again(mongo: MongoRunner) -> None:
    async def scenario() -> list[str]:
        notifier = Recorder()
        service = make(FakeModrinth(newer()), notifier=notifier)
        bundle_id = await bundle_with(three_mods())
        await service.enqueue(bundle_id, None)
        claimed = await JobDatabase().claim("w", datetime.now(timezone.utc), timedelta(seconds=60))
        assert claimed is not None
        context = JobContext(claimed, JobDatabase(), "w")
        await service._run(claimed, context)
        await service._run(claimed, context)  # the checkpoint holds: the step does not run twice
        # And a retry that lost the checkpoint (crash after the insert) finds the digest stored.
        claimed.checkpoint.clear()
        await service._run(claimed, context)
        return notifier.sent

    assert len(mongo(scenario)) == 1


@pytest.mark.network
def test_latest_with_a_malformed_id_is_a_404(mongo: MongoRunner) -> None:
    async def scenario() -> None:
        await make(FakeModrinth({})).latest("not-an-id")

    with pytest.raises(HTTP_404_NOT_FOUND):
        mongo(scenario)


@pytest.mark.network
def test_latest_many_with_several_checks_per_bundle_returns_only_the_newest(mongo: MongoRunner) -> None:
    async def scenario() -> Any:
        db = UpdateCheckDatabase()
        ids = [PydanticObjectId(await bundle_with([])) for _ in range(3)]
        for bundle in ids[:2]:
            for day in (3, 1, 5, 2):
                await db.insert(UpdateCheck(bundle_id=bundle, build_number=day,
                                            checked_at=datetime(2026, 10, day, tzinfo=timezone.utc)))
        found = await db.latest_many(ids)
        return {k: v.build_number for k, v in found.items()}, ids

    found, ids = mongo(scenario)
    assert found == {ids[0]: 5, ids[1]: 5}


@pytest.mark.network
def test_a_mod_with_an_exception_already_on_a_stable_does_not_hear_of_betas(mongo: MongoRunner) -> None:
    # Code review (2026-10-12): the resolver keeps it on stables (one fits), so a newer beta would be
    # announced every day and never built.
    async def scenario() -> UpdateCheck:
        api = FakeModrinth({"h-I": [version_doc("i-b9", "I", "2.0-beta.9", type="beta")]})
        bundle_id = await bundle_with([entry("I", "i-r1", "1.0")], channels=["release"], exceptions={"I": "beta"})
        return await make(api).compute(bundle_id)

    assert mongo(scenario).updates == []


@pytest.mark.network
def test_a_bridged_mod_is_checked_for_updates_through_its_own_way(mongo: MongoRunner) -> None:
    """Batch C (d-7985ee-7e602f): a safe update keeps the way the mod is installed by; one through
    Kilt asks Modrinth for its Forge versions, not the pack's Fabric ones."""
    async def scenario() -> FakeModrinth:
        api = FakeModrinth({})
        bridged = entry("K", "k1", "1").model_copy(update={"via": "kilt"})
        bundle_id = await bundle_with([entry("A", "a1", "1"), bridged], version="1.21.1", secondary=["kilt"])
        await make(api).compute(bundle_id)
        return api

    [call] = mongo(scenario).calls
    assert {item["hash"]: item["loaders"] for item in call} == {"h-A": ["fabric"], "h-K": ["forge"]}


@pytest.mark.network
def test_a_mod_whose_bridge_the_pack_turned_off_is_not_checked(mongo: MongoRunner) -> None:
    """Review of batch C (minor 3): with its bridge off the mod is a problem of the pack; the daily
    check announces nothing for it, neither through the bridge nor natively (a change of way)."""
    async def scenario() -> FakeModrinth:
        api = FakeModrinth({})
        bridged = entry("K", "k1", "1").model_copy(update={"via": "kilt"})
        bundle_id = await bundle_with([entry("A", "a1", "1"), bridged], version="1.21.1")
        await make(api).compute(bundle_id)
        return api

    [call] = mongo(scenario).calls
    assert [item["hash"] for item in call] == ["h-A"]


@pytest.mark.network
def test_the_daily_message_names_a_known_pair_and_still_updates(mongo: MongoRunner) -> None:
    """O8 tanda 3 (K-Q3): the notice says the update makes a pair the base knows; it still announces it (D8)."""
    from src.model.modpack.known_issue import IssueSide, KnownIssue
    from tests._actors import EDITOR

    async def scenario() -> tuple[list[str], list[str]]:
        notifier = Recorder()
        bundle_id = await bundle_with(three_mods())
        when = datetime(2026, 10, 27, tzinfo=timezone.utc)
        await KnownIssue.insert(KnownIssue(a=IssueSide(project_id="A", title="A"), b=IssueSide(project_id="B", title="B"),
                                           status="confirmed", summary="negro", author=EDITOR.ref(), at=when,
                                           updated_at=when, key="k"))
        service = make(FakeModrinth(newer()), notifier=notifier)
        await run_check(service, bundle_id)
        check = await service.latest(bundle_id)
        return notifier.sent, [u.project_id for u in check.updates] if check else []

    sent, updated = mongo(scenario)
    assert updated[0] == "A" and len(sent) == 1 and "⚠ conocida: A ✕ B (negro)" in sent[0]


def test_the_daily_message_cuts_warnings_before_any_update() -> None:
    """Review B6: Discord takes 2000 characters; the base's warnings are cut first, every update stays whole,
    and the notice says how many warnings were left for the panel."""
    import asyncio
    from src.library.knowledge import KnownWarning

    service = make(FakeModrinth({}))
    updates = [AvailableUpdate(project_id=p, title=f"Mod {p}", from_version="1.0", to_version="2.0") for p in "ABCDEFGH"]
    long = KnownWarning(issue_id="i", status="confirmed", summary="x" * 200, project_ids=["A"], text="y" * 200, broken=True)

    async def known(*_: Any) -> dict[str, list[KnownWarning]]:
        return {u.project_id: [long, long] for u in updates}

    class Bundles:
        async def bundle_get(self, bundle_id: str) -> Any:
            return type("Bundle", (), {"name": "Survival"})()

    service._known = known  # type: ignore[method-assign, assignment]
    service.modpackDB = cast(Any, Bundles())
    check = UpdateCheck.model_construct(bundle_id=PydanticObjectId(), build_number=3, checked_at=datetime.now(timezone.utc), updates=updates)
    text = asyncio.run(service._message("b", check))
    assert len(text) <= 2000 and text.count("⚠ conocida") >= 1
    assert all(f"Mod {p} 1.0→2.0" in text for p in "ABCDEFGH") and text.endswith("en el panel")


@pytest.mark.network
def test_a_modpack_with_only_test_builds_is_told_to_approve_one(mongo: MongoRunner) -> None:
    """W9, also for /v1 and the scheduler: a pack whose only builds are tests is not «sin build»."""
    async def scenario() -> Any:
        bundle_id = await bundle_with(three_mods(), recommended=None)
        await ModpackBundle.get_pymongo_collection().update_one({"_id": PydanticObjectId(bundle_id)}, {"$set": {"latest_build": None}})
        await ModpackBuild.find_one(ModpackBuild.bundle_id == PydanticObjectId(bundle_id)).update({"$set": {"test": True}})
        with pytest.raises(HTTP_409_CONFLICT) as error:
            await make(FakeModrinth({})).enqueue(bundle_id, EDITOR)
        return error.value.detail

    assert mongo(scenario) == "Este modpack solo tiene builds sin aprobar (1): aprueba uno para poder buscar actualizaciones."

