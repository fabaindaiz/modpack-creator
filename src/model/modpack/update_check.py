from beanie import Document, PydanticObjectId
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, model_validator
from pymongo import ASCENDING, DESCENDING, IndexModel
from typing import Literal, Optional
from src.model.utils import AnswersItsId

# Why the channel matters for an update (T9: an enum in the schema).
UpdateKind = Literal["", "beta", "alpha", "leaves_beta"]


class AvailableUpdate(BaseModel):
    """A newer version Modrinth has for a file of the build (version numbers, for people to read).
    `pinned` marks a mod the admin fixed: Modrinth's answer ignores pins, so it is shown, never
    counted or notified."""
    project_id: str = Field(description="The mod's Modrinth project id.")
    from_version: str = Field(description="The version number the build has.")
    to_version: str = Field(description="The newer version number Modrinth has.")
    pinned: bool = Field(default=False, description="Whether the mod is pinned: shown for information, never counted "
                         "nor announced.")
    # The project's name for people; the id when the catalog does not have it (and for documents
    # stored before this field).
    title: str = Field(default="", description="The mod's name; its project id when the catalog does not have it.")
    # Modrinth's version ids behind the numbers, to read the changelog of what arrives; empty for
    # checks stored before these fields (their page shows no changelog).
    from_version_id: str = Field(default="", description="The Modrinth version id the build has; empty in older "
                                 "checks.")
    to_version_id: str = Field(default="", description="The newer Modrinth version id, to read its changelog; empty in "
                               "older checks.")
    # Why the channel matters (M2): "" a plain update; "beta" or "alpha", a newer one in the channel
    # of the mod's exception; "leaves_beta", a stable that ends the exception of a mod on a beta or
    # alpha. Empty in checks stored before this field.
    kind: UpdateKind = Field(default="", description="Why the channel matters: empty for a plain update; `beta` or "
                             "`alpha` for one in the mod's channel exception; `leaves_beta` for a release that ends "
                             "it.")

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

class UpdateCheck(AnswersItsId, Document):
    """One check of a modpack's recommended build against Modrinth, never edited afterwards.
    `error` is set when Modrinth could not answer; `notified_digest` when this check sent a
    notification, so the same updates are not announced twice."""
    bundle_id: PydanticObjectId = Field(description="The `_id` of the modpack checked.")
    build_number: int = Field(description="The build checked: the modpack's recommended one then, else its latest; 0 when a failed "
                              "check found neither, or could not read the modpack.")
    checked_at: datetime = Field(description="When Modrinth was asked.")
    updates: list[AvailableUpdate] = Field(default_factory=list, description="The newer versions Modrinth has for "
                                           "the build's mods.")
    error: Optional[str] = Field(default=None, description="Why the check failed, as `Type: message`: Modrinth not "
                                 "answering, no build to check, or another error; null when it did not fail.")
    notified_digest: Optional[str] = Field(default=None, description="A digest of the updates this check announced, so "
                                           "the same ones are not announced twice; null when it announced nothing.")

    class Settings:
        indexes = [IndexModel([("bundle_id", ASCENDING), ("checked_at", DESCENDING), ("_id", DESCENDING)])]
