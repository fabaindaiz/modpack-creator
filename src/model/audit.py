from beanie import Document
from datetime import datetime
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel
from typing import Any, Optional
from src.model.users import ActorRef
from src.model.utils import AnswersItsId

# Every action the audit log holds (T9): what the code writes (`AuditService.record`; tests/test_response_enums.py
# keeps it equal) and what it no longer writes but old events still say. The schema gives it as the enum of
# `action`; the field stays a string, so an old event always reads.
RETIRED_AUDIT_ACTIONS: tuple[str, ...] = ("bundle.import",)
AUDIT_ACTIONS: tuple[str, ...] = (
    "api_key.create", "api_key.delete", "api_key.revoke", "build.approve", "build.create", "build.name",
    "build.recommend", "build.request", "build.stable", "build.star", "bundle.catalog_refresh",
    "bundle.channel_exception", "bundle.channel_exception.delete", "bundle.create", "bundle.decision",
    "bundle.delete", "bundle.import", "bundle.import.request", "bundle.pin", "bundle.pin.import",
    "bundle.project.add", "bundle.project.remove", "bundle.project.replace", "bundle.replacement.delete",
    "bundle.update", "bundle.update_check", "bundle.via", "diagnostics.download", "knowledge.edit", "knowledge.join",
    "knowledge.mark", "knowledge.status", "knowledge.withdraw", "note.archive", "note.create", "note.edit", "note.unarchive",
    "replacement.delete", "replacement.set", "server.bundle", "server.create", "server.import",
    "server.import.confirm", "server.import.local", "server.import.request", "server.refresh", "server.rollback",
    "server.scan", "server.scan.queue", "server.update",
)

class AuditTarget(BaseModel):
    """What an action was done to: a kind (server, bundle, ...), its id and, when known, the name it
    had then (A10): a renamed or deleted target still reads by that name."""
    kind: str = Field(description="What kind of thing it was done to: `bundle` (a modpack), `server`, `knowledge`, "
                      "`replacement`, `api_key` or `diagnostics`.")
    id: str = Field(description="Its id: the document's `_id`, or the Modrinth project id of a `replacement`.")
    name: Optional[str] = Field(default=None, description="Its name when the action was done; null when it was not "
                                "known.")

class AuditEvent(AnswersItsId, Document):
    """One thing someone did, written once and never changed."""
    at: datetime = Field(description="When it was done.")
    actor: ActorRef = Field(description="Who did it.")
    action: str = Field(description="What was done, as `area.verb`; one of the enum, `bundle.import` only in old events.",
                        json_schema_extra={"enum": list(AUDIT_ACTIONS)})
    target: AuditTarget = Field(description="What it was done to.")
    details: dict[str, Any] = Field(default_factory=dict, description="What changed, as the action records it; its "
                                    "keys depend on `action`.")
    request_id: Optional[str] = Field(default=None, description="The id of the HTTP request that did it, to match it "
                                      "with the server's logs; null when it came from a job or the scheduler.")

    class Settings:
        # The page's leading match and sort (A11): newest first, within its dates. Its filters live
        # inside `$facet`, which uses no index, so an index on a filter field would only cost on
        # every write (final review of batch A, 2026-10-13).
        indexes = [
            IndexModel([("at", DESCENDING), ("_id", DESCENDING)]),
            # A mod's pin changes, removal and return in a pack (O8 tanda 2, user-walk N6).
            IndexModel([("target.id", ASCENDING), ("details.project_id", ASCENDING), ("at", DESCENDING)]),
        ]

class Facet(BaseModel):
    """One option of an audit filter with how many events it has: a value (a sub, an action,
    `kind:id`), what it reads as (a name; the value when there is none) and its count."""
    value: str = Field(description="What is counted: a person's `sub`, an action, or a target as `kind:id`.")
    label: str = Field(description="What the value reads as for people: a name, or the value itself when there is "
                       "none.")
    count: int = Field(description="How many events have it.")

class AuditPage(BaseModel):
    """A page of events and, for each filter, its options counted with the other filters (A12)."""
    events: list[AuditEvent] = Field(description="The events of this page, newest first.")
    actors: list[Facet] = Field(default_factory=list, description="The people who did something in the log, each "
                                "with its number of events.")
    actions: list[Facet] = Field(default_factory=list, description="The actions in the log, each with its number of "
                                 "events.")
    targets: list[Facet] = Field(default_factory=list, description="The targets in the log, each with its number of "
                                 "events; empty in one modpack's log, where the target is always the modpack.")
