from beanie import Document
from datetime import datetime
from pymongo import ASCENDING, IndexModel
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field
from src.library.diagnostics import RETENTION_DAYS

class DiagnosticEvent(Document):
    """One request, unhandled error or job run (O7). Flat: the fields of the other kinds stay unset.
    SCHEMA in `src/library/diagnostics.py` says what each field means; the downloaded file repeats it."""
    at: datetime
    kind: Literal["request", "error", "job"]
    request_id: Optional[str] = None
    user: Optional[str] = None
    # request
    method: Optional[str] = None
    route: Optional[str] = None
    status: Optional[int] = None
    duration_ms: Optional[float] = None
    # error
    source: Optional[str] = None
    logger: Optional[str] = None
    error_type: Optional[str] = None
    message: Optional[str] = None
    traceback: Optional[str] = None
    # job
    job_kind: Optional[str] = None
    job_id: Optional[str] = None
    attempt: Optional[int] = None
    outcome: Optional[str] = None

    class Settings:
        # TTL: MongoDB's monitor deletes an event RETENTION_DAYS after its `at` (a BSON date), every
        # 60 s. A single-field index (a compound one ignores expireAfterSeconds); it also serves the
        # export's range and order. Changing the days later is a `collMod`, not a new createIndex.
        indexes = [
            IndexModel([("at", ASCENDING)], name="at_ttl", expireAfterSeconds=RETENTION_DAYS * 24 * 3600),
            # Finding an error by the id a user quotes (d-7985ee-4a7337); sparse: most events of the scheduler
            # have none.
            IndexModel([("request_id", ASCENDING)], name="request_id", sparse=True),
        ]


class ErrorTrail(BaseModel):
    """What was recorded under one request id: the request, its error and the jobs it queued (d-7985ee-4a7337)."""
    request_id: str = Field(description="The id asked for, as the `X-Request-ID` of the request and the `request_id` "
                            "of its error.")
    events: list[dict[str, Any]] = Field(description="Its events, oldest first, in the diagnostics file's schema: "
                                         "`kind` is `request`, `error` or `job`; an error's `traceback` is redacted.")
