"""Check the recommended build of a modpack for newer versions (N5).

Modrinth's `POST /version_files/update_individual` answers, for each file hash and its own loaders,
game version and channels, the newest version by date (M1; not in the OpenAPI, see
docs/references.md). Nothing older than the build's version is announced (d-7985ee-6dc34c). It
ignores the modpack's pins, so a pinned mod comes back marked `pinned` and is neither counted nor
notified. A check is stored; a notification goes out
only when the (non-pinned) updates differ from the last ones announced for that modpack.
"""
import hashlib
import asyncio
import logging
import re
from datetime import datetime, time, timezone, tzinfo
from typing import Any, Optional
from zoneinfo import ZoneInfo
from beanie import PydanticObjectId
from src.database.jobs import JobDatabase
from src.database.modpack import ModpackDatabase
from src.database.modrinth import ModrinthDatabase
from src.database.update_check import UpdateCheckDatabase
from src.database.knowledge import KnowledgeDatabase
from src.library.knowledge import KnownWarning
from src.services.knowledge import warnings_for
from src.exceptions import HTTP_404_NOT_FOUND, HTTP_409_CONFLICT
from src.library.api.client.modrinth import ModrinthAPI
from src.library.bridges import bridges_for, guest_of
from src.library.resolution import CHANNEL_RANK, EXCEPTION_CHANNELS, Target
from src.library import utils
from src.library.utils import getenv, getenv_opt, utcnow
from src.model.audit import AuditTarget
from src.model.jobs import Job
from src.model.modpack import AvailableUpdate, UpdateCheck
from src.model.modpack.update_check import UpdateKind
from src.model.users import Actor
from src.library.auth.scopes import Area, key_area
from src.services.audit import AuditSink
from src.services.jobs import Handler, JobContext, JobFailed, NotificationSink

DISCORD_LIMIT = 2000
# How the notice marks an update whose channel matters (M2; owner, 2026-10-12).
KIND_NOTE = {"beta": " (beta)", "alpha": " (alpha)", "leaves_beta": " (estable: deja la beta)"}
NO_BUILD = "This modpack has no build yet: create one to search for updates."
ONLY_TESTS = "This modpack only has unapproved builds ({numbers}): approve one to search for updates."
CHECK_RUNNING = "There is already a check running for this modpack"
DEFAULT_TZ = "America/Santiago"
CHECK_AT = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")
logger = logging.getLogger("modpack.update_check")

def parse_check_at(value: str) -> time:
    """`HH:MM`, 24 hours, two digits each; anything else is a ValueError that names the variable."""
    found = CHECK_AT.fullmatch(value.strip())
    if found is None:
        raise ValueError(f"UPDATE_CHECK_AT must be HH:MM, 00:00 to 23:59 (got {value!r})")
    return time(int(found.group(1)), int(found.group(2)))

def schedule_from_env() -> Optional[tuple[time, ZoneInfo]]:
    """The daily schedule from UPDATE_CHECK_AT and UPDATE_CHECK_TZ, None if UPDATE_CHECK_AT is not
    set. A bad time or an unknown zone raises: the app must not start with a schedule that never runs.
    So does a value load_env ignored because YAML did not read it as text (N-R5): an unquoted 10:30
    would otherwise leave the variable unset and the schedule off, without a word."""
    _refuse_unquoted("UPDATE_CHECK_AT")
    raw = getenv_opt("UPDATE_CHECK_AT")
    if raw is None or not raw.strip():
        return None
    at = parse_check_at(raw)
    _refuse_unquoted("UPDATE_CHECK_TZ")
    name = getenv("UPDATE_CHECK_TZ", DEFAULT_TZ).strip()
    try:
        return at, ZoneInfo(name)
    except (KeyError, ValueError, OSError) as error:  # ZoneInfoNotFoundError is a KeyError
        raise ValueError(f"UPDATE_CHECK_TZ is not a known time zone (got {name!r})") from error

UNQUOTED = {
    "UPDATE_CHECK_AT": 'UPDATE_CHECK_AT debe ir entre comillas en .env.yaml (p. ej. "04:30"): YAML lee 10:30 como un número',
    "UPDATE_CHECK_TZ": 'UPDATE_CHECK_TZ debe ir entre comillas en .env.yaml (p. ej. "America/Santiago"): YAML no lo leyó como texto',
}

def _refuse_unquoted(name: str) -> None:
    if name in utils.SKIPPED_NON_STRING:
        raise ValueError(UNQUOTED[name])

def due_today(now_utc: datetime, at: time, tz: tzinfo, last_checked_at: Optional[datetime]) -> bool:
    """True if the local time has passed `at` and the last check was on an earlier local date.
    Dates are local to `tz`, never UTC: around Chile's clock changes the two differ in the evening,
    and a check at 23:30 must not count as the next day's. A naive datetime is read as UTC."""
    local_now = _as_utc(now_utc).astimezone(tz)
    if local_now.time() < at:
        return False
    if last_checked_at is None:
        return True
    return _as_utc(last_checked_at).astimezone(tz).date() < local_now.date()

def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value

def digest_of(updates: list[AvailableUpdate]) -> str:
    """What was announced: the non-pinned updates, as 'project:from>to', sorted, hashed."""
    lines = sorted(f"{u.project_id}:{u.from_version}>{u.to_version}" for u in updates if not u.pinned)
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()

class UpdateCheckService():
    def __init__(self,
            modpackDB: ModpackDatabase,
            modrinthAPI: ModrinthAPI,
            modrinthDB: ModrinthDatabase,
            updateCheckDB: UpdateCheckDatabase,
            jobDB: JobDatabase,
            audit: AuditSink,
            notifier: Optional[NotificationSink] = None,
            knowledgeDB: Optional[KnowledgeDatabase] = None,
            ) -> None:
        self.modpackDB = modpackDB
        # The knowledge base, for what the notice warns of (O8 tanda 3, K-Q3).
        self.knowledgeDB = knowledgeDB or KnowledgeDatabase()
        self.api = modrinthAPI
        self.modrinthDB = modrinthDB
        self.checkDB = updateCheckDB
        self.jobDB = jobDB
        self.audit = audit
        self.notifier = notifier

    async def compute(self, bundle_id: str) -> UpdateCheck:
        """Ask Modrinth about the files of the recommended build (else the latest). Not stored.
        Raises if Modrinth fails; 409 if the modpack has no build.

        One `update_individual` request for every file, each with its loaders and its channels: the
        pack's, widened to its exception's for a mod that has one (M1). Only if some mod has an
        exception, a second request for those with the pack's channels alone: what it finds is the
        stable that ends the exception. Nothing published before the build's version is announced:
        a mod never goes back (d-7985ee-6dc34c). What arrives is kept in the catalog, changelog
        included (M6)."""
        bundle = await self.modpackDB.bundle_get(bundle_id)
        number = bundle.recommended_build or bundle.latest_build
        if number is None:
            raise HTTP_409_CONFLICT(f"Bundle '{bundle_id}' has no build")
        build = await self.modpackDB.build_get(bundle_id, number)
        target = Target(game_version=bundle.version, loader=bundle.loader.value)
        # A mod through a bridge the pack turned off is a problem of the pack, not an update: nothing
        # is announced for it, neither bridged nor native (a change of way; review of batch C).
        active = {b.key for b in bridges_for(bundle.loader.value, bundle.version) if b.key in bundle.secondary_loaders}
        entries = [e for e in build.lock.entries if e.file is not None and (e.via is None or e.via in active)]
        exceptions = bundle.channel_exceptions

        def query(entry: Any, channels: list[str]) -> dict[str, Any]:
            # A safe update keeps the mod's way (batch C): through its bridge, the guest's versions.
            guest = guest_of(entry.via, bundle.loader.value) if entry.via else None
            loaders = [guest] if guest else sorted(target.loaders(entry.project_type))
            return {"hash": entry.file.sha512, "loaders": loaders,
                    "game_versions": [bundle.version], "version_types": channels}

        def widened(project_id: str) -> list[str]:
            limit = CHANNEL_RANK.get(exceptions.get(project_id, ""), -1)
            return bundle.channels + [c for c in EXCEPTION_CHANNELS
                                      if CHANNEL_RANK[c] <= limit and c not in bundle.channels]

        found = await self.api.files_update_individual([query(e, widened(e.project_id)) for e in entries]) \
            if entries else {}
        excepted = [e for e in entries if e.project_id in exceptions]
        stable = await self.api.files_update_individual([query(e, list(bundle.channels)) for e in excepted]) \
            if excepted else {}
        arrived = [v for v in [*found.values(), *stable.values()]]
        if arrived:
            await self.modrinthDB.version_upsert_many(
                v.model_copy(update={"changelog": v.changelog or ""}) for v in arrived)
        locked = await self._locked_versions([e.version_id for e in entries])

        updates: list[AvailableUpdate] = []
        for entry in entries:
            current = locked.get(entry.version_id)
            if current is None:
                logger.warning("update check: %s is not in Modrinth; its updates cannot be dated", entry.version_id)
                continue

            def newer(version: Any) -> bool:
                return (version is not None and version.project_id == entry.project_id
                        and version.version_id != entry.version_id
                        and _as_utc(version.date_published) > _as_utc(current.date_published))

            assert entry.file is not None  # `entries` keeps only the ones with a file
            hash = entry.file.sha512
            kind: UpdateKind = ""
            latest = None
            on_beta = current.version_type not in bundle.channels
            if entry.project_id in exceptions and not on_beta:
                # Already on a stable: the resolver keeps it on stables (the floor fits the pack's
                # channels), so only a newer stable is an update; a beta would never be built.
                if newer(stable.get(hash)):
                    latest = stable[hash]
            elif newer(stable.get(hash)) and on_beta:
                kind, latest = "leaves_beta", stable[hash]
            elif newer(found.get(hash)):
                latest = found[hash]
                # A newer version in the channel of the mod's exception: "beta" or "alpha" (T9: an enum).
                kind = "beta" if latest.version_type == "beta" and "beta" not in bundle.channels else (
                    "alpha" if latest.version_type == "alpha" and "alpha" not in bundle.channels else "")
            if latest is not None:
                updates.append(AvailableUpdate(
                    project_id=entry.project_id, from_version=entry.version_number,
                    to_version=latest.version_number, pinned=entry.project_id in bundle.pins,
                    from_version_id=entry.version_id, to_version_id=latest.version_id, kind=kind))
        updates.sort(key=lambda u: u.project_id)
        titles = {p.project_id: p.title for p in await self.modrinthDB.project_find_by_modrinth_id([u.project_id for u in updates])}
        for update in updates:
            update.title = titles.get(update.project_id) or update.project_id
        return UpdateCheck(bundle_id=PydanticObjectId(bundle_id), build_number=number, checked_at=utcnow(), updates=updates)

    async def _locked_versions(self, version_ids: list[str]) -> dict[str, Any]:
        """The build's versions, by id, from the catalog; the ones it lacks in one batch from Modrinth."""
        known = {v.version_id: v for v in await self.modrinthDB.version_find_by_version_ids(version_ids)}
        missing = [i for i in version_ids if i not in known]
        if missing:
            fetched = await self.api.version_get_many(missing)
            if fetched:
                await self.modrinthDB.version_upsert_many(fetched)
            known.update({v.version_id: v for v in fetched})
        return known

    async def enqueue(self, bundle_id: str, actor: Optional[Actor]) -> Job:
        """Queue a check of a modpack; 409 if it already has an active job (the key is shared with
        every job of the bundle), or if it has no build yet: there is nothing to compare with. `actor`
        is None for the scheduler, which is not recorded."""
        bundle = await self.modpackDB.bundle_get(bundle_id)
        if (bundle.recommended_build or bundle.latest_build) is None:
            # Only test builds is not «no build» (W9): say which, as the updates page does.
            tests = sorted(b.number for b in await self.modpackDB.build_find(bundle_id) if b.test)
            if tests:
                raise HTTP_409_CONFLICT(ONLY_TESTS.format(numbers=", ".join(map(str, tests))))
            raise HTTP_409_CONFLICT(NO_BUILD)
        try:
            job = await self.jobDB.enqueue("update_check", key=f"bundle:{bundle_id}",
                                           payload={"bundle_id": bundle_id},
                                           requested_by=actor.ref() if actor is not None else None)
        except HTTP_409_CONFLICT as error:
            raise HTTP_409_CONFLICT(CHECK_RUNNING) from error
        if actor is not None:
            await self.audit.record(actor, "bundle.update_check", AuditTarget(kind="bundle", id=bundle_id), {})
        return job

    async def schedule(self, now: datetime, at: time, tz: tzinfo) -> list[Job]:
        """Queue a check of every modpack with a build that has not been checked today (local
        date). One without any build is skipped: it would fail every day. A modpack with an active
        job is skipped too (409), and so is one another process queued first."""
        bundles = [b for b in await self.modpackDB.bundle_find().to_list()
                   if b.id is not None and (b.recommended_build or b.latest_build) is not None]
        last = await self.checkDB.latest_many([b.id for b in bundles if b.id is not None])
        queued = []
        for bundle in bundles:
            if bundle.id is None:
                continue
            checked = last.get(bundle.id)
            if not due_today(now, at, tz, checked.checked_at if checked else None):
                continue
            try:
                queued.append(await self.enqueue(str(bundle.id), actor=None))
            except HTTP_409_CONFLICT:
                continue
        return queued

    async def run_scheduler(self, stop: asyncio.Event, at: time, tz: tzinfo, check: float = 300.0) -> None:
        """Call `schedule` every `check` seconds until `stop` is set."""
        while not stop.is_set():
            try:
                await self.schedule(utcnow(), at, tz)
            except Exception:
                logger.exception("update check scheduler error")
            try:
                await asyncio.wait_for(stop.wait(), check)
            except asyncio.TimeoutError:
                pass

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def latest(self, bundle_id: str, *, actor: Optional[Actor] = None) -> Optional[UpdateCheck]:
        """The pack's latest check, or None if it was never checked. `actor`: the panel's session or `/v1`'s caller
        (N4 of the API keys inventory); None for an internal call."""
        if not PydanticObjectId.is_valid(bundle_id):
            raise HTTP_404_NOT_FOUND(f"Bundle '{bundle_id}' not found")
        return await self.checkDB.latest(PydanticObjectId(bundle_id))

    async def latest_many(self, bundle_ids: list[str]) -> dict[PydanticObjectId, UpdateCheck]:
        return await self.checkDB.latest_many([PydanticObjectId(b) for b in bundle_ids])

    def handlers(self) -> dict[str, Handler]:
        return {"update_check": self._run}

    async def _run(self, job: Job, context: JobContext) -> None:
        bundle_id = job.payload["bundle_id"]

        async def check() -> dict[str, Any]:
            result: Optional[UpdateCheck] = None
            try:
                result = await self.compute(bundle_id)
                # Notify, then insert: deliberate. A crash in between repeats one notice; the other
                # order would lose it for good.
                if await self._should_notify(result):
                    result.notified_digest = digest_of(result.updates)
                    if self.notifier is not None:
                        await self.notifier.notify(await self._message(bundle_id, result))
                await self.checkDB.insert(result)
                return {"updates": len(result.updates), "notified": result.notified_digest is not None}
            except Exception as error:
                # Everything (Modrinth down, no build, MongoDB failing a read or the insert, a bug)
                # ends as a stored check with its error and no notice: the scheduler counts it as
                # the day's, instead of queueing the modpack again every 5 minutes.
                message = f"{type(error).__name__}: {error}"[:500]
                await self._store_error(bundle_id, result.build_number if result is not None else None, message)
                return {"error": message}

        outcome = await context.step("check", check)
        if "error" in outcome:
            raise JobFailed(outcome["error"])

    async def _store_error(self, bundle_id: str, build_number: Optional[int], message: str) -> None:
        """Best effort: the build is the one computed, else the bundle's, else 0; if MongoDB cannot
        store it either, the job still fails and the line is logged."""
        try:
            if build_number is None:
                try:
                    bundle = await self.modpackDB.bundle_get(bundle_id)
                    build_number = bundle.recommended_build or bundle.latest_build
                except Exception:
                    logger.warning("update check: bundle unreadable for the error check", exc_info=True)
            await self.checkDB.insert(UpdateCheck(
                bundle_id=PydanticObjectId(bundle_id), build_number=build_number or 0,
                checked_at=utcnow(), error=message))
        except Exception:
            logger.exception("update check: the failed check could not be stored")

    async def _should_notify(self, check: UpdateCheck) -> bool:
        if not any(not u.pinned for u in check.updates):
            return False
        last = await self.checkDB.last_notified(check.bundle_id)
        return last is None or last.notified_digest != digest_of(check.updates)

    async def _known(self, bundle_id: str, check: UpdateCheck, shown: list[AvailableUpdate]) -> dict[str, list[KnownWarning]]:
        """What the knowledge base confirmed in the checked build with these updates in (O8 tanda 3, K-Q3). It only
        warns: the notice still goes, and nothing is held back (D8). A failing read warns of nothing."""
        try:
            build = await self.modpackDB.build_get(bundle_id, check.build_number)
            after = {e.project_id: e.version_id for e in build.lock.entries} | \
                {u.project_id: u.to_version_id for u in shown if u.to_version_id}
            return await warnings_for(self.knowledgeDB, self.modrinthDB, after, build.request.target.game_version,
                                      build.request.target.loader)
        except Exception:
            logger.warning("update check: the knowledge base could not be read for the notice", exc_info=True)
            return {}

    async def _message(self, bundle_id: str, check: UpdateCheck) -> str:
        bundle = await self.modpackDB.bundle_get(bundle_id)
        shown = [u for u in check.updates if not u.pinned]
        known = await self._known(bundle_id, check, shown)
        head = f"🔎 {bundle.name} (build {check.build_number}): {len(shown)} mods con actualización — "
        plain = [f"{u.title} {u.from_version}→{u.to_version}{KIND_NOTE.get(u.kind, '')}" for u in shown]
        notes = [[f" ⚠ conocida: {w.text} ({w.summary})" for w in known.get(u.project_id, [])] for u in shown]

        def text_of(kept: list[list[str]], left: int) -> str:
            listing = ", ".join(update + "".join(warned) for update, warned in zip(plain, kept))
            return head + listing + (f" · ⚠ {left} avisos más de la base de conocimiento en el panel" if left else "")

        whole = text_of(notes, 0)
        if len(whole) <= DISCORD_LIMIT:
            return whole
        # Over Discord's limit: the warnings go first, so every update stays whole (review B6); the ones that fit
        # stay, in order, with room kept for saying how many were left out.
        total = sum(len(n) for n in notes)
        room = DISCORD_LIMIT - len(text_of([[] for _ in notes], total))
        kept: list[list[str]] = [[] for _ in notes]
        for i, warned in enumerate(notes):
            for note in warned:
                if len(note) <= room:
                    kept[i].append(note)
                    room -= len(note)
        return text_of(kept, total - sum(len(k) for k in kept))[:DISCORD_LIMIT]
