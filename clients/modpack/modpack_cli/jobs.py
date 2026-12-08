"""Waiting for a job (docs/superpowers/specs/2026-12-07-cli-design.md, «Esperar cualquier trabajo»): `call --wait`
on any 202, and `modpack job <id> [--wait]`.

- The job to follow is the one the 202's `Location` names (`/v1/job/<id>`), else the answer's `_id`. It is read with
  `job_get` as the schema has it, through this CLI's server only: the key never follows a `Location` elsewhere.
- Every 2 s until `done` or `failed`, for 600 s by default (`--timeout`).
- `failed` ends with 10, and the timeout with 11; in JSON the error carries the last state of the job."""
import re
from typing import Annotated, Any
from urllib.parse import quote

import httpx
import typer

from modpack_cli.errors import CliError, Exit
from modpack_cli.output import FieldsOption, JsonOption
from modpack_cli.sending import DOT_SEGMENTS, Prepared, fetch
from modpack_cli.transport import Connection

POLL_EVERY = 2.0
DEFAULT_TIMEOUT = 600.0
FINAL = ("done", "failed")
_JOB_PATH = re.compile(r"/job/([0-9A-Za-z]+)/?$")

TimeoutOption = Annotated[float, typer.Option(min=0, help="Seconds to wait before giving up (exit code 11).")]


def job_id_of(headers: httpx.Headers, body: Any) -> str:
    """The job a 202 answered: its `Location`, else its body's `_id`."""
    found = _JOB_PATH.search(httpx.URL(headers.get("Location", "")).path)
    if found:
        return found.group(1)
    if isinstance(body, dict) and isinstance(body.get("_id"), str):
        return str(body["_id"])
    raise CliError(Exit.ERROR, "The server queued a job but named none to follow")


def read_job(connection: Connection, job_id: str, deadline: float | None = None) -> dict[str, Any]:
    """The job, read once; a 429 is waited for only while `deadline` allows."""
    if job_id in DOT_SEGMENTS:
        raise CliError(Exit.USAGE, f"{job_id} is not a job id")
    op = connection.schema.operation("job_get")
    _, _, job = fetch(connection, op, Prepared(path=op.path.replace("{id}", quote(job_id, safe=""))),
                      deadline=deadline)
    if not isinstance(job, dict):
        raise CliError(Exit.ERROR, f"job_get answered no job for {job_id}")
    return job


def wait(connection: Connection, job_id: str, timeout: float) -> dict[str, Any]:
    """Read the job until it is final; `done` is answered, `failed` and the timeout are errors."""
    deadline = connection.clock() + timeout
    while True:
        job = read_job(connection, job_id, deadline)
        status = job.get("status")
        if status == "done":
            return job
        if status == "failed":
            detail = f"Job {job_id} failed: {job.get('error') or 'no reason given'}"
            raise CliError(Exit.JOB_FAILED, detail, body={"detail": detail, "code": "job_failed", "job": job})
        left = deadline - connection.clock()
        if left <= 0:
            detail = (f"Job {job_id} is still {status} after {timeout:g} s: follow it with "
                      f"`modpack job {job_id} --wait`")
            raise CliError(Exit.TIMEOUT, detail, body={"detail": detail, "code": "timeout", "job": job})
        connection.sleep(min(POLL_EVERY, left))


def register(app: typer.Typer) -> None:
    """Add `job` to the app."""

    @app.command("job")
    def job(ctx: typer.Context,
            job_id: Annotated[str, typer.Argument(help="The job's id, as a 202 or its Location gives it.")],
            wait_: Annotated[bool, typer.Option("--wait", help="Wait until the job is done or failed.")] = False,
            timeout: TimeoutOption = DEFAULT_TIMEOUT,
            as_json: JsonOption = False, fields: FieldsOption = None) -> None:
        """Show a job: its status, progress, steps and error. With --wait, follow it to its end."""
        connection = ctx.find_root().obj
        assert isinstance(connection, Connection)
        printer = connection.output(force_json=as_json, fields=fields)
        printer.emit(wait(connection, job_id, timeout) if wait_ else read_job(connection, job_id))
