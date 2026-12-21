from datetime import datetime
from typing import Literal, Optional

from beanie import Document
from pydantic import BaseModel, ConfigDict, Field
from pymongo import ASCENDING, IndexModel

# What a key may do in one area (d-7985ee-949803): nothing, read, or read and edit.
AreaLevel = Literal["none", "read", "edit"]
# Servers are read-only for a key (d-7985ee-8b8143): no key ever reaches a Pterodactyl write.
ServersLevel = Literal["none", "read"]


class ApiKeyPermissions(BaseModel):
    """A key's permission per area (d-7985ee-949803, with Servers from d-7985ee-8b8143). Every area starts at
    "none": a key, or a document stored before an area existed, can do nothing it was not given. `import` is a
    Python keyword: the field is `import_`, stored and sent as `import`."""
    model_config = ConfigDict(extra="ignore", populate_by_name=True, serialize_by_alias=True)

    modpacks: AreaLevel = "none"
    # "Publicar builds": approve, stable, recommended, and any build at all (d-7985ee-9d3845).
    builds: AreaLevel = "none"
    notes: AreaLevel = "none"
    knowledge: AreaLevel = "none"
    replacements: AreaLevel = "none"
    import_: AreaLevel = Field(default="none", alias="import")
    servers: ServersLevel = "none"


class ApiKey(Document):
    """A user's API key (d-7985ee-36a9c9): never the secret, only its SHA-256 under a unique index, and the first
    characters to tell it apart in a list. The owner is `iss` + `sub`, never the email. A key reaches every pack
    only with `all_packs`; otherwise only `bundle_ids` (d-7985ee-167102). It always expires (d-7985ee-4f1e3f);
    revoking stamps `revoked_at` and keeps the document, which still counts toward the cap of 10 until it is
    deleted (d-7985ee-170188). Every field after `hash` has a default, so a document stored by an older version
    still reads, failing closed."""
    iss: str
    sub: str
    name: str
    hash: str
    prefix: str = ""
    permissions: ApiKeyPermissions = Field(default_factory=ApiKeyPermissions)
    all_packs: bool = False
    bundle_ids: list[str] = Field(default_factory=list)
    created_at: datetime
    expires_at: datetime
    last_used_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    # Marked «De operador» by an operator when created (d-7985ee-1488b6); a key stored before the mark reads as
    # unmarked. It never changes afterwards (d-7985ee-207f52).
    operator: bool = False

    # Without use_cache (i-7985ee-c7b593): a revoked key must stop working on the next request, on every worker.
    class Settings:
        use_cache = False
        indexes = [
            IndexModel([("hash", ASCENDING)], unique=True, name="hash_1"),
            IndexModel([("iss", ASCENDING), ("sub", ASCENDING)], name="iss_1_sub_1"),
        ]
