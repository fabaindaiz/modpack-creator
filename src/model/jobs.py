from beanie import Document
from datetime import datetime
from pydantic import BaseModel, Field
from pymongo import ASCENDING, DESCENDING, IndexModel
from typing import Any, Literal, Optional
from src.model.users.actor import ActorRef
from src.model.utils import AnswersItsId

class JobProgress(BaseModel):
    """What a job is processing and how far it is (spec 2026-10-09-economia-de-requests, E8)."""
    label: str = Field(description="What the job is processing now, for people to read.")
    done: int = Field(description="How many items of this step are done.")
    total: int = Field(description="How many items this step has in all.")

# Every value `JobDatabase` writes: queued when asked (and again when an attempt fails with attempts left), running
# while a worker holds its lease, done or failed when it ends. The last two are final.
JobStatus = Literal["queued", "running", "done", "failed"]
JOB_FINAL_STATES: tuple[JobStatus, ...] = ("done", "failed")
# Every kind of job the code queues (T9; tests/test_response_enums.py keeps it equal to the `enqueue` calls). No kind
# was ever retired. The schema gives it as the enum of `kind`; the field stays a string, as the queue's own tests
# queue kinds of their own.
JOB_KINDS: tuple[str, ...] = ("build_create", "catalog_refresh", "modpack_import", "notify", "server_import",
                              "server_rollback", "server_scan", "server_update", "update_check")

class Job(AnswersItsId, Document):
    """A durable job (i-7985ee-0ec295): claimed atomically by one worker at a time under a lease,
    with a checkpoint per step. Delivery is at least once: a step that already ran is in
    `checkpoint`, and a retry sees it."""
    kind: str = Field(description="What the job does; one of the enum.", json_schema_extra={"enum": list(JOB_KINDS)})
    # At most one active job per key (a server, say): enforced by a unique partial index, not a
    # lock in memory, so it holds across processes (in-process-guarantees).
    key: Optional[str] = Field(default=None, description="What the job works on, such as `server:<id>` or "
                               "`bundle:<id>`: one active job per key at a time; null when it has no such limit.")
    payload: dict[str, Any] = Field(default_factory=dict,
                                    description="The job's input, as it was queued; its keys depend on `kind`.")

    status: JobStatus = Field(default="queued", description="`queued`, `running`, then `done` or `failed`, which are "
                              "final.")
    # True while queued or running: the partial index filters on it. A boolean and not
    # `status $in [...]`, which partial indexes accept only from MongoDB 6.0.
    active: bool = Field(default=True, description="Whether the job is still `queued` or `running`.")
    attempts: int = Field(default=0, description="How many times a worker has started it.")
    max_attempts: int = Field(default=3, description="How many attempts it gets before it ends as `failed`.")
    owner: Optional[str] = Field(default=None, description="The worker that holds it while it runs, and the last one "
                                 "once it ended; null while it waits to start, its first time or a retry.")
    lease_until: Optional[datetime] = Field(default=None, description="Until when its worker holds it without a "
                                            "heartbeat; after that, another worker may take it over.")
    step: Optional[str] = Field(default=None, description="The last step it finished; null before the first.")
    checkpoint: dict[str, Any] = Field(default_factory=dict, description="What each finished step recorded, by step "
                                       "name: a retry starts after them.")
    error: Optional[str] = Field(default=None, description="Why the last attempt failed; null while none has, and again "
                                 "once a later attempt succeeds. Secrets are redacted.")
    # What a failed request keeps, kept for a failed job too (d-7985ee-4a7337).
    error_type: Optional[str] = Field(default=None, description="The exception's class when the last attempt failed "
                                      "with an error nothing expected, as `KeyError`; null for a controlled failure "
                                      "(its `error` says it) and while none has failed.")
    traceback: Optional[str] = Field(default=None, description="That unexpected error's traceback, redacted and "
                                     "bounded. Only an operator reads it: null for anyone else.")
    request_id: Optional[str] = Field(default=None, description="The id of the request that queued it (its "
                                      "`X-Request-ID`); null for the jobs this API queues on its own.")
    created_at: datetime = Field(description="When it was queued.")
    # Not claimed before this time: a failed attempt waits before the next (JobDatabase.release).
    available_at: Optional[datetime] = Field(default=None, description="Not started again before this time, after a "
                                             "failed attempt; null when it may start now.")
    finished_at: Optional[datetime] = Field(default=None, description="When it ended as `done` or `failed`; null until "
                                            "then.")
    progress: Optional[JobProgress] = Field(default=None, description="How far the running step is; null when it has "
                                            "not said.")
    # Until when it waits its turn (the limit of an external API); None when it is not waiting.
    waiting_until: Optional[datetime] = Field(default=None, description="Until when it waits for an external API's "
                                              "rate limit; null when it is not waiting.")
    # The last time the worker said something about it: its heartbeat, progress or wait.
    updated_at: Optional[datetime] = Field(default=None, description="The last time its worker reported on it: a "
                                           "heartbeat, its progress or a wait.")
    # Who asked for it; None for the worker's own jobs and for jobs stored before this field.
    requested_by: Optional[ActorRef] = Field(default=None, description="Who asked for it; null for the jobs this API "
                                             "queues on its own.")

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
