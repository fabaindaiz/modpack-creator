from beanie import Document, Indexed
from datetime import datetime
from pydantic import BaseModel, Field
from typing import Annotated, ClassVar, Optional
from src.model.utils import ID_DESCRIPTION, AnswersItsId

class PterodactylPermission(BaseModel):
    description: str
    keys: dict[str, str]

class PterodactylAccount(BaseModel):
    admin: bool
    email: str
    username: str
    first_name: str
    last_name: str
    language: str

class PterodactylFile(BaseModel):
    name: str = Field(description="The file's name.")
    size: int = Field(description="Its size, in bytes.")
    mode_bits: str = Field(description="Its Unix permission bits, in octal, such as `644`.")

    is_file: bool = Field(description="Whether it is a file; false for a directory.")
    is_symlink: bool = Field(description="Whether it is a symbolic link.")
    mimetype: str = Field(description="Its media type, as the panel guesses it.")

    created_at: datetime = Field(description="When it was created, as the panel says.")
    modified_at: datetime = Field(description="When it was last modified.")

class PterodactylServer(AnswersItsId, Document):
    # `server_external` answers the panel's servers, registered here or not: one not registered has no `_id`.
    id_always_set: ClassVar[bool] = False
    id_description: ClassVar[str] = f"{ID_DESCRIPTION[:-1]}; null for a panel server not registered here."

    identifier: str = Field(description="The server's short id in the Pterodactyl panel, as in its URL.")
    internal_id: int = Field(description="The server's numeric id in the Pterodactyl panel.")
    uuid: str = Field(description="The server's UUID in the Pterodactyl panel.")

    name: str = Field(description="The server's name in the panel.")
    node: str = Field(description="The panel node it runs on.")
    description: str = Field(description="The server's description in the panel.")

    status: Optional[str] = Field(description="What the panel is doing with it, such as `installing` or "
                                  "`restoring_backup`; null when nothing.")
    is_suspended: bool = Field(description="Whether the panel has it suspended.")
    is_installing: bool = Field(description="Whether the panel is installing it.")
    is_transferring: bool = Field(description="Whether the panel is moving it to another node.")

    # The bundle this server runs: what a scan is compared with by default. Ours, not the
    # panel's, so refreshing the server from the panel keeps it.
    bundle_id: Optional[str] = Field(default=None, description="The `_id` of the modpack it runs, which its scans are "
                                     "compared with; null when it is not linked to one.")

class ServerState(BaseModel):
    """What the panel says about a server before touching it: its status (None when idle; else
    installing, restoring_backup...), flags, and how many backups it may keep."""
    status: Optional[str]
    is_suspended: bool
    is_installing: bool
    is_transferring: bool
    backup_limit: int

class ServerResources(BaseModel):
    """Its power state (offline, starting, running, stopping) and uptime. Cached by the panel
    for up to 20 s: a state is confirmed by polling, never by the 204 of a power signal."""
    current_state: str
    is_suspended: bool
    uptime_ms: int

class PterodactylBackup(BaseModel):
    uuid: str
    name: str
    is_successful: bool
    is_locked: bool
    bytes: int
    created_at: datetime
    completed_at: Optional[datetime]
