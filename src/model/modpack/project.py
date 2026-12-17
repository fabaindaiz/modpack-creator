from beanie import Document, Indexed, PydanticObjectId
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field
from pymongo import ASCENDING, IndexModel
from typing import Annotated, Optional
from src.library.datatypes import CustomEnum
from src.library.resolution import Lock, ResolveRequest
from src.library.scan import ClaimedFile, LocalFile
from src.model.utils import AnswersItsId, MinecraftLoaders

class ProjectOrigin(CustomEnum):
    """Where a project of the pack came from (i-7985ee-063a3a, d-7985ee-b15dd4). Both resolve the
    same way; replacing the pack's content keeps what the admin added."""
    pack = "pack"
    admin = "admin"

class PinSource(CustomEnum):
    """Where a pinned version came from (O2, the minimal base of O8): the imported pack's own version,
    the admin's choice, what resolving freely takes, or what a scanned server runs."""
    pack = "pack"
    admin = "admin"
    resolution = "resolution"
    server = "server"

class PinOrigin(BaseModel):
    """One candidate version of a pinned mod, with where it came from and whether it passes the
    pack's validation (its Minecraft version, loader and channels, as the resolver checks them)."""
    source: PinSource = Field(description="Where the version came from: `pack` (the imported modpack's own), `admin` "
                              "(chosen by hand), `resolution` (what resolving freely takes) or `server` (what a "
                              "scanned server runs).")
    version_id: str = Field(description="The Modrinth version id.")
    version_number: Optional[str] = Field(default=None, description="Its version number, for people to read; null when "
                                          "not known.")
    # None when it was not checked (the version was not in the catalog).
    valid: Optional[bool] = Field(default=None, description="Whether it fits the modpack's Minecraft version, loader "
                                  "and channels; null when it was not checked.")
    # Why it does not pass, in the panel's words («Modrinth no la marca para 1.20.1»).
    problem: Optional[str] = Field(default=None, description="Why it does not fit, in the panel's words (Spanish); "
                                   "null when it fits or was not checked.")
    # What named it: the imported pack and its version, a server.
    label: Optional[str] = Field(default=None, description="What named it, for people to read: the imported modpack "
                                 "and its version, or a server.")
    at: Optional[datetime] = Field(default=None, description="When it was recorded; null in older records.")
    # The server whose scan offered it: one «servidor» origin per linked server (owner, 2026-10-22).
    # None for the other sources, and for a server's origin stored before (it is known by its label).
    server_id: Optional[str] = Field(default=None, description="The `_id` of the server whose scan offered it; null "
                                     "for the other sources.")

    @property
    def key(self) -> str:
        """What tells it from the others of the mod: its source, and a server's id."""
        return f"{self.source.value}:{self.server_id}" if self.server_id is not None else self.source.value

class PinRecord(BaseModel):
    """A mod's pin with its origins (O2): one per source, and the one the pack uses. `selected` is
    `resolution` (or None) when nothing is pinned: the resolver chooses freely. The bundle's `pins`
    keeps the version in use, so everything that reads pins reads it as before."""
    origins: list[PinOrigin] = Field(default_factory=list, description="Every candidate version of the mod, one per "
                                     "source (one per server for `server`).")
    selected: Optional[PinSource] = Field(default=None, description="The source in use; `resolution` or null when "
                                          "nothing is pinned and resolving chooses freely.")
    # Which origin of `selected` is in use, by its key, where a source has several (a server each);
    # None reads as the first of the source.
    selected_key: Optional[str] = Field(default=None, description="Which origin of that source is in use, as "
                                        "`server:<id>` when a source has several; null for the first one.")
    # How many times it was written: a write carries the revision it read, and is refused if another
    # wrote meanwhile (review, 2026-10-22). 0 for a record stored before, or none at all.
    rev: int = Field(default=0, description="Its revision, raised by each write: a change made from an older one is "
                     "refused with 409.")

    def origin(self, source: PinSource) -> Optional[PinOrigin]:
        return next((o for o in self.origins if o.source == source), None)

    def by_key(self, key: str) -> Optional[PinOrigin]:
        return next((o for o in self.origins if o.key == key), None)

    def in_use(self) -> Optional[PinOrigin]:
        """The origin the pack uses; None when nothing is pinned."""
        if self.selected is None:
            return None
        if self.selected_key is not None:
            return self.by_key(self.selected_key)
        return self.origin(self.selected)

class PastOrigin(BaseModel):
    """An origin a pin no longer has (O8 D2): replaced, dropped, or gone with its mod (`removed_mod`,
    P5 of d-7985ee-a68b5c), and when (`until`)."""
    origin: PinOrigin = Field(description="The origin as it was.")
    until: datetime = Field(description="When it was replaced or dropped.")
    removed_mod: bool = Field(default=False, description="Whether it went because the mod left the modpack.")

class PackProject(BaseModel):
    """A Modrinth project in a bundle, by its Modrinth id: a reference, not a copy of the project
    that would go stale as the catalog refreshes (i-7985ee-a17c2c)."""
    project_id: str = Field(description="The Modrinth project id.")
    origin: ProjectOrigin = Field(description="How it entered the modpack: `pack` (with an imported modpack) or "
                                  "`admin` (added by hand).")

class ModpackBundleCreate(BaseModel):
    """What a client may set when creating a bundle: never its content or build pointers, which
    only ModpackService changes. A request body, never stored: a field it does not know is a 422
    that names it, not a field ignored (T5 of d-7985ee-f3ccd6)."""
    model_config = ConfigDict(extra="forbid")
    name: str
    description: str
    version: str
    loader: MinecraftLoaders
    loader_version: Optional[str] = None
    channels: list[str] = ["release"]
    pins: dict[str, str] = {}
    replacements: dict[str, Optional[str]] = {}
    server_decisions: dict[str, bool] = {}

class ModpackBundlePatch(BaseModel):
    # A request body, never stored: `{"pinz": …}` is a 422, not a 200 that changes nothing.
    model_config = ConfigDict(extra="forbid")
    name: Optional[str] = None
    description: Optional[str] = None
    version: Optional[str] = None
    loader: Optional[MinecraftLoaders] = None
    loader_version: Optional[str] = None
    channels: Optional[list[str]] = None
    # The maps change key by key: a key left out stays. In pins and server_decisions a null value
    # removes the key (RFC 7396); in replacements null keeps its meaning, "drop the mod", so a
    # pack's rule is removed with its own route.
    pins: Optional[dict[str, Optional[str]]] = None
    replacements: Optional[dict[str, Optional[str]]] = None
    server_decisions: Optional[dict[str, Optional[bool]]] = None
    # The bridges turned on (batch C, d-7985ee-a8d395): the whole list is replaced.
    secondary_loaders: Optional[list[str]] = None
    # The dependencies required even for no accepted loader (d-7985ee-91fca5): the whole list is replaced.
    required_dependencies: Optional[list[str]] = None

# The fields of ModpackBundlePatch written key by key, and those where a null value removes the key.
BUNDLE_KEYED_FIELDS = ("pins", "replacements", "server_decisions")
BUNDLE_NULL_REMOVES = ("pins", "server_decisions")

class ModpackBundle(AnswersItsId, Document):
    """A modpack definition: what to resolve. What gets deployed is a build of it."""
    name: str = Field(description="The modpack's name.")
    description: str = Field(description="The modpack's description, for people to read.")
    # The game version.
    version: str = Field(description="The Minecraft version it is for, such as `1.20.1`.")
    loader: MinecraftLoaders = Field(description="The mod loader it runs on.")
    # The loader version, fixed by the admin. If unset, a build takes the stable one from the
    # loader's meta (Fabric, Quilt); NeoForge and Forge have none, so they need it set to export.
    loader_version: Optional[str] = Field(default=None, description="The loader version, fixed by hand; null to take "
                                          "the loader's stable one when a build is made (Forge and NeoForge need it "
                                          "set).")

    # Changed only through ModpackService, with atomic updates: concurrent additions all stay.
    projects: list[PackProject] = Field(default_factory=list, description="The Modrinth projects asked for; their "
                                        "dependencies are not listed, the resolution adds them.")
    # Jars not on Modrinth, by sha512 (d-7985ee-c8a15d): kept on the server, never exported.
    local_files: list[LocalFile] = Field(default_factory=list, description="Jars that are not on Modrinth: kept on "
                                         "the servers by an update, never put in an `.mrpack`.")
    # Jars on servers the admin confirmed as a project of this bundle (import candidates).
    claimed_files: list[ClaimedFile] = Field(default_factory=list, description="Jars on servers that Modrinth does "
                                             "not know by hash, confirmed by hand as one of its projects.")

    # What resolution reads (i-7985ee-7f735a). Defaults, so bundles stored before load as before.
    # Version channels allowed, most stable first.
    channels: list[str] = Field(default_factory=lambda: ["release"], description="The version channels it takes "
                                "(`release`, `beta`, `alpha`), most stable first.")
    # Modrinth project id → version id the admin fixed.
    pins: dict[str, str] = Field(default_factory=dict, description="The pinned mods: Modrinth project id to the "
                                 "version id it is fixed to.")
    # Modrinth project id → the origins of its pin (O2): where each candidate version came from and
    # which one is in use. A pin without a record (every pin stored before O2) reads as the admin's.
    pin_origins: dict[str, PinRecord] = Field(default_factory=dict, description="Where each pin's candidate "
                                              "versions came from and which one is in use, by Modrinth project id.")
    # Modrinth project id → what its pin's origins replaced or dropped, oldest first (O8 D2): written
    # with each record, and kept when the mod is removed (P5). The history shows it (`past_origins`).
    pin_history: dict[str, list[PastOrigin]] = Field(default_factory=dict, description="The origins each pin no "
                                                     "longer has, oldest first, by Modrinth project id.")
    # Modrinth project id → the last revision its pin record was written with. Kept when the mod is
    # removed, so a record written after it is added again never repeats a revision a read from before
    # the removal carries (review, 2026-10-26). Absent (every pack stored before) reads as 0.
    pin_revs: dict[str, int] = Field(default_factory=dict, description="The last revision of each pin record, by "
                                     "Modrinth project id; kept when the mod is removed.")
    # Modrinth project id of a dependency → substitute project id, or None to drop it (d-7985ee-1187f0). Added to the global
    # rules, and wins over them for the same project (d-7985ee-86fffa).
    replacements: dict[str, Optional[str]] = Field(default_factory=dict, description="This modpack's replacement "
                                                   "rules for dependencies: Modrinth project id to the project used "
                                                   "instead, or null to leave it out; they win over the global ones. A "
                                                   "mod the pack asked for is taken out with `project_remove`.")
    # Modrinth project id → whether an ambiguous mod goes on the server (d-7985ee-f0c7a6).
    server_decisions: dict[str, bool] = Field(default_factory=dict, description="Whether each mod that may or may "
                                              "not run on a server goes on it, by Modrinth project id.")
    # Modrinth project id → the least stable channel it also accepts ("beta" or "alpha"): the
    # admin's choice, or the version a server import found. It only has an effect while none of the
    # project's versions fits in `channels` (decided by the owner, 2026-10-09).
    channel_exceptions: dict[str, str] = Field(default_factory=dict, description="A less stable channel (`beta` or "
                                               "`alpha`) a mod also accepts, by Modrinth project id; it applies only "
                                               "while none of its versions fits `channels`.")
    # The bridges the pack turned on (batch C, d-7985ee-a8d395): keys of src/library/bridges.py.
    # Kept when the Minecraft version changes; only those that apply to it take effect.
    secondary_loaders: list[str] = Field(default_factory=list, description="The bridges turned on, which run mods of "
                                         "another loader; only those that apply to `version` take effect.")
    # Mods moved to their native versions («Pasar a nativa», d-7985ee-8e5f9e).
    native_only: list[str] = Field(default_factory=list, description="The Modrinth project ids of the mods moved "
                                   "from a bridge to their native versions.")
    # Dependencies required even when they exist for no loader the pack accepts (d-7985ee-91fca5): left out with a
    # notice by default, they stay problems while listed here.
    required_dependencies: list[str] = Field(default_factory=list, description="The Modrinth project ids of "
                                             "dependencies the modpack requires even when they exist for no loader "
                                             "it accepts. By default such a dependency is left out with a notice "
                                             "(the lock's `omitted`); listed here, it stays a problem that blocks the "
                                             "build.")

    # Build pointers (i-7985ee-098611): latest follows the newest build; recommended moves only
    # when the admin moves it, and going back is moving it to an older build.
    # When its Modrinth information was last compared with Modrinth (spec 2026-10-09-economia-de-requests, E1).
    modrinth_checked_at: Optional[datetime] = Field(default=None, description="When its mods were last compared with "
                                                    "Modrinth; null if never.")
    # When "Actualizar desde Modrinth" last ran: once a minute per pack (E3).
    manual_refreshed_at: Optional[datetime] = Field(default=None, description="When a refresh from Modrinth was last "
                                                    "asked for by hand, at most once a minute; null if never.")
    latest_build: Optional[int] = Field(default=None, description="The number of the newest build that is not a test; "
                                        "null before the first.")
    recommended_build: Optional[int] = Field(default=None, description="The number of the build servers install by "
                                             "default; null until one is chosen.")

class ModpackBuild(AnswersItsId, Document):
    """A resolved bundle, frozen (i-7985ee-098611): numbered per bundle and never edited, so a
    deploy can always say exactly what it installs, and go back to it."""
    bundle_id: PydanticObjectId = Field(description="The `_id` of its modpack.")
    number: int = Field(description="Its number within the modpack, from 1.")
    created_at: datetime = Field(description="When it was made.")
    # The loader version frozen with the build; None if there was none to take (i-7985ee-7352b3).
    loader_version: Optional[str] = Field(default=None, description="The loader version it was made with; null when "
                                          "there was none to take.")
    # The build job that made it, if one did: a retry of that job finds it instead of making another.
    job_id: Optional[str] = Field(default=None, description="The `_id` of the job that made it; null when no job did.")
    # A test build (O8 B1, d-7985ee-a99db7): numbered like any other, never the latest nor the
    # recommended until approved. Its name and star (B2, B3) are the only other fields ever written
    # after it is made, each with its own $set: what it froze never changes.
    test: bool = Field(default=False, description="Whether it is a test build: never the latest nor the recommended "
                       "until approved.")
    name: Optional[str] = Field(default=None, description="A name given by hand; null when it has none.")
    starred: bool = Field(default=False, description="Whether it is starred, to find it again.")
    # «Estable» (O8 tanda 2, T3b of d-7985ee-16be41): it worked, it is not a test; several may be.
    # Apart from the star (to find it) and the recommended one (installed by default, the floor).
    stable: bool = Field(default=False, description="Whether it was marked stable: it worked; several builds may be.")
    # The bundle's local files when the build was made.
    local_files: list[LocalFile] = Field(default_factory=list, description="The modpack's local files when it was "
                                         "made.")
    request: ResolveRequest = Field(description="What was resolved: the modpack's target, mods and rules then.")
    lock: Lock = Field(description="What the resolution chose: the exact version and file of every mod.")

    class Settings:
        # Two builds created at once cannot share a number: the second insert fails.
        indexes = [IndexModel([("bundle_id", ASCENDING), ("number", ASCENDING)], unique=True)]

class ModpackResolution(AnswersItsId, Document):
    """The latest resolution of a bundle, kept only to show it (spec §3): never the input of a
    build, which always resolves again. `request_digest` says which request produced it, so the
    page can tell when the pack has changed since."""
    bundle_id: Annotated[PydanticObjectId, Indexed(unique=True)] = Field(description="The `_id` of its modpack.")
    resolved_at: datetime = Field(description="When it was resolved.")
    request_digest: str = Field(description="A sha256 of what was resolved: another digest now means the modpack "
                                "changed since.")
    lock: Lock = Field(description="What the resolution chose.")

class ModpackReplacement(AnswersItsId, Document):
    """A global replacement rule (d-7985ee-86fffa): wherever a dependency asks for project_id,
    use `replacement` instead, or nothing if it is None."""
    project_id: Annotated[str, Indexed(unique=True)] = Field(description="The Modrinth project id it replaces, "
                                                             "wherever a dependency asks for it.")
    replacement: Optional[str] = Field(description="The Modrinth project id used instead; null to leave it out.")
