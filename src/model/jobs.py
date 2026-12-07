from beanie import Document
from datetime import datetime
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel
from typing import Any, Literal, Optional
from src.model.users.actor import ActorRef

class JobProgress(BaseModel):
    """What a job is processing and how far it is (spec 2026-10-09-economia-de-requests, E8)."""
    label: str
    done: int
    total: int

# Every value `JobDatabase` writes: queued when asked (and again when an attempt fails with attempts left), running
# while a worker holds its lease, done or failed when it ends. The last two are final.
JobStatus = Literal["queued", "running", "done", "failed"]
JOB_FINAL_STATES: tuple[JobStatus, ...] = ("done", "failed")
# Every kind of job the code queues (T9; tests/test_response_enums.py keeps it equal to the `enqueue` calls). No kind
# was ever retired. The schema gives it as the enum of `kind`; the field stays a string, as the queue's own tests
# queue kinds of their own.
JOB_KINDS: tuple[str, ...] = ("build_create", "catalog_refresh", "modpack_import", "notify", "server_import",
                              "server_rollback", "server_scan", "server_update", "update_check")

class Job(Document):
    """A durable job (i-7985ee-0ec295): claimed atomically by one worker at a time under a lease,
    with a checkpoint per step. Delivery is at least once: a step that already ran is in
    `checkpoint`, and a retry sees it."""
    kind: str = Field(description="What the job does; one of the enum.", json_schema_extra={"enum": list(JOB_KINDS)})
    # At most one active job per key (a server, say): enforced by a unique partial index, not a
    # lock in memory, so it holds across processes (in-process-guarantees).
    key: Optional[str] = None
    payload: dict[str, Any] = Field(default_factory=dict)

    status: JobStatus = Field(default="queued", description="`queued`, `running`, then `done` or `failed`, which are final.")
    # True while queued or running: the partial index filters on it. A boolean and not
    # `status $in [...]`, which partial indexes accept only from MongoDB 6.0.
    active: bool = True
    attempts: int = 0
    max_attempts: int = 3
    owner: Optional[str] = None
    lease_until: Optional[datetime] = None
    step: Optional[str] = None
    checkpoint: dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None
    created_at: datetime
    # Not claimed before this time: a failed attempt waits before the next (JobDatabase.release).
    available_at: Optional[datetime] = None
    finished_at: Optional[datetime] = None
    progress: Optional[JobProgress] = None
    # Until when it waits its turn (the limit of an external API); None when it is not waiting.
    waiting_until: Optional[datetime] = None
    # The last time the worker said something about it: its heartbeat, progress or wait.
    updated_at: Optional[datetime] = None
    # Who asked for it; None for the worker's own jobs and for jobs stored before this field.
    requested_by: Optional[ActorRef] = None

    class Settings:
        indexes = [
            IndexModel([("key", ASCENDING)], unique=True, name="one_active_job_per_key",
                       partialFilterExpression={"active": True, "key": {"$type": "string"}}),
            IndexModel([("status", ASCENDING), ("created_at", ASCENDING)]),
            # The bar's poll: a person's active jobs (spec 2026-10-09-economia-de-requests, E8).
            IndexModel([("requested_by.iss", ASCENDING), ("requested_by.sub", ASCENDING), ("active", ASCENDING)],
                       name="active_by_requester"),
            # The panel's list of recent jobs.
            IndexModel([("created_at", DESCENDING)]),
            # The newest job of a key: JobDatabase.last_real_update, which a rollback checks.
            IndexModel([("key", ASCENDING), ("created_at", DESCENDING)]),
            # The rollbacks of one update: JobDatabase.rollbacks_of. Partial: only rollbacks carry it.
            IndexModel([("payload.update_id", ASCENDING), ("created_at", DESCENDING)], name="rollbacks_of_an_update",
                       partialFilterExpression={"kind": "server_rollback"}),
        ]

def is_real_update(job: Job) -> bool:
    """A server update that was asked to write: `dry_run` is explicitly False. A job without the
    key is a simulation, for the worker and for every check: failing closed."""
    return job.kind == "server_update" and job.payload.get("dry_run") is False

class RollbackState(BaseModel):
    """What the panel can still offer to undo a failed update (d-7985ee-5445a0): the modes
    allowed, the done rollback A, if one reverted it (then only B is left), the newest B that
    failed and the newest attempt of either mode that failed, so the page can say that an attempt
    already did not work."""
    update: Job
    allowed: list[Literal["A", "B"]]
    reverted_with_a: Optional[Job] = None
    failed_b: Optional[Job] = None
    last_failed: Optional[Job] = None

class UpdateState(BaseModel):
    """What a server's page shows of its last real update, from one read of it (review of batch B,
    minor 5): the build the panel installed (`JobService.installed_build`) and the rollback on offer
    (`JobService.rollback_state`)."""
    installed: Optional[int] = None
    rollback: Optional[RollbackState] = None
