from pymongo import ASCENDING, IndexModel
from beanie import Document, Indexed, PydanticObjectId
from datetime import datetime
from typing import Annotated, Optional
from pydantic import BaseModel, Field
from src.model.jobs import Job
from src.model.utils import AnswersItsId
from src.library.jarmeta import ModMetadata
from src.library.scan import ScanFile
from src.model.modpack import ModpackBundle

class ServerScan(AnswersItsId, Document):
    """What one directory of a server had at one moment (i-7985ee-43df2f, option 1): every jar
    with its hashes and the Modrinth version they match. Read from the server, never written to it;
    the next scan reuses the hashes of files that did not change."""
    server_id: Annotated[PydanticObjectId, Indexed()] = Field(description="The `_id` of the server scanned.")
    directory: str = Field(description="The server directory read, such as `/mods`.")
    scanned_at: datetime = Field(description="When it was read.")
    full: bool = Field(description="Whether it hashed every jar again; false when it reused the hashes of files "
                       "that did not change.")
    files: list[ScanFile] = Field(description="Every file in the directory, with what it was identified as.")
    # The pack the server was linked to when scanned (O8 tanda 2, user-walk N5): a mod's history only
    # counts its own pack's scans. None for a server without a pack, and for scans stored before.
    bundle_id: Optional[str] = Field(default=None, description="The `_id` of the modpack the server was linked to "
                                     "then; null when it had none.")

    class Settings:
        # A mod's history reads the scans of a pack (O8 tanda 2, final review).
        indexes = [IndexModel([("bundle_id", ASCENDING), ("directory", ASCENDING)])]
    # How the scan compared with the server's build, as announced; None if it was not linked.
    drift: Optional[str] = Field(default=None, description="How the files compared with the modpack's build, as the "
                                 "message announced it (Spanish text for people); null when it was not compared.")
    # Why it was full (a `FullReason` code of src/library/scan.py); None when it read only what changed,
    # and on scans stored before it was kept (owner, 2026-10-21).
    full_reason: Optional[str] = Field(default=None, description="Why it read every jar, such as `first`, `forced`, "
                                       "`periodic` or `restored`; null when it read only what changed.")
    # The server's node when it was scanned (`GET /api/client/servers/{id}`): a transfer leaves no
    # activity event, so a different node makes the next scan full. None when the panel did not say,
    # and on scans stored before it was kept, which never count as a change.
    node: Optional[str] = Field(default=None, description="The panel node the server was on; null when the panel did "
                                "not say.")

class ProjectCandidate(BaseModel):
    """A Modrinth project a jar's metadata may be: by its mod id as a slug, or by a name search."""
    project_id: str
    slug: str
    title: str
    via: str

class ImportCandidate(BaseModel):
    """A jar Modrinth does not know by hash, with the projects its metadata points to. It joins
    the bundle only when the admin confirms one (d-7985ee-c8a15d)."""
    path: str
    sha512: str
    metadata: Optional[ModMetadata]
    candidates: list[ProjectCandidate]

class ImportResult(BaseModel):
    """What importing a server did: projects added, candidates waiting for the admin, jars
    registered as local files, and jars too large to read."""
    added: list[str]
    candidates: list[ImportCandidate]
    local: list[str]
    too_large: list[str]
    # What it recorded as running (B5, d-7985ee-58801d): the mods it marked «En el servidor» and the
    # channel exceptions it set, only where the admin had decided nothing.
    on_server: list[str] = []
    channel_exceptions: dict[str, str] = {}

class BundleForServer(BaseModel):
    """A bundle made for a server: created and linked, and what importing the server did, or why
    it failed (the bundle stays created and linked, and importing can be tried again)."""
    bundle: ModpackBundle
    imported: Optional[ImportResult]
    # The server's import job (T1): the import runs there and shows its progress.
    import_job: Optional[Job] = None
    import_error: Optional[str]
