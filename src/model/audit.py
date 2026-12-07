from beanie import Document
from datetime import datetime
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel
from typing import Any, Optional
from src.model.users import ActorRef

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
    kind: str
    id: str
    name: Optional[str] = None

class AuditEvent(Document):
    """One thing someone did, written once and never changed."""
    at: datetime
    actor: ActorRef
    action: str = Field(description="What was done, as `area.verb`; one of the enum, `bundle.import` only in old events.",
                        json_schema_extra={"enum": list(AUDIT_ACTIONS)})
    target: AuditTarget
    details: dict[str, Any] = Field(default_factory=dict)
    request_id: Optional[str] = None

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
    value: str
    label: str
    count: int

class AuditPage(BaseModel):
    """A page of events and, for each filter, its options counted with the other filters (A12)."""
    events: list[AuditEvent]
    actors: list[Facet] = Field(default_factory=list)
    actions: list[Facet] = Field(default_factory=list)
    targets: list[Facet] = Field(default_factory=list)
