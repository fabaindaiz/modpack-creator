from datetime import datetime
from typing import Literal, Optional

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, IndexModel

from src.model.users.actor import ActorRef
from src.model.utils import AnswersItsId

# Suspected by an editor, confirmed or rejected (a false alarm) by an operator (K-Q2 of d-7985ee-57d185).
IssueStatus = Literal["suspected", "confirmed", "rejected"]


class IssueVersion(BaseModel):
    """An end of a range, kept whole when it is marked: drawing a warning never asks Modrinth, and another
    pack's catalog may not have it (user-walk K5)."""
    version_id: str = Field(description="The Modrinth version id.")
    version_number: str = Field(description="The version number, for people to read.")
    published: datetime = Field(description="When Modrinth published it.")
    game_versions: list[str] = Field(description="The Minecraft versions Modrinth lists it for.")
    loaders: list[str] = Field(description="The loaders Modrinth lists it for.")


# One entry per pair (or per mod alone) among the entries not rejected (review B2 of O8 tanda 3): unique on the pair,
# partial on the live states (MongoDB 6.0+ takes `$in` in a partial filter; the image is 8.0). A missing `b` is
# indexed as null, so a version broken alone is one entry per mod. Not in `Settings.indexes`: `init_databases`
# creates it apart so that duplicates written before it never stop the app from starting.
LIVE_PAIR_INDEX = IndexModel([("a.project_id", ASCENDING), ("b.project_id", ASCENDING)], name="live_pair", unique=True,
                             partialFilterExpression={"status": {"$in": ["suspected", "confirmed"]}})


class IssueSide(BaseModel):
    """A mod of a known issue and where it breaks: from `broken_from` (the first broken, included) to
    `fixed_in` (the first good, left out); empty is any version, or not known yet (K-Q2)."""
    project_id: str = Field(description="The mod's Modrinth project id.")
    # Its name when it was marked: the page reads even if Modrinth retires the mod (K16).
    title: str = Field(description="The mod's name when the issue was marked or last edited.")
    broken_from: Optional[IssueVersion] = Field(default=None, description="The first version that breaks, included; "
                                                "null when every version before `fixed_in` breaks, or it is not known.")
    fixed_in: Optional[IssueVersion] = Field(default=None, description="The first version that works again, left out "
                                             "of the range; null when no fix is known.")


class KnownIssue(AnswersItsId, Document):
    """An entry of the knowledge base (O8 tanda 3, d-7985ee-a99db7 D6–D10, d-7985ee-57d185): two mods that fail
    together, or one version alone (`b` empty, K-Q4). Global to the installation, with the packs it was seen in.
    It only warns (D8): it never changes a resolution. A pair is stored with `a.project_id < b.project_id`."""
    a: IssueSide = Field(description="The first mod, and the versions of it that break.")
    b: Optional[IssueSide] = Field(default=None, description="The other mod of the pair, and its versions that break; "
                                   "null when a version of `a` breaks on its own.")
    # Where it was seen, empty for any.
    game_version: Optional[str] = Field(default=None, description="The Minecraft version it happens on; null for any.")
    # Other Minecraft versions it applies on too, added when someone joins from one of them and widens it (K10 of
    # d-7985ee-c0cbfb); meaningless while `game_version` is empty. Entries stored before it read as none.
    also_game_versions: list[str] = Field(default_factory=list, description="Other Minecraft versions it happens on "
                                          "too; ignored while `game_version` is null.")
    loader: Optional[str] = Field(default=None, description="The loader it happens on; null for any.")
    status: IssueStatus = Field(description="`suspected` when an editor marked it, then `confirmed` or `rejected` "
                                "(a false alarm) by an operator.")
    summary: str = Field(description="What goes wrong, in a person's words.")
    note_ids: list[str] = Field(default_factory=list, description="The `_id`s of the version notes behind it, of the "
                                "modpacks the caller reaches.")
    seen_in: list[str] = Field(default_factory=list, description="The `_id`s of the modpacks it was seen in, of those "
                               "the caller reaches.")
    author: ActorRef = Field(description="Who marked it.")
    at: datetime = Field(description="When it was marked.")
    updated_at: datetime = Field(description="When it last changed.")
    # How many times it was written: an edit carries the revision it read (user-walk K11).
    rev: int = Field(default=0, description="Its revision, raised by each write: an edit sends the one it read, and is "
                     "refused with 409 if another write came first.")
    key: str = Field(description="The key the mark was sent with: sending the same key again answers this entry "
                     "instead of making a second one.")

    class Settings:
        indexes = [
            IndexModel([("a.project_id", ASCENDING)]),
            IndexModel([("b.project_id", ASCENDING)]),
            IndexModel([("key", ASCENDING)], unique=True),
        ]
