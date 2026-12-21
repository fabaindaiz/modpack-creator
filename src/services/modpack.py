import asyncio
import logging
import re
from collections.abc import Awaitable, Callable, Collection, Iterable, Mapping
import math
from datetime import datetime, timedelta, timezone
from dataclasses import dataclass, field
from typing import Annotated, Any, Literal, Optional, Sequence
from beanie import PydanticObjectId
from pydantic import BaseModel, Field
from src.library.knowledge import KnownWarning
from src.library.paging import DEFAULT_LIMIT, Page, clamp
from src.services.knowledge import merge_warnings, warnings_for, warnings_many
from src.database import ModpackDatabase, ModrinthDatabase, PterodactylDatabase
from src.library.api.client.loaders import LoaderMetaAPI
from src.library.api.client.modrinth import ID_CHUNK, ModrinthAPI
from src.library.changes import ChangeSet, VersionFacts, diff_entries, direction, ChangeReason, ChangeSummary, RequestChange, change_reason, request_changes, summary_of
from src.library.scan import Unexplained, compare, unexplained_for
from src.library.mrpack import mrpack_index, write_mrpack
from src.library.builds import build_name
from src.library.history import BuildPoint, PinEvent, PresenceEvent, ScanPoint, Suggested, history_page, mod_history, origin_key, suggested_version
from src.services.jobs import Handler, JobContext, JobFailed, NotificationSink, installed_of
from src.library.pins import past_origins
from src.database.jobs import JobDatabase
from src.database.audit import AuditDatabase
from src.database.knowledge import KnowledgeDatabase
from src.database.note import NoteDatabase
from src.model.jobs import Job
from src.library.bridges import BRIDGES, REPLACES, VIA_RISK_EN, bridge as find_bridge, companions, guest_of
from src.library.resolution import CHANNEL_RANK, EXCEPTION_CHANNELS, Candidate, Catalog, Lock, LockEntry, Problem, ResolveRequest, Target, free_request, project_kind, merge_replacements, request_digest, resolve
from src.model.modpack import BUNDLE_KEYED_FIELDS, AvailableUpdate, LoaderVersion, UpdateCheck, ModpackBuild, ModpackBundle, ModpackBundleCreate, ModpackBundlePatch, ModpackReplacement, ModpackResolution, PackProject, PinOrigin, PinRecord, PinSource, ProjectOrigin
from src.library.pins import ORIGIN_LABEL, PIN_WRITE_TRIES, PinView, import_is_safe, import_selects, pack_target, pin_view, resolution_inputs, version_problem
from src.model.modrinth import ModrinthProject, ModrinthVersion, ModrinthVersionList, VersionBrief
from src.model.modrinth.version import ModrinthDependencyType
from src.model.pterodactyl import PterodactylServer, ServerScan
from src.model.audit import AuditTarget
from src.model.users import Actor
from src.library.auth.scopes import Area, key_area, key_dangerous, key_limited, key_packs, key_require
from src.services.audit import AuditSink
from src.services.api_keys import KEY_SPENT, ApiKeyService, job_actor
from src.services.modrinth import FILL_DEADLINE, fill_catalog
from src.library.utils import MODRINTH_ID, as_utc
from src.services.pterodactyl import SCAN_DIRECTORY
from src.exceptions import *

# Each round fetches what the lock needs; a dependency chain deeper than this is reported as an
# incomplete lock instead of fetching forever.
RESOLVE_ROUNDS = 32
# A pack's Modrinth information is checked at most this often (E1); a build always checks (E2).
CATALOG_WINDOW = timedelta(minutes=5)
# How often the manual "Actualizar desde Modrinth" may run for one pack (E3).
MANUAL_REFRESH_EVERY = timedelta(minutes=1)
# How long what Modrinth lacks (an unknown project, a removed version) is taken as lacking.
LACKS_RECHECK = timedelta(hours=24)
# How long after its build job ended a blocked build still opens the dialog.
BLOCKED_BUILD_RECENT = timedelta(minutes=1)
# What a Modrinth project id looks like; anything else is not a key to store.
# One request decides at most this many mods: a bigger one is a mistake or abuse.
MAX_DECISIONS = 500
# Fields of a bundle that a patch may leave out but never set to null: the bundle would not load.
BUNDLE_NOT_NULL = ("name", "description", "version", "loader", "channels", "secondary_loaders",
                   "required_dependencies", *BUNDLE_KEYED_FIELDS)

# What a catalog job hears as it goes: what it processes, done and total.
Report = Callable[[str, int, int], Awaitable[None]]


class _NeedsModrinth(Exception):
    """Resolving from the catalog alone is not enough: something must come from Modrinth."""


def _refuse_blocked(lock: Lock, titles: Optional[dict[str, str]] = None) -> None:
    """BuildBlocked if the lock is not complete, has problems, or has mods whose place on the server
    waits for the admin: a build is something that can be deployed as it is. Each reason starts with its mod's title,
    its id when `titles` lacks it (d-7985ee-dc3f20)."""
    if not lock.complete or lock.problems or lock.undecided:
        def named(project_id: Optional[str]) -> str:
            return (titles or {}).get(project_id or "", project_id or "")

        def problem(p: Problem) -> str:
            if not p.project_id:
                return p.detail
            # A detail that starts with the id (`via_change`, `bridge_dependency`) gets the title in its place.
            if p.detail.startswith(p.project_id):
                return named(p.project_id) + p.detail[len(p.project_id):]
            return f"{named(p.project_id)}: {p.detail}"

        reasons = [problem(p) for p in lock.problems]
        reasons += [f"{named(e.project_id)}: whether it goes on the server is not decided yet" for e in lock.undecided]
        if not lock.complete:
            reasons.append("the resolution did not finish")
        raise BuildBlocked("This lock cannot be frozen: " + "; ".join(reasons), lock,
                           only_undecided=lock.complete and not lock.problems and bool(lock.undecided))


def _catalog_key(bundle_id: str) -> str:
    return f"catalog:{bundle_id}"


def candidate(version: ModrinthVersion) -> Candidate:
    return Candidate.from_modrinth({**version.model_dump(mode="json"), "id": version.version_id})

logger = logging.getLogger("modpack.changes")
# How long a preview waits for changelogs in all (N-R2): Modrinth rate-limiting may back off for a
# minute per request, and a page about a game server must not wait for it.
CHANGELOG_DEADLINE = 10.0
# How long a loader version from the loader's meta is kept (U4/M4; owner, 2026-10-09).
LOADER_VERSION_TTL = timedelta(hours=24)


class ApproveResult(BaseModel):
    """What approving a test build did (O8 B1): whether this call approved it (a second one does
    nothing), the build in force after it (the recommended, else the latest) and the builds made after
    it, for the notice (user-walk W11, W12): whether it is the recommended after the call, and when it
    was made."""
    bundle: ModpackBundle = Field(description="The modpack after the approval.")
    approved: bool = Field(description="Whether this call approved it; false when it already was.")
    in_force: Optional[int] = Field(description="The number of the build in force after it: the recommended one, "
                                    "else the latest; null when there is none.")
    newer: list[int] = Field(description="The numbers of the builds made after it.")
    recommended: bool = Field(default=False, description="Whether it is the recommended build after the call.")
    created_at: Optional[datetime] = Field(default=None, description="When the approved build was made.")


class HistoryPage(BaseModel):
    """A page of a mod's history: its entries, and whether older ones remain («Ver más»)."""
    entries: list[Any]
    more: bool


# The notes shown next to each change of a comparison (T6).
COMPARE_NOTES = 2

# Entries per page of a mod's history (T3).
HISTORY_PAGE = 20


# A build of the other kind is queued or running (O8 B1, user-walk W6): by whether that one is a test.
BUILD_OTHER_KIND = {False: "A normal build is already in progress: wait for it to finish to build an unapproved one.",
                    True: "An unapproved build is already in progress: wait for it to finish to build a normal one."}


class ChangePreview(BaseModel):
    """What changes between two locks, with the changelog of each version that arrives."""
    changes: ChangeSet
    # Version id -> Markdown, or None if Modrinth has no text for it. Versions in `failed` are absent.
    changelogs: dict[str, Optional[str]]
    # Versions whose changelog could not be read (Modrinth down, or it does not know the version).
    failed: set[str]
    # Versions whose changelog was not fetched before the deadline: asking again may work.
    timed_out: set[str] = set()
    # Version id -> version number, for the ids in `changes`; an id without one is shown as itself.
    numbers: dict[str, str] = {}
    # Project id -> "down" or "branch" for the changed mods that go back or change branch (F27,
    # d-7985ee-322302); a mod that goes forward, or whose versions the catalog lacks, is absent.
    directions: dict[str, str] = {}
    # The changed mods that go forward (O8 B4's summary): the others are in `directions` or unknown.
    up: set[str] = set()
    # The changed mods whose new version is the pack's pin: a step back there is the pin's.
    pinned: set[str] = set()
    # Against a server only (F28, d-7985ee-83e764): the jars of its last scan, taken at `scanned_at`,
    # that the build does not explain, which stop a real update before it writes; None if none.
    unexplained: Optional[Unexplained] = None
    scanned_at: Optional[datetime] = None
    # Against a server only (batch C, C6): bridge label -> how many of the build's mods go on the
    # server through it, listed apart because only starting the server says whether they run.
    bridged: dict[str, int] = {}
    # Between two builds only (O8 B4): what changed in their requests, why each mod of the changes is
    # there (the newer side's; a removed one, the older's), and how many moved each way.
    request: list[RequestChange] = []
    reasons: dict[str, ChangeReason] = {}
    summary: Optional[ChangeSummary] = None
    # What the notes say (O8 tanda 2, T6): each build's verdict, and the newest notes of each arriving version.
    verdicts: dict[int, tuple[str, int]] = {}
    notes: dict[str, list[Any]] = {}
    # What the knowledge base says of the arriving side (O8 tanda 3), by project: confirmed entries, and
    # between two builds suspicions too (K-Q1). It only warns (D8).
    known: dict[str, list[KnownWarning]] = {}

    @property
    def downgrades(self) -> list[str]:
        return sorted(p for p, d in self.directions.items() if d == "down")


@dataclass
class PackPins:
    """What pinning an imported pack's versions did (O2), for the import's report."""
    # Pinned to the pack's version, in use.
    pinned: list[str] = field(default_factory=list)
    # Of those, the ones Modrinth does not mark for the pack: project id -> why.
    outside: dict[str, str] = field(default_factory=dict)
    # Offered only, on the card: another choice was in use, or the pack's version goes back.
    offered: list[str] = field(default_factory=list)
    # Left alone: someone pinned the mod while the import ran.
    kept: list[str] = field(default_factory=list)
    # Not written: every one of PIN_WRITE_TRIES writes met another write of the mod's record (contention, not
    # anyone's choice); the pack's version is neither in use nor offered, and importing again offers it.
    busy: list[str] = field(default_factory=list)


def _version_facts(found: ModrinthVersion) -> VersionFacts:
    """What tells whether a version comes after another (`direction`)."""
    return VersionFacts(published=found.date_published, game_versions=tuple(found.game_versions),
                        loaders=tuple(found.loaders))


def _with_origin(record: PinRecord, origin: PinOrigin, select: bool) -> PinRecord:
    """`record` with `origin` in place of the one of its source; in use if `select`, and otherwise the
    one in use stays, which server's included (review, 2026-10-22)."""
    origins = [origin if o.source == origin.source else o for o in record.origins]
    if not any(o.source == origin.source for o in record.origins):
        origins.append(origin)
    if select:
        return PinRecord(origins=origins, selected=origin.source, selected_key=origin.key, rev=record.rev)
    return PinRecord(origins=origins, selected=record.selected, selected_key=record.selected_key, rev=record.rev)


def _rev(bundle: ModpackBundle, project_id: str) -> int:
    """The revision of a mod's pin record as read: a record written from it carries it."""
    record = bundle.pin_origins.get(project_id)
    return record.rev if record is not None else 0


# After PIN_WRITE_TRIES writes, each meeting another write of the same mod's pin in between.
PIN_BUSY = "The pinned version of that mod changed in the meantime; try again"


def _confirm_hint(actor: Optional[Actor], intent: str, flag: str, action: str) -> str:
    """How a 409 that asks to confirm ends (T2 of d-7985ee-bba5b4): a session repeats with `flag`; a key never
    confirms a dangerous action (d-7985ee-a6964a), so «repeat with» would lead it into a 403 `dangerous_action`:
    it is told that a person does it in the panel."""
    if key_limited(actor):
        return f"An API key cannot confirm {action}: {intent[0].lower() + intent[1:]}, a person does it in the panel."
    return f"{intent}, repeat with {flag}=true."


# Who runs a floor, as `_floor_sources_of` names it for the panel's dialog, and as /v1's detail says it.
_USER_BUILD = re.compile(r"el build (.+)")
_USER_SERVER = re.compile(r"el servidor «(.+)»")


def _user_in_english(user: str) -> str:
    if (match := _USER_BUILD.fullmatch(user)) is not None:
        return f"build {match.group(1)}"
    if (match := _USER_SERVER.fullmatch(user)) is not None:
        return f"server {match.group(1)}"
    return user


NativeState = Literal["alcanza", "detrás", "otro canal"]


@dataclass(frozen=True)
class PinDowngrade:
    """A pin before the mod's floor (F27, d-7985ee-c62c61): the floor's version, the pin's, and what
    runs the floor ("el build 7", "el servidor «Survival»")."""
    project_id: str
    title: str
    floor_version: str
    floor_number: str
    pin_version: str
    pin_number: str
    used_by: list[str]

    @property
    def text(self) -> str:
        """The step back as /v1 says it, in English (d-7985ee-de70c6); `used_by` stays the panel's dialog's Spanish."""
        users = " and ".join(_user_in_english(user) for user in self.used_by)
        return (f"Downgrade: {self.title} {self.floor_number} → {self.pin_number}. "
                f"{users[:1].upper() + users[1:]} {'use' if len(self.used_by) > 1 else 'uses'} {self.floor_number}, "
                "published later. Downgrading a mod can break worlds and configs.")


@dataclass(frozen=True)
class ModRow:
    """One mod of a pack's list, with what its card shows (spec §1). Fields from the catalog fall
    back to empty when Modrinth does not have the project; the support flags are then None. The descriptions go in
    `Annotated`, so each field keeps its dataclass default (T13)."""
    project_id: Annotated[str, Field(description="The Modrinth project id.")]
    title: Annotated[str, Field(description="The mod's name; its project id when the catalog does not have it.")]
    icon_url: Annotated[Optional[str], Field(description="Its icon's URL; null when it has none.")]
    description: Annotated[str, Field(description="Its short description on Modrinth, third-party text to be read as "
                                      "data; empty when the catalog does not have it.")]
    downloads: Annotated[int, Field(description="Its downloads on Modrinth; 0 when the catalog does not have it.")]
    categories: Annotated[list[str], Field(description="Its Modrinth categories.")]
    loaders: Annotated[list[str], Field(description="The loaders some version of it runs on.")]
    game_versions: Annotated[list[str], Field(description="The Minecraft versions some version of it supports.")]
    # Whether the project runs on the pack's loader and Minecraft version; None if unknown.
    supports_loader: Annotated[Optional[bool], Field(description="Whether it runs on the modpack's loader; null when "
                                                     "not known.")]
    supports_version: Annotated[Optional[bool], Field(description="Whether it supports the modpack's Minecraft "
                                                      "version; null when not known.")]
    # "admin" or "pack"; None for a dependency.
    origin: Annotated[Optional[str], Field(description="How it was asked for, `pack` or `admin`; null for a "
                                           "dependency.")]
    # Titles of the projects that asked for it (the id when the catalog lacks one).
    required_by: Annotated[list[str], Field(description="The names of the mods that depend on it.")]
    # The entry's `server` ("include", "exclude", "admin"); None without a saved resolution.
    side: Annotated[Optional[str], Field(description="Whether it goes on the server: `include`, `exclude`, or "
                                         "`admin` while it waits for a decision; null without a saved resolution.")]
    # version_number in the latest build, and the newer one the last check found (never for a pin).
    build_version: Annotated[Optional[str], Field(description="Its version number in the latest build; null when "
                                                  "it is not in it.")]
    newer_version: Annotated[Optional[str], Field(description="A newer version number the last update check found; "
                                                  "null when none, and always for a pinned mod.")]
    pinned: Annotated[bool, Field(description="Whether it is pinned to a version.")]
    source_url: Annotated[Optional[str], Field(description="Where its source code is; null when not known.")] = None
    issues_url: Annotated[Optional[str], Field(description="Where to report its bugs; null when not known.")] = None
    # The ids of the projects in `required_by`, in its order: each name opens its card.
    requested_by: Annotated[list[str], Field(description="The Modrinth project ids of `required_by`, in the same "
                                             "order.")] = field(default_factory=list)
    # "beta" or "alpha" when the catalog's versions for the pack's Minecraft version and loader are
    # all outside the pack's channels: the most stable of them (see `outside_channel`).
    version_channel: Annotated[Optional[str], Field(description="When every version for the modpack's target is "
                                                    "outside its channels, the most stable of them, `beta` or "
                                                    "`alpha`; null otherwise.")] = None
    # When its pin is before the mod's floor (F27, d-7985ee-f43772): the floor's version number.
    pin_floor: Annotated[Optional[str], Field(description="When its pin is older than what is already installed, "
                                              "the installed version number; null otherwise.")] = None
    # What the row's pin select offers (A3, owner 2026-10-13): the catalog's versions for the pack's
    # target, newest first, at most PIN_OPTIONS and then the pinned one; None when the catalog has
    # no list for the project (the select points to the card).
    pin_options: Annotated[Optional[list["VersionOption"]], Field(description="The newest versions it can be pinned "
                                                                  "to, newest first, then the pinned one; null when "
                                                                  "the catalog has no list.")] = None
    # The pinned version's id, or None.
    pinned_version: Annotated[Optional[str], Field(description="The Modrinth version id it is pinned to; null when "
                                                   "not pinned.")] = None
    # The bridge it runs through (batch C), None when native.
    via: Annotated[Optional[str], Field(description="The bridge it runs through; null when it runs natively.")] = None
    # For a bridged mod, its native version: "alcanza" (caught up with the installed one: offered),
    # "detrás" (older), "otro canal" (only outside the pack's channels); None when there is none. The values are
    # data, in Spanish (d-7985ee-de70c6); the schema gives them as an enum (T9).
    native: Annotated[Optional[NativeState], Field(description="For a mod through a bridge, its native version: "
                                                   "`alcanza` (caught up, offered), `detrás` (older) or `otro canal` "
                                                   "(only outside the channels); null when there is none.")] = None
    # A bridged mod that goes on the server: «servidor: probar antes» (d-7985ee-98c52a).
    server_risky: Annotated[bool, Field(description="Whether it runs through a bridge on the server, to be tested "
                                        "first.")] = False
    # Where the pinned version came from (O2): each origin, the one in use first marked. Empty for a
    # mod with no pin; a pin stored before O2 shows one, «elegida a mano».
    pin_origins: Annotated[list["OriginRow"], Field(description="Where each candidate version of its pin came from; "
                                                    "empty when not pinned.")] = field(default_factory=list)
    # The last resolution took the imported pack's own version outside Modrinth's tags (O2).
    off_tags: Annotated[bool, Field(description="Whether the last resolution took the imported modpack's own version, "
                                    "which Modrinth does not list for the target.")] = False


@dataclass(frozen=True)
class OriginRow:
    """One origin of a mod's pin, as its card shows it (O2)."""
    source: Annotated[str, Field(description="Where the version came from: `pack`, `admin`, `resolution` or "
                                 "`server`.")]
    label: Annotated[str, Field(description="That source's name, in Spanish for people to read.")]
    version_id: Annotated[str, Field(description="The Modrinth version id.")]
    version_number: Annotated[Optional[str], Field(description="Its version number; null when not known.")]
    # Whether it passes the pack's validation; None when unknown.
    valid: Annotated[Optional[bool], Field(description="Whether it fits the modpack's Minecraft version, loader and "
                                           "channels; null when not checked.")]
    problem: Annotated[Optional[str], Field(description="Why it does not fit, in Spanish for people to read; null when "
                                            "it fits.")]
    # What named it: the imported pack and its version.
    named_by: Annotated[Optional[str], Field(description="What named it: the imported modpack and its version, or a "
                                             "server; null when nothing did.")]
    in_use: Annotated[bool, Field(description="Whether it is the version the modpack uses.")]
    # The server a «servidor» origin is from: one per linked server (2026-10-22).
    server_id: Annotated[Optional[str], Field(description="The `_id` of the server it came from; null for the other "
                                              "sources.")] = None


@dataclass
class ModList:
    rows: Annotated[list[ModRow], Field(description="Every mod of the modpack, dependencies included.")]
    resolution: Annotated[Optional[ModpackResolution], Field(description="The last saved resolution; null before the "
                                                             "first.")]
    stale: Annotated[bool, Field(description="Whether the modpack changed since that resolution.")]
    # Rows still without an icon after filling the catalog.
    icons_missing: Annotated[int, Field(description="How many rows still have no icon.")]
    # A title for every row and every project the resolution's suggestions and problems name (the
    # id when the catalog lacks it), from the same single fill: a page never fills twice.
    titles: Annotated[dict[str, str], Field(description="A name for every Modrinth project id the list names, its id "
                                            "when the catalog lacks it.")] = field(default_factory=dict)
    # The pinned projects no row shows (they left the pack and are not a dependency), in pin order:
    # listed apart so their pin can still be removed. `titles` names them.
    orphan_pins: Annotated[list[str], Field(description="Pinned Modrinth project ids that are no longer in the "
                                            "modpack, so their pin can still be removed.")] = field(
        default_factory=list)
    # The card of each project a problem is about that no row shows (an unresolvable dependency),
    # from the same fill: "Con problemas" shows every problem with its mod's card.
    problem_cards: Annotated[dict[str, ModRow], Field(description="A row for each project a problem names that no "
                                                      "row shows, by Modrinth project id.")] = field(
        default_factory=dict)
    # The mods moved to native that can still go back to the bridge: what is installed of them (the
    # build in force, the servers) still runs through it (review of batch C).
    via_back: Annotated[set[str], Field(description="Mods moved to their native versions that can still go back to "
                                        "the bridge, as the installed ones still run through it.")] = field(
        default_factory=set)


@dataclass
class VersionOption:
    version_id: Annotated[str, Field(description="The Modrinth version id.")]
    version_number: Annotated[str, Field(description="Its version number, for people to read.")]
    channel: Annotated[str, Field(description="Its channel: `release`, `beta` or `alpha`.")]
    published: Annotated[datetime, Field(description="When Modrinth published it; the Unix epoch when not known.")]


# How many of a project's catalog versions its page shows; "Cargar todas" asks Modrinth for the rest.
MOD_PAGE_VERSIONS = 50
# How many versions a mod's row offers to pin, besides the pinned one (A3, owner 2026-10-13).
PIN_OPTIONS = 15
# A pinned version the catalog does not have still gets an option, with no publication date.
_UNKNOWN_DATE = datetime.fromtimestamp(0, timezone.utc)


def pin_choices(versions: Iterable[ModrinthVersion | VersionBrief], game_version: str, loaders: Collection[str],
                channels: Collection[str]) -> list[VersionOption]:
    """The versions a project can be pinned to: listed, for this Minecraft version and one of these
    loaders, in these channels, newest first."""
    allowed = [v for v in versions if game_version in v.game_versions and set(loaders) & set(v.loaders)
               and v.version_type.value in channels and v.status.value == "listed"]
    allowed.sort(key=lambda v: v.date_published, reverse=True)
    return [VersionOption(version_id=v.version_id, version_number=v.version_number,
                          channel=v.version_type.value, published=v.date_published) for v in allowed]


def exception_channels(channel: Optional[str]) -> set[str]:
    """The channels a project's exception adds: its own and the more stable ones (as the resolver)."""
    limit = CHANNEL_RANK.get(channel or "", -1)
    return {name for name, rank in CHANNEL_RANK.items() if rank <= limit}


@dataclass(frozen=True)
class ProjectRemoval:
    """What removing a mod did (d-7985ee-881689): the pack's projects afterwards, the dependents the
    removal decided with (None when nothing could say), and what went with the mod, as stored the
    moment it went. The panel's notice reads these, never a second read that could contradict them."""
    projects: list[PackProject]
    dependents: Optional[list[str]]
    cleared: dict[str, Any]


@dataclass(frozen=True)
class ModUse:
    """A pack that uses a mod (spec §2, "dónde se usa"): as one of its projects (`origin` "admin" or
    "pack") or as a dependency its saved resolution brought in (`origin` None, `dependency_of` the
    titles of who asked for it), with the recommended and latest builds that include the mod, as
    (build number, version number); None when that build does not include it or there is none."""
    bundle_id: str
    bundle_name: str
    origin: Optional[str]
    dependency_of: list[str]
    recommended: Optional[tuple[int, str]]
    latest: Optional[tuple[int, str]]
    # The ids of the projects in `dependency_of`, in its order: each name opens its card.
    requested_by: list[str] = field(default_factory=list)
    # True when the pack's resolution has a problem about the mod (B4): a dependency it could not
    # give a version, for one.
    problem: bool = False


# What a bundle id looks like (a MongoDB ObjectId): anything else names no pack.
BUNDLE_ID = re.compile(r"[0-9a-fA-F]{24}")


@dataclass(frozen=True)
class PackMark:
    """The pack a mod's page was opened from (spec §2): its Minecraft version and loader, and whether
    the project, as the catalog has it, supports them."""
    bundle_id: str
    name: str
    game_version: str
    loader: str
    supports_version: bool
    supports_loader: bool
    version_channel: Optional[str] = None


@dataclass(frozen=True)
class ServerUse:
    """A server whose latest scan identified the mod; `version` is the version number, None when the
    catalog does not know the identified version."""
    server_id: str
    server_name: str
    version: Optional[str]
    scanned_at: datetime


@dataclass(frozen=True)
class VersionRow:
    version_id: str
    version_number: str
    channel: str
    published: datetime
    game_versions: list[str]
    loaders: list[str]


@dataclass
class ModPage:
    """What a mod's local page shows: the project, where it is used, and its versions from the
    catalog (newest first, at most MOD_PAGE_VERSIONS; `versions_partial` says they are only the ones
    fetched for the packs, not all of Modrinth's). `dependencies` are the projects its catalog versions
    require; `titles` names them and every other project the page names (the id when unknown)."""
    project: ModrinthProject
    uses: list[ModUse]
    servers: list[ServerUse]
    versions: list[VersionRow]
    versions_partial: bool
    titles: dict[str, str]
    dependencies: list[str] = field(default_factory=list)
    # The pack the page was opened from, with its version and loader marked; None without one.
    pack: Optional[PackMark] = None


@dataclass
class _ModLocal:
    """What MongoDB says about a project, read before asking Modrinth anything (mod_page)."""
    versions: list[ModrinthVersion]
    dependencies: list[str]
    bundles: list[ModpackBundle]
    # Bundle id -> the ids of the projects that asked for the mod, in the bundle's saved resolution.
    requested: dict[str, list[str]]
    # (bundle id, build number) -> version number of the mod in that build.
    in_builds: dict[tuple[str, int], str]
    # (server, scanned at, identified version id), by server name.
    servers: list[tuple[PterodactylServer, datetime, Optional[str]]]
    numbers: dict[str, str]
    # The bundles whose saved resolution has a problem about the mod (B4).
    problem: set[str] = field(default_factory=set)


def _related(project_id: str, local: _ModLocal, named: Sequence[str]) -> list[str]:
    """The other projects a mod's page names: its dependencies, who asked for it and `named`."""
    requesters = (r for ids in local.requested.values() for r in ids)
    return [i for i in dict.fromkeys([*local.dependencies, *requesters, *named]) if i != project_id]


def _version_row(version: ModrinthVersion) -> VersionRow:
    return VersionRow(version_id=version.version_id, version_number=version.version_number,
                      channel=version.version_type.value, published=version.date_published,
                      game_versions=list(version.game_versions), loaders=list(version.loaders))


def outside_channel(target: Target, project_type: str, versions: Sequence[ModrinthVersion]) -> Optional[str]:
    """The most stable channel among the versions that fit the pack (its Minecraft version and loader,
    listed) when none of them is in the pack's channels; None when one is, or when none fits: the
    catalog may simply not have them, and the card then keeps what the project says."""
    fitting = [v.version_type.value for v in versions if target.fits(candidate(v), project_type)]
    if not fitting or any(channel in target.channels for channel in fitting):
        return None
    return min(fitting, key=lambda channel: CHANNEL_RANK.get(channel, 99))


def _floor_sources_of(in_force: Optional[int], build: Optional[ModpackBuild],
                      linked: Iterable[tuple[str, Optional[ServerScan]]]) -> dict[str, dict[str, list[str]]]:
    """Who runs each version of each project, from the build in force (`in_force`, its number, and
    `build`) and the latest scan of each linked server (`linked`: its name and scan, or None):
    project id -> version id -> ["el build 7", "el servidor «Survival»"]. Pure."""
    seen: dict[str, dict[str, list[str]]] = {}
    if build is not None:
        for entry in build.lock.entries:
            seen.setdefault(entry.project_id, {}).setdefault(entry.version_id, []).append(f"el build {in_force}")
    for name, scan in linked:
        for file in scan.files if scan is not None else []:
            if file.project_id and file.version_id:
                users = seen.setdefault(file.project_id, {}).setdefault(file.version_id, [])
                if f"el servidor «{name}»" not in users:
                    users.append(f"el servidor «{name}»")
    return seen


def _floors_of(sources: Mapping[str, Mapping[str, list[str]]]) -> dict[str, list[str]]:
    """A mod never goes back (owner, 2026-10-12, d-7985ee-6dc34c): each project's versions in the
    build in force and in the last scan of every server linked to the pack (`_floor_sources_of`).
    Which of them is the floor (the newest that fits the target) the resolver decides, fetching
    through its usual path any version the catalog lacks."""
    return {project: sorted(versions) for project, versions in sources.items()}


class ModpackService():
    def __init__(self,
            modpackDB: ModpackDatabase,
            modrinthDB: ModrinthDatabase,
            modrinthAPI: ModrinthAPI,
            loaderAPI: LoaderMetaAPI,
            audit: AuditSink,
            notifier: Optional[NotificationSink] = None,
            pterodactylDB: Optional[PterodactylDatabase] = None,
            changelog_deadline: float = CHANGELOG_DEADLINE,
            icon_deadline: float = FILL_DEADLINE,
            clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
            jobDB: Optional[JobDatabase] = None,
            noteDB: Optional[NoteDatabase] = None,
            auditDB: Optional[AuditDatabase] = None,
            knowledgeDB: Optional[KnowledgeDatabase] = None,
            keys: Optional[ApiKeyService] = None,
            ) -> None:
        self.clock = clock
        # A build an API key queued runs as that key again (API keys task 8); without it, such a build fails.
        self.keys = keys
        # The knowledge base, for its warnings (O8 tanda 3): read only, never in `lock.problems` (D8, K1).
        self.knowledgeDB = knowledgeDB or KnowledgeDatabase()
        # The notes, for what the builds' list says of each build (O8 tanda 2, T5).
        self.noteDB = noteDB or NoteDatabase()
        # A mod's pin changes, removal and return, for its history (O8 tanda 2).
        self.auditDB = auditDB or AuditDatabase()
        self.jobDB = jobDB or JobDatabase()
        self.pterodactylDB = pterodactylDB or PterodactylDatabase()
        self.changelog_deadline = changelog_deadline
        self.icon_deadline = icon_deadline
        self.modpackDB = modpackDB
        self.modrinthDB = modrinthDB
        self.modrinthAPI = modrinthAPI
        self.loaderAPI = loaderAPI
        self.audit = audit
        self.notifier = notifier

    @key_area(Area.MODPACKS, "read")
    async def bundle_find(self, *, actor: Optional[Actor]) -> list[ModpackBundle]:
        """Every pack; for a key limited to some packs, only those (d-7985ee-167102)."""
        bundles = await self.modpackDB.bundle_find().to_list()
        packs = key_packs(actor)
        return bundles if packs is None else [b for b in bundles if str(b.id) in packs]

    @key_area(Area.MODPACKS, "read")
    async def bundle_page(self, *, actor: Optional[Actor], before: Optional[str] = None,
                          limit: int = DEFAULT_LIMIT) -> Page[ModpackBundle]:
        """A page of the packs, newest first (T12); for a key limited to some packs, a page of those only: the
        filter is the database's, so no page comes back short while more remain."""
        return await self.modpackDB.bundle_page(key_packs(actor), before, clamp(limit))

    @key_area(Area.MODPACKS, "edit", all_packs=True)
    async def bundle_create(self, bundle: ModpackBundle | ModpackBundleCreate, actor: Actor) -> ModpackBundle:
        """Create a pack; from `/v1` it arrives as the request's model and becomes a document only after the key's
        check (a document is the base's)."""
        if not isinstance(bundle, ModpackBundle):
            bundle = ModpackBundle(**bundle.model_dump())
        return await self._bundle_create(bundle, actor)

    async def _bundle_create(self, bundle: ModpackBundle, actor: Actor) -> ModpackBundle:
        """`bundle_create` without the key's check: for a service that checked its own (an import)."""
        created = await self.modpackDB.bundle_insert(bundle=bundle)
        await self.audit.record(actor, "bundle.create", _bundle(str(created.id)))
        return created

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def bundle_get(self, bundle_id: str, *, actor: Optional[Actor]) -> ModpackBundle:
        return await self.modpackDB.bundle_get(bundle_id=bundle_id)

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def bundle_update(self, bundle_id: str, patch: ModpackBundlePatch, actor: Actor,
                            confirm_downgrade: bool = False) -> ModpackBundle:
        """Change the fields sent, and the maps only at the keys sent (see ModpackBundlePatch).

        422, with nothing written, for a null on a field the bundle needs (it would no longer
        load) or a map key that is not a Modrinth id (it would become a nested key). A pin before
        its mod's floor is a DowngradeRefused (409), as in pin_set, unless `confirm_downgrade`
        (d-7985ee-0b9ebb). Each new pin passes «fijar»'s review too (`_pin_checked`, point 2 of
        d-7985ee-658aa9): a version of the mod's other way, or of a project that is neither the pack's
        nor its resolution's, is a 422 for everyone.

        An API key changes none of what is dangerous (d-7985ee-058658, a6964a, 658aa9): the loader, the
        Minecraft version, a loader version already set, the bridges, a mod that runs on a server made
        client-only, or a pin before its floor even confirmed. A 403 `dangerous_action` before anything
        is written, also for the safe fields sent with it.
        """
        sent = patch.model_dump(exclude_unset=True)
        for name in BUNDLE_NOT_NULL:
            if name in sent and sent[name] is None:
                raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{name}' cannot be empty")
        ids = [key for name in BUNDLE_KEYED_FIELDS for key in sent.get(name) or {}]
        for key in ids + list(sent.get("required_dependencies") or []):
            if not MODRINTH_ID.fullmatch(key):
                raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{key}' is not a Modrinth project id")
        new_pins = {p: v for p, v in (sent.get("pins") or {}).items() if v is not None}
        current = await self.modpackDB.bundle_get(bundle_id) \
            if key_limited(actor) or sent.get("secondary_loaders") or new_pins else None
        if current is not None and key_limited(actor):
            await self._refuse_dangerous_patch(current, sent, actor)
        if sent.get("secondary_loaders"):
            # Only the bridges of the pack's loader (batch C, d-7985ee-a8d395); one that does not
            # cover its Minecraft version is kept and has no effect until it does.
            assert current is not None
            loader = str((patch.loader or current.loader).value)
            known = {b.key for b in BRIDGES if b.host == loader}
            unknown = [k for k in sent["secondary_loaders"] if k not in known]
            if unknown:
                raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{unknown[0]}' is not a bridge for {loader}")
        if new_pins:
            assert current is not None
            for project_id, version_id in sorted(new_pins.items()):
                await self._pin_checked(current, project_id, version_id, confirm_downgrade, downgrade=False)
            # A session that confirms needs no floor; a key's confirmation is asked what it confirms.
            downgrades = await self.pin_downgrades(current, new_pins) if not confirm_downgrade or key_limited(actor) else {}
            if downgrades and confirm_downgrade:
                key_dangerous(actor, "pin a mod below the version in use (" +
                              "; ".join(f"{d.title} {d.floor_number} → {d.pin_number}" for _, d in sorted(downgrades.items()))
                              + ")")
            elif downgrades:
                first = downgrades[sorted(downgrades)[0]]
                raise DowngradeRefused(" ".join(d.text for _, d in sorted(downgrades.items())) + " " +
                                       _confirm_hint(actor, "To pin them anyway", "confirm_downgrade",
                                                     "a downgrade"), first,
                                       [d for _, d in sorted(downgrades.items())])
        updated = await self.modpackDB.bundle_update(bundle_id=bundle_id, patch=patch)
        await self.audit.record(actor, "bundle.update", _bundle(bundle_id))
        return updated

    async def _refuse_dangerous_patch(self, bundle: ModpackBundle, sent: Mapping[str, Any], actor: Actor) -> None:
        """The fields of a pack's PATCH that no key changes (d-7985ee-058658, a6964a, 658aa9): the loader and the
        Minecraft version (sending the value it has is no change), a loader version that already had one (setting
        the first is open), the bridges, and a mod the build in force or a linked server runs made client-only."""
        if "loader" in sent and str(getattr(sent["loader"], "value", sent["loader"])) != str(bundle.loader.value):
            key_dangerous(actor, "change the loader of an existing modpack")
        if "version" in sent and sent["version"] != bundle.version:
            key_dangerous(actor, "change the Minecraft version of an existing modpack")
        if "loader_version" in sent and bundle.loader_version and sent["loader_version"] != bundle.loader_version:
            key_dangerous(actor, "change a loader version that is already set")
        if "secondary_loaders" in sent and set(sent["secondary_loaders"] or ()) != set(bundle.secondary_loaders):
            key_dangerous(actor, "add or remove a bridge (secondary_loaders)")
        await self._refuse_client_only(bundle, {p: v for p, v in (sent.get("server_decisions") or {}).items()
                                                if v is not None}, actor)

    async def _refuse_client_only(self, bundle: ModpackBundle, decisions: Mapping[str, bool], actor: Actor) -> None:
        """403 for a key that makes client-only a mod the build in force or a linked server runs (point 3 of
        d-7985ee-658aa9: a content mod that stops loading takes its blocks out of the world). Deciding a mod never
        built, or keeping one on the server, is open. The floors' sources are read only for a key."""
        leaving = [p for p, server in decisions.items() if not server and bundle.server_decisions.get(p) is not False]
        if not key_limited(actor) or not leaving:
            return
        running = sorted(set(leaving) & set(await self._floor_sources(bundle)))
        if running:
            key_dangerous(actor, "make client-only a mod the build in force or a linked server runs (" +
                          ", ".join(running) + ")")

    async def _refuse_removal(self, bundle: ModpackBundle, removed: Iterable[str], actor: Actor) -> None:
        """403 for a key that removes a mod the build in force or a linked server runs, or a mod of an active bridge
        (the bridge or a companion: «quitar un puente», point 4 of d-7985ee-658aa9 and A3). Removing a mod never
        built is open. Read only for a key."""
        gone = set(removed)
        if not key_limited(actor) or not gone:
            return
        loader = str(bundle.loader.value)
        bridged = {c for key in bundle.secondary_loaders if (b := find_bridge(key, loader, bundle.version)) is not None
                   for c, _ in companions(b, bundle.version)}
        refused = sorted(gone & (bridged | set(await self._floor_sources(bundle))))
        if refused:
            key_dangerous(actor, "remove a mod the build in force or a linked server runs, or one of an active "
                                 "bridge (" + ", ".join(refused) + ")")

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def bundle_replacement_delete(self, bundle_id: str, project_id: str, actor: Actor) -> ModpackBundle:
        """Remove the pack's own replacement rule for one mod; the global rule, if any, applies
        again. 422 for an id that is not a Modrinth id, 404 if the pack has no rule for it."""
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth project id")
        updated = await self.modpackDB.bundle_replacement_unset(bundle_id, project_id)
        await self.audit.record(actor, "bundle.replacement.delete", _bundle(bundle_id), {"project_id": project_id})
        return updated

    async def decision_set(self, bundle_id: str, project_id: str, server: bool, actor: Actor) -> ModpackBundle:
        """Decide whether one mod goes on the server; only that decision changes, atomically.
        422 for an id that is not a Modrinth project id: it would become a nested key."""
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth project id")
        if key_limited(actor) and not server:
            await self._refuse_client_only(await self.modpackDB.bundle_get(bundle_id), {project_id: server}, actor)
        updated = await self.modpackDB.bundle_decision_set(bundle_id, project_id, server)
        await self.audit.record(actor, "bundle.decision", _bundle(bundle_id),
                                {"project_id": project_id, "server": server})
        return updated

    async def decisions_set(self, bundle_id: str, decisions: dict[str, bool], actor: Actor) -> ModpackBundle:
        """Decide several mods at once, in one atomic write. 422 if there is none or any id is not a
        Modrinth project id: every id is checked first, so nothing is written for a bad batch."""
        if not decisions:
            raise HTTP_422_UNPROCESSABLE_ENTITY("There is no decision to save")
        if len(decisions) > MAX_DECISIONS:
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"Too many decisions at once (at most {MAX_DECISIONS})")
        for project_id in decisions:
            if not MODRINTH_ID.fullmatch(project_id):
                raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth project id")
        if key_limited(actor) and not all(decisions.values()):
            await self._refuse_client_only(await self.modpackDB.bundle_get(bundle_id), decisions, actor)
        updated = await self.modpackDB.bundle_decisions_set(bundle_id, decisions)
        await self.audit.record(actor, "bundle.decision", _bundle(bundle_id), {"decisions": decisions})
        return updated

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def pin_set(self, bundle_id: str, project_id: str, version_id: str, actor: Actor,
                      confirm_downgrade: bool = False) -> ModpackBundle:
        """Pin one mod of the bundle to a version, atomically; only that pin changes.

        A dependency can be pinned too ("Usar la beta" on its card): a project the pack's last saved
        resolution names, as an entry or as a problem.

        422 for an id that is not a Modrinth id (it would become a nested key), a project that is
        neither the bundle's nor one its last resolution names, or a version that is not of that
        project: the catalog is asked first, Modrinth if the catalog does not have it. A version
        before the mod's floor is a DowngradeRefused (409) unless `confirm_downgrade` (F27,
        d-7985ee-c62c61); the event then says it goes back. A version of the other way (native for a
        mod installed through a bridge, or bridged for a native one) is a 422: changing a mod's way asks
        first (d-7985ee-7e602f). Nothing is written for a refused pin.
        """
        for value in (project_id, version_id):
            if not MODRINTH_ID.fullmatch(value):
                raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{value}' is not a Modrinth id")
        bundle = await self.modpackDB.bundle_get(bundle_id)
        found, downgrade = await self._pin_checked(bundle, project_id, version_id, confirm_downgrade, actor=actor)
        if downgrade is not None:
            # Confirmed going back: never a key's (d-7985ee-a6964a; N7 of the inventory).
            key_dangerous(actor, f"pin a mod below the version in use ({downgrade.title} {downgrade.floor_number} → "
                                 f"{downgrade.pin_number})")
        previous = bundle.pins.get(project_id)
        for _ in range(PIN_WRITE_TRIES):
            record = bundle.pin_origins.get(project_id)
            if record is None:
                # Only while it still has none: an import or a scan may have stored one meanwhile.
                if await self.modpackDB.bundle_pin_set_unrecorded(bundle_id, project_id, version_id):
                    updated = await self.modpackDB.bundle_get(bundle_id)
                    break
                bundle = await self.modpackDB.bundle_get(bundle_id)
                continue
            # A mod with origins (O2): the admin's version becomes its «elegida a mano» origin, in use.
            problem = version_problem(candidate(found), self._target(bundle), bundle.channel_exceptions.get(project_id))
            record = _with_origin(record, PinOrigin(
                source=PinSource.admin, version_id=version_id, version_number=found.version_number,
                valid=problem is None, problem=problem, at=self.clock()), select=True)
            written = await self.modpackDB.bundle_pin_record_set(bundle_id, project_id, record, version_id)
            bundle = await self.modpackDB.bundle_get(bundle_id)
            if written:
                updated = bundle
                break
        else:
            raise HTTP_409_CONFLICT(PIN_BUSY)
        # Where it came from too (O8 tanda 2, user-walk N4): the mod's history reads it.
        details: dict[str, Any] = {"project_id": project_id, "version_id": version_id, "from_version_id": previous}
        if downgrade is not None:
            details["downgrade"] = {"from": downgrade.floor_number, "to": downgrade.pin_number}
        await self.audit.record(actor, "bundle.pin", _bundle(bundle_id), details)
        return updated

    @staticmethod
    def _target(bundle: ModpackBundle) -> Target:
        return pack_target(bundle)

    async def pin_origin_select(self, bundle_id: str, project_id: str, source: PinSource, actor: Actor,
                                confirm_downgrade: bool = False, server_id: Optional[str] = None) -> ModpackBundle:
        """
        Put one of a pinned mod's origins in use (O2), from its card: the pack's version, the one
        chosen by hand, a server's, or «resolución» (unpinned: the resolver chooses freely, never
        going back). The same checks as pin_set: a version before the mod's floor is a
        DowngradeRefused (409) unless `confirm_downgrade` (going back is only ever this explicit
        choice, d-7985ee-6dc34c), and one of the other way is a 422. 422 too for an origin the mod
        does not have. Only that mod's pin and origins change, in one write. A server's origin is
        named by `server_id` too, one per linked server (2026-10-22); without it, the first.
        """
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth id")
        for _ in range(PIN_WRITE_TRIES):
            bundle = await self.modpackDB.bundle_get(bundle_id)
            view = pin_view(bundle, project_id)
            if view is None:
                raise HTTP_422_UNPROCESSABLE_ENTITY("That mod has no pinned version with origins")
            stored = [o for o in view.origins if o.source != PinSource.resolution]
            details: dict[str, Any] = {"project_id": project_id, "origin": source.value,
                                       "from_version_id": bundle.pins.get(project_id)}
            rev = _rev(bundle, project_id)
            if source == PinSource.resolution:
                written = await self.modpackDB.bundle_pin_record_set(
                    bundle_id, project_id, PinRecord(origins=stored, selected=PinSource.resolution, rev=rev), None)
                details["version_id"] = None
            else:
                chosen = view.by_key(f"{source.value}:{server_id}") if server_id is not None else view.origin(source)
                if chosen is None:
                    raise HTTP_422_UNPROCESSABLE_ENTITY(f"That mod has no {source.value} origin version")
                _, downgrade = await self._pin_checked(bundle, project_id, chosen.version_id, confirm_downgrade,
                                                       actor=actor)
                if downgrade is not None:
                    # No /v1 route reaches it (inventory §8): defence in depth, as pin_set.
                    key_dangerous(actor, f"pin a mod below the version in use ({downgrade.title} "
                                         f"{downgrade.floor_number} → {downgrade.pin_number})")
                written =await self.modpackDB.bundle_pin_record_set(
                    bundle_id, project_id, PinRecord(origins=stored, selected=source, selected_key=chosen.key, rev=rev),
                    chosen.version_id)
                details["version_id"] = chosen.version_id
                if chosen.server_id is not None:
                    details["server_id"] = chosen.server_id
                if downgrade is not None:
                    details["downgrade"] = {"from": downgrade.floor_number, "to": downgrade.pin_number}
            if written:
                break
        else:
            raise HTTP_409_CONFLICT(PIN_BUSY)
        await self.audit.record(actor, "bundle.pin", _bundle(bundle_id), details)
        return await self.modpackDB.bundle_get(bundle_id)

    async def pins_from_pack(self, bundle_id: str, versions: Mapping[str, ModrinthVersion], label: str,
                             actor: Actor) -> PackPins:
        """
        Pin each mod of an imported pack to the pack's own version (O2): its «versión del modpack»
        origin, checked as the resolver checks the pack (`version_problem`) and kept with that
        result. A version that does not pass is still used, and marked. It is put in use only where
        nothing else was chosen (no pin, or the pack's version already in use) and only where it is
        known not to go back (d-7985ee-6dc34c, `import_is_safe`): elsewhere it is only offered on the
        mod's card. A pin someone sets meanwhile is left alone. `versions` must be keyed by plain
        Modrinth ids.
        """
        bundle = await self.modpackDB.bundle_get(bundle_id)
        target = self._target(bundle)
        wanted = {p: v for p, v in versions.items() if MODRINTH_ID.fullmatch(p)}
        unsafe = await self._import_unsafe(bundle, wanted)
        result = PackPins()
        for project_id, version in wanted.items():
            problem = version_problem(candidate(version), target, bundle.channel_exceptions.get(project_id))
            origin = PinOrigin(source=PinSource.pack, version_id=version.version_id,
                               version_number=version.version_number, valid=problem is None, problem=problem,
                               label=label, at=self.clock())
            pinned = bundle.pins.get(project_id)
            for _ in range(PIN_WRITE_TRIES):
                base = bundle.pin_origins.get(project_id)
                if base is None and pinned is not None:
                    # A pin stored before O2 is the admin's: kept, and in use.
                    base = PinRecord(origins=[PinOrigin(source=PinSource.admin, version_id=pinned)], selected=PinSource.admin)
                selects = import_selects(pin_view(bundle, project_id), safe=project_id not in unsafe)
                if selects:
                    record = _with_origin(base or PinRecord(), origin, select=True)
                    written = await self.modpackDB.bundle_pin_record_set(bundle_id, project_id, record, version.version_id,
                                                                         when_pin=pinned)
                else:
                    record = _with_origin(base or PinRecord(selected=PinSource.resolution), origin, select=False)
                    written = await self.modpackDB.bundle_pin_record_set(bundle_id, project_id, record, pinned,
                                                                         when_pin=pinned)
                if written:
                    break
                bundle = await self.modpackDB.bundle_get(bundle_id)
                if bundle.pins.get(project_id) != pinned:
                    # A pin someone set meanwhile is left alone.
                    result.kept.append(project_id)
                    break
                # Only its record changed (a scan's origin): written again, from a fresh read.
            else:
                # Every try met another write of its record: not written, and nobody's choice either.
                result.busy.append(project_id)
            if not written:
                continue
            if selects:
                result.pinned.append(project_id)
                if problem is not None:
                    result.outside[project_id] = problem
            else:
                result.offered.append(project_id)
        if result.pinned or result.offered or result.busy:
            await self.audit.record(actor, "bundle.pin.import", _bundle(bundle_id),
                                    {"source": label, "pinned": len(result.pinned), "outside": sorted(result.outside),
                                     "offered": result.offered, **({"busy": result.busy} if result.busy else {})})
        return result

    async def _pin_checked(self, bundle: ModpackBundle, project_id: str, version_id: str,
                           confirm_downgrade: bool, downgrade: bool = True, actor: Optional[Actor] = None
                           ) -> tuple[ModrinthVersion, Optional[PinDowngrade]]:
        """pin_set's checks, for any way of pinning: the project is the pack's or its resolution's,
        the version is that project's and keeps its way, and a step back needs `confirm_downgrade`
        (refused to a key with where it is done instead: T2 of d-7985ee-bba5b4).
        Without `downgrade`, the step back is left to the caller (the PATCH asks it of all its pins at once)."""
        if project_id not in {p.project_id for p in bundle.projects} and not await self._resolution_names(bundle, project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY("That project is neither in the modpack nor one of its dependencies")
        found = await self._version(version_id)
        if found is None or found.project_id != project_id:
            raise HTTP_422_UNPROCESSABLE_ENTITY("The version does not belong to that project")
        saved = await self.modpackDB.resolution_get(bundle.id) if bundle.id is not None else None
        installed = next((e for e in saved.lock.entries if e.project_id == project_id), None) if saved else None
        if installed is not None:
            loader = str(bundle.loader.value)
            native = bool(set(found.loaders) & Target(game_version=bundle.version, loader=loader,
                                                      channels=frozenset(bundle.channels)).loaders(installed.project_type))
            bridged = not native and any(b.guest in found.loaders for b in BRIDGES if b.host == loader)
            if (installed.via is not None and native) or (installed.via is None and bridged):
                # A pin never changes a mod's way (final review, d-7985ee-7e602f): that asks first.
                raise HTTP_422_UNPROCESSABLE_ENTITY(
                    "That version changes the mod's way (native or through the bridge): that is done by moving the mod to "
                    "native or back to the bridge, which asks to confirm")
        if not downgrade:
            return found, None
        back = (await self.pin_downgrades(bundle, {project_id: version_id})).get(project_id)
        if back is not None and not confirm_downgrade:
            # The panel asks with its dialog and /v1's description names the flag; a key is told where it is done.
            hint = " " + _confirm_hint(actor, "To pin it anyway", "confirm_downgrade", "a downgrade") \
                if key_limited(actor) else ""
            raise DowngradeRefused(back.text + hint, back)
        return found, back

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def via_set(self, bundle_id: str, project_id: str, native: bool, actor: Actor,
                      confirm: bool = False) -> ModpackBundle:
        """Move a mod to its native versions (`native`) or back to the bridge's (batch C,
        d-7985ee-8e5f9e). Changing a mod's way does not always work (its config or the world's data
        may not carry over): without `confirm` it is a ViaChangeRefused (409) that describes the
        change, and nothing is written (d-7985ee-7e602f). Back to the bridge is a 422 once the build in
        force or a server runs its native version (review of batch C). Audited as `bundle.via`.
        An API key never confirms it (d-7985ee-a6964a): a 403 `dangerous_action`; unconfirmed, the same 409."""
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth id")
        if confirm:
            key_dangerous(actor, f"change the way of {project_id} ({'to native' if native else 'back to the bridge'})")
        bundle = await self.modpackDB.bundle_get(bundle_id)
        if not native and await self._installed_native(bundle, [project_id]):
            raise HTTP_422_UNPROCESSABLE_ENTITY(
                "That mod is already installed in its native version: it does not go back to the bridge "
                "(that would be another change of way)")
        if not confirm:
            stored = await self.modrinthDB.project_find_by_modrinth_id([project_id])
            title = stored[0].title if stored else project_id
            loader = str(bundle.loader.value)
            active = next((b.label for b in BRIDGES if b.host == loader and b.key in bundle.secondary_loaders), None)
            # The change as the panel's dialog says it (`change`, Spanish) and as /v1's detail says it (English).
            label = active or "el puente"
            way = (f"vía {label} → nativa ({loader})", f"nativa → vía {label}")[0 if native else 1]
            through = f"through {active}" if active else "through the bridge"
            way_en = (f"{through} → native ({loader})", f"native → {through}")[0 if native else 1]
            raise ViaChangeRefused(
                f"{title}: {way_en}. {VIA_RISK_EN} " + _confirm_hint(actor, "To do it anyway", "confirm_via",
                                                                     "a change of way"), project_id=project_id,
                title=title, to_native=native, change=f"{title}: {way}")
        updated = await self.modpackDB.bundle_native_only_set(bundle_id, project_id, native)
        await self.audit.record(actor, "bundle.via", _bundle(bundle_id),
                                {"project_id": project_id, "to": "nativa" if native else "puente"})
        return updated

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def required_dependency_set(self, bundle_id: str, project_id: str, required: bool,
                                      actor: Actor) -> ModpackBundle:
        """Require one dependency even where it exists for no loader the pack accepts (`required`), or
        omit it again (d-7985ee-91fca5, i-7985ee-fdbb5b): the panel's «Exigirla» and «Volver a omitirla».
        Only that id changes, on the stored list: unlike a `bundle_update` built from a list read before,
        a change made meanwhile is kept. The same permission as `bundle_update`, which sets the whole list.
        422 for an id that is not a Modrinth id; audited as `bundle.update`."""
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth project id")
        updated = await self.modpackDB.bundle_required_dependency_set(bundle_id, project_id, required)
        await self.audit.record(actor, "bundle.update", _bundle(bundle_id),
                                {"project_id": project_id, "required_dependency": required})
        return updated

    async def channel_exception_set(self, bundle_id: str, project_id: str, channel: str, actor: Actor) -> ModpackBundle:
        """Let one project also take versions of `channel` ("beta" or "alpha") while none of its
        versions fits in the pack's channels ("Usar la beta"); only that key changes, atomically.

        422 for an id that is not a Modrinth id, another channel, or a project that is neither the
        bundle's nor one its last resolution names, as pin_set. Nothing is written for a refusal.
        """
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth id")
        if channel not in EXCEPTION_CHANNELS:
            raise HTTP_422_UNPROCESSABLE_ENTITY("Only beta or alpha can be accepted for a mod")
        bundle = await self.modpackDB.bundle_get(bundle_id)
        if project_id not in {p.project_id for p in bundle.projects} and not await self._resolution_names(bundle, project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY("That project is neither in the modpack nor one of its dependencies")
        updated = await self.modpackDB.bundle_channel_exception_set(bundle_id, project_id, channel)
        await self.audit.record(actor, "bundle.channel_exception", _bundle(bundle_id),
                                {"project_id": project_id, "channel": channel})
        return updated

    async def channel_exception_unset(self, bundle_id: str, project_id: str, actor: Actor) -> ModpackBundle:
        """Remove one project's channel exception. 422 for an id that is not a Modrinth id."""
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth id")
        updated = await self.modpackDB.bundle_channel_exception_unset(bundle_id, project_id)
        await self.audit.record(actor, "bundle.channel_exception.delete", _bundle(bundle_id), {"project_id": project_id})
        return updated

    async def _resolution_names(self, bundle: ModpackBundle, project_id: str) -> bool:
        """Whether the bundle's last saved resolution names the project, as an entry or a problem."""
        saved = await self.modpackDB.resolution_get(bundle.id) if bundle.id is not None else None
        if saved is None:
            return False
        return any(e.project_id == project_id for e in saved.lock.entries) \
            or any(p.project_id == project_id for p in saved.lock.problems)

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def pin_unset(self, bundle_id: str, project_id: str, actor: Actor) -> ModpackBundle:
        """Remove the pin of one mod; only that pin changes. 422 for an id that is not a Modrinth id."""
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth id")
        for _ in range(PIN_WRITE_TRIES):
            bundle = await self.modpackDB.bundle_get(bundle_id)
            previous = bundle.pins.get(project_id)
            view = pin_view(bundle, project_id) if project_id in bundle.pin_origins else None
            if view is None:
                if await self.modpackDB.bundle_pin_set_unrecorded(bundle_id, project_id, None):
                    updated = await self.modpackDB.bundle_get(bundle_id)
                    break
                continue
            # With origins (O2), unpinning is «resolución» in use; the other origins stay on offer.
            if await self.modpackDB.bundle_pin_record_set(bundle_id, project_id, PinRecord(
                    origins=[o for o in view.origins if o.source != PinSource.resolution], selected=PinSource.resolution,
                    rev=_rev(bundle, project_id)), None):
                updated = await self.modpackDB.bundle_get(bundle_id)
                break
        else:
            raise HTTP_409_CONFLICT(PIN_BUSY)
        await self.audit.record(actor, "bundle.pin", _bundle(bundle_id),
                                {"project_id": project_id, "version_id": None, "from_version_id": previous})
        return updated

    async def _version_project(self, version_id: str) -> Optional[str]:
        """The project a version belongs to: from the catalog, else from Modrinth (which does not
        know it: None)."""
        found = await self._version(version_id)
        return found.project_id if found is not None else None

    async def _version(self, version_id: str) -> Optional[ModrinthVersion]:
        """A version from the catalog, else from Modrinth; None when Modrinth does not know it."""
        stored = await self.modrinthDB.version_find_by_version_id(version_id)
        if stored is not None:
            return stored
        try:
            return await self.modrinthAPI.version_get(version_id)
        except HTTPException as error:
            if error.status_code == 404:
                return None
            raise

    # Content (i-7985ee-063a3a).

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def project_find(self, bundle_id: str, *, actor: Optional[Actor]) -> list[PackProject]:
        return (await self.modpackDB.bundle_get(bundle_id)).projects

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def project_add(self, bundle_id: str, refs: list[str], origin: ProjectOrigin, actor: Actor) -> list[PackProject]:
        """
        Add Modrinth projects to a bundle, by slug or id, marked with their origin.

        All or nothing: a reference Modrinth does not know refuses the whole request.

        :param refs: Modrinth slugs or project ids.
        :param origin: Whether the pack brings them or the admin adds them.
        :return: The bundle's projects afterwards.
        """
        bundle = await self.modpackDB.bundle_get(bundle_id)
        projects = await self._modrinth_projects(refs)
        # Only an add by hand (review of the minors): what a pack brings enters, as a conflict.
        for found in projects if origin == ProjectOrigin.admin else []:
            await self._refuse_replaced(bundle, found)
        added = await self.modpackDB.bundle_projects_add(
            bundle_id, [PackProject(project_id=p.project_id, origin=origin) for p in projects])
        # By id too: a mod's history finds its return (O8 tanda 2).
        await self.audit.record(actor, "bundle.project.add", _bundle(bundle_id),
                                {"refs": list(refs), "origin": origin.value, "project_ids": [p.project_id for p in added]})
        return added

    async def _installed_native(self, bundle: ModpackBundle, project_ids: Iterable[str],
                                sources: Optional[dict[str, dict[str, list[str]]]] = None) -> set[str]:
        """Of these projects, those that the build in force or a linked server already runs in a native
        version: going back to the bridge would be a change of way the resolution never makes (review
        of batch C). Only MongoDB is read; a version the catalog lacks may be native, so it counts as
        one (it fails closed). `sources`, when the caller already read them (`_floor_sources`)."""
        wanted = set(project_ids)
        if not wanted:
            return set()
        read = sources if sources is not None else await self._floor_sources(bundle)
        installed = {p: versions for p, versions in read.items() if p in wanted}
        found = {v.version_id: v for v in await self.modrinthDB.version_find_by_version_ids(
            sorted({v for versions in installed.values() for v in versions}))}
        native = Target(game_version=bundle.version, loader=str(bundle.loader.value)).loaders("mod")
        return {p for p, versions in installed.items()
                if any(v not in found or native & set(found[v].loaders) for v in versions)}

    async def _refuse_replaced(self, bundle: ModpackBundle, found: ModrinthProject) -> None:
        """A project an active bridge replaces (Fabric API with Connector, d-7985ee-d7fcae) would only
        end in a conflict: a 422 that names what goes in its place (review of batch C)."""
        loader = str(bundle.loader.value)
        for key in bundle.secondary_loaders:
            active = find_bridge(key, loader, bundle.version)
            replacement = REPLACES.get(key, {}).get(found.project_id) if active is not None else None
            if active is not None and replacement is not None:
                named = await self.modrinthDB.project_find_by_modrinth_id([replacement])
                title = named[0].title if named else (await self._modrinth_projects([replacement]))[0].title
                raise HTTP_422_UNPROCESSABLE_ENTITY(
                    f"With {active.label}, {found.title} is replaced by {title}: add that one instead")

    async def bridge_companions_missing(self, bundle_id: str, project_id: str) -> list[tuple[str, str]]:
        """For a project that only fits through an active bridge, the bridge's mods (the bridge and
        its companions, spec §1) the pack lacks as projects, as (project id, title), in the table's
        order: what the add asks to confirm before it enters (C4, d-7985ee-56a529). Empty when the
        project runs natively, is already in the pack, or the pack has no bridge on (then Modrinth is
        not asked at all). The project resolves alone, with the pack's target, floors and rules, so
        its way is the one the resolution would take (native first, C3). `project_id` may be a slug.
        Writes only the catalog (what it fetched); adds nothing. Up to RESOLVE_ROUNDS of Modrinth
        calls: the catalog job's work (O6); a request asks `bridge_companions_now`."""
        return await self._bridge_companions(bundle_id, project_id, local_only=False)

    async def bridge_companions_now(self, bundle_id: str, project_id: str, actor: Actor) -> list[tuple[str, str]]:
        """
        `bridge_companions_missing` inside a request (O6, owner 2026-10-21): the project's way is
        resolved from the catalog only. When the catalog lacks what it takes, the pack's catalog job
        is queued with the project as a candidate (or the queued one takes it) and CatalogPending
        names it: asking again once it ends answers. Fetching the project itself, and the titles of
        the companions, are one batch call each, as any add.
        """
        try:
            return await self._bridge_companions(bundle_id, project_id, local_only=True)
        except _NeedsModrinth:
            stored = await self.modrinthDB.project_find_by_modrinth_id([project_id])
            candidate = stored[0].project_id if stored else project_id
            job = await self._catalog_job(bundle_id, actor, force=False, candidates=[candidate])
            raise CatalogPending(job, BRIDGE_PENDING)

    async def _bridge_companions(self, bundle_id: str, project_id: str, local_only: bool) -> list[tuple[str, str]]:
        bundle = await self.modpackDB.bundle_get(bundle_id)
        request = await self._request(bundle)
        if not request.target.bridges:
            return []
        stored = await self.modrinthDB.project_find_by_modrinth_id([project_id])
        found = stored[0] if stored else (await self._modrinth_projects([project_id]))[0]
        owned = {p.project_id for p in bundle.projects}
        if found.project_id in owned:
            return []
        await self._refuse_replaced(bundle, found)
        game_version = request.target.game_version
        # The bridge itself or one of its companions («Agregar el puente»): the rest of its mods.
        used = next((b for b in request.target._active_bridges()
                     if found.project_id in {c for c, _ in companions(b, game_version)}), None)
        if used is None:
            alone = request.model_copy(update={"projects": [found.project_id],
                                               "origins": {found.project_id: ProjectOrigin.admin.value}})
            lock = await self._resolve(alone, local_only=local_only)
            way = next((e.via for e in lock.entries if e.project_id == found.project_id), None)
            used = find_bridge(way, request.target.loader, game_version) if way else None
        if used is None:
            return []
        missing = [c for c, _ in companions(used, game_version) if c not in owned and c != found.project_id]
        known = {p.project_id: p.title for p in await self.modrinthDB.project_find_by_modrinth_id(missing)}
        lacking = [c for c in missing if c not in known]
        known |= {p.project_id: p.title for p in await self._projects_fetch(lacking)} if lacking else {}
        return [(c, known.get(c, c)) for c in missing]

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def pack_replace(self, bundle_id: str, refs: list[str], actor: Actor) -> list[PackProject]:
        """
        Replace what the pack brings with `refs`; what the admin added stays (d-7985ee-b15dd4).

        :return: The bundle's projects afterwards.
        """
        return await self._pack_replace(bundle_id, refs, actor)

    async def _pack_replace(self, bundle_id: str, refs: list[str], actor: Actor) -> list[PackProject]:
        """`pack_replace` without the key's area: for a service that checked its own (an import, with Import ·
        edit and the pack's scope), so importing never asks for Modpacks · edit. What a key may not remove
        (`_refuse_removal`) is refused here, so by any way in, before the write."""
        bundle = await self.modpackDB.bundle_get(bundle_id)
        projects = await self._modrinth_projects(refs)
        kept = {p.project_id for p in projects}
        await self._refuse_removal(bundle, [p.project_id for p in bundle.projects
                                            if p.origin == ProjectOrigin.pack and p.project_id not in kept], actor)
        replaced = await self.modpackDB.bundle_pack_replace(
            bundle_id, [PackProject(project_id=p.project_id, origin=ProjectOrigin.pack) for p in projects])
        await self.audit.record(actor, "bundle.project.replace", _bundle(bundle_id), {"refs": list(refs)})
        return replaced

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def project_remove(self, bundle_id: str, project_id: str, actor: Actor) -> ProjectRemoval:
        """Remove a project from the pack. Its pin, server decision and channel exception go with it,
        in the same write, unless the last saved resolution brings it as a dependency of another mod;
        without a saved resolution they stay, since nothing says nobody needs it (d-7985ee-881689).
        The resolution is read once: the answer carries the dependents it decided with, for the
        panel's notice. The event names what was cleared, as the write found it (a pin set a moment
        before is named too). A key never removes a mod that runs or one of an active bridge (`_refuse_removal`)."""
        if key_limited(actor):
            await self._refuse_removal(await self.modpackDB.bundle_get(bundle_id), [project_id], actor)
        dependents = await self.project_dependents(bundle_id, project_id) if MODRINTH_ID.fullmatch(project_id) else None
        clear = dependents == []
        remaining, before = await self.modpackDB.bundle_project_remove(bundle_id, project_id, clear_keys=clear)
        cleared: dict[str, Any] = {}
        if clear:
            for name, values in (("pin", before.get("pins")), ("server_decision", before.get("server_decisions")),
                                 ("channel_exception", before.get("channel_exceptions"))):
                if isinstance(values, dict) and project_id in values:
                    cleared[name] = values[project_id]
        await self.audit.record(actor, "bundle.project.remove", _bundle(bundle_id),
                                {"project_id": project_id, "cleared": cleared})
        return ProjectRemoval(projects=remaining, dependents=dependents, cleared=cleared)

    async def bridge_idle(self, bundle_id: str) -> list[str]:
        """The bridge mods still in the pack when no mod runs through a bridge any more (d-7985ee-80ee9a),
        by title: what the panel suggests removing, never removes. A mod of the saved resolution counts
        while it is in the pack or a mod in it still brings it. Without a bridge on, or a resolution, none. A read."""
        bundle = await self.modpackDB.bundle_get(bundle_id)
        loader = str(bundle.loader.value)
        found = [b for key in bundle.secondary_loaders if (b := find_bridge(key, loader, bundle.version)) is not None]
        saved = await self.modpackDB.resolution_get(bundle.id) if found and bundle.id is not None else None
        if saved is None:
            return []
        pack = {p.project_id for p in bundle.projects}
        # A dependency counts while a mod still in the pack asks for it, directly or through another
        # one: the saved resolution is from before the removal (final review).
        alive = set(pack)
        grew = True
        while grew:
            more = {e.project_id for e in saved.lock.entries
                    if e.origin is None and e.project_id not in alive and alive & set(e.requested_by)}
            alive |= more
            grew = bool(more)
        if any(e.via for e in saved.lock.entries if e.project_id in alive):
            return []
        ids = [i for b in found for i, _ in companions(b, bundle.version) if i in pack]
        titles = {p.project_id: p.title for p in await self.modrinthDB.project_find_by_modrinth_id(ids)}
        return [titles.get(i, i) for i in dict.fromkeys(ids)]

    async def project_dependents(self, bundle_id: str, project_id: str) -> Optional[list[str]]:
        """The other mods that, in the last saved resolution, need this one: the requesters of its
        entry, or of its problem when it could not be resolved. None when nothing can say: without a
        saved resolution, or with one of the pack as it was before (its digest is not the current
        request's), since a mod added since may need it (review, 2026-10-12). A read."""
        bundle = await self.modpackDB.bundle_get(bundle_id)
        saved = await self.modpackDB.resolution_get(bundle.id) if bundle.id is not None else None
        if saved is None or saved.request_digest != request_digest(await self._request(bundle)):
            return None
        requesters = [*(r for e in saved.lock.entries if e.project_id == project_id for r in e.requested_by),
                      *(r for p in saved.lock.problems if p.project_id == project_id for r in p.requested_by)]
        return sorted({r for r in requesters if r != project_id})

    async def _modrinth_projects(self, refs: list[str]) -> list[ModrinthProject]:
        """The Modrinth projects these slugs or ids name, stored in the catalog; 404 naming any
        that Modrinth does not know."""
        found = list(await self.modrinthAPI.project_get_many(list(refs))) if refs else []
        known = {key for p in found for key in (p.project_id, p.slug)}
        missing = [ref for ref in refs if ref not in known]
        if missing:
            raise HTTP_404_NOT_FOUND(f"Modrinth has no project {', '.join(missing)}")
        return await self.modrinthDB.project_upsert_many(found)

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def mod_list(self, bundle_id: str, check: Optional[UpdateCheck],
                       bundle: Optional[ModpackBundle] = None, *, actor: Optional[Actor] = None) -> ModList:
        """
        The pack's mods as one list: its projects in order, then the dependencies of the latest
        saved resolution (its entries without an origin) by title, each with its card data. Without a
        resolution, only the pack's projects. The pins no row shows are listed apart. The catalog is
        filled first, in one call within `icon_deadline` (best effort), for the missing icons and for
        the projects the resolution's suggestions and problems (with who asked and the other side
        of an incompatibility) and those pins name; a problem's mod without a row gets its card
        from that fill too. A Modrinth that is down gives the list without them, never an error.
        Writes the catalog.

        :param check: The latest update check, for the newer versions; None shows none.
        :param bundle: The bundle, when the page already read it.
        :param actor: Who asks: the panel's session or `/v1`'s caller (N1 of the API keys inventory); None for an
            internal call. A key needs Modpacks · read and this pack.

        The bundle, its latest build and the floors' sources (the build in force, the linked servers'
        scans) are read once, for the resolution's staleness and the pins (review of batch B, minor 5).
        """
        bundle = bundle if bundle is not None else await self.modpackDB.bundle_get(bundle_id)
        read: dict[int, ModpackBuild] = {}
        if bundle.latest_build is not None:
            read[bundle.latest_build] = await self.modpackDB.build_get(bundle_id, bundle.latest_build)
        resolution = await self.modpackDB.resolution_get(bundle.id)  # type: ignore[arg-type]
        # Read only when something asks: the resolution's staleness, the pins, the mods moved to native.
        sources = await self._floor_sources(bundle, read) \
            if resolution is not None or bundle.pins or bundle.native_only else {}
        stale = resolution is not None and \
            resolution.request_digest != request_digest(await self._request(bundle, sources=sources))
        entries = {e.project_id: e for e in resolution.lock.entries} if resolution else {}
        in_build: dict[str, str] = {}
        if bundle.latest_build is not None:
            in_build = {e.project_id: e.version_number for e in read[bundle.latest_build].lock.entries}
        pack = {p.project_id: p.origin.value for p in bundle.projects}
        # Only what the resolution brought in itself: an entry with an origin was asked for by the
        # pack, and one no longer in it was removed or replaced since (that does not resolve again).
        dependencies = [i for i, e in entries.items() if i not in pack and e.origin is None]
        orphan_pins = [i for i in bundle.pins if i not in pack and i not in dependencies]
        requesters = {r for e in entries.values() for r in e.requested_by}
        named: list[str] = list(orphan_pins)
        # The channel exceptions are listed by title too, with or without a row.
        named += [i for i in bundle.channel_exceptions if i not in pack and i not in dependencies]
        if resolution is not None:
            named += [x.project_id for x in resolution.lock.suggestions]
            named += [r for x in resolution.lock.suggestions for r in x.requested_by]
            named += [x.project_id for x in resolution.lock.problems if x.project_id]
            # Who asked for a problem's mod and the other side of an incompatibility: its text names them.
            named += [r for x in resolution.lock.problems for r in x.requested_by]
            named += [x.conflict_with for x in resolution.lock.problems if x.conflict_with]
            # The dependencies left out with a notice (d-7985ee-91fca5), and who requires them.
            named += [x.project_id for x in resolution.lock.omitted]
            named += [r for x in resolution.lock.omitted for r in x.requested_by]
        catalog = await fill_catalog(self.modrinthDB, self.modrinthAPI,
                                     [*pack, *dependencies, *sorted(requesters), *named], self.icon_deadline)
        # The newer versions are against the build the check looked at: only shown next to that
        # build's versions, the latest's (a check of the recommended build compares older ones).
        current = check is not None and check.build_number == bundle.latest_build
        newer = {u.project_id: u.to_version for u in check.updates if not u.pinned} if check and current else {}
        target = Target(game_version=bundle.version, loader=str(bundle.loader.value), channels=frozenset(bundle.channels),
                        bridges=frozenset(bundle.secondary_loaders))
        lock_saved = resolution.lock if resolution is not None else None
        for_version: dict[str, list[ModrinthVersion]] = {}
        for found_version in await self.modrinthDB.version_find_for_game_version([*pack, *dependencies], bundle.version):
            for_version.setdefault(found_version.project_id, []).append(found_version)
        # A pin can go back after it was set, when the floor rises; the page never asks Modrinth.
        # The build in force and the servers, read once above, for the pins and the mods moved to native.
        pins_back = await self.pin_downgrades(bundle, bundle.pins, fetch=False, sources=sources) if bundle.pins else {}
        # What each row's pin select offers (A3): the catalog's list for each row's target and its
        # versions, as briefs, in two queries for the whole page, never Modrinth. Only the list of
        # the row's own loaders (final review, 2026-10-13: every list was read whole).
        def kind_of(project_id: str) -> str:
            found, entry = catalog.get(project_id), entries.get(project_id)
            return entry.project_type if entry else project_kind(found.project_type.value, found.loaders) if found else "mod"

        def way_loaders(project_id: str) -> list[str]:
            """The loaders of the row's own way: its bridge's guest for a mod that runs through one
            (final review: a native pin would change its way without asking, d-7985ee-7e602f)."""
            entry = entries.get(project_id)
            guest = guest_of(entry.via, str(bundle.loader.value)) if entry is not None and entry.via else None
            return [guest] if guest else sorted(target.loaders(kind_of(project_id)))

        listed: dict[str, ModrinthVersionList] = {}
        for record in await self.modrinthDB.version_lists_find([*pack, *dependencies], bundle.version):
            if record.loaders == way_loaders(record.project_id):
                listed[record.project_id] = record
        wanted = {i for record in listed.values() for i in record.version_ids}
        wanted |= {bundle.pins[i] for i in [*pack, *dependencies] if i in bundle.pins}
        # The «resolución» origin of a pinned mod (O2): what the last resolution would take freely.
        freely = dict(lock_saved.free) if lock_saved is not None else {}
        wanted |= set(freely.values())
        known = {v.version_id: v for v in await self.modrinthDB.version_briefs(sorted(wanted))} if wanted else {}

        def origin_rows(project_id: str, entry: Optional[LockEntry]) -> list[OriginRow]:
            """The card's origins of a mod whose pin has them (O2); none for a pin stored before."""
            if project_id not in bundle.pin_origins:
                return []
            resolved = freely.get(project_id) if project_id in bundle.pins else (entry.version_id if entry else None)
            view = pin_view(bundle, project_id, resolved=resolved)
            if view is None:
                return []

            def number(origin: PinOrigin) -> Optional[str]:
                if origin.version_number:
                    return origin.version_number
                if entry is not None and entry.version_id == origin.version_id:
                    return entry.version_number
                brief = known.get(origin.version_id)
                return brief.version_number if brief else None

            return [OriginRow(source=o.source.value, label=ORIGIN_LABEL[o.source], version_id=o.version_id,
                              version_number=number(o), valid=o.valid, problem=o.problem, named_by=o.label,
                              in_use=o.key == view.selected_key, server_id=o.server_id) for o in view.origins]

        def pin_options(project_id: str) -> Optional[list[VersionOption]]:
            loaders = way_loaders(project_id)
            record = listed.get(project_id)
            if record is None:
                return None
            channels = set(bundle.channels) | exception_channels(bundle.channel_exceptions.get(project_id))
            options = pin_choices((known[i] for i in record.version_ids if i in known), bundle.version, loaders,
                                  channels)[:PIN_OPTIONS]
            pinned = bundle.pins.get(project_id)
            if pinned is not None and pinned not in {o.version_id for o in options}:
                stored = known.get(pinned)
                options.append(VersionOption(version_id=pinned, version_number=stored.version_number if stored else pinned,
                                             channel=stored.version_type.value if stored else "",
                                             published=stored.date_published if stored else _UNKNOWN_DATE))
            return options

        def native_state(project_id: str, entry: Optional[LockEntry]) -> Optional[NativeState]:
            """For a bridged mod: whether a native version caught up, is behind, or exists only outside
            the pack's channels (batch C)."""
            if entry is None or entry.via is None:
                return None
            if lock_saved is not None and project_id in lock_saved.native_available:
                return "alcanza"
            if lock_saved is not None and project_id in lock_saved.native_behind:
                return "detrás"
            natives = [v for v in for_version.get(project_id, []) if target.loaders(entry.project_type) & set(v.loaders)]
            return "otro canal" if natives else None

        def row(project_id: str, origin: Optional[str]) -> ModRow:
            found, entry = catalog.get(project_id), entries.get(project_id)
            pinned = project_id in bundle.pins
            supports_loader = supports_version = version_channel = None
            if found is not None:
                kind = entry.project_type if entry else project_kind(found.project_type.value, found.loaders)
                supports_loader = bool(target.loaders(kind) & set(found.loaders))
                supports_version = bundle.version in found.game_versions
                version_channel = outside_channel(target, kind, for_version.get(project_id, []))
            return ModRow(
                project_id=project_id, title=found.title if found else project_id,
                icon_url=found.icon_url if found else None, description=found.description if found else "",
                downloads=found.downloads if found else 0, categories=list(found.categories) if found else [],
                loaders=list(found.loaders) if found else [], game_versions=list(found.game_versions) if found else [],
                supports_loader=supports_loader, supports_version=supports_version, origin=origin,
                required_by=[catalog[r].title if r in catalog else r for r in (entry.requested_by if entry else [])],
                requested_by=list(entry.requested_by) if entry else [],
                side=entry.server if entry else None, build_version=in_build.get(project_id),
                newer_version=None if pinned else newer.get(project_id), pinned=pinned,
                source_url=found.source_url if found else None, issues_url=found.issues_url if found else None,
                version_channel=version_channel,
                pin_floor=pins_back[project_id].floor_number if pinned and project_id in pins_back else None,
                pin_options=pin_options(project_id),
                pinned_version=bundle.pins.get(project_id),
                via=entry.via if entry else None,
                native=native_state(project_id, entry),
                server_risky=entry is not None and entry.via is not None and entry.server == "include",
                pin_origins=origin_rows(project_id, entry), off_tags=entry is not None and entry.off_tags)

        rows = [row(i, origin) for i, origin in pack.items()]
        rows += sorted((row(i, None) for i in dependencies), key=lambda r: r.title)
        titles = {i: catalog[i].title if i in catalog else i for i in named}
        titles.update({r.project_id: r.title for r in rows})
        shown = {r.project_id for r in rows}
        problem_cards = {x.project_id: row(x.project_id, None) for x in (resolution.lock.problems if resolution else [])
                         if x.project_id and x.project_id not in shown}
        return ModList(rows=rows, resolution=resolution, stale=stale,
                       icons_missing=sum(1 for r in rows if r.icon_url is None), titles=titles, orphan_pins=orphan_pins,
                       problem_cards=problem_cards,
                       via_back=set(bundle.native_only) - await self._installed_native(bundle, bundle.native_only, sources))

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def project_versions(self, bundle_id: str, project_id: str, *,
                               actor: Optional[Actor] = None) -> list[VersionOption]:
        """
        The versions of one project the admin can pin it to: those for the pack's Minecraft version
        and the loaders its resolution accepts for the project's type, in the channels the pack (and its
        exception's) allows, newest first. From the catalog when it accounts for the project's versions (the
        resolution's checks keep them current); else asked of Modrinth once and stored with its
        list (spec 2026-10-09-economia-de-requests, F6). 422 for an id that is not a Modrinth id.
        """
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{project_id}' is not a Modrinth id")
        bundle = await self.modpackDB.bundle_get(bundle_id)
        stored = await self.modrinthDB.project_find_by_modrinth_id([project_id])
        kind = project_kind(stored[0].project_type.value, stored[0].loaders) if stored else "mod"
        target = Target(game_version=bundle.version, loader=str(bundle.loader.value), channels=frozenset(bundle.channels))
        loaders = sorted(target.loaders(kind))
        record = next((r for r in await self.modrinthDB.version_lists_find([project_id], bundle.version)
                       if r.loaders == loaders), None)
        if record is not None:
            found = [v for v in await self.modrinthDB.version_find_listed(project_id, record.version_ids)
                     if bundle.version in v.game_versions and set(loaders) & set(v.loaders)]
        else:
            found = await self._versions_fetch(project_id, loaders, bundle.version)
        channels = set(bundle.channels) | exception_channels(bundle.channel_exceptions.get(project_id))
        return pin_choices(found, bundle.version, loaders, channels)

    # A mod's local page (spec §2, "Ficha local de cada mod").

    async def mod_page(self, project_id: str, named: Sequence[str] = (), pack: Optional[str] = None) -> ModPage:
        """
        Everything a mod's page shows: the project, the packs that use it (as a project or as a
        dependency of their saved resolution, with their recommended and latest builds that include
        it), the servers whose latest scan identified it, and its versions from the catalog. Never
        waits for Modrinth for the versions. Opened from a pack (`pack`, its bundle id), the page
        marks the pack's Minecraft version and loader; an id that is not a bundle's is ignored.

        Modrinth is asked once, within `icon_deadline`, for every project the page names that the
        catalog lacks (or has without an icon): its dependencies, who asked for it and `named` (e.g.
        the mod the panel came from). A stored project is filled best effort: Modrinth failing leaves
        those names as ids. A project the catalog does not have is fetched with them in a call whose
        failure is raised (UpstreamError, TimeoutError): the panel shows it with a retry. Fetched by
        slug, its relatives are only known once Modrinth gives its id: they are filled after it, best
        effort, within what is left of the same deadline. Writes the catalog.

        :param project_id: A Modrinth project id, or a slug.
        :param named: More project ids whose titles the page shows.
        :param pack: The bundle id of the pack the page was opened from, if any.
        :return: The page; 404 if the id is not a Modrinth id or Modrinth does not know the project.
        """
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_404_NOT_FOUND(f"{project_id} is not a Modrinth id")
        bundle = await self._pack(pack)
        stored = await self.modrinthDB.project_find_by_ref(project_id)
        key = stored.project_id if stored is not None else project_id
        local = await self._mod_local(key)
        others = _related(key, local, named)
        if stored is not None:
            catalog = await fill_catalog(self.modrinthDB, self.modrinthAPI, [key, *others], self.icon_deadline)
            project = catalog.get(key, stored)
        else:
            loop = asyncio.get_running_loop()
            started = loop.time()
            known = {p.project_id: p for p in await self.modrinthDB.project_find_by_modrinth_id(others)}
            missing = [i for i in others if i not in known or not known[i].icon_url]
            fetched = list(await asyncio.wait_for(self.modrinthAPI.project_get_many([key, *missing]),
                                                  self.icon_deadline))
            found = next((p for p in fetched if key in (p.project_id, p.slug)), None)
            if found is None:
                raise HTTP_404_NOT_FOUND(f"Modrinth does not know the mod {key}")
            catalog = {**known, **{p.project_id: p for p in await self.modrinthDB.project_upsert_many(fetched)}}
            project = catalog[found.project_id]
            if found.project_id != key:
                # It was a slug: what MongoDB has about the project is under its id, and so are the
                # relatives the page names.
                key = found.project_id
                local = await self._mod_local(key)
                relatives = [i for i in _related(key, local, named) if i not in catalog]
                if relatives:
                    left = max(self.icon_deadline - (loop.time() - started), 0.0)
                    catalog.update(await fill_catalog(self.modrinthDB, self.modrinthAPI, relatives, left))
        for_version = (await self.modrinthDB.version_find_for_game_version([project.project_id], bundle.version)
                       if bundle is not None else [])
        return self._mod_page(project, local, catalog, named, bundle, for_version)

    async def _pack(self, bundle_id: Optional[str]) -> Optional[ModpackBundle]:
        """The bundle a mod's page was opened from; None when the id is not a bundle's."""
        if not bundle_id or not BUNDLE_ID.fullmatch(bundle_id):
            return None
        found = await self.modpackDB.bundle_find([bundle_id]).to_list()
        return found[0] if found else None

    async def _mod_local(self, project_id: str) -> _ModLocal:
        """The reads of mod_page, all on MongoDB: the catalog's versions and their required
        dependencies, the packs that use the project, their builds, and the servers' latest scans."""
        versions = await self.modrinthDB.version_find_by_project(project_id, MOD_PAGE_VERSIONS)
        dependencies = list(dict.fromkeys(
            d.project_id for v in versions for d in v.dependencies
            if d.dependency_type == ModrinthDependencyType.required and d.project_id and d.project_id != project_id))
        bundles = {str(b.id): b for b in await self.modpackDB.bundle_find_with_project(project_id)}
        requested: dict[str, list[str]] = {}
        problem: set[str] = set()
        for resolution in await self.modpackDB.resolution_find_with_dependency(project_id):
            owner = str(resolution.bundle_id)
            asked = [r for e in resolution.lock.entries if e.project_id == project_id and e.origin is None
                     for r in e.requested_by]
            about = [p for p in resolution.lock.problems if p.project_id == project_id]
            if about:
                problem.add(owner)
            requested[owner] = list(dict.fromkeys([*asked, *(r for p in about for r in p.requested_by)]))
        extra = [i for i in requested if i not in bundles]
        if extra:
            bundles.update({str(b.id): b for b in await self.modpackDB.bundle_find(extra).to_list()})
        # As mod_list: a project of the pack is listed as such, never as a dependency too; and a
        # resolution whose bundle is gone names nobody.
        requested = {b: ids for b, ids in requested.items()
                     if b in bundles and all(p.project_id != project_id for p in bundles[b].projects)}
        wanted = [(b.id, n) for b in bundles.values() if b.id is not None
                  for n in (b.recommended_build, b.latest_build) if n is not None]
        in_builds = {(str(build.bundle_id), build.number): e.version_number
                     for build in await self.modpackDB.build_find_numbers(wanted)
                     for e in build.lock.entries if e.project_id == project_id}
        hits = await self.pterodactylDB.scan_latest_identifying(project_id, SCAN_DIRECTORY)
        by_id = {server.id: server for server in await self.pterodactylDB.server_find().to_list()} if hits else {}
        servers: list[tuple[PterodactylServer, datetime, Optional[str]]] = [
            (by_id[server_id], scanned_at, version_id) for server_id, scanned_at, version_id in hits if server_id in by_id]
        servers.sort(key=lambda s: (s[0].name.casefold(), str(s[0].id)))
        identified = [v for _, _, v in servers if v]
        numbers = {v.version_id: v.version_number for v in await self.modrinthDB.version_find_by_version_ids(identified)}
        return _ModLocal(versions=versions, dependencies=dependencies, bundles=list(bundles.values()),
                         requested=requested, in_builds=in_builds, servers=servers, numbers=numbers,
                         problem={b for b in problem if b in requested})

    @staticmethod
    def _mod_page(project: ModrinthProject, local: _ModLocal, catalog: dict[str, ModrinthProject],
                  named: Sequence[str], bundle: Optional[ModpackBundle] = None,
                  for_version: Sequence[ModrinthVersion] = ()) -> ModPage:
        def title(project_id: str) -> str:
            return catalog[project_id].title if project_id in catalog else project_id

        def built(bundle_id: str, number: Optional[int]) -> Optional[tuple[int, str]]:
            version = local.in_builds.get((bundle_id, number)) if number is not None else None
            return (number, version) if number is not None and version is not None else None

        uses: list[ModUse] = []
        for using in sorted(local.bundles, key=lambda b: (b.name.casefold(), str(b.id))):
            bundle_id = str(using.id)
            origin = next((p.origin.value for p in using.projects if p.project_id == project.project_id), None)
            uses.append(ModUse(bundle_id=bundle_id, bundle_name=using.name, origin=origin,
                               dependency_of=[title(r) for r in local.requested.get(bundle_id, [])],
                               recommended=built(bundle_id, using.recommended_build),
                               latest=built(bundle_id, using.latest_build),
                               requested_by=list(local.requested.get(bundle_id, [])),
                               problem=bundle_id in local.problem))
        servers = [ServerUse(server_id=str(server.id), server_name=server.name,
                             version=local.numbers.get(version_id) if version_id else None, scanned_at=scanned_at)
                   for server, scanned_at, version_id in local.servers]
        mark = None
        if bundle is not None:
            target = Target(game_version=bundle.version, loader=str(bundle.loader.value), channels=frozenset(bundle.channels))
            mark = PackMark(bundle_id=str(bundle.id), name=bundle.name, game_version=bundle.version,
                            loader=str(bundle.loader.value), supports_version=bundle.version in project.game_versions,
                            supports_loader=bool(target.loaders(project_kind(project.project_type.value, project.loaders)) & set(project.loaders)),
                            version_channel=outside_channel(target, project_kind(project.project_type.value, project.loaders), for_version))
        shown = [project.project_id, *local.dependencies, *named]
        return ModPage(project=project, uses=uses, servers=servers,
                       versions=[_version_row(v) for v in local.versions], versions_partial=True,
                       titles={i: title(i) for i in shown}, dependencies=local.dependencies, pack=mark)

    async def mod_versions_all(self, project_id: str) -> list[VersionRow]:
        """
        Every version Modrinth has of a project, newest first: asked without filters within
        `icon_deadline`, and stored in the catalog. Modrinth failing or not answering is raised
        (UpstreamError, TimeoutError). 404 for an id that is not a Modrinth id. Writes the catalog.
        """
        if not MODRINTH_ID.fullmatch(project_id):
            raise HTTP_404_NOT_FOUND(f"{project_id} is not a Modrinth id")
        found = list(await asyncio.wait_for(self.modrinthAPI.project_versions(project_id), self.icon_deadline))
        if found:
            await self.modrinthDB.version_upsert_many(found)
        found.sort(key=lambda v: v.date_published, reverse=True)
        return [_version_row(v) for v in found]

    # Resolution (i-7985ee-7f735a).

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def resolve(self, bundle_id: str, actor: Optional[Actor] = None) -> Lock:
        """
        Resolve a bundle into a lock from the catalog, never waiting for Modrinth (spec
        2026-10-09-economia-de-requests, E6–E7). When the catalog lacks something, a catalog job
        brings it and resolves the pack (CatalogPending names it; asking again names the same one).
        Past the window, the pack resolves from the catalog at once and the check is left in that job.

        The latest resolution is saved to show it, never as the input of a build: build_create
        resolves again and freezes that lock.

        :return: The lock; `complete` is False only if the dependency chain ran past RESOLVE_ROUNDS.
        """
        bundle = await self.modpackDB.bundle_get(bundle_id)
        request = await self._request(bundle)
        try:
            lock = await self._resolve(request, local_only=True)
        except _NeedsModrinth:
            raise CatalogPending(await self._catalog_job(bundle_id, actor, force=False))
        await self._resolution_save(bundle, request, lock)
        # What the catalog lacks for the «resolución» origin of a pin (O2) the catalog job reads.
        if self._stale(bundle) or lock.free_needs:
            await self._catalog_job(bundle_id, actor, force=False)
        return lock

    async def resolve_current(self, bundle_id: str, actor: Optional[Actor] = None) -> Optional[Lock]:
        """
        Resolve the bundle by itself after an action, from the catalog alone (O9 D2, owner
        2026-10-26: «sin aumentar la cantidad de requests»): never asks Modrinth and, unlike
        `resolve`, never queues the check of a pack past the window; that is «Traer de Modrinth» and
        the daily check. What the catalog lacks queues the pack's catalog job, the one «Resolver»
        queued before, which resolves the pack when it ends; then None, and the action stands.
        """
        bundle = await self.modpackDB.bundle_get(bundle_id)
        request = await self._request(bundle)
        try:
            lock = await self._resolve(request, local_only=True)
        except _NeedsModrinth:
            await self._catalog_job(bundle_id, actor, force=False)
            return None
        await self._resolution_save(bundle, request, lock)
        if lock.free_needs:
            await self._catalog_job(bundle_id, actor, force=False)
        return lock

    async def resolve_fetching(self, bundle_id: str, report: Optional[Report] = None, force: bool = False) -> Lock:
        """Resolve asking Modrinth for what the catalog lacks, and checking it first if the pack is past
        the window (or `force`): the catalog job's work. `report` hears how far it is."""
        bundle = await self.modpackDB.bundle_get(bundle_id)
        request = await self._request(bundle)
        lock = await self._resolve_checked(bundle, request, check=force or self._stale(bundle), report=report)
        await self._resolution_save(bundle, request, lock)
        return lock

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def catalog_refresh(self, bundle_id: str, actor: Actor) -> Job:
        """
        "Actualizar desde Modrinth" (E3): a catalog job that checks the pack now, inside the window
        too. If one is already queued or running, that one. Once a minute per pack: sooner is a
        QuotaExceeded that says when.
        """
        active = await self.jobDB.active_for(_catalog_key(bundle_id))
        if active is not None:
            if not active.payload.get("force") and await self.jobDB.force_if_queued(active.id):
                # A job a resolve left (not forced) and still queued: it now checks Modrinth too.
                active.payload["force"] = True
            return active
        bundle = await self.modpackDB.bundle_get(bundle_id)
        last = bundle.manual_refreshed_at
        if last is not None:
            last = as_utc(last)
            left = MANUAL_REFRESH_EVERY - (self.clock() - last)
            if left > timedelta(0):
                raise QuotaExceeded(f"You can refresh again in {math.ceil(left.total_seconds())} s",
                                    left.total_seconds())
        await self.modpackDB.bundle_manual_refreshed_at_set(bundle_id, self.clock())
        job = await self._catalog_job(bundle_id, actor, force=True)
        await self.audit.record(actor, "bundle.catalog_refresh", _bundle(bundle_id), {"job_id": str(job.id)})
        return job

    async def _catalog_job(self, bundle_id: str, actor: Optional[Actor], force: bool,
                           candidates: Sequence[str] = ()) -> Job:
        """The pack's catalog job: a new one, or the one already queued or running (never two).
        `candidates` are mods about to be added whose way through a bridge it looks up too (O6); a
        queued job takes them, a running one does not (asking again after it queues another)."""
        key = _catalog_key(bundle_id)
        payload: dict[str, Any] = {"bundle_id": bundle_id, "force": force}
        if candidates:
            payload["candidates"] = list(candidates)
        try:
            return await self.jobDB.enqueue("catalog_refresh", key=key, payload=payload,
                                            requested_by=actor.ref() if actor is not None else None)
        except HTTP_409_CONFLICT:
            active = await self.jobDB.active_for(key)
            if active is None:
                raise
            if candidates and await self.jobDB.candidates_add_if_queued(active.id, list(candidates)):
                known = list(active.payload.get("candidates") or [])
                active.payload["candidates"] = known + [c for c in candidates if c not in known]
            return active

    async def active_jobs(self, bundle_id: str) -> list[Job]:
        """The pack's queued or running jobs: its catalog, its build, its update check (E8) and an
        import into it (O9 user-walk, A3)."""
        return await self.jobDB.active_for_pack([_catalog_key(bundle_id), f"build:{bundle_id}", f"bundle:{bundle_id}"],
                                                bundle_id)

    def handlers(self) -> dict[str, Handler]:
        return {"catalog_refresh": self._catalog_run, "build_create": self._build_run}

    async def _catalog_run(self, job: Job, context: JobContext) -> None:
        bundle_id = job.payload["bundle_id"]

        async def run() -> dict[str, Any]:
            lock = await self.resolve_fetching(bundle_id, report=context.progress, force=bool(job.payload.get("force")))
            if job.payload.get("force"):
                # «Actualizar desde Modrinth» also asks the loader's meta again (U4/M4).
                bundle = await self.modpackDB.bundle_get(bundle_id)
                if bundle.loader_version is None:
                    try:
                        await self._loader_version(str(bundle.loader.value), bundle.version, force=True)
                    except Exception:
                        # The resolution is saved: a meta that is down only leaves the old one (or
                        # none, asked again at the next build), never a failed refresh.
                        logger.warning("loader meta for %s %s failed on refresh", bundle.loader.value,
                                       bundle.version, exc_info=True)
            await context.progress("Resolviendo el modpack", 1, 1)
            return {"entries": len(lock.entries), "problems": len(lock.problems), "undecided": len(lock.undecided)}

        await context.step("resolve", run)
        candidates = [str(c) for c in job.payload.get("candidates") or []]
        if candidates:

            async def look_up() -> dict[str, Any]:
                """The way of each mod about to be added through a bridge (O6): what the add asks
                from the catalog when it is clicked again."""
                for done, candidate in enumerate(candidates):
                    await context.progress("Buscando cómo corre el mod con el puente", done, len(candidates))
                    try:
                        await self.bridge_companions_missing(bundle_id, candidate)
                    except HTTPException:
                        # Refused for a reason the add says itself when clicked again (a replaced
                        # mod, one Modrinth does not know): the pack's catalog job still ends well.
                        logger.info("bridge candidate %s of %s refused", candidate, bundle_id, exc_info=True)
                return {"candidates": len(candidates)}

            await context.step("candidates", look_up)

    async def _loader_version(self, loader: str, game_version: str, force: bool = False) -> Optional[str]:
        """The loader version for this Minecraft version (U4/M4): the kept one while it is younger than
        LOADER_VERSION_TTL, unless `force`; else the loader's meta, kept. If the meta fails, the
        kept one, however old; with none kept, the failure."""
        key = f"{loader}|{game_version}"
        kept = await self.modpackDB.loader_version_get(key)
        if kept is not None and not force and self.clock() - as_utc(kept.fetched_at) < LOADER_VERSION_TTL:
            return kept.version
        try:
            version = await self.loaderAPI.loader_version(loader, game_version)
        except Exception:
            if kept is None:
                raise
            logger.warning("loader meta for %s failed; using the kept %s", key, kept.version, exc_info=True)
            return kept.version
        await self.modpackDB.loader_version_save(LoaderVersion(key=key, version=version, fetched_at=self.clock()))
        return version

    def _stale(self, bundle: ModpackBundle) -> bool:
        """Whether the pack's Modrinth information is past the window (E1): never checked, or longer ago."""
        checked = bundle.modrinth_checked_at
        checked = as_utc(checked) if checked is not None else None
        return checked is None or self.clock() - checked >= CATALOG_WINDOW

    async def _resolve_checked(self, bundle: ModpackBundle, request: ResolveRequest, check: bool,
                               report: Optional[Report] = None) -> Lock:
        """Resolve; with `check`, what the catalog has of the pack is compared with Modrinth first
        and the pack is marked checked now."""
        prior: list[str] = []
        if check and bundle.id is not None:
            saved = await self.modpackDB.resolution_get(bundle.id)
            prior = list(dict.fromkeys([*request.projects, *(e.project_id for e in saved.lock.entries)] if saved
                                       else request.projects))
        lock = await self._resolve(request, check=check, prior=prior, report=report)
        if check:
            await self.modpackDB.bundle_checked_at_set(str(bundle.id), self.clock())
        return lock

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def resolution(self, bundle_id: str, bundle: Optional[ModpackBundle] = None,
                         sources: Optional[dict[str, dict[str, list[str]]]] = None, *,
                         actor: Optional[Actor] = None,
                         ) -> Optional[tuple[ModpackResolution, bool]]:
        """
        The bundle's latest saved resolution and whether it is stale, or None if there is none.

        Stale: the bundle's request now has another digest than the one that produced it. For
        display only: no build reads it. `bundle` and `sources` (`_floor_sources`), when the page
        already read them: neither is read again (review of batch B, minor 5).
        """
        bundle = bundle if bundle is not None else await self.modpackDB.bundle_get(bundle_id)
        saved = await self.modpackDB.resolution_get(bundle.id)  # type: ignore[arg-type]
        if saved is None:
            return None
        return saved, saved.request_digest != request_digest(await self._request(bundle, sources=sources))

    async def current_resolutions(self, bundles: Sequence[ModpackBundle]) -> dict[str, ModpackResolution]:
        """
        The saved resolution of each bundle whose request has not changed since, by bundle id, for the
        dashboard (B2): what it leaves undecided or unresolved. A stale one is left out, as the
        set-up leaves it out (`resolution`; review of batch B, minor 4). Read only, never resolved
        again, in one query each for every bundle (the resolutions, the replacement rules, the builds
        in force, the servers) and then the latest scan of each server linked to a resolved bundle.
        A bundle whose build in force is gone has no current resolution.
        """
        by_id = {b.id: b for b in bundles if b.id is not None}
        saved = await self.modpackDB.resolution_find_many(list(by_id))
        if not saved:
            return {}
        global_rules = {r.project_id: r.replacement for r in await self.modpackDB.replacement_find()}
        resolved = [by_id[s.bundle_id] for s in saved if s.bundle_id in by_id]
        in_force = {b.id: b.recommended_build or b.latest_build for b in resolved}
        builds = {(b.bundle_id, b.number): b for b in await self.modpackDB.build_find_numbers(
            [(i, n) for i, n in in_force.items() if i is not None and n is not None])}
        linked = {str(b.id) for b in resolved}
        servers = [s for s in await self.pterodactylDB.server_find().to_list() if s.bundle_id in linked]
        scans = {str(s.id): await self.pterodactylDB.scan_latest(str(s.id), SCAN_DIRECTORY) for s in servers}
        current: dict[str, ModpackResolution] = {}
        for found in saved:
            bundle = by_id.get(found.bundle_id)
            if bundle is None:
                continue
            number = in_force[bundle.id]
            build = builds.get((bundle.id, number)) if number is not None else None  # type: ignore[arg-type]
            if number is not None and build is None:
                continue
            sources = _floor_sources_of(number, build, [(s.name, scans[str(s.id)]) for s in servers
                                                        if s.bundle_id == str(bundle.id)])
            request = await self._request(bundle, global_rules=global_rules, sources=sources)
            if found.request_digest == request_digest(request):
                current[str(bundle.id)] = found
        return current

    async def _resolution_save(self, bundle: ModpackBundle, request: ResolveRequest, lock: Lock) -> None:
        await self.modpackDB.resolution_save(ModpackResolution(
            bundle_id=bundle.id, resolved_at=datetime.now(timezone.utc),  # type: ignore[arg-type]
            request_digest=request_digest(request), lock=lock))

    async def _request(self, bundle: ModpackBundle, global_rules: Optional[Mapping[str, Optional[str]]] = None,
                       sources: Optional[dict[str, dict[str, list[str]]]] = None) -> ResolveRequest:
        """What resolving the bundle asks now. `global_rules` (the replacement rules) and `sources`
        (`_floor_sources`), when the caller already read them."""
        if global_rules is None:
            global_rules = {r.project_id: r.replacement for r in await self.modpackDB.replacement_find()}
        floors = _floors_of(sources if sources is not None else await self._floor_sources(bundle))
        unchecked, free = resolution_inputs(bundle)
        return ResolveRequest(
            unchecked=unchecked, free=free,
            target=Target(game_version=bundle.version, loader=str(bundle.loader.value),
                          channels=frozenset(bundle.channels),
                          bridges=frozenset(k for k in bundle.secondary_loaders
                                            if find_bridge(k, str(bundle.loader.value), bundle.version))),
            native_only=set(bundle.native_only), required=set(bundle.required_dependencies),
            projects=[p.project_id for p in bundle.projects],
            origins={p.project_id: p.origin.value for p in bundle.projects},
            pins=bundle.pins, server_decisions=bundle.server_decisions, channel_exceptions=bundle.channel_exceptions,
            replacements=merge_replacements(global_rules, bundle.replacements), floors=floors)

    async def _import_unsafe(self, bundle: ModpackBundle, wanted: Mapping[str, ModrinthVersion]) -> set[str]:
        """The mods whose imported version is not known to keep them from going back
        (`import_is_safe`; review, 2026-10-22): against every floor that fits the pack, with a floor
        the catalog lacks counted as unknown, not as none. Reads only MongoDB."""
        sources = await self._floor_sources(bundle)
        floors_of = {p: list(sources[p]) for p in wanted if sources.get(p)}
        if not floors_of:
            return set()
        ids = sorted({v for versions in floors_of.values() for v in versions})
        known = {v.version_id: v for v in await self.modrinthDB.version_find_by_version_ids(ids)}
        projects = {p.project_id: p for p in await self.modrinthDB.project_find_by_modrinth_id(sorted(floors_of))}
        target = self._target(bundle)
        unsafe: set[str] = set()
        for project_id, version in wanted.items():
            kind = project_kind(projects[project_id].project_type.value, projects[project_id].loaders) if project_id in projects else "mod"
            floors: dict[str, Optional[VersionFacts]] = {}
            for floor_id in floors_of.get(project_id, []):
                found = known.get(floor_id)
                if found is None:
                    floors[floor_id] = None
                elif (bundle.version in found.game_versions and bool(target.loaders(kind) & set(found.loaders))
                      and str(found.status.value) == "listed"):
                    floors[floor_id] = _version_facts(found)
            if not import_is_safe(_version_facts(version), version.version_id, floors):
                unsafe.add(project_id)
        return unsafe

    async def _floor_sources(self, bundle: ModpackBundle,
                             read: Optional[Mapping[int, ModpackBuild]] = None) -> dict[str, dict[str, list[str]]]:
        """The floors' sources (`_floor_sources_of`): the build in force and the latest scan of every
        server linked to the pack, but for a server whose installed build is one of the pack's test
        builds not yet approved (H1, d-7985ee-3bb53b). Only MongoDB is read; `read` holds builds of the
        bundle the caller already has, by number, so the one in force is not read again."""
        in_force = bundle.recommended_build or bundle.latest_build
        build = None
        if in_force is not None:
            build = read[in_force] if read is not None and in_force in read \
                else await self.modpackDB.build_get(str(bundle.id), in_force)
        servers = await self.pterodactylDB.server_find_by_bundle(str(bundle.id))
        installed = await self._installed_by_server(str(bundle.id), servers)
        tests = {b.number for b in await self.modpackDB.build_find_numbers(
            [(bundle.id, n) for n in set(installed.values())]) if b.test} if installed else set()  # type: ignore[misc]
        linked = [(server.name, await self.pterodactylDB.scan_latest(str(server.id), SCAN_DIRECTORY))
                  for server in servers if installed.get(str(server.id)) not in tests]
        return _floor_sources_of(in_force, build, linked)

    async def _installed_by_server(self, bundle_id: str, servers: Sequence[PterodactylServer]) -> dict[str, int]:
        """The build of this pack the panel last installed on each of these servers, by server id, in
        one query (`installed_of`); a server it never installed one of this pack on is absent."""
        installed: dict[str, int] = {}
        for last in await self.jobDB.last_real_updates([f"server:{server.id}" for server in servers]) if servers else []:
            number = installed_of(last)
            if number is not None and last.payload.get("bundle_id") == bundle_id:
                installed[str(last.payload.get("server_id"))] = number
        return installed

    async def pack_warnings(self, bundle: ModpackBundle) -> dict[str, list[KnownWarning]]:
        """What the knowledge base confirmed in this pack (O8 tanda 3, K-Q1), by project: in its build in force
        and in the latest scan of each linked server (the jars that really run, user-walk K7), each warning with
        where. Suspicions never show here. It only warns (D8). Never Modrinth."""
        return (await self._packs_warnings([bundle])).get(str(bundle.id), {})

    async def _packs_warnings(self, bundles: Sequence[ModpackBundle]) -> dict[str, dict[str, list[KnownWarning]]]:
        """`pack_warnings` of several packs, by pack id, in a bounded number of reads (review B8): their builds in
        force in one query, their servers and those servers' latest scans gathered, then one read of the base and
        one of the catalog for all of them (`warnings_many`)."""
        in_force = {str(b.id): b.recommended_build or b.latest_build for b in bundles}
        wanted = [(b.id, number) for b in bundles if b.id is not None and (number := in_force[str(b.id)]) is not None]
        builds = {str(b.bundle_id): b for b in await self.modpackDB.build_find_numbers(wanted)}
        servers = await asyncio.gather(*(self.pterodactylDB.server_find_by_bundle(str(b.id)) for b in bundles))
        scans = await asyncio.gather(*(asyncio.gather(*(self.pterodactylDB.scan_latest(str(s.id), SCAN_DIRECTORY)
                                                        for s in linked)) for linked in servers))
        # (pack id, where, versions, Minecraft version, loader), in each pack's order: its build, then its servers.
        sources: list[tuple[str, str, dict[str, str], str, str]] = []
        for bundle, linked, latest in zip(bundles, servers, scans):
            build = builds.get(str(bundle.id))
            if build is not None and build.number == in_force[str(bundle.id)]:
                target = build.request.target
                sources.append((str(bundle.id), f"build {build.number}", {e.project_id: e.version_id for e in build.lock.entries},
                                target.game_version, target.loader))
            for server, scan in zip(linked, latest):
                if scan is None:
                    continue
                running = {f.project_id: f.version_id for f in scan.files
                           if f.status == "identified" and f.project_id and f.version_id}
                sources.append((str(bundle.id), server.name, running, bundle.version, str(bundle.loader.value)))
        warned = await warnings_many(self.knowledgeDB, self.modrinthDB, [(v, gv, ld) for _, _, v, gv, ld in sources])
        by_pack: dict[str, list[tuple[str, dict[str, list[KnownWarning]]]]] = {str(b.id): [] for b in bundles}
        for (pack, where, _, _, _), found in zip(sources, warned):
            by_pack[pack].append((where, found))
        return {pack: merge_warnings(listed) for pack, listed in by_pack.items()}

    async def build_warnings(self, bundle_id: str, number: int) -> dict[str, list[KnownWarning]]:
        """What the base confirmed in this build's own versions (user-walk K24): an old build keeps its warning."""
        build = await self.modpackDB.build_get(bundle_id, number)
        target = build.request.target
        return await warnings_for(self.knowledgeDB, self.modrinthDB, {e.project_id: e.version_id for e in build.lock.entries},
                                  target.game_version, target.loader)

    async def known_counts(self, bundles: Sequence[ModpackBundle]) -> dict[str, int]:
        """How many confirmed entries apply to each pack (the dashboard), from its build in force and its
        servers' scans; a pack without any is absent."""
        counts: dict[str, int] = {}
        for pack, warnings in (await self._packs_warnings(bundles)).items():
            warned = {w.issue_id for listed in warnings.values() for w in listed}
            if warned:
                counts[pack] = len(warned)
        return counts

    async def build_verdicts(self, bundle_id: str) -> dict[int, tuple[str, int]]:
        """Each build's verdict, from its notes not archived (O8 tanda 2, T5): the newest note's, and how
        many say it. A build without notes is absent. A read."""
        found: dict[int, tuple[str, int]] = {}
        for note in await self.noteDB.find(bundle_id, builds_only=True, limit=2000):
            number = note.build_number
            if number is None:
                continue
            if number not in found:
                found[number] = (note.verdict, 1)
            elif found[number][0] == note.verdict:
                found[number] = (note.verdict, found[number][1] + 1)
        return found

    async def mod_history(self, bundle_id: str, project_id: str, before: Optional[datetime] = None,
                          limit: int = HISTORY_PAGE, after_key: Optional[str] = None) -> HistoryPage:
        """A mod's history in the pack (O8 tanda 2, D2, T2, T3): only what changed, newest first, `limit`
        entries after the one at `before` with `after_key` (review of tanda 2). One read per source, each projected to this mod (user-walk N6): the
        builds, the scans of the pack (a scan of another pack never; one stored before scans knew their
        pack only if its server is linked now, N5), the audit, the notes. Only MongoDB: never Modrinth."""
        bundle = await self.modpackDB.bundle_get(bundle_id)
        builds = await self.modpackDB.build_points(bundle_id, project_id)
        linked = await self.pterodactylDB.server_find_by_bundle(bundle_id) if self.pterodactylDB else []
        scans = await self.pterodactylDB.scan_points(bundle_id, [str(s.id) for s in linked], project_id, SCAN_DIRECTORY) \
            if self.pterodactylDB else []
        names = {str(s.id): s.name for s in await self.pterodactylDB.server_find().to_list()} if scans and self.pterodactylDB else {}
        events = await self.auditDB.mod_events(bundle_id, project_id)
        notes = await self.noteDB.find(bundle_id, project_id=project_id)
        ids = {v for b in builds for v in [b[3]] if v} | {v for s in scans for v in [s[2]] if v}
        ids |= {str(v) for e in events for v in (e.details.get("version_id"), e.details.get("from_version_id")) if v}
        numbers = {v.version_id: v.version_number for v in await self.modrinthDB.version_find_by_version_ids(sorted(ids))} if ids else {}
        def number(version_id: Optional[str]) -> Optional[str]:
            return numbers.get(version_id, version_id) if version_id else None
        entries = mod_history(
            [BuildPoint(number=n, at=as_utc(at), version=number(v), version_id=v, test=t, stable=st) for n, at, (t, st), v in builds],
            [ScanPoint(server=names.get(server, "un servidor"), server_id=server, at=as_utc(at), version=number(v))
             for server, at, v in scans],
            [PinEvent(at=as_utc(e.at), author=e.actor.name, from_version=number(e.details.get("from_version_id")),
                      to_version=number(e.details.get("version_id")), known="from_version_id" in e.details, id=str(e.id))
             for e in events if e.action == "bundle.pin"],
            # MongoDB gives dates back without a timezone (final review, critical 1).
            [p.model_copy(update={"until": as_utc(p.until)}) for p in past_origins(bundle.pin_history.get(project_id, []))],
            [n.model_copy(update={"at": as_utc(n.at)}) for n in notes],
            [PresenceEvent(at=as_utc(e.at), added=e.action == "bundle.project.add", id=str(e.id))
             for e in events if e.action != "bundle.pin"],
            in_use={origin_key(o) for o in (bundle.pin_origins[project_id].origins if project_id in bundle.pin_origins else [])})
        page = history_page(entries, as_utc(before) if before is not None else None, after_key, limit)
        return HistoryPage(entries=page.entries, more=page.more)

    async def suggestion_for(self, bundle_id: str, project_id: str) -> Optional[Suggested]:
        """The version suggested for a mod of the pack (T4 of d-7985ee-16be41): from the last stable build, or
        from its notes, for the pack's target and the way it runs now; None when there is none, or it is the
        version pinned already. Only MongoDB."""
        bundle = await self.modpackDB.bundle_get(bundle_id)
        builds = await self.modpackDB.build_find(bundle_id)
        notes = [*await self.noteDB.find(bundle_id, project_id=project_id), *await self.noteDB.find(bundle_id, builds_only=True)]
        resolution = await self.modpackDB.resolution_get(bundle.id)  # type: ignore[arg-type]
        now = next((e for e in resolution.lock.entries if e.project_id == project_id), None) if resolution else None
        noted = {n.build_number for n in notes if n.build_number is not None}
        ids = sorted({n.version_id for n in notes if n.version_id}
                     | {e.version_id for b in builds if b.number in noted for e in b.lock.entries if e.project_id == project_id})
        catalog = {v.version_id: v for v in await self.modrinthDB.version_find_by_version_ids(ids)} if ids else {}
        loader = str(bundle.loader.value)

        def fits(version_id: str) -> bool:
            found = catalog.get(version_id)
            return found is not None and bundle.version in found.game_versions and loader in found.loaders

        suggested = suggested_version(project_id, builds, notes, bundle.version, loader, now.via if now else None, fits)
        if suggested is None or bundle.pins.get(project_id) == suggested.version_id:
            return None
        return suggested

    async def version_changelog(self, project_id: str, version_id: str) -> tuple[Optional[str], str]:
        """A version's changelog when its history unfolds it (D12, P4 of d-7985ee-a68b5c): from the
        catalog, else from Modrinth with the comparison's deadline, then kept in the catalog. The text,
        and «ok», «failed» or «timed_out»."""
        preview = await self._preview({}, {project_id: version_id})
        if version_id in preview.timed_out:
            return None, "timed_out"
        if version_id in preview.failed:
            return None, "failed"
        return preview.changelogs.get(version_id), "ok"

    async def installed_builds(self, bundle_id: str) -> set[int]:
        """The builds of the pack installed on its linked servers (O8 B3: the list never folds them)."""
        servers = await self.pterodactylDB.server_find_by_bundle(bundle_id)
        return set((await self._installed_by_server(bundle_id, servers)).values())

    async def _versions_known(self, version_ids: Sequence[str]) -> dict[str, ModrinthVersion]:
        """These versions from the catalog, and the ones it lacks from Modrinth in one request (then
        kept). A version neither knows is absent."""
        found = {v.version_id: v for v in await self.modrinthDB.version_find_by_version_ids(sorted(set(version_ids)))}
        missing = sorted(set(version_ids) - found.keys())
        if missing:
            fetched = list(await self.modrinthAPI.version_get_many(missing))
            if fetched:
                await self.modrinthDB.version_upsert_many(fetched)
            found.update({v.version_id: v for v in fetched})
        return found

    async def pin_downgrades(self, bundle: ModpackBundle, pins: Mapping[str, str],
                             fetch: bool = True,
                             sources: Optional[dict[str, dict[str, list[str]]]] = None) -> dict[str, PinDowngrade]:
        """The pins (project id -> version id) before their mod's floor (F27, d-7985ee-322302): the
        floor is the newest of the versions the build in force and the linked servers run that is
        for the pack's Minecraft version, and a pin goes back when it was published before it (a pin
        for another Minecraft version or loader is a branch change, not a step back). With `fetch`,
        a version the catalog lacks is read from Modrinth; without it, that pin is left out."""
        sources = sources if sources is not None else await self._floor_sources(bundle)
        wanted = {p: v for p, v in pins.items() if p in sources}
        if not wanted:
            return {}
        ids = [*wanted.values(), *(v for p in wanted for v in sources[p])]
        if fetch:
            versions = await self._versions_known(ids)
        else:
            versions = {v.version_id: v for v in await self.modrinthDB.version_find_by_version_ids(sorted(set(ids)))}
        projects = {p.project_id: p for p in await self.modrinthDB.project_find_by_modrinth_id(sorted(wanted))}
        titles = {i: p.title for i, p in projects.items()}
        target = Target(game_version=bundle.version, loader=str(bundle.loader.value), channels=frozenset(bundle.channels))

        def fits(found: ModrinthVersion, project_id: str) -> bool:
            """As the resolver's floor (Target.fits): this game version, a loader the pack runs for
            the project's type, and listed (review, 2026-10-12)."""
            kind = project_kind(projects[project_id].project_type.value, projects[project_id].loaders) if project_id in projects else "mod"
            return (bundle.version in found.game_versions and bool(target.loaders(kind) & set(found.loaders))
                    and str(found.status.value) == "listed")

        def facts(found: ModrinthVersion) -> VersionFacts:
            return VersionFacts(published=found.date_published, game_versions=tuple(found.game_versions),
                                loaders=tuple(found.loaders))

        found_downgrades: dict[str, PinDowngrade] = {}
        for project_id, pin_id in wanted.items():
            pinned = versions.get(pin_id)
            floors = [versions[v] for v in sources[project_id] if v in versions and fits(versions[v], project_id)]
            if pinned is None or not floors:
                continue
            floor = max(floors, key=lambda v: as_utc(v.date_published))
            if floor.version_id != pin_id and direction(facts(floor), facts(pinned)) == "down":
                found_downgrades[project_id] = PinDowngrade(
                    project_id=project_id, title=titles.get(project_id, project_id), floor_version=floor.version_id,
                    floor_number=floor.version_number, pin_version=pin_id, pin_number=pinned.version_number,
                    used_by=sources[project_id][floor.version_id])
        return found_downgrades

    async def _resolve(self, request: ResolveRequest, check: bool = False, prior: Sequence[str] = (),
                       local_only: bool = False, report: Optional[Report] = None) -> Lock:
        """
        Resolve from the catalog, asking Modrinth only for what it lacks (spec 2026-10-09-economia-de-
        requests, F2). With `check`, every project the catalog already accounts for is compared
        with Modrinth before it is used: the `prior` ones at once, the rest as resolution reaches
        them, each batch in one request for the projects and one for their new versions. Whatever
        is fetched is stored as it arrives: a failure halfway keeps it. With `local_only`, needing
        Modrinth raises _NeedsModrinth instead. `report` hears what is processed and how far.
        """
        catalog = Catalog()
        checked: set[str] = set()
        if check and prior:
            if report is not None:
                await report("Revisando cambios en Modrinth", 0, 1)
            await self._check(list(prior), request.target.game_version, checked)
        lock = resolve(request, catalog)
        for _ in range(RESOLVE_ROUNDS):
            if lock.complete:
                return await self._free_loaded(catalog, lock, request, check, checked, local_only, report)
            await self._load(catalog, lock, request, check, checked, local_only, report)
            lock = resolve(request, catalog)
        return lock

    async def _free_loaded(self, catalog: Catalog, lock: Lock, request: ResolveRequest, check: bool, checked: set[str],
                           local_only: bool, report: Optional[Report]) -> Lock:
        """The complete lock, with the free choice of its origin-pinned mods (O2, `Lock.free`) once
        their versions are read: the same path as the rest, a round or two. With `local_only`, what
        the catalog lacks for it is left for the catalog job, never waited for: the pins are what the
        lock takes, so it is complete either way."""
        for _ in range(2):
            if not lock.free_needs:
                return lock
            needs = lock.free_needs
            floors = {v for p in needs for v in request.floors.get(p, [])}
            alone = resolve(free_request(request), catalog)
            wanting = Lock(entries=[], problems=[], suggestions=[], needs_versions=alone.needs_versions & floors,
                           needs_projects=alone.needs_projects & needs, needs_types=alone.needs_types & needs,
                           needs_bridged=alone.needs_bridged & needs)
            try:
                await self._load(catalog, wanting, request, check, checked, local_only, report)
            except _NeedsModrinth:
                return lock
            again = resolve(request, catalog)
            if not again.complete:
                return lock
            lock = again
        return lock

    async def _load(self, catalog: Catalog, lock: Lock, request: ResolveRequest, check: bool, checked: set[str],
                    local_only: bool = False, report: Optional[Report] = None) -> None:
        """Put in `catalog` what `lock` needs: from MongoDB when the catalog accounts for it, else
        from Modrinth (each project's versions for the target, once; projects and versions by id,
        in batches)."""
        game_version = request.target.game_version
        wanted_types = sorted(lock.needs_projects | lock.needs_types)
        if wanted_types:
            stored = {p.project_id: p for p in await self.modrinthDB.project_find_by_modrinth_id(wanted_types)}
            since = self.clock() - LACKS_RECHECK
            unknown = await self.modrinthDB.unknown_find([i for i in wanted_types if i not in stored], since)
            missing = [i for i in wanted_types if i not in stored and i not in unknown]
            if missing and local_only:
                raise _NeedsModrinth()
            fetched = {p.project_id: p for p in await self._projects_fetch(missing)} if missing else {}
            # What Modrinth does not know is remembered: a day without asking again (F6).
            await self.modrinthDB.unknown_add([i for i in missing if i not in fetched], self.clock())
            for project_id in wanted_types:
                found = fetched.get(project_id) or stored.get(project_id)
                catalog.types[project_id] = project_kind(found.project_type.value, found.loaders) if found else "unknown"
                if found is not None and found.loaders:
                    catalog.loaders[project_id] = set(found.loaders)
        if lock.needs_projects:
            needed = sorted(lock.needs_projects)
            if check:
                await self._check([i for i in needed if i not in checked], game_version, checked)
            records = {(r.project_id, tuple(r.loaders)): r
                       for r in await self.modrinthDB.version_lists_find(needed, game_version)}
            targets = {i: sorted(request.target.loaders(catalog.types.get(i, "mod"))) for i in needed}
            cold = [i for i in needed if (i, tuple(targets[i])) not in records]
            if cold and local_only:
                raise _NeedsModrinth()
            fetched_cold = 0
            # Every listed version the catalog accounts for, in one query for the round (code review,
            # 2026-10-09: it was one per project).
            listed_ids = sorted({i for p in needed if (p, tuple(targets[p])) in records
                                 for i in records[(p, tuple(targets[p]))].version_ids})
            listed: dict[str, list[ModrinthVersion]] = {}
            for version in await self.modrinthDB.version_find_by_version_ids(listed_ids) if listed_ids else []:
                listed.setdefault(version.project_id, []).append(version)
            for project_id in needed:
                loaders = targets[project_id]
                record = records.get((project_id, tuple(loaders)))
                if record is not None:
                    versions = listed.get(project_id, [])
                else:
                    if report is not None:
                        await report("Versiones de los mods", fetched_cold, len(cold))
                    versions = await self._versions_fetch(project_id, loaders, game_version)
                    fetched_cold += 1
                    checked.add(project_id)
                catalog.by_project.setdefault(project_id, [])
                for version in versions:
                    if game_version in version.game_versions and set(loaders) & set(version.loaders):
                        catalog.add(candidate(version))
            if cold and report is not None:
                await report("Versiones de los mods", fetched_cold, len(cold))
        if lock.needs_bridged:
            bridged = sorted(lock.needs_bridged)
            guests = sorted(request.target.loaders_with_bridges("mod") - request.target.loaders("mod"))
            bridged_lists = {r.project_id: r for r in await self.modrinthDB.version_lists_find(bridged, game_version)
                             if r.loaders == guests}
            if local_only and any(i not in bridged_lists for i in bridged):
                raise _NeedsModrinth()
            for project_id in bridged:
                bridged_list = bridged_lists.get(project_id)
                if bridged_list is not None:
                    versions = await self.modrinthDB.version_find_listed(project_id, bridged_list.version_ids)
                else:
                    versions = await self._versions_fetch(project_id, guests, game_version)
                    checked.add(project_id)
                catalog.bridged_loaded.add(project_id)
                for version in versions:
                    if game_version in version.game_versions and set(guests) & set(version.loaders):
                        catalog.add(candidate(version))
        if lock.needs_versions:
            asked = sorted(lock.needs_versions)
            stored_versions = await self.modrinthDB.version_find_by_version_ids(asked)
            gone = await self.modrinthDB.gone_find(asked, self.clock() - LACKS_RECHECK)
            catalog.gone |= gone
            missing_ids = sorted(set(asked) - {v.version_id for v in stored_versions} - gone)
            if missing_ids and local_only:
                raise _NeedsModrinth()
            fetched_versions = list(await self.modrinthAPI.version_get_many(missing_ids)) if missing_ids else []
            if fetched_versions:
                await self.modrinthDB.version_upsert_many(fetched_versions)
            not_returned = set(missing_ids) - {v.version_id for v in fetched_versions}
            catalog.gone |= not_returned
            await self.modrinthDB.gone_add(sorted(not_returned), self.clock())
            for version in [*stored_versions, *fetched_versions]:
                catalog.add(candidate(version))

    async def _versions_fetch(self, project_id: str, loaders: list[str], game_version: str) -> list[ModrinthVersion]:
        """A project's versions for a target, from Modrinth (the first time only), stored at once with
        the list of ids the project names now."""
        versions = list(await self.modrinthAPI.project_versions(project_id, loaders, [game_version]))
        if versions:
            await self.modrinthDB.version_upsert_many(versions)
        stored = await self.modrinthDB.project_find_by_modrinth_id([project_id])
        listed = set(stored[0].versions) if stored else set()
        await self.modrinthDB.version_list_save(ModrinthVersionList(
            project_id=project_id, game_version=game_version, loaders=loaders,
            version_ids=sorted(listed | {v.version_id for v in versions}), fetched_at=self.clock()))
        return versions

    async def _projects_fetch(self, project_ids: list[str]) -> list[ModrinthProject]:
        """Projects from Modrinth, in batches, stored."""
        found = list(await self.modrinthAPI.project_get_many(project_ids)) if project_ids else []
        if found:
            await self.modrinthDB.project_upsert_many(found)
        return found

    async def _check(self, project_ids: list[str], game_version: str, checked: set[str]) -> None:
        """Compare what the catalog accounts for of these projects with what Modrinth lists now: one
        request for the projects (by batch), one for the versions it lists that the catalog lacks.
        A version it no longer lists stops being used. Projects without a list are left to fetch."""
        records = await self.modrinthDB.version_lists_find(project_ids, game_version)
        known = sorted({r.project_id for r in records})
        checked.update(project_ids)
        if not known:
            return
        current = {p.project_id: set(p.versions) for p in await self._projects_fetch(known)}
        new_ids = sorted({i for r in records for i in current.get(r.project_id, set()) - set(r.version_ids)})
        fetched = list(await self.modrinthAPI.version_get_many(new_ids)) if new_ids else []
        if fetched:
            await self.modrinthDB.version_upsert_many(fetched)
        for record in records:
            listed = current.get(record.project_id, set())
            record.version_ids = sorted(listed)
            record.fetched_at = self.clock()
            await self.modrinthDB.version_list_save(record)

    # Builds (i-7985ee-098611).

    # Any build, a test one too, is «Publicar builds» for a key (d-7985ee-9d3845).
    @key_area(Area.BUILDS, "edit", pack="bundle_id")
    async def build_request(self, bundle_id: str, actor: Actor, test: bool = False) -> Job:
        """
        "Crear build" in the panel (E9): resolved from the catalog first, with no request, a pack
        that cannot be built is refused at once (BuildBlocked, as build_create). Otherwise, or when
        the catalog lacks something, the build job: it checks Modrinth (bringing what is missing),
        resolves and freezes (build_create). Asking again while it is queued or running gives that job;
        asking for the other kind (a test build, O8 B1, or a normal one) is a 409 (user-walk W6).
        """
        bundle = await self.modpackDB.bundle_get(bundle_id)
        request = await self._request(bundle)
        try:
            lock = await self._resolve(request, local_only=True)
        except _NeedsModrinth:
            # The catalog lacks something: the build job brings it itself, one click (if that leaves
            # the build blocked, the dialog opens as the job ends).
            pass
        else:
            await self._resolution_save(bundle, request, lock)
            _refuse_blocked(lock, await self._blocked_titles(lock))
        key = f"build:{bundle_id}"
        payload: dict[str, Any] = {"bundle_id": bundle_id, **({"test": True} if test else {})}
        try:
            job = await self.jobDB.enqueue("build_create", key=key, payload=payload, requested_by=actor.ref())
        except HTTP_409_CONFLICT:
            active = await self.jobDB.active_for(key)
            if active is None:
                raise
            if bool(active.payload.get("test", False)) != test:
                raise HTTP_409_CONFLICT(BUILD_OTHER_KIND[bool(active.payload.get("test", False))]) from None
            return active
        await self.audit.record(actor, "build.request", _bundle(bundle_id), {"job_id": str(job.id)})
        return job

    async def last_failed_job(self, bundle_id: str) -> Optional[Job]:
        """The pack's newest job of its catalog or its build if it failed just now (code review,
        2026-10-09: a failed job ended with no word); None otherwise."""
        found = [j for j in [await self.jobDB.last_for_key(_catalog_key(bundle_id)),
                             await self.jobDB.last_for_key(f"build:{bundle_id}")]
                 if j is not None and j.status == "failed" and j.finished_at is not None]
        if not found:
            return None
        newest = max(found, key=lambda j: as_utc(j.finished_at))  # type: ignore[arg-type]
        return newest if self.clock() - as_utc(newest.finished_at) <= BLOCKED_BUILD_RECENT else None  # type: ignore[arg-type]

    async def last_build_test(self, bundle_id: str) -> bool:
        """Whether the pack's last build job was a test build's (O8 B1): the dialog it opens when blocked
        builds a test too."""
        last = await self.jobDB.last_for_key(f"build:{bundle_id}")
        return last is not None and bool(last.payload.get("test", False))

    async def last_build_blocked(self, bundle_id: str) -> bool:
        """Whether the pack's last build job ended just now without a build, blocked by what its check found."""
        last = await self.jobDB.last_for_key(f"build:{bundle_id}")
        if last is None or last.active or last.finished_at is None:
            return False
        finished = as_utc(last.finished_at)
        # Only just now: an old blocked build does not reopen the dialog when another job ends.
        return self.clock() - finished <= BLOCKED_BUILD_RECENT and bool(last.checkpoint.get("build", {}).get("blocked"))

    async def _build_run(self, job: Job, context: JobContext) -> None:
        bundle_id = job.payload["bundle_id"]
        asked = job.requested_by
        if asked is None:
            raise JobFailed("A build with no one who asked for it is not made: it would not appear in the audit")
        # Who asked, for the audit: the identity is iss + sub; a build needs no operator role. Asked with an API key,
        # the key again (task 8): spent since, the build is not made.
        try:
            actor = await job_actor(asked, self.keys)
        except InvalidToken:
            raise JobFailed(KEY_SPENT) from None

        async def run() -> dict[str, Any]:
            try:
                build = await self.build_create(bundle_id, actor, report=context.progress, job_id=str(job.id),
                                                test=bool(job.payload.get("test", False)))
            except BuildBlocked as blocked:
                return {"blocked": True, "problems": len(blocked.lock.problems), "undecided": len(blocked.lock.undecided)}
            return {"number": build.number}

        await context.step("build", run)

    async def _blocked_titles(self, lock: Lock) -> dict[str, str]:
        """The catalog's titles of the mods a blocked build names (d-7985ee-dc3f20); none when it is not blocked."""
        named = {p.project_id for p in lock.problems if p.project_id} | {e.project_id for e in lock.undecided}
        if not named:
            return {}
        return {p.project_id: p.title for p in await self.modrinthDB.project_find_by_modrinth_id(sorted(named))}

    async def build_create(self, bundle_id: str, actor: Actor, report: Optional[Report] = None,
                           job_id: Optional[str] = None, test: bool = False) -> ModpackBuild:
        """
        Resolve the bundle and freeze the lock as its next build; latest moves to it, unless it is a
        test build (O8 B1): that one never moves it, on a retry neither (user-walk W5).

        Refused with 409 when the lock is not complete, has problems, or has mods whose place on
        the server waits for the admin: a build is something that can be deployed as it is.

        :return: The new build.
        """
        if job_id is not None:
            # A retry of the job that already inserted its build (code review, 2026-10-09): that one,
            # with the pointer moved (idempotent), never a second build.
            done = next((b for b in await self.modpackDB.build_find(bundle_id) if b.job_id == job_id), None)
            if done is not None:
                if not done.test:
                    await self.modpackDB.bundle_latest_build(bundle_id, done.number)
                return done
        bundle = await self.modpackDB.bundle_get(bundle_id)
        request = await self._request(bundle)
        lock = await self._resolve_checked(bundle, request, check=True, report=report)
        if await self._reread_versions([e.version_id for e in lock.entries]):
            lock = await self._resolve(request, report=report)
        await self._resolution_save(bundle, request, lock)
        _refuse_blocked(lock, await self._blocked_titles(lock))
        if report is not None:
            await report("Congelando el build", 1, 1)
        loader_version = bundle.loader_version or await self._loader_version(str(bundle.loader.value), bundle.version)
        builds = await self.modpackDB.build_find(bundle_id)
        number = (builds[0].number if builds else 0) + 1
        build = await self.modpackDB.build_insert(ModpackBuild(
            bundle_id=bundle.id, number=number, created_at=datetime.now(timezone.utc),  # type: ignore[arg-type]
            loader_version=loader_version, local_files=bundle.local_files, request=request, lock=lock, job_id=job_id,
            test=test))
        if not test:
            await self.modpackDB.bundle_latest_build(bundle_id, number)
        await self.audit.record(actor, "build.create", _bundle(bundle_id), {"number": number, **({"test": True} if test else {})})
        if self.notifier is not None:
            # A test says so (H4, d-7985ee-3bb53b): not taken for a release.
            await self.notifier.notify(
                f"🧪 {bundle.name}: build {number} creado sin aprobar, {len(lock.entries)} archivos." if test
                else f"📦 {bundle.name}: build {number} creado, {len(lock.entries)} archivos.")
        return build

    async def _reread_versions(self, version_ids: list[str]) -> bool:
        """M3: read the lock's versions again, a hundred a request, and store them. An author can edit
        a version in place (game versions, loaders, channel, dependencies, files) and the project's
        version list does not show it. True if any stored one changed in a way resolution reads."""
        if not version_ids:
            return False
        fields = {"game_versions", "loaders", "version_type", "status", "dependencies", "files"}
        stored = {v.version_id: v.model_dump(include=fields, mode="json")
                  for v in await self.modrinthDB.version_find_by_version_ids(version_ids)}
        fresh = await self.modrinthAPI.version_get_many(version_ids)
        if fresh:
            await self.modrinthDB.version_upsert_many(fresh)
        return any(stored.get(v.version_id) != v.model_dump(include=fields, mode="json") for v in fresh)

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def build_find(self, bundle_id: str, *, actor: Optional[Actor]) -> list[ModpackBuild]:
        return await self.modpackDB.build_find(bundle_id)

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def build_page(self, bundle_id: str, *, actor: Optional[Actor], before: Optional[str] = None,
                         limit: int = DEFAULT_LIMIT) -> Page[ModpackBuild]:
        """A page of a pack's builds, newest first (T12)."""
        return await self.modpackDB.build_page(bundle_id, before, clamp(limit))

    async def latest_builds(self) -> list[tuple[ModpackBundle, Optional[ModpackBuild]]]:
        """Every bundle with its newest build, or None if it has none yet."""
        bundles = await self.modpackDB.bundle_find().to_list()
        latest = await self.modpackDB.build_find_latest(bundles)
        return [(bundle, latest.get(bundle.id) if bundle.id is not None else None) for bundle in bundles]

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def build_get(self, bundle_id: str, number: int, *, actor: Optional[Actor]) -> ModpackBuild:
        return await self.modpackDB.build_get(bundle_id, number)

    @key_area(Area.MODPACKS, "read", pack="bundle_id")
    async def build_mrpack(self, bundle_id: str, number: int, *, actor: Optional[Actor]) -> tuple[str, bytes]:
        """
        A build as a .mrpack for players (i-7985ee-7352b3): the same files the server gets, by
        their Modrinth URL, validated against the format before it is returned.

        :return: A file name and the archive. 409 if the build has no loader version, or if the
            index would break the format.
        """
        bundle = await self.modpackDB.bundle_get(bundle_id)
        build = await self.modpackDB.build_get(bundle_id, number)
        if build.loader_version is None:
            raise HTTP_409_CONFLICT(f"Build {number} has no {build.request.target.loader} version: set the "
                                    "bundle's loader_version and create a new build")
        index = mrpack_index(name=bundle.name, version_id=str(number), summary=bundle.description,
                             game_version=build.request.target.game_version, loader=build.request.target.loader,
                             loader_version=build.loader_version, entries=build.lock.entries)
        try:
            data = write_mrpack(index)
        except ValueError as error:
            raise HTTP_409_CONFLICT(f"Build {number} does not produce a valid .mrpack: {error}") from error
        safe = re.sub(r"[^A-Za-z0-9._-]+", "-", bundle.name).strip("-") or "modpack"
        return f"{safe}-{number}.mrpack", data

    @key_area(Area.BUILDS, "edit", pack="bundle_id")
    async def build_recommend(self, bundle_id: str, number: int, actor: Actor) -> ModpackBundle:
        """Point recommended at an existing build; going back is pointing at an older one. Never at a
        test build (H2, d-7985ee-3bb53b): it is approved first, or with `build_approve(recommend=True)`.
        A key never moves it back (`_refuse_older`)."""
        await self._refuse_older(bundle_id, number, actor)
        if (await self.modpackDB.build_get(bundle_id, number)).test:
            raise HTTP_409_CONFLICT(f"Build {number} is not approved: approve it first.")
        bundle = await self.modpackDB.bundle_recommend_build(bundle_id, number)
        await self.audit.record(actor, "build.recommend", _bundle(bundle_id), {"number": number})
        return bundle

    async def _refuse_older(self, bundle_id: str, number: int, actor: Actor) -> None:
        """403 for a key that would recommend a build older than the one in force (the recommended, else the
        latest): «Actualizar…» takes the recommended, so it is a step back waiting for the operator (point 6 of
        d-7985ee-658aa9). Forward is open. Read only for a key."""
        if not key_limited(actor):
            return
        bundle = await self.modpackDB.bundle_get(bundle_id)
        in_force = bundle.recommended_build or bundle.latest_build
        if in_force is not None and number < in_force:
            key_dangerous(actor, f"recommend build {number}, older than build {in_force} in force")

    @key_area((Area.MODPACKS, Area.BUILDS), "edit", pack="bundle_id")
    async def build_patch(self, bundle_id: str, number: int, fields: Mapping[str, Any], actor: Actor) -> ModpackBuild:
        """`PATCH …/build/{number}` (O8 B2, B3): its name (Modpacks), its star (Modpacks) and «estable» (Publicar
        builds, A2), each only when sent. Every area the fields need is asked before anything is written, so a key
        that may name but not mark stable gets its 403 with nothing changed."""
        assert fields, "the route refuses an empty PATCH (422) before it calls this"
        if "name" in fields or "starred" in fields:
            key_require(actor, Area.MODPACKS, "edit")
        if "stable" in fields:
            key_require(actor, Area.BUILDS, "edit")
        build: Optional[ModpackBuild] = None
        if "name" in fields:
            build = await self.build_name(bundle_id, number, fields["name"], actor)
        if "starred" in fields:
            build = await self.build_star(bundle_id, number, bool(fields["starred"]), actor)
        if "stable" in fields:
            build = await self.build_stable(bundle_id, number, bool(fields["stable"]), actor)
        assert build is not None
        return build

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def build_name(self, bundle_id: str, number: int, name: Optional[str], actor: Actor) -> ModpackBuild:
        """Name a build (O8 B2): trimmed, at most 60 characters; empty takes the name away."""
        build = await self.modpackDB.build_set(bundle_id, number, {"name": build_name(name)})
        await self.audit.record(actor, "build.name", _bundle(bundle_id), {"number": number, "name": build.name})
        return build

    @key_area(Area.BUILDS, "edit", pack="bundle_id")
    async def build_stable(self, bundle_id: str, number: int, stable: bool, actor: Actor) -> ModpackBuild:
        """Mark a build «estable», or take the mark away (O8 tanda 2, T3b of d-7985ee-16be41). A test is
        approved first, as for recommending it (409)."""
        if stable and (await self.modpackDB.build_get(bundle_id, number)).test:
            raise HTTP_409_CONFLICT("Approve the build before marking it stable.")
        build = await self.modpackDB.build_set(bundle_id, number, {"stable": stable})
        await self.audit.record(actor, "build.stable", _bundle(bundle_id), {"number": number, "stable": stable})
        return build

    @key_area(Area.MODPACKS, "edit", pack="bundle_id")
    async def build_star(self, bundle_id: str, number: int, starred: bool, actor: Actor) -> ModpackBuild:
        """Star a build or take its star away (O8 B3): the state is said, never toggled (user-walk W14)."""
        build = await self.modpackDB.build_set(bundle_id, number, {"starred": starred})
        await self.audit.record(actor, "build.star", _bundle(bundle_id), {"number": number, "starred": starred})
        return build

    @key_area(Area.BUILDS, "edit", pack="bundle_id")
    async def build_approve(self, bundle_id: str, number: int, actor: Actor, recommend: bool = False) -> ApproveResult:
        """
        Approve a test build (O8 B1): it becomes a normal build, latest moves to it if it is the newest
        ($max), and with `recommend` it is the recommended too. A build already approved, or never a
        test, is left as it is (`approved` False), and never recommended by this call: «Aprobar y
        recomendar» was a test's action, and from a stale page it would move the recommended silently
        (review of tanda 1); `recommended` says whether it is the recommended, and `build_recommend`
        moves it. 404 if it does not exist. A key never approves and recommends a test older than the
        build in force (`_refuse_older`).
        """
        build = await self.modpackDB.build_get(bundle_id, number)
        if recommend and build.test:
            await self._refuse_older(bundle_id, number, actor)
        approved =await self.modpackDB.build_approve(bundle_id, number)
        if approved:
            await self.modpackDB.bundle_latest_build(bundle_id, number)
            await self.audit.record(actor, "build.approve", _bundle(bundle_id), {"number": number, "recommend": recommend})
        if recommend and approved:
            bundle = await self.modpackDB.bundle_recommend_build(bundle_id, number)
        else:
            bundle = await self.modpackDB.bundle_get(bundle_id)
        if approved and self.notifier is not None:
            await self.notifier.notify(f"📦 {bundle.name}: build {number} aprobado.")
        newer = sorted(b.number for b in await self.modpackDB.build_find(bundle_id) if b.number > number)
        return ApproveResult(bundle=bundle, approved=approved, in_force=bundle.recommended_build or bundle.latest_build,
                             newer=newer, recommended=bundle.recommended_build == number, created_at=build.created_at)

    # Changes between locks (N3).

    async def change_preview(self, before: Lock, after: Lock) -> ChangePreview:
        """
        What changes from one lock to another, with the changelogs of the versions that arrive.

        A changelog comes from the catalog, or else from Modrinth, and is then kept in the catalog.
        A read that fails marks its version in `failed`: the preview never raises for it. Like
        `resolve`, it writes only to the catalog of Modrinth data.
        """
        return await self._preview({e.project_id: e.version_id for e in before.entries},
                                   {e.project_id: e.version_id for e in after.entries},
                                   {e.version_id: e.version_number for e in [*before.entries, *after.entries]})

    async def _preview(self, before: dict[str, str], after: dict[str, str],
                       numbers: Optional[dict[str, str]] = None, pins: Optional[Mapping[str, str]] = None) -> ChangePreview:
        """`change_preview` on maps of project id to version id; `numbers` are the version numbers
        already known, the others are read from the catalog (never from Modrinth), as are the dates
        that tell a step back (F27). `pins` are the pack's, to tell a step back that is a pin's."""
        changes = diff_entries(before, after)
        shown = {v for c in [*changes.added, *changes.removed, *changes.changed] for v in (c.from_version, c.to_version) if v}
        stored_shown = {v.version_id: v for v in await self.modrinthDB.version_find_by_version_ids(sorted(shown))}
        known = {**{i: v.version_number for i, v in stored_shown.items()}, **(numbers or {})}
        known = {v: n for v, n in known.items() if v in shown}

        def facts(version_id: Optional[str]) -> Optional[VersionFacts]:
            found = stored_shown.get(version_id) if version_id else None
            return None if found is None else VersionFacts(
                published=found.date_published, game_versions=tuple(found.game_versions), loaders=tuple(found.loaders))

        every = {c.project_id: direction(facts(c.from_version), facts(c.to_version)) for c in changes.changed}
        directions: dict[str, str] = {p: d for p, d in every.items() if d in ("down", "branch")}
        pinned = {c.project_id for c in changes.changed if pins and pins.get(c.project_id) == c.to_version}
        arriving = sorted({c.to_version for c in changes.added + changes.changed if c.to_version})
        changelogs: dict[str, Optional[str]] = {}
        for version_id in arriving:
            stored = stored_shown.get(version_id)
            if stored is not None and stored.changelog is not None:
                changelogs[version_id] = stored.changelog or None
        missing = [v for v in arriving if v not in changelogs]
        failed: set[str] = set()
        timed_out: set[str] = set()

        async def fetch() -> None:
            # M6: a hundred versions a request, changelog included (labrinth's default), instead
            # of one request per version. A version without text is stored empty, never asked again.
            for start in range(0, len(missing), ID_CHUNK):
                chunk = missing[start:start + ID_CHUNK]
                try:
                    versions = await self.modrinthAPI.version_get_many(chunk)
                except Exception:
                    logger.warning("changelogs of %d versions not available", len(chunk), exc_info=True)
                    failed.update(chunk)
                    continue
                versions = [v.model_copy(update={"changelog": v.changelog or ""}) for v in versions]
                if versions:
                    await self.modrinthDB.version_upsert_many(versions)
                for version in versions:
                    changelogs[version.version_id] = version.changelog or None
                failed.update(v for v in chunk if v not in changelogs)

        if missing:
            try:
                await asyncio.wait_for(fetch(), timeout=self.changelog_deadline)
            except asyncio.TimeoutError:
                timed_out.update(v for v in missing if v not in changelogs and v not in failed)
        return ChangePreview(changes=changes, changelogs=changelogs, failed=failed, timed_out=timed_out,
                             numbers=known, directions=directions, pinned=pinned,
                             up={p for p, d in every.items() if d == "up"})

    async def compare_builds(self, bundle_id: str, from_number: int, to_number: int) -> ChangePreview:
        """The change from one build of the bundle to another; 404 if either does not exist."""
        before = await self.modpackDB.build_get(bundle_id, from_number)
        after = before if to_number == from_number else await self.modpackDB.build_get(bundle_id, to_number)
        numbers = {e.version_id: e.version_number for e in [*before.lock.entries, *after.lock.entries]}
        # The pins are the newer build's own, never the pack's of today (O8, user-walk W17).
        preview = await self._preview({e.project_id: e.version_id for e in before.lock.entries},
                                      {e.project_id: e.version_id for e in after.lock.entries}, numbers,
                                      pins=after.request.pins)
        moved = {c.project_id for c in [*preview.changes.added, *preview.changes.changed, *preview.changes.removed]}
        reasons = {e.project_id: change_reason(e, before.request.pins) for e in before.lock.entries if e.project_id in moved}
        reasons |= {e.project_id: change_reason(e, after.request.pins) for e in after.lock.entries if e.project_id in moved}
        verdicts = {n: v for n, v in (await self.build_verdicts(bundle_id)).items() if n in (from_number, to_number)}
        arriving = sorted({c.to_version for c in [*preview.changes.added, *preview.changes.changed] if c.to_version})
        notes: dict[str, list[Any]] = {}
        for found in await self.noteDB.find(bundle_id, version_ids=arriving) if arriving else []:
            if found.project_id and len(notes.setdefault(found.project_id, [])) < COMPARE_NOTES:
                notes[found.project_id].append(found)
        target = after.request.target
        known = await warnings_for(self.knowledgeDB, self.modrinthDB, {e.project_id: e.version_id for e in after.lock.entries},
                                   target.game_version, target.loader, suspected=True)
        return preview.model_copy(update={"verdicts": verdicts, "notes": notes, "known": known,
                                          "request": request_changes(before.request, after.request, numbers),
                                          "reasons": reasons, "summary": summary_of(preview.changes, {**preview.directions, **{p: "up" for p in preview.up}})})

    async def update_preview(self, updates: list[AvailableUpdate], bundle_id: Optional[str] = None,
                             build_number: Optional[int] = None) -> ChangePreview:
        """What the updates of a check change, with the changelogs of the versions that arrive. An
        update stored without version ids (before they were kept) is left out. With the check's pack and
        build, what the knowledge base confirmed in that build with the updates applied (O8 tanda 3, K-Q3):
        a mod that does not change can be half of the pair. A read."""
        usable = [u for u in updates if u.from_version_id and u.to_version_id]
        numbers = {i: n for u in usable for i, n in ((u.from_version_id, u.from_version), (u.to_version_id, u.to_version))}
        preview = await self._preview({u.project_id: u.from_version_id for u in usable},
                                      {u.project_id: u.to_version_id for u in usable}, numbers)
        if bundle_id is not None and build_number is not None:
            build = await self.modpackDB.build_get(bundle_id, build_number)
            after = {e.project_id: e.version_id for e in build.lock.entries} | {u.project_id: u.to_version_id for u in usable}
            preview.known = await warnings_for(self.knowledgeDB, self.modrinthDB, after,
                                               build.request.target.game_version, build.request.target.loader)
        return preview

    async def server_change_preview(self, server_id: str, build_number: int) -> ChangePreview:
        """
        What updating a server to a build would change: what its latest scan identified, against
        what the build puts on the server (the entries that go there, not the client-only ones).
        409 if the server has no bundle or no scan; 404 if the build does not exist. A read.
        """
        server = await self.pterodactylDB.server_get(server_id)
        if server.bundle_id is None:
            raise HTTP_409_CONFLICT(f"Server '{server_id}' is not linked to a bundle")
        build = await self.modpackDB.build_get(server.bundle_id, build_number)
        scan = await self.pterodactylDB.scan_latest(server_id, SCAN_DIRECTORY)
        if scan is None:
            raise HTTP_409_CONFLICT("Scan the server before comparing")
        before = {f.project_id: f.version_id for f in scan.files
                  if f.status == "identified" and f.project_id and f.version_id}
        after = {e.project_id: e.version_id for e in build.lock.entries if e.server == "include"}
        bundle = await self.modpackDB.bundle_get(server.bundle_id)
        preview = await self._preview(before, after, {e.version_id: e.version_number for e in build.lock.entries},
                                      pins=bundle.pins)
        # What the real update's preflight would refuse (update.py), from this scan rather than a fresh one.
        jars = unexplained_for(compare(scan.files, build.lock.entries, build.local_files, bundle.claimed_files,
                                       bundle_projects=[p.project_id for p in bundle.projects]), bundle)
        if jars.in_pack or jars.foreign:
            preview.unexplained, preview.scanned_at = jars, scan.scanned_at
        labels = {b.key: b.label for b in BRIDGES}
        bridged: dict[str, int] = {}
        for entry in build.lock.entries:
            if entry.server == "include" and entry.via is not None:
                label = labels.get(entry.via, entry.via)
                bridged[label] = bridged.get(label, 0) + 1
        preview.bridged = bridged
        # What the knowledge base confirmed in what the build puts on the server (O8 tanda 3, K-Q3): a warning.
        preview.known = await warnings_for(self.knowledgeDB, self.modrinthDB, after, build.request.target.game_version,
                                           build.request.target.loader)
        return preview

    # Global replacement rules (d-7985ee-86fffa).

    @key_area(Area.REPLACEMENTS, "read")
    async def replacement_find(self, *, actor: Optional[Actor]) -> list[ModpackReplacement]:
        return await self.modpackDB.replacement_find()

    # A global rule reaches every pack: a key limited to some is a 403 (A6).
    @key_area(Area.REPLACEMENTS, "edit", all_packs=True)
    async def replacement_set(self, project_id: str, replacement: Optional[str], actor: Actor) -> ModpackReplacement:
        rule = await self.modpackDB.replacement_set(ModpackReplacement(project_id=project_id, replacement=replacement))
        await self.audit.record(actor, "replacement.set", _replacement(project_id), {"replacement": replacement})
        return rule

    @key_area(Area.REPLACEMENTS, "edit", all_packs=True)
    async def replacement_delete(self, project_id: str, actor: Actor) -> bool:
        if not await self.modpackDB.replacement_delete(project_id):
            raise HTTP_404_NOT_FOUND(f"No replacement rule for project '{project_id}'")
        await self.audit.record(actor, "replacement.delete", _replacement(project_id))
        return True

def _bundle(bundle_id: str) -> AuditTarget:
    return AuditTarget(kind="bundle", id=bundle_id)

def _replacement(project_id: str) -> AuditTarget:
    return AuditTarget(kind="replacement", id=project_id)
