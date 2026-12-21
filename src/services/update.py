"""Update a server to a build (i-7985ee-495708), and roll it back on request.

The procedure of research/2026-10-operacion-pterodactyl.md, with the owner's decisions:
- on request only, without warning players: save-all and stop (d-7985ee-c2adc8);
- the API downloads each new jar, checks its sha512 against the build and uploads it to a staging
  folder while the server still runs (d-7985ee-a13b33);
- five minutes stable count as success; without a backup slot nothing starts (d-7985ee-5cc6ee);
- on failure the server is stopped and a person chooses rollback A or B; after a done A only B
  is left, after a done B nothing (d-7985ee-5445a0);
- a jar the build does not explain stops the update: import first, or make a new build if the
  bundle already has it (d-7985ee-c8a15d, F26).

Every step is a job step with a checkpoint, so a retry continues where it stopped; a step that
creates something looks for it first (the backup, by name). A dry run reads everything, verifies
the downloads and writes nothing: it records what it would do. Writes still go through the
Pterodactyl client's gate (PTERODACTYL_WRITES).
"""
import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Optional
from urllib.parse import urlparse
from src.database.jobs import JobDatabase
from src.database.modpack import ModpackDatabase
from src.database.pterodactyl import PterodactylDatabase
from src.exceptions import *
from src.services.api_keys import OPERATOR_KEY_SPENT, ApiKeyService, operator_job_actor
from src.library.api.client.download import Downloader
from src.library.api.client.pterodactyl import PterodactylAPI
from src.library.mrpack import ALLOWED_DOMAINS, folder
from src.library.resolution import LockEntry
from src.library.scan import Unexplained, compare, unexplained_for
from src.model.jobs import Job, is_real_update
from src.model.pterodactyl import PterodactylFile, PterodactylServer
from src.library.auth.roles import operator_only
from src.model.audit import AuditTarget
from src.model.users import Actor
from src.services.audit import AuditSink
from src.services.jobs import Handler, JobContext, JobFailed, NotificationSink, done_rollback
from src.services.pterodactyl import PterodactylService

import functools
import hashlib

logger = logging.getLogger("modpack.update")

@dataclass
class UpdateTiming:
    """Waits of the procedure, in seconds. The panel caches a server's state for up to 20 s, so
    a state is confirmed by polling, never by the answer to a power signal."""
    save_wait: float = 10
    poll: float = 10
    stop_timeout: float = 600
    kill_timeout: float = 120
    start_timeout: float = 600
    verify_seconds: float = 300
    backup_timeout: float = 1800
    restore_timeout: float = 1800
    sleep: Callable[[float], Awaitable[None]] = field(default=asyncio.sleep)
    clock: Callable[[], float] = field(default=time.monotonic)

class CheckFailed(Exception):
    """The server did not start, or did not stay up, with the new jars."""

class Ops:
    """The writes of one run: sent, or, in a dry run, only recorded."""
    def __init__(self, dry_run: bool) -> None:
        self.dry_run = dry_run
        self.log: list[str] = []

    async def write(self, description: str, action: Callable[[], Awaitable[Any]]) -> Any:
        self.log.append(description)
        if self.dry_run:
            return None
        return await action()

class UpdateService():
    def __init__(self,
            pterodactylAPI: PterodactylAPI,
            pterodactylService: PterodactylService,
            pterodactylDB: PterodactylDatabase,
            modpackDB: ModpackDatabase,
            downloader: Downloader,
            jobDB: JobDatabase,
            audit: AuditSink,
            notifier: Optional[NotificationSink] = None,
            timing: Optional[UpdateTiming] = None,
            keys: Optional[ApiKeyService] = None,
            ) -> None:
        self.api = pterodactylAPI
        # To check, when an update or a rollback an API key queued runs, that the key is still an operator's.
        self.keys = keys
        self.servers = pterodactylService
        self.serverDB = pterodactylDB
        self.modpackDB = modpackDB
        self.downloader = downloader
        self.jobDB = jobDB
        self.audit = audit
        self.notifier = notifier
        self.timing = timing or UpdateTiming()

    # Queuing. Operators only, a dry run too (it reads the panel on behalf of a write); the
    # request is recorded after it is validated and before the job exists: no job without its
    # event, and a failed record queues nothing.

    @operator_only
    async def enqueue_update(self, server_id: str, actor: Actor, build: Optional[int] = None, dry_run: bool = True) -> Job:
        """Queue an update of a server to a build of its bundle (by default the recommended one, else
        the latest). A dry run unless dry_run is False. 409 if the server has no bundle or build,
        or already has an active job."""
        server = await self.serverDB.server_get(server_id)
        if server.bundle_id is None:
            raise HTTP_409_CONFLICT(f"Server '{server_id}' is not linked to a bundle")
        bundle = await self.modpackDB.bundle_get(server.bundle_id)
        number = build or bundle.recommended_build or bundle.latest_build
        if number is None:
            raise HTTP_409_CONFLICT(f"Bundle '{bundle.id}' has no build")
        await self.modpackDB.build_get(str(bundle.id), number)
        await self._refuse_if_busy(server_id)
        await self.audit.record(actor, "server.update", AuditTarget(kind="server", id=server_id),
                                {"build": number, "dry_run": dry_run})
        return await self.jobDB.enqueue("server_update", key=f"server:{server_id}",
                                        payload={"server_id": server_id, "bundle_id": str(bundle.id), "build": number,
                                                 "dry_run": dry_run},
                                        requested_by=actor.ref())

    @operator_only
    async def enqueue_rollback(self, server_id: str, update_id: str, mode: str, actor: Actor) -> Job:
        """Queue rollback A (bring the old jars back) or B (restore the pre-update backup) of a
        failed update of this server (d-7985ee-5445a0). Refused, in this order:
        1. it is not a failed update of this server;
        2. it was a dry run: it changed nothing;
        3. a later real update superseded it, even one refused in preflight that wrote nothing
           (R17): from then on the server is restored by hand in Pterodactyl;
        4. a rollback B of it ended done: nothing is left to undo;
        5. a rollback A of it ended done and A is asked again: only B is left (the panel asks for
           the server's name for it, since it loses what was played since the backup);
        6. it never reached the step the mode needs (`swap` for A, `backup` for B);
        7. the server is busy.
        A failed rollback closes nothing: after it, A and B are both still there. Every refusal
        comes before the event: it leaves no event and no job."""
        if mode not in ("A", "B"):
            raise HTTPException(status_code=422, detail="mode must be A or B")
        update = await self.jobDB.get(update_id)
        if update.kind != "server_update" or update.payload.get("server_id") != server_id or update.status != "failed":
            raise HTTP_409_CONFLICT(f"Job '{update_id}' is not a failed update of server '{server_id}'")
        if not is_real_update(update):
            raise HTTP_409_CONFLICT(f"Job '{update_id}' was a dry run: it changed nothing to roll back")
        latest = await self.jobDB.last_real_update(f"server:{server_id}")
        latest_update = latest.payload.get("update_id") if latest and latest.kind == "server_rollback" else \
            (str(latest.id) if latest else None)
        if latest_update != str(update.id):
            raise HTTP_409_CONFLICT(f"Job '{update_id}' is not the latest update of server '{server_id}': "
                                    "a later real update superseded it")
        rollbacks = await self.jobDB.rollbacks_of(str(update.id))
        if done_rollback(rollbacks, "B") is not None:
            raise HTTP_409_CONFLICT("The update was already undone by restoring the backup.")
        if mode == "A" and done_rollback(rollbacks, "A") is not None:
            raise HTTP_409_CONFLICT("It was already undone by going back to the previous build: only restoring the backup is left.")
        needed = "swap" if mode == "A" else "backup"
        if needed not in update.checkpoint:
            raise HTTP_409_CONFLICT(f"The update never reached its {needed} step: nothing to roll back with {mode}")
        await self._refuse_if_busy(server_id)
        # The id as stored, not as typed: rollbacks_of and last_real_update match it exactly.
        update_id = str(update.id)
        await self.audit.record(actor, "server.rollback", AuditTarget(kind="server", id=server_id),
                                {"update_id": update_id, "mode": mode})
        return await self.jobDB.enqueue("server_rollback", key=f"server:{server_id}",
                                        payload={"server_id": server_id, "update_id": update_id, "mode": mode},
                                        requested_by=actor.ref())

    async def _refuse_if_busy(self, server_id: str) -> None:
        """Same 409 as JobDatabase.enqueue, raised before the event is recorded: a refused request
        leaves no event. Only a race between two requests can still reach the unique index."""
        key = f"server:{server_id}"
        if await self.jobDB.active_for(key) is not None:
            raise HTTP_409_CONFLICT(f"There is already an active job for {key}")

    def handlers(self) -> dict[str, Handler]:
        return {"server_update": self._update, "server_rollback": self._rollback}

    # The update.

    async def _asked_by_an_operator(self, job: Job) -> None:
        """Fail the job, before it reads or writes anything, when the API key that queued it no longer holds the
        operator role (d-7985ee-8333a3, M1's review): revoked, expired, deleted, or its owner left the role. A
        session's job, or one stored without who asked, runs as before."""
        if job.requested_by is None or job.requested_by.key_id is None:
            return
        try:
            await operator_job_actor(job.requested_by, self.keys)
        except InvalidToken:
            raise JobFailed(OPERATOR_KEY_SPENT) from None

    async def _update(self, job: Job, context: JobContext) -> None:
        await self._asked_by_an_operator(job)
        payload = job.payload
        dry_run = not is_real_update(job)
        ops = Ops(dry_run)
        server = await self.serverDB.server_get(payload["server_id"])
        plan = await context.step("preflight", lambda: self._preflight(job, server, dry_run))
        if not plan["install"] and not plan["remove"]:
            if not dry_run:
                # Its preflight scan recorded no drift (a real run's never does): record the state it confirmed.
                await self._rescan(server)
            return
        ident = server.identifier
        try:
            await context.step("staging", lambda: self._staging(job, ident, plan, ops))
        except JobFailed as failed:
            await self._notify(f"⛔ {server.name} no se actualizó: {failed}", dry_run)
            if not dry_run:
                # Nothing was written: the preflight scan's comparison is true, record it (it recorded
                # none) so the dashboard does not read "Sin comparar" (round 1 review).
                try:
                    await self.servers.record_drift(str(server.id))
                except Exception:
                    logger.warning("recording the comparison after a failed update failed", exc_info=True)
            raise
        await context.step("save", lambda: self._save(ident, ops))
        await context.step("stop", lambda: self._stop(ident, ops))
        backup = await context.step("backup", lambda: self._backup(job, server, ops))
        await context.step("swap", lambda: self._swap(job, ident, plan, ops))
        try:
            await context.step("start", lambda: self._start(ident, ops))
            await context.step("verify", lambda: self._verify(ident, ops))
        except CheckFailed as failed:
            await self._stop(ident, ops)
            message = (f"⚠️ {server.name}: el build {plan['build']} no quedó estable ({failed}). El servidor quedó "
                       f"parado; para deshacer la instalación, elige volver al build anterior o restaurar el respaldo.")
            await self._notify(message, dry_run)
            raise JobFailed(f"{failed}: server stopped, waiting for rollback A or B") from failed
        await context.step("finish", lambda: self._finish(ident, backup, server, plan, ops))
        if dry_run:
            await context.step("log", lambda: _value({"lines": ops.log}))

    async def _preflight(self, job: Job, server: PterodactylServer, dry_run: bool) -> dict[str, Any]:
        """Only reads: a fresh scan, the build, the server's state and backup slots. Any reason
        not to update fails the job here, before anything is written."""
        def refuse(reason: str) -> JobFailed:
            return JobFailed(reason)
        try:
            if server.bundle_id is None:
                raise refuse("the server is not linked to a bundle")
            bundle = await self.modpackDB.bundle_get(server.bundle_id)
            build = await self.modpackDB.build_get(str(bundle.id), job.payload["build"])
            # A real update changes the server right after: this scan's drift would be stale at once.
            scan = await self.servers.scan(str(server.id), actor=None, record_drift=dry_run)
            comparison = compare(scan.files, build.lock.entries, build.local_files, bundle.claimed_files,
                                 [p.project_id for p in bundle.projects])
            jars = unexplained_for(comparison, bundle)
            if jars.in_pack or jars.foreign:
                raise refuse(_unexplained_reason(jars))
            entries = {e.project_id: e for e in build.lock.entries}
            install = [entries[e.project_id] for _, e in comparison.different_version] + \
                      [entries[e.project_id] for e in comparison.missing]
            remove = [f.path for f, _ in comparison.different_version] + [f.path for f in comparison.extra]
            for entry in install:
                if entry.file is None or urlparse(entry.file.url).hostname not in ALLOWED_DOMAINS:
                    raise refuse(f"{entry.project_id} has no file from an allowed domain")
            items = [install_item(e) for e in install]
            staying = {f.path for f in scan.files if f.path not in remove}
            clashes = [i["filename"] for i in items if f"/{i['folder']}/{i['filename']}" in staying]
            if clashes:
                raise refuse(f"new jars would overwrite files that stay: {', '.join(clashes)}")
            # bundle_id: the panel's real run from this plan is refused if the server was relinked since.
            plan = {"build": build.number, "bundle": bundle.name, "bundle_id": str(bundle.id), "remove": remove,
                    "install": items}
            if not install and not remove:
                return plan
            state = await self.api.server_state(server.identifier)
            if state.status is not None or state.is_suspended or state.is_installing or state.is_transferring:
                raise refuse(f"the server is busy (status {state.status})")
            _, count = await self.api.backups(server.identifier)
            if count >= state.backup_limit:
                raise refuse(f"no backup slot left ({count} of {state.backup_limit})")
            return plan
        except JobFailed as failed:
            await self._notify(f"⛔ {server.name} no se actualizó: {failed}", dry_run)
            raise

    async def _staging(self, job: Job, ident: str, plan: dict[str, Any], ops: Ops) -> dict[str, Any]:
        """Download each new jar, check it against the build, and upload it to a staging folder,
        while the server still runs. A jar that does not match stops everything before the stop."""
        staging = f"/mods.staging/{job.id}"
        for item in plan["install"]:
            _verifiable(item)
        if ops.dry_run:
            # U1 (owner, 2026-10-09): the dry run downloads nothing. The build's own data is checked
            # above; the real run verifies each download against it before stopping the server. What
            # it would write is still listed (Ops only records it in a dry run).
            if plan["install"]:
                await ops.write("mkdir /mods.staging", _never)
                await ops.write(f"mkdir {staging}", _never)
            for batch in upload_batches([(i["filename"], i["size"]) for i in plan["install"]], UPLOAD_BATCH_BYTES, UPLOAD_PART_OVERHEAD):
                await ops.write(f"upload {staging}: {', '.join(name for name, _ in batch)}", _never)
            return {"staging": staging, "files": [i["filename"] for i in plan["install"]]}
        present = {f.name: f.size for f in await self._files_if_any(ident, staging)}
        folder_made = bool(present)
        by_name = {item["filename"]: item for item in plan["install"]}
        missing = [(item["filename"], item["size"]) for item in plan["install"]
                   if present.get(item["filename"]) != item["size"]]
        # U2 (owner, 2026-10-09): one signed URL and one POST per batch, never more than
        # UPLOAD_BATCH_BYTES in memory: each batch is downloaded, verified and uploaded in turn.
        for batch in upload_batches(missing, UPLOAD_BATCH_BYTES, UPLOAD_PART_OVERHEAD):
            files: list[tuple[str, bytes]] = []
            for filename, _ in batch:
                item = by_name[filename]
                data = await self.downloader.download_file(item["url"])
                if len(data) != item["size"] or hashlib.sha512(data).hexdigest() != item["sha512"]:
                    raise JobFailed(f"{filename} downloaded from Modrinth does not match the build: nothing was installed")
                files.append((filename, data))
            if not folder_made:
                # Only now, after the first batch checked out: a bad download writes nothing.
                await ops.write("mkdir /mods.staging", lambda: self.api.files_create_folder(ident, "/", "mods.staging"))
                await ops.write(f"mkdir {staging}", lambda: self.api.files_create_folder(ident, "/mods.staging", str(job.id)))
                folder_made = True
            upload = functools.partial(self.api.server_files_upload_many, ident, staging, files)
            await ops.write(f"upload {staging}: {', '.join(name for name, _ in files)}", upload)
        if plan["install"]:
            # Only when something went up: with nothing to install the folder is never made, and
            # listing it would be Wings' 404 (code review, 2026-10-09).
            uploaded = {f.name: f.size for f in await self.api.server_files(ident, staging)}
            wrong = [i["filename"] for i in plan["install"] if uploaded.get(i["filename"]) != i["size"]]
            if wrong:
                raise JobFailed(f"staging does not hold what was uploaded: {', '.join(wrong)}")
        return {"staging": staging, "files": [i["filename"] for i in plan["install"]]}

    async def _files_if_any(self, ident: str, directory: str) -> list[PterodactylFile]:
        """A directory's files, or none if it does not exist: Wings answers 404 for a missing
        directory and the panel passes it on (A1). A staging folder is only made once its first jar
        checks out, so the first listing of a fresh one always finds nothing."""
        try:
            return list(await self.api.server_files(ident, directory))
        except UpstreamError as error:
            if error.upstream_status != 404:
                raise
            return []

    async def _save(self, ident: str, ops: Ops) -> dict[str, Any]:
        await ops.write("command save-all", lambda: self.api.server_command(ident, "save-all"))
        if not ops.dry_run:
            await self.timing.sleep(self.timing.save_wait)
        return {}

    async def _wait(self, check: Callable[[], Awaitable[bool]], timeout: float) -> bool:
        start = self.timing.clock()
        while True:
            if await check():
                return True
            if self.timing.clock() - start >= timeout:
                return False
            await self.timing.sleep(self.timing.poll)

    async def _state_is(self, ident: str, state: str) -> bool:
        return (await self.api.resources(ident)).current_state == state

    async def _stop(self, ident: str, ops: Ops) -> dict[str, Any]:
        """Stop, confirmed by polling until offline; kill if it does not stop in time."""
        if await self._state_is(ident, "offline"):
            return {"killed": False}
        await ops.write("power stop", lambda: self.api.server_power(ident, "stop"))
        if ops.dry_run:
            return {"killed": False}
        if await self._wait(lambda: self._state_is(ident, "offline"), self.timing.stop_timeout):
            return {"killed": False}
        await ops.write("power kill", lambda: self.api.server_power(ident, "kill"))
        if await self._wait(lambda: self._state_is(ident, "offline"), self.timing.kill_timeout):
            return {"killed": True}
        raise JobFailed("the server did not stop, not even when killed: a person has to look at it")

    async def _backup(self, job: Job, server: PterodactylServer, ops: Ops) -> dict[str, Any]:
        """A locked backup, found by its name first so a retry never makes a second one."""
        name = f"pre-update {job.id}"
        ident = server.identifier
        backups, _ = await self.api.backups(ident)
        existing = next((b for b in backups if b.name == name), None)
        if ops.dry_run:
            ops.log.append(f"backup {name}")
            return {"uuid": None, "name": name}
        backup = existing or await ops.write(f"backup {name}", lambda: self.api.backup_create(ident, name, locked=True))

        async def completed() -> bool:
            return (await self.api.backup_get(ident, backup.uuid)).completed_at is not None
        if not await self._wait(completed, self.timing.backup_timeout):
            await self._restart_after_abort(server, ops, "the backup did not finish in time")
        if not (await self.api.backup_get(ident, backup.uuid)).is_successful:
            await self._restart_after_abort(server, ops, "the backup failed")
        return {"uuid": backup.uuid, "name": name}

    async def _restart_after_abort(self, server: PterodactylServer, ops: Ops, reason: str) -> None:
        """Before the swap nothing changed in mods/: start the server again and fail the job."""
        await ops.write("power start", lambda: self.api.server_power(server.identifier, "start"))
        await self._notify(f"⛔ {server.name} no se actualizó: {reason}; se volvió a arrancar sin cambios.", ops.dry_run)
        raise JobFailed(reason)

    async def _swap(self, job: Job, ident: str, plan: dict[str, Any], ops: Ops) -> dict[str, Any]:
        """Old files out to mods.old/<job>, then the new ones in from staging, each to its folder: mods/,
        or the world's datapacks folder for a datapack (d-7985ee-af0efd). Out first: a crash between
        the two leaves the folder without either, and a retry finishes it from staging. The checkpoint
        keeps each file's folder, for rollback A."""
        old = f"mods.old/{job.id}"
        await ops.write("mkdir /mods.old", lambda: self.api.files_create_folder(ident, "/", "mods.old"))
        await ops.write(f"mkdir /{old}", lambda: self.api.files_create_folder(ident, "/mods.old", str(job.id)))
        out = [(p.strip("/").rsplit("/", 1)[0], p.rsplit("/", 1)[-1]) for p in plan["remove"]]
        into = [(_folder(i), i["filename"]) for i in plan["install"]]
        # Every folder a new file goes to exists before anything moves: a fresh server may have no world/
        # nor world/datapacks, and a rename into a missing folder fails on a Wings older than the one that
        # makes it. Failing then would leave the old files out and no swap checkpoint for rollback A. Wings'
        # create-folder is a mkdir -p, so one that exists is no error (docs/references.md).
        for path in _folders_to_make({f for f, _ in into} - {"mods"}):
            parent, name = f"/{path}".rsplit("/", 1)
            make = functools.partial(self.api.files_create_folder, ident, parent or "/", name)
            await ops.write(f"mkdir /{path}", make)
        present = {} if ops.dry_run else await self._names_in(ident, {f for f, _ in out + into})
        staged = set() if ops.dry_run else {f.name for f in await self._files_if_any(ident, f"/mods.staging/{job.id}")}
        if not ops.dry_run:
            # Every new file is staged, or already in its folder (a retry after the move): otherwise the
            # old ones must not go out with nothing to put in (code review, 2026-10-09).
            lost = [n for f, n in into if n not in staged and n not in present[f]]
            if lost:
                raise JobFailed(f"the staging folder no longer holds {', '.join(lost)}: nothing was installed")
        moves_out = [(f"{f}/{n}", f"{old}/{n}") for f, n in out if ops.dry_run or n in present[f]]
        if moves_out:
            await ops.write(f"rename {len(moves_out)} old jars to /{old}", lambda: self.api.files_rename(ident, "/", moves_out))
        for target in dict.fromkeys(f for f, _ in into):
            moves_in = [(f"mods.staging/{job.id}/{n}", f"{f}/{n}") for f, n in into
                        if f == target and (ops.dry_run or n in staged)]
            if moves_in:
                # One rename per folder, so the log names where each went; the folder was made above.
                rename = functools.partial(self.api.files_rename, ident, "/", moves_in)
                await ops.write(f"rename {len(moves_in)} new jars into /{target}", rename)
        return {"old": old, "moved_out": [n for _, n in out], "moved_in": [n for _, n in into],
                "folders_out": {n: f for f, n in out}, "folders_in": {n: f for f, n in into}}

    async def _names_in(self, ident: str, folders: set[str]) -> dict[str, set[str]]:
        """The file names in each of `folders`, and only those; /mods is always there, any other may not
        exist yet (Wings' 404)."""
        return {f: {x.name for x in await (self.api.server_files(ident, "/mods") if f == "mods"
                                          else self._files_if_any(ident, f"/{f}"))}
                for f in sorted(folders)}

    async def _start(self, ident: str, ops: Ops) -> dict[str, Any]:
        await ops.write("power start", lambda: self.api.server_power(ident, "start"))
        if not ops.dry_run and not await self._wait(lambda: self._state_is(ident, "running"), self.timing.start_timeout):
            raise CheckFailed("it did not reach running")
        return {}

    async def _verify(self, ident: str, ops: Ops) -> dict[str, Any]:
        """Running for verify_seconds without going down, its uptime always growing (a restart
        resets it)."""
        if ops.dry_run:
            ops.log.append(f"verify {self.timing.verify_seconds:.0f} s running")
            return {}
        start, last = self.timing.clock(), -1
        while self.timing.clock() - start < self.timing.verify_seconds:
            await self.timing.sleep(self.timing.poll)
            resources = await self.api.resources(ident)
            if resources.current_state != "running":
                raise CheckFailed(f"it went {resources.current_state}")
            if resources.uptime_ms < last:
                raise CheckFailed("it restarted")
            last = resources.uptime_ms
        return {"uptime_ms": last}

    async def _finish(self, ident: str, backup: dict[str, Any], server: PterodactylServer,
                      plan: dict[str, Any], ops: Ops) -> dict[str, Any]:
        """Release the backup's lock, announce it, and record the state the update left (`_rescan`).
        mods.old stays until a person removes it."""
        if backup.get("uuid") and not ops.dry_run and (await self.api.backup_get(ident, backup["uuid"])).is_locked:
            await ops.write("unlock backup", lambda: self.api.backup_lock_toggle(ident, backup["uuid"]))
        await self._notify(f"✅ {server.name} actualizado a {plan['bundle']}, build {plan['build']}.", ops.dry_run)
        if not ops.dry_run:
            await self._rescan(server, plan)
        return {}

    async def _rescan(self, server: PterodactylServer, plan: Optional[dict[str, Any]] = None) -> None:
        """After a real update that ended well, scan the server again and record how it compares
        with its build (F37): the preflight's scan predates the new jars and records none. Only
        reads the panel (lists and downloads). Best effort, inside the finish step and never a step
        of its own: the update already succeeded, so a failure here is logged, never the job's."""
        # U3 (owner, 2026-10-09): what this update uploaded was verified against the build before the
        # stop, so its jars take the build's hashes when the listing shows them with that size.
        seeds = rescan_seeds(plan or {})
        try:
            await self.servers.scan(str(server.id), actor=None, record_drift=True, seeds=seeds)
        except Exception:
            logger.warning("the scan after the update failed: the server's state waits for the next scan",
                           exc_info=True, extra={"server_id": str(server.id)})

    # Rollbacks, only on request (d-7985ee-5445a0).

    async def _rollback(self, job: Job, context: JobContext) -> None:
        await self._asked_by_an_operator(job)
        payload = job.payload
        ops = Ops(dry_run=False)
        server = await self.serverDB.server_get(payload["server_id"])
        update = await self.jobDB.get(payload["update_id"])
        ident, mode = server.identifier, payload["mode"]
        await context.step("stop", lambda: self._stop(ident, ops))
        if mode == "A":
            await context.step("files", lambda: self._rollback_files(ident, update, ops))
        else:
            await context.step("restore", lambda: self._restore(ident, update, ops))
        try:
            await context.step("start", lambda: self._start(ident, ops))
            await context.step("verify", lambda: self._verify(ident, ops))
        except CheckFailed as failed:
            await self._stop(ident, ops)
            # The undo is named by its action, as the panel's buttons name it (owner, 2026-12-02).
            action = "al volver al build anterior" if mode == "A" else "al restaurar el respaldo"
            await self._notify(f"⚠️ {server.name}: {action}, el servidor no quedó estable ({failed}); quedó parado.", False)
            raise JobFailed(f"rollback {mode}: {failed}") from failed
        done = "volviendo al build anterior" if mode == "A" else "restaurando el respaldo"
        await self._notify(f"↩️ {server.name}: instalación deshecha {done}; el servidor corre.", False)

    async def _rollback_files(self, ident: str, update: Job, ops: Ops) -> dict[str, Any]:
        """Rollback A: the new files out to mods.old/<job>/new, the old ones back where they were. A swap
        recorded before datapacks had folders moved only mods/."""
        swap = update.checkpoint["swap"]
        old = swap["old"]
        folders_in, folders_out = swap.get("folders_in", {}), swap.get("folders_out", {})
        await ops.write(f"mkdir /{old}/new", lambda: self.api.files_create_folder(ident, f"/{old}", "new"))
        present = await self._names_in(ident, {folders_in.get(n, "mods") for n in swap["moved_in"]})
        kept = {f.name for f in await self._files_if_any(ident, f"/{old}")}
        out = [(f"{folders_in.get(n, 'mods')}/{n}", f"{old}/new/{n}") for n in swap["moved_in"]
               if n in present[folders_in.get(n, "mods")]]
        back = [(f"{old}/{n}", f"{folders_out.get(n, 'mods')}/{n}") for n in swap["moved_out"] if n in kept]
        if out:
            await ops.write("rename new jars out", lambda: self.api.files_rename(ident, "/", out))
        if back:
            await ops.write("rename old jars back", lambda: self.api.files_rename(ident, "/", back))
        return {"out": [a for a, _ in out], "back": [b for _, b in back]}

    async def _restore(self, ident: str, update: Job, ops: Ops) -> dict[str, Any]:
        """Rollback B: restore the pre-update backup, truncating, and wait until the panel is idle.
        Not atomic, and loses what was played since the backup: a person chose it."""
        uuid = update.checkpoint["backup"]["uuid"]
        await ops.write("restore backup", lambda: self.api.backup_restore(ident, uuid, truncate=True))

        async def idle() -> bool:
            return (await self.api.server_state(ident)).status is None
        if not await self._wait(idle, self.timing.restore_timeout):
            raise JobFailed("the restore did not finish in time: a person has to look at it")
        return {"restored": uuid}

    async def _notify(self, text: str, dry_run: bool) -> None:
        if self.notifier is not None and not dry_run:
            await self.notifier.notify(text)

def install_item(entry: LockEntry) -> dict[str, Any]:
    """What the plan keeps of a file to install, with the folder it goes in: the .mrpack's (`folder`), so a
    datapack goes to the world and not to mods/, where Fabric does not load it (d-7985ee-af0efd). Only for
    an entry with a file (the preflight refused the others)."""
    assert entry.file is not None
    return {"project_id": entry.project_id, "filename": entry.file.filename, "url": entry.file.url,
            "sha512": entry.file.sha512, "sha1": entry.file.sha1, "size": entry.file.size,
            "folder": folder(entry.project_type)}


def _folders_to_make(folders: set[str]) -> list[str]:
    """Each of `folders` and every folder above it, parents first: `world/datapacks` makes `world`, then
    `world/datapacks`."""
    paths = {"/".join(f.split("/")[:i + 1]) for f in folders for i in range(len(f.split("/")))}
    return sorted(paths, key=lambda p: (p.count("/"), p))


def _folder(item: dict[str, Any]) -> str:
    """An install item's folder: a plan made before datapacks had one put everything in mods/."""
    return str(item.get("folder") or "mods")


def rescan_seeds(plan: dict[str, Any]) -> dict[str, tuple[int, str, str]]:
    """Path → (size, sha1, sha512) of what an update installed, where it put it (U3)."""
    return {f"/{_folder(i)}/{i['filename']}": (i["size"], i["sha1"], i["sha512"])
            for i in plan.get("install", []) if i.get("sha1")}


async def _value(value: dict[str, Any]) -> dict[str, Any]:
    return value

def _unexplained_reason(jars: Unexplained) -> str:
    """Why jars the build does not explain stop the update, pointing at the fix (F26)."""
    reasons = []
    if jars.foreign:
        reasons.append(f"import the server: the modpack does not explain {', '.join(jars.foreign)}")
    if jars.in_pack:
        reasons.append(f"create a new build: the modpack already includes them and the build does not: {', '.join(jars.in_pack)}")
    return "; ".join(reasons)


def _verifiable(item: dict[str, Any]) -> None:
    """A jar to install must carry its sha512 and size: what the real run checks each download
    against (the preflight already refused a host outside the allowed ones). JobFailed otherwise."""
    if not item.get("sha512") or not isinstance(item.get("size"), int):
        raise JobFailed(f"{item.get('filename')} has no sha512 or size in the build: nothing was installed")


async def _never() -> None:
    raise AssertionError("a dry run never writes")


# How many bytes go up to staging in one POST (U2). Wings' own upload_limit applies per file; a proxy
# in front of it may cap a whole request: the panel's documented nginx allows 100m, Cloudflare 100 MB
# decimal. 90 MB, each part counted with its multipart headers, leaves room under both (code review,
# 2026-10-09; ASSUMPTION: the owner's proxy is not stricter).
UPLOAD_BATCH_BYTES = 90 * 1000 * 1000
# What one part of the multipart body adds to its file: boundary and headers, with the file name.
UPLOAD_PART_OVERHEAD = 1024


def upload_batches(items: list[tuple[str, int]], limit: int, overhead: int = 0) -> list[list[tuple[str, int]]]:
    """The jars to upload (name, size) in order, grouped so no batch passes `limit` bytes, each part
    counted with `overhead`; a jar bigger than the limit goes alone."""
    batches: list[list[tuple[str, int]]] = []
    current: list[tuple[str, int]] = []
    total = 0
    for name, size in items:
        if current and total + size + overhead > limit:
            batches.append(current)
            current, total = [], 0
        current.append((name, size))
        total += size + overhead
    if current:
        batches.append(current)
    return batches
