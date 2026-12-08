"""The knowledge base (O8 tanda 3, d-7985ee-a99db7 D6–D10, D13; d-7985ee-57d185): marking a pair of mods, or one
version alone, as a suspicion; an operator confirms or rejects it. It only warns (D8)."""
import asyncio
from datetime import datetime, timezone
from typing import Any, Callable, Literal, Mapping, Optional, Sequence

from pydantic import BaseModel, ConfigDict

from src.database.knowledge import KnowledgeDatabase, PairTaken
from src.database.modpack import ModpackDatabase
from src.database.modrinth import ModrinthDatabase
from src.database.note import NoteDatabase
from src.exceptions import *
from src.library.api.client.modrinth import ModrinthAPI
from src.library.auth.roles import operator_only
from src.library.auth.scopes import Area, key_area, key_packs
from src.library.changes import VersionFacts
from src.library.knowledge import KnownWarning, issue_applies, same_hotfix_group, side_state, warning_of
from src.library.paging import DEFAULT_LIMIT, Page, clamp
from src.library.utils import as_utc
from src.model.audit import AuditTarget
from src.model.modpack.known_issue import IssueSide, IssueVersion, KnownIssue
from src.model.modrinth import ModrinthVersion
from src.model.users import Actor
from src.services.audit import AuditSink

SUMMARY_MAX = 200
# The entries read for one set of versions: far more than a pack meets.
WARNINGS_READ = 500
# How many of those reads run at once when the dashboard's shared read comes back full.
READ_AT_ONCE = 10
# How many of a mod's catalog versions «Arreglado en» offers.
RANGE_CHOICES = 200
ISSUE_BUSY = "The entry changed meanwhile; open it again"
ISSUE_EXISTS = "There is already an entry for these mods"


async def warnings_for(knowledgeDB: KnowledgeDatabase, modrinthDB: ModrinthDatabase, versions: Mapping[str, str],
                       game_version: str, loader: str, *, suspected: bool = False) -> dict[str, list[KnownWarning]]:
    """The warnings of these versions (project id -> version id) on this Minecraft version and loader, by each
    project they name: one read of the base for these mods, then the catalog's dates of only the versions of the
    mods that match; never Modrinth (user-walk K5, K6). Confirmed entries only, and suspicions if asked (the
    comparison, K-Q1); a version the catalog lacks warns of nothing. It only warns (D8)."""
    return (await warnings_many(knowledgeDB, modrinthDB, [(versions, game_version, loader)], suspected=suspected))[0]


def _projects(issue: KnownIssue) -> list[str]:
    return [issue.a.project_id] + ([issue.b.project_id] if issue.b else [])


async def warnings_many(knowledgeDB: KnowledgeDatabase, modrinthDB: ModrinthDatabase,
                        sources: Sequence[tuple[Mapping[str, str], str, str]], *,
                        suspected: bool = False) -> list[dict[str, list[KnownWarning]]]:
    """`warnings_for` of several sets of versions (versions, Minecraft version, loader), in their order: one read of
    the base for all their mods and one of the catalog for all the versions that match, whatever the number of sets
    (the dashboard, review B8). The read's cap grows with the sets, but an entry whose mods are in different sets is
    read and warns in none, so a read that comes back full may lack a set's own entries: then each set of mods is read
    again with its own cap, at once (`_read_each`). One read when the base fits; one more per distinct set of mods
    when it does not (about 50–150 with ~50 packs, in waves of `READ_AT_ONCE`)."""
    found: list[dict[str, list[KnownWarning]]] = [{} for _ in sources]
    every = sorted({p for versions, _, _ in sources for p in versions})
    if not every:
        return found
    statuses = ["confirmed", "suspected"] if suspected else ["confirmed"]
    cap = WARNINGS_READ * len(sources)
    read = await knowledgeDB.find(within=every, status=statuses, limit=cap)
    if len(read) >= cap and len(sources) > 1:
        issues = await _read_each(knowledgeDB, [versions for versions, _, _ in sources], statuses)
    else:
        issues = [[i for i in read if all(p in versions for p in _projects(i))] for versions, _, _ in sources]
    wanted = sorted({versions[p] for (versions, _, _), mine in zip(sources, issues) for i in mine for p in _projects(i)})
    if not wanted:
        return found
    catalog = {v.version_id: v for v in await modrinthDB.version_find_by_version_ids(wanted)}
    for n, ((versions, game_version, loader), mine) in enumerate(zip(sources, issues)):
        facts = {p: VersionFacts(published=v.date_published, game_versions=tuple(v.game_versions),
                                 loaders=tuple(v.loaders))
                 for p in {p for i in mine for p in _projects(i)}
                 if (v := catalog.get(versions[p])) is not None and v.project_id == p}
        for issue in mine:
            if issue_applies(issue, facts, game_version, loader):
                warning = warning_of(issue)
                for project_id in warning.project_ids:
                    found[n].setdefault(project_id, []).append(warning)
    return found


async def _read_each(knowledgeDB: KnowledgeDatabase, sets: Sequence[Mapping[str, str]],
                     statuses: list[str]) -> list[list[KnownIssue]]:
    """The entries of each set of mods, each read with its own cap, so no set's volume hides another's warnings; a
    set of mods shared by several sources is read once, and at most `READ_AT_ONCE` reads run at a time."""
    keys = [tuple(sorted(versions)) for versions in sets]
    gate = asyncio.Semaphore(READ_AT_ONCE)

    async def one(projects: tuple[str, ...]) -> list[KnownIssue]:
        async with gate:
            return await knowledgeDB.find(within=list(projects), status=statuses, limit=WARNINGS_READ)

    distinct = list(dict.fromkeys(keys))
    by_key = dict(zip(distinct, await asyncio.gather(*(one(k) for k in distinct))))
    return [by_key[k] for k in keys]


def merge_warnings(sources: list[tuple[str, dict[str, list[KnownWarning]]]]) -> dict[str, list[KnownWarning]]:
    """The warnings of several sources of a pack (its build in force, each linked server's scan, user-walk K7), one
    per entry and project, each with where it applies, in the sources' order."""
    found: dict[str, dict[str, KnownWarning]] = {}
    for where, warnings in sources:
        for project_id, listed in warnings.items():
            for warning in listed:
                kept = found.setdefault(project_id, {}).setdefault(warning.issue_id, warning.model_copy(update={"where": []}))
                if where not in kept.where:
                    kept.where.append(where)
    return {project_id: list(by_issue.values()) for project_id, by_issue in found.items()}


class IssueExists(HTTP_409_CONFLICT):
    """A pair already in the base, not rejected: its id, so the editor joins it (user-walk K10)."""

    def __init__(self, issue_id: str) -> None:
        super().__init__(f"{ISSUE_EXISTS}: {issue_id}")
        self.issue_id = issue_id


class WidenHint(BaseModel):
    """What the «Ya hay una entrada» dialog says next to «También en Minecraft …» (K10)."""
    game_version: str
    likely: bool
    text: str


class SideInput(BaseModel):
    """A side as it is asked for: the mod and the version ids of its range, if any. Never stored (`IssueSide` is):
    inside a `/v1` body, a field it does not know is a 422 (T5 of d-7985ee-f3ccd6)."""
    model_config = ConfigDict(extra="forbid")
    project_id: str
    broken_from: Optional[str] = None
    fixed_in: Optional[str] = None


def _target(issue_id: str) -> AuditTarget:
    return AuditTarget(kind="knowledge", id=issue_id)


def _mine(issue: KnownIssue, actor: Actor) -> bool:
    return (issue.author.iss, issue.author.sub) == (actor.iss, actor.sub)


def _can_edit(issue: KnownIssue, actor: Actor) -> bool:
    """Who changes an entry (user-walk K22): a suspicion, its author or an operator; anything else, an operator."""
    return actor.is_operator or (issue.status == "suspected" and _mine(issue, actor))


def _game_versions(issue: KnownIssue) -> list[str]:
    """The Minecraft versions an entry is limited to, widened ones included (K10); empty is any."""
    return [issue.game_version, *issue.also_game_versions] if issue.game_version else []


# A key already used for another mark, or by another person (review of T15): never that entry, as for notes.
KEY_TAKEN = "That key already belongs to another entry: open the form again"


def _same_mark(issue: KnownIssue, bundle_id: str, first: IssueSide, second: Optional[IssueSide],
               actor: Actor) -> bool:
    """Whether a stored entry is the one this mark would make: the same person, the same pair, seen in the same
    modpack (as a note's key is its author's in its pack). An entry edited since to another pair is no longer it."""
    pair = (issue.a.project_id, issue.b.project_id if issue.b else None)
    return ((issue.author.iss, issue.author.sub) == (actor.iss, actor.sub) and bundle_id in issue.seen_in
            and pair == (first.project_id, second.project_id if second else None))


class KnowledgeService:
    def __init__(self, knowledgeDB: KnowledgeDatabase, modrinthDB: ModrinthDatabase, modrinthAPI: ModrinthAPI,
                 audit: AuditSink, modpackDB: ModpackDatabase, noteDB: NoteDatabase,
                 clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc)) -> None:
        self.knowledgeDB = knowledgeDB
        self.modrinthDB = modrinthDB
        self.modrinthAPI = modrinthAPI
        self.audit = audit
        self.modpackDB = modpackDB
        self.noteDB = noteDB
        self.clock = clock

    async def _of_pack(self, bundle_id: str, note_ids: list[str], already: Sequence[str] = ()) -> list[str]:
        """These notes, once each, after checking the pack exists (404) and each note is one of its own, not
        archived (422, review B7): an entry backed by another pack's note would show it under the wrong pack.
        A note the entry `already` has may be archived by now: a form sent again after that is the repeat it is,
        not an invalid note (review of 2026-10-30); it is still checked to be of this pack."""
        await self.modpackDB.bundle_get(bundle_id)
        wanted = list(dict.fromkeys(note_ids))
        if not wanted:
            return []
        repeated = [n for n in wanted if n in already]
        new = [n for n in wanted if n not in already]
        own = {str(n.id) for n in await self.noteDB.find_by_ids(new) if n.bundle_id == bundle_id} if new else set()
        if repeated:
            own |= {str(n.id) for n in await self.noteDB.find_by_ids(repeated, archived_too=True)
                    if n.bundle_id == bundle_id}
        if any(n not in own for n in wanted):
            raise HTTP_422_UNPROCESSABLE_ENTITY("One of the notes is not from this modpack")
        return wanted

    async def _versions(self, ids: list[str]) -> dict[str, ModrinthVersion]:
        """These versions from the catalog, and the ones it lacks from Modrinth (a read, never a write)."""
        found = {v.version_id: v for v in await self.modrinthDB.version_find_by_version_ids(ids)}
        missing = [i for i in ids if i not in found]
        if missing:
            found |= {v.version_id: v for v in await self.modrinthAPI.version_get_many(missing)}
        return found

    async def _titles(self, project_ids: list[str]) -> dict[str, str]:
        found = {p.project_id: p.title for p in await self.modrinthDB.project_find_by_modrinth_id(project_ids)}
        missing = [p for p in project_ids if p not in found]
        if missing:
            found |= {p.project_id: p.title for p in await self.modrinthAPI.project_get_many(missing)}
        return found

    async def _sides(self, a: SideInput, b: Optional[SideInput]) -> tuple[IssueSide, Optional[IssueSide]]:
        """The sides as stored: each version checked to be its mod's (422, user-walk K15), the range forward,
        the pair in a fixed order (K10), the ends kept whole (K5)."""
        given = [a] + ([b] if b is not None else [])
        if b is not None and a.project_id == b.project_id:
            raise HTTP_422_UNPROCESSABLE_ENTITY("An incompatibility is between two different mods")
        ids = sorted({v for s in given for v in (s.broken_from, s.fixed_in) if v})
        versions, titles = await asyncio.gather(self._versions(ids), self._titles([s.project_id for s in given]))

        def end(side: SideInput, version_id: Optional[str]) -> Optional[IssueVersion]:
            if not version_id:
                return None
            found = versions.get(version_id)
            if found is None or found.project_id != side.project_id:
                raise HTTP_422_UNPROCESSABLE_ENTITY(f"Version {version_id} is not from this mod")
            return IssueVersion(version_id=found.version_id, version_number=found.version_number,
                                published=found.date_published, game_versions=found.game_versions,
                                loaders=found.loaders)

        sides = []
        for side in given:
            start, stop = end(side, side.broken_from), end(side, side.fixed_in)
            if start is not None and stop is not None and as_utc(stop.published) <= as_utc(start.published):
                raise HTTP_422_UNPROCESSABLE_ENTITY("fixed_in must come after broken_from")
            sides.append(IssueSide(project_id=side.project_id, title=titles.get(side.project_id, side.project_id),
                                   broken_from=start, fixed_in=stop))
        sides.sort(key=lambda s: s.project_id)
        return sides[0], sides[1] if len(sides) > 1 else None

    async def _scoped(self, issues: Sequence[KnownIssue], actor: Optional[Actor]) -> list[KnownIssue]:
        """The entries as this caller sees them: for a key limited to some packs, without the packs and the notes
        out of its scope (d-7985ee-658aa9, point 10). The entry itself is global and stays visible."""
        packs = key_packs(actor)
        if packs is None:
            return list(issues)
        note_ids = sorted({n for issue in issues for n in issue.note_ids})
        own = {str(n.id) for n in await self.noteDB.find_by_ids(note_ids, archived_too=True)
               if n.bundle_id in packs} if note_ids else set()
        return [issue.model_copy(update={"seen_in": [b for b in issue.seen_in if b in packs],
                                         "note_ids": [n for n in issue.note_ids if n in own]})
                for issue in issues]

    async def _one(self, issue: KnownIssue, actor: Optional[Actor]) -> KnownIssue:
        return (await self._scoped([issue], actor))[0]

    @key_area(Area.KNOWLEDGE, "edit", pack="bundle_id")
    async def issue_mark(self, bundle_id: str, a: SideInput, b: Optional[SideInput], game_version: Optional[str],
                   loader: Optional[str], summary: str, note_ids: list[str], key: str, actor: Actor) -> KnownIssue:
        """Mark two mods, or one version alone (`b` None, K-Q4), as a suspicion seen in this pack (editor).
        The same `key` is the same entry; a pair already in the base, not rejected, is a 409 that names it."""
        if not summary.strip():
            raise HTTP_422_UNPROCESSABLE_ENTITY("Write in one line what happens")
        repeat = await self.knowledgeDB.find_by_key(key)
        note_ids = await self._of_pack(bundle_id, note_ids, repeat.note_ids if repeat is not None else ())
        first, second = await self._sides(a, b)
        if repeat is not None and not _same_mark(repeat, bundle_id, first, second, actor):
            raise HTTP_409_CONFLICT(KEY_TAKEN)
        existing = await self.knowledgeDB.find_pair(first.project_id, second.project_id if second else None)
        if existing is not None and existing.key != key:
            raise IssueExists(str(existing.id))
        now = self.clock()
        new = KnownIssue(
            a=first, b=second, game_version=game_version or None, loader=loader or None, status="suspected",
            summary=summary.strip()[:SUMMARY_MAX], note_ids=note_ids, seen_in=[bundle_id],
            author=actor.ref(), at=now, updated_at=now, key=key)
        try:
            issue = await self.knowledgeDB.insert(new)
        except PairTaken:
            raise await self._pair_taken(first, second) from None
        if not _same_mark(issue, bundle_id, first, second, actor):
            raise HTTP_409_CONFLICT(KEY_TAKEN)
        if issue is new:  # a repeat answers the stored entry and records nothing
            await self.audit.record(actor, "knowledge.mark", _target(str(issue.id)), {"bundle_id": bundle_id})
        return await self._one(issue, actor)

    async def _pair_taken(self, a: IssueSide, b: Optional[IssueSide], issue_id: Optional[str] = None) -> HTTPException:
        """The 409 of a pair that already has a live entry other than `issue_id` (review B2): it names the entry, or
        says the base changed when the other one is gone by now (a race)."""
        existing = await self.knowledgeDB.find_pair(a.project_id, b.project_id if b else None)
        if existing is not None and str(existing.id) != issue_id:
            return IssueExists(str(existing.id))
        return HTTP_409_CONFLICT(ISSUE_BUSY)

    async def _check_pair(self, a: IssueSide, b: Optional[IssueSide], issue_id: str) -> None:
        """One live entry per pair (review B2): a change that would make this entry a second one is a 409."""
        error = await self._pair_taken(a, b, issue_id)
        if isinstance(error, IssueExists):
            raise error

    @key_area(Area.KNOWLEDGE, "edit", pack="bundle_id")
    async def issue_join(self, issue_id: str, bundle_id: str, note_ids: list[str], actor: Actor,
                         also_game_version: Optional[str] = None) -> KnownIssue:
        """Add this pack and these notes to an entry, without repeating them (editor), whatever its revision: two
        joins at once both land (review B4). With `also_game_version`, the entry widens to that Minecraft version
        too (K10 of d-7985ee-c0cbfb), as an edit would: a suspicion by its author or an operator, a confirmed or
        rejected entry by an operator (403); nothing widens unless asked (D8)."""
        issue = await self.knowledgeDB.get(issue_id)
        note_ids = await self._of_pack(bundle_id, note_ids, issue.note_ids)
        add: dict[str, list[str]] = {"seen_in": [bundle_id], "note_ids": note_ids}
        where: dict[str, Any] = {}
        widen = also_game_version or None
        if widen is not None and issue.game_version is not None and widen not in _game_versions(issue):
            if not _can_edit(issue, actor):
                raise HTTP_403_FORBIDDEN("Only the person who marked a suspicion, or an operator, widens it; a confirmed entry, only an operator")
            add["also_game_versions"] = [widen]
            # The rights were read with the entry: they hold only while it is the same kind of entry.
            where = {"status": issue.status, "game_version": issue.game_version}
        if not await self.knowledgeDB.add(issue_id, add, {"updated_at": self.clock()}, where):
            raise HTTP_409_CONFLICT(ISSUE_BUSY)
        widened = {"also_game_version": widen} if "also_game_versions" in add else {}
        await self.audit.record(actor, "knowledge.join", _target(issue_id), {"bundle_id": bundle_id, **widened})
        return await self._one(await self.knowledgeDB.get(issue_id), actor)

    @key_area(Area.KNOWLEDGE, "edit")
    async def issue_edit(self, issue_id: str, rev: int, a: SideInput, b: Optional[SideInput], game_version: Optional[str],
                   loader: Optional[str], summary: str, actor: Actor,
                   also_game_versions: Optional[list[str]] = None) -> KnownIssue:
        """Edit an entry's mods, ranges and where it was seen: a suspicion by its author or an operator, a
        confirmed or rejected entry by an operator (403, user-walk K22); from the revision read (409)."""
        issue = await self.knowledgeDB.get(issue_id)
        # Not `operator_only`: an editor edits their own suspicion.
        if not _can_edit(issue, actor):
            raise HTTP_403_FORBIDDEN("Only an operator edits a confirmed entry or another person's")
        first, second = await self._sides(a, b)
        if issue.status != "rejected":
            await self._check_pair(first, second, issue_id)
        # The widened versions (K10): the ones kept (None keeps them all), never the main one, and none when
        # the entry is for any Minecraft (they would come back with a later version; review of 2026-10-30).
        kept = issue.also_game_versions if also_game_versions is None else also_game_versions
        also = [v for v in dict.fromkeys(kept) if v and v != game_version] if game_version else []
        fields = {"a": first.model_dump(), "b": second.model_dump() if second else None,
                  "game_version": game_version or None, "also_game_versions": also, "loader": loader or None,
                  "summary": (summary.strip() or issue.summary)[:SUMMARY_MAX], "updated_at": self.clock()}
        try:
            written = await self.knowledgeDB.update(issue_id, rev, fields)
        except PairTaken:
            raise await self._pair_taken(first, second, issue_id) from None
        if not written:
            raise HTTP_409_CONFLICT(ISSUE_BUSY)
        await self.audit.record(actor, "knowledge.edit", _target(issue_id), {})
        return await self._one(await self.knowledgeDB.get(issue_id), actor)

    @operator_only
    async def issue_status(self, issue_id: str, rev: int, status: Literal["suspected", "confirmed", "rejected"],
                         actor: Actor) -> KnownIssue:
        """Confirm an entry, reject it (a false alarm) or send it back to suspicion (operator, D10). A rejected entry
        whose pair has a newer live one stays rejected: 409 naming it (review B2)."""
        issue = await self.knowledgeDB.get(issue_id)
        if status != "rejected" and issue.status == "rejected":
            await self._check_pair(issue.a, issue.b, issue_id)
        try:
            written = await self.knowledgeDB.update(issue_id, rev, {"status": status, "updated_at": self.clock()})
        except PairTaken:
            raise await self._pair_taken(issue.a, issue.b, issue_id) from None
        if not written:
            raise HTTP_409_CONFLICT(ISSUE_BUSY)
        await self.audit.record(actor, "knowledge.status", _target(issue_id), {"status": status})
        return await self.knowledgeDB.get(issue_id)

    @key_area(Area.KNOWLEDGE, "edit")
    async def issue_withdraw(self, issue_id: str, actor: Actor) -> KnownIssue:
        """Its author takes back their own suspicion (user-walk K23): it becomes rejected. Another person's is
        403; an entry no longer suspected is 409."""
        issue = await self.knowledgeDB.get(issue_id)
        if not _mine(issue, actor):
            raise HTTP_403_FORBIDDEN("Only the person who marked a suspicion withdraws it")
        if issue.status != "suspected":
            raise HTTP_409_CONFLICT("It is no longer a suspicion: an operator decides it")
        if not await self.knowledgeDB.update(issue_id, issue.rev, {"status": "rejected", "updated_at": self.clock()}):
            raise HTTP_409_CONFLICT(ISSUE_BUSY)
        await self.audit.record(actor, "knowledge.withdraw", _target(issue_id), {})
        return await self._one(await self.knowledgeDB.get(issue_id), actor)

    @key_area(Area.KNOWLEDGE, "read")
    async def get(self, issue_id: str, *, actor: Optional[Actor]) -> KnownIssue:
        return await self._one(await self.knowledgeDB.get(issue_id), actor)

    @key_area(Area.KNOWLEDGE, "read")
    async def find(self, project: Optional[str] = None, status: Optional[str] = None,
                   game_version: Optional[str] = None, before: Optional[datetime] = None,
                   before_id: Optional[str] = None, limit: int = 20, *, actor: Optional[Actor]) -> list[KnownIssue]:
        """Entries newest first, of a mod, in a state, on a Minecraft version (a read); a page after (`before`,
        `before_id`). A limited key reads them without the packs and notes out of its scope."""
        return await self._scoped(await self.knowledgeDB.find(
            project=project, status=[status] if status else None, game_version=game_version, before=before,
            before_id=before_id, limit=limit), actor)

    @key_area(Area.KNOWLEDGE, "read")
    async def page(self, project: Optional[str] = None, status: Optional[str] = None,
                   game_version: Optional[str] = None, before: Optional[str] = None, limit: int = DEFAULT_LIMIT, *,
                   actor: Optional[Actor]) -> Page[KnownIssue]:
        """A page of the entries for `/v1`, newest first by `_id` (T12), as `find` filters them; a limited key reads
        them without the packs and notes out of its scope."""
        found = await self.knowledgeDB.page(project=project, status=[status] if status else None,
                                            game_version=game_version, before=before, limit=clamp(limit))
        return Page(await self._scoped(found, actor), found.next)

    async def range_choices(self, issue: KnownIssue) -> dict[str, list[IssueVersion]]:
        """For «Arreglado en», by project: the catalog's versions of each side's mod, newest first, after its
        «Rota desde» and on its branch (user-walk K14), or on the entry's Minecraft version (a read, never Modrinth)."""
        choices: dict[str, list[IssueVersion]] = {}
        for side in [issue.a] + ([issue.b] if issue.b is not None else []):
            start = side.model_copy(update={"fixed_in": None})
            kept = []
            for v in await self.modrinthDB.version_find_by_project(side.project_id, RANGE_CHOICES):
                facts = VersionFacts(published=v.date_published, game_versions=tuple(v.game_versions),
                                     loaders=tuple(v.loaders))
                if side.broken_from is not None and v.version_id == side.broken_from.version_id:
                    continue
                if side_state(start, facts) != "in":
                    continue
                if side.broken_from is None and issue.game_version and not set(_game_versions(issue)) & set(v.game_versions):
                    continue
                kept.append(IssueVersion(version_id=v.version_id, version_number=v.version_number,
                                         published=v.date_published, game_versions=v.game_versions, loaders=v.loaders))
            choices[side.project_id] = kept
        return choices

    async def widen_hint(self, issue: KnownIssue, game_version: str) -> Optional[WidenHint]:
        """Whether joining from `game_version` may widen the entry, and how likely the mods work on both (K10 of
        d-7985ee-c0cbfb, the rule of docs/research/2026-10-30-compatibilidad-versiones-minecraft.md): one hotfix group;
        else a version of either mod in the catalog listing both (never Modrinth); else very probably not. None when
        the entry already covers it. A read, and only a suggestion: nothing widens unless asked."""
        limited = _game_versions(issue)
        if not game_version or not limited or game_version in limited:
            return None
        for seen in limited:
            if same_hotfix_group(seen, game_version):
                return WidenHint(game_version=game_version, likely=True, text=(
                    f"Probablemente sea compatible: Minecraft {game_version} y {seen} son del mismo grupo de "
                    "correcciones, y los mods suelen funcionar en ambas."))
        titles = {s.project_id: s.title for s in [issue.a] + ([issue.b] if issue.b else [])}
        for version in await self.modrinthDB.version_find_for_game_version(sorted(titles), game_version):
            listed = next((g for g in limited if g in version.game_versions), None)
            if listed is not None:
                return WidenHint(game_version=game_version, likely=True, text=(
                    f"Probablemente sea compatible: {titles[version.project_id]} {version.version_number} sirve "
                    f"para Minecraft {game_version} y {listed} a la vez."))
        return WidenHint(game_version=game_version, likely=False, text=(
            f"Es muy probable que no sea compatible: entre Minecraft {game_version} y {issue.game_version} suele "
            "haber cambios que rompen los mods."))

    async def suspected_count(self) -> int:
        return await self.knowledgeDB.count("suspected")
