import asyncio
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Iterable, Optional, Sequence
from src.library.resolution import LOADER_ACCEPTS, TYPE_LOADERS
from src.library.api.client.modrinth import ModrinthAPI
from src.database.modrinth import ModrinthDatabase
from src.model.modrinth import ModrinthProject, ModrinthVersion
from src.model.modrinth.version import ModrinthVersionDependency
from src.exceptions import *
from src.library.auth.scopes import Area, key_area
from src.library.paging import DEFAULT_LIMIT, Page, clamp
from src.model.users import Actor
from src.library.utils import as_utc, utcnow

# The project types a pack takes (resolution's SUPPORTED_TYPES), as Modrinth's search names them.
SEARCH_TYPES = ("mod", "shader", "resourcepack", "datapack")
# How long filling the catalog for a page waits for Modrinth: a page must not wait for it.
FILL_DEADLINE = 5.0
# How long the catalog trusts that a project has no icon, or that Modrinth does not know an id.
RECHECK_AFTER = timedelta(hours=24)
# How long a search's hits are reused.
SEARCH_REUSE = timedelta(minutes=10)

logger = logging.getLogger("modrinth.catalog")


async def fill_catalog(modrinthDB: ModrinthDatabase, modrinthAPI: ModrinthAPI, project_ids: list[str],
                       deadline: float) -> dict[str, ModrinthProject]:
    """
    The catalog's projects by Modrinth project id, after fetching in one batch call the ones it
    lacks or that have no icon. Best effort: if Modrinth fails or does not answer within `deadline`
    seconds, that is logged and what the catalog had is returned.
    """
    wanted = list(dict.fromkeys(project_ids))
    stored = {p.project_id: p for p in await modrinthDB.project_find_by_modrinth_id(wanted)}
    now = datetime.now(timezone.utc)
    # Asked again only after a day: an id Modrinth did not know, or a project it gave without an icon
    # (spec 2026-10-09-economia-de-requests, F6). One stored before `fetched_at` existed is asked.
    unknown = await modrinthDB.unknown_find([i for i in wanted if i not in stored], now - RECHECK_AFTER)
    missing = [i for i in wanted if (i not in stored and i not in unknown)
               or (i in stored and not stored[i].icon_url and _older(stored[i].fetched_at, now))]
    if missing:
        async def fetch() -> list[ModrinthProject]:
            found = list(await modrinthAPI.project_get_many(missing))
            returned = {p.project_id for p in found} | {p.slug for p in found}
            await modrinthDB.unknown_add([i for i in missing if i not in returned and i not in stored], now)
            return await modrinthDB.project_upsert_many(found)
        try:
            for project in await asyncio.wait_for(fetch(), deadline):
                stored[project.project_id] = project
        except Exception:
            logger.warning("catalog fill of %d projects failed or ran out of time", len(missing), exc_info=True)
    return stored


def _older(fetched_at: Optional[datetime], now: datetime) -> bool:
    if fetched_at is None:
        return True
    return now - as_utc(fetched_at) >= RECHECK_AFTER


# How long the Minecraft versions Modrinth lists are kept before asking again (F09, d-7985ee-a44a91).
GAME_VERSIONS_TTL = timedelta(days=1)
# How long a failure to get them is remembered: the pages that show the form do not wait on a
# Modrinth that is down at every load.
GAME_VERSIONS_RETRY = timedelta(minutes=5)
# How long a page waits for them, in seconds: past it, the text field (final review of batch B).
GAME_VERSIONS_TIMEOUT = 3.0

class ModrinthService():
    def __init__(self,
            modrinthAPI: ModrinthAPI,
            modrinthDB: ModrinthDatabase,
            clock: Callable[[], datetime] = utcnow,
            ) -> None:
        self.modrinthAPI = modrinthAPI
        self.modrinthDB = modrinthDB
        self.clock = clock
        self._game_versions: Optional[tuple[datetime, list[str]]] = None
        self._game_versions_failed: Optional[datetime] = None
        # One request at a time: pages loading together wait for the same answer.
        self._game_versions_lock = asyncio.Lock()

    async def game_versions_release(self) -> Optional[list[str]]:
        """The Minecraft releases Modrinth lists, newest first, for the form that creates a pack
        (F09, d-7985ee-a44a91): asked at most once a day and kept in memory. None when Modrinth
        fails, and for five minutes after: the form falls back to its text field."""
        known, cached = self._game_versions_cached(self.clock())
        if known:
            return cached
        async with self._game_versions_lock:
            now = self.clock()
            known, cached = self._game_versions_cached(now)
            if known:
                return cached
            try:
                tags = await asyncio.wait_for(self.modrinthAPI.game_versions(), GAME_VERSIONS_TIMEOUT)
            except Exception:
                logger.warning("Modrinth game versions failed", exc_info=True)
                self._game_versions_failed = now
                return None
            releases = [t.version for t in tags if t.version_type == "release"]
            self._game_versions = (now, releases)
            return releases

    def _game_versions_cached(self, now: datetime) -> tuple[bool, Optional[list[str]]]:
        """(True, the kept list), (True, None) while a recent failure is remembered, or (False, None)
        to ask Modrinth."""
        if self._game_versions is not None and now - self._game_versions[0] < GAME_VERSIONS_TTL:
            return True, self._game_versions[1]
        if self._game_versions_failed is not None and now - self._game_versions_failed < GAME_VERSIONS_RETRY:
            return True, None
        return False, None

    # The catalog is Modpacks for a key (A1 of the plan): it names no pack, so a limited key reads it too.
    @key_area(Area.MODPACKS, "read")
    async def project_find(self, game_version: Optional[str] = None, loader: Optional[str] = None, *,
                           actor: Optional[Actor]) -> list[ModrinthProject]:
        return await self.modrinthDB.project_find(game_version=game_version, loader=loader).to_list()

    @key_area(Area.MODPACKS, "read")
    async def project_page(self, game_version: Optional[str] = None, loader: Optional[str] = None, *,
                           actor: Optional[Actor], before: Optional[str] = None,
                           limit: int = DEFAULT_LIMIT) -> Page[ModrinthProject]:
        """A page of the catalog, newest first (T12)."""
        return await self.modrinthDB.project_page(game_version=game_version, loader=loader, before=before,
                                                  limit=clamp(limit))

    async def search(self, query: str, game_version: Optional[str], loader: Optional[str], limit: int = 10) -> list[dict[str, Any]]:
        """
        Search Modrinth for projects to add to a pack, as Modrinth returns the hits.

        Facets are ANDed groups of ORed clauses: any type a pack takes, the game version, and the
        loaders that run in the pack. Shaders, resource packs and datapacks have loaders of their
        own, so those are in the loader group: a Fabric filter alone would hide them all.
        """
        facets = [[f"project_type:{t}" for t in SEARCH_TYPES]]
        if game_version:
            facets.append([f"versions:{game_version}"])
        if loader:
            loaders = set(LOADER_ACCEPTS.get(loader, {loader})).union(*TYPE_LOADERS.values())
            facets.append([f"categories:{name}" for name in sorted(loaders)])
        # The same search (case and spaces aside) within ten minutes is answered from MongoDB (F6).
        text = " ".join(query.split()).casefold()
        key = json.dumps([text, game_version, loader, limit])
        now = datetime.now(timezone.utc)
        cached = await self.modrinthDB.search_get(key, now - SEARCH_REUSE)
        if cached is not None:
            return cached
        hits = await self.modrinthAPI.search(text, facets, limit)
        await self.modrinthDB.search_save(key, hits, now)
        return hits

    async def projects_filled(self, project_ids: list[str], deadline: float = FILL_DEADLINE) -> dict[str, ModrinthProject]:
        """The catalog's projects by Modrinth project id, fetching first (in one call, best effort,
        within `deadline` seconds) the ones it lacks or that have no icon; see `fill_catalog`."""
        return await fill_catalog(self.modrinthDB, self.modrinthAPI, project_ids, deadline)

    @key_area(Area.MODPACKS, "read")
    async def project_get(self, project_id: str, *, actor: Optional[Actor]) -> ModrinthProject:
        return await self.modrinthDB.project_get(project_id)
    
    async def project_create(self, slug: str) -> ModrinthProject:
        """
        Add a project to the database.
        
        :param slug: The slug of the project to add.
        :return: The created ModrinthProject object.
        """
        project = await self.modrinthAPI.project_get(slug)
        return await self.modrinthDB.project_insert(project)
    
    @key_area(Area.MODPACKS, "edit")
    async def project_create_many(self, slugs: list[str], *, actor: Optional[Actor]) -> Iterable[ModrinthProject]:
        """
        Add multiple projects to the database, refreshing those already in it.
        
        :param slugs: The list of project slugs to add.
        """
        projects = await self.modrinthAPI.project_get_many(slugs)
        return await self.modrinthDB.project_upsert_many(projects)
    
    async def project_update(self, project_id: str) -> ModrinthProject:
        """
        Update a project in the database with what Modrinth returns now.
        
        :param project_id: The database ID of the project to update.
        :return: The updated ModrinthProject object.
        """
        document = await self.modrinthDB.project_get(project_id)
        project = await self.modrinthAPI.project_get(document.slug)
        return await self.modrinthDB.project_save(project, document.id)

    @key_area(Area.MODPACKS, "edit")
    async def project_update_many(self, project_ids: list[str], *, actor: Optional[Actor]) -> Iterable[ModrinthProject]:
        """
        Update multiple projects in the database with what Modrinth returns now.
        
        Modrinth does not promise any order, so projects are matched by their Modrinth project_id,
        and one it returns that was not asked for is ignored.

        :param project_ids: The database IDs of the projects to update.
        """
        documents = await self.modrinthDB.project_find(project_ids=project_ids).to_list()
        asked = {doc.project_id for doc in documents}
        projects = await self.modrinthAPI.project_get_many(slugs=[doc.slug for doc in documents])
        return await self.modrinthDB.project_upsert_many(p for p in projects if p.project_id in asked)

    async def version_dependencies(self, version_id: str) -> list[ModrinthVersionDependency]:
        """
        The dependencies of one version, with the version, the versions it pins and every project
        it names stored in the catalog.

        Per version, never per project: /project/{id}/dependencies mixes the dependencies of every
        version of a project, for every game version and loader, incompatible ones included.

        :param version_id: The Modrinth ID of the version.
        :return: Its dependencies, as Modrinth declares them.
        """
        [version] = await self.modrinthAPI.version_get_many([version_id])
        pinned = [d.version_id for d in version.dependencies if d.version_id]
        versions = [version, *(await self.modrinthAPI.version_get_many(pinned) if pinned else [])]
        named = {d.project_id for d in version.dependencies if d.project_id}
        project_ids = sorted({v.project_id for v in versions} | named)
        await self.modrinthDB.project_upsert_many(await self.modrinthAPI.project_get_many(project_ids))
        await self.modrinthDB.version_upsert_many(versions)
        return version.dependencies
