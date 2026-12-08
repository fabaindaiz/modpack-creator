from beanie import Document, PydanticObjectId
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, model_validator
from pymongo import ASCENDING, DESCENDING, IndexModel
from typing import Literal, Optional

# Why the channel matters for an update (T9: an enum in the schema).
UpdateKind = Literal["", "beta", "alpha", "leaves_beta"]


class AvailableUpdate(BaseModel):
    """A newer version Modrinth has for a file of the build (version numbers, for people to read).
    `pinned` marks a mod the admin fixed: Modrinth's answer ignores pins, so it is shown, never
    counted or notified."""
    project_id: str
    from_version: str
    to_version: str
    pinned: bool = False
    # The project's name for people; the id when the catalog does not have it (and for documents
    # stored before this field).
    title: str = ""
    # Modrinth's version ids behind the numbers, to read the changelog of what arrives; empty for
    # checks stored before these fields (their page shows no changelog).
    from_version_id: str = ""
    to_version_id: str = ""
    # Why the channel matters (M2): "" a plain update; "beta" or "alpha", a newer one in the channel
    # of the mod's exception; "leaves_beta", a stable that ends the exception of a mod on a beta or
    # alpha. Empty in checks stored before this field.
    kind: UpdateKind = ""

    @field_validator("kind", mode="before")
    @classmethod
    def _old_kinds_read_as_plain(cls, value: object) -> object:
        """Before T9 a release outside the pack's channels was stored as "release": it reads as a plain update
        (review of 2026-12-07)."""
        return value if value in ("", "beta", "alpha", "leaves_beta") else ""

    @model_validator(mode="after")
    def _title_falls_back_to_the_id(self) -> "AvailableUpdate":
        if not self.title:
            self.title = self.project_id
        return self

class UpdateCheck(Document):
    """One check of a modpack's recommended build against Modrinth, never edited afterwards.
    `error` is set when Modrinth could not answer; `notified_digest` when this check sent a
    notification, so the same updates are not announced twice."""
    bundle_id: PydanticObjectId
    build_number: int
    checked_at: datetime
    updates: list[AvailableUpdate] = Field(default_factory=list)
    error: Optional[str] = None
    notified_digest: Optional[str] = None

    class Settings:
        indexes = [IndexModel([("bundle_id", ASCENDING), ("checked_at", DESCENDING), ("_id", DESCENDING)])]
