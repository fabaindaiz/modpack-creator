from datetime import datetime
from typing import Literal, Optional

from beanie import Document
from pydantic import BaseModel, Field
from pymongo import ASCENDING, IndexModel

from src.model.users.actor import ActorRef
from src.model.utils import AnswersItsId

# What a note says of what it is about (O8 D4): it worked, it failed, it worked with problems, not tried.
Verdict = Literal["works", "fails", "issues", "untested"]


class NoteTarget(BaseModel):
    """What a note is about (O8 D3): a build of the pack, or a mod's version in it."""
    build_number: Optional[int] = None
    project_id: Optional[str] = None
    version_id: Optional[str] = None
    version_number: Optional[str] = None


class NoteVersion(BaseModel):
    """A note as it was before an edit (O8 D11): kept, a click away."""
    verdict: Verdict = Field(description="What the note said then: `works`, `fails`, `issues` or `untested`.")
    text: str = Field(description="The comment it had then.")
    error: Optional[str] = Field(default=None, description="The error it had pasted then; null when none.")
    at: datetime = Field(description="When that text was written.")


class VersionNote(AnswersItsId, Document):
    """A note on a build or on a mod's version in a pack (O8 tanda 2, d-7985ee-a99db7 D3–D5, D11): its
    verdict, a comment and the error pasted (cut and masked, P2 and P3 of d-7985ee-a68b5c). Only its
    author edits it; archiving is deleting. `key` makes a form sent twice one note."""
    bundle_id: str = Field(description="The `_id` of the modpack it belongs to.")
    build_number: Optional[int] = Field(default=None, description="The build it is about; null when it is about a "
                                        "mod's version.")
    project_id: Optional[str] = Field(default=None, description="The Modrinth project id of the mod it is about; null "
                                      "when it is about a build.")
    version_id: Optional[str] = Field(default=None, description="The Modrinth version id of that mod; null when it is "
                                      "about a build.")
    version_number: Optional[str] = Field(default=None, description="That version's number, for people to read; null "
                                          "when it is about a build.")
    # Where it was seen, with the server's name then (user-walk N22).
    server_id: Optional[str] = Field(default=None, description="The `_id` of the server where it was seen; null when "
                                     "none was named.")
    server_name: Optional[str] = Field(default=None, description="That server's name when the note was written.")
    verdict: Verdict = Field(description="What it says: `works`, `fails`, `issues` (works with problems) or "
                             "`untested`.")
    text: str = Field(description="The comment, in the author's words.")
    error: Optional[str] = Field(default=None, description="The error the author pasted, cut to length and with "
                                 "secrets masked; null when none, and left out by `note_find`.")
    author: ActorRef = Field(description="Who wrote it; only the author edits it.")
    at: datetime = Field(description="When it was written.")
    edited_at: Optional[datetime] = Field(default=None, description="When it was last edited; null if never.")
    previous: list[NoteVersion] = Field(default_factory=list, description="What it said before each edit, oldest "
                                        "first.")
    archived: bool = Field(default=False, description="Whether its author archived it: it is kept, and listed only "
                           "when archived notes are asked for.")
    # How many times it was written: an edit carries the revision it read (user-walk N15).
    rev: int = Field(default=0, description="Its revision, raised by each write: an edit sends the one it read, and is "
                     "refused with 409 if another write came first.")
    key: str = Field(description="The key the note was sent with: sending the same key again answers this note "
                     "instead of making a second one.")

    class Settings:
        indexes = [
            IndexModel([("bundle_id", ASCENDING), ("project_id", ASCENDING), ("version_id", ASCENDING)]),
            IndexModel([("bundle_id", ASCENDING), ("build_number", ASCENDING)]),
            IndexModel([("key", ASCENDING)], unique=True),
        ]
