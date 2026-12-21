"""`modpack call <operationId> [name=value ...]`: any operation of the API, as the schema declares it
(docs/superpowers/specs/2026-12-07-cli-design.md, «El núcleo genérico» and «Seguridad de las acciones»).

`run` is what `call` and every shortcut do, in this order, nothing sent until the last step:
- an operation marked `panel-only` (a server from before operator keys) is refused (4): no API key reaches it, and
  asking would spend one of the key's requests; one marked `operator` is sent, and the server decides;
- the arguments are made into the request (`sending.prepare`), or a usage error (2);
- `--dry-run` prints the request, without the key, and stops;
- an operation marked `destructive` needs `--yes` (2 without it);
- a binary answer with no `-o` and a terminal on stdout is refused (2);
- then it is sent, and with `--wait` a 202 is followed to its job's end (`jobs.py`)."""
from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated, Any

import httpx
import typer

from modpack_cli import jobs
from modpack_cli.errors import CliError, Exit
from modpack_cli.output import FieldsOption, JsonOption, Printer
from modpack_cli.schema import Operation
from modpack_cli.sending import answers_binary, dry_run, fetch, parse_json, prepare, send, write_answer
from modpack_cli.transport import Connection

WaitOption = Annotated[bool, typer.Option("--wait", help="If the server queues a job (202), follow it to its end.")]


@dataclass
class Request:
    """One run of an operation, as the command line gave it."""
    operation_id: str
    pairs: list[str] = field(default_factory=list)
    body: str | None = None
    files: list[str] = field(default_factory=list)
    out: Path | None = None
    yes: bool = False
    dry_run: bool = False
    wait: bool = False
    timeout: float = jobs.DEFAULT_TIMEOUT


def _reachable(connection: Connection, operation_id: str) -> Operation:
    op = connection.schema.operation(operation_id)
    if op.spec.get("x-access") == "panel-only":
        raise CliError(Exit.FORBIDDEN, f"{op.id} is done in the panel only: no API key reaches it")
    return op


def fetch_operation(connection: Connection, operation_id: str, pairs: list[str],
                    body: str | None = None) -> tuple[int, httpx.Headers, Any]:
    """What a shortcut that combines or filters answers uses: the operation sent through `run`'s guards, its JSON
    answer read whole. Only for operations that are neither destructive nor answer a file."""
    op = _reachable(connection, operation_id)
    if "destructive" in op.safety or answers_binary(op):
        raise CliError(Exit.ERROR, f"{op.id} is destructive or answers a file: a shortcut does not fetch it")
    return fetch(connection, op, prepare(op, pairs, body, []))


def run(connection: Connection, printer: Printer, request: Request) -> None:
    op = _reachable(connection, request.operation_id)
    prepared = prepare(op, request.pairs, request.body, request.files)
    if request.dry_run:
        printer.emit(dry_run(connection, op, prepared))
        return
    if "destructive" in op.safety and not request.yes:
        raise CliError(Exit.USAGE, f"{op.id} is destructive: add --yes to run it (--dry-run shows what it would "
                                   f"send)")
    if request.out is None and answers_binary(op) and printer.terminal:
        raise CliError(Exit.USAGE, f"{op.id} answers a file: save it with -o PATH")
    response = send(connection, op, prepared)
    if request.wait and response.status_code == 202:
        try:
            content = connection.client.read(response)
        finally:
            response.close()
        body = parse_json(connection, content) if content else None
        printer.emit(jobs.wait(connection, jobs.job_id_of(response.headers, body), request.timeout))
        return
    write_answer(connection, printer, response, request.out)


def register(app: typer.Typer) -> None:
    """Add `call` to the app."""

    @app.command("call")
    def call(ctx: typer.Context,
             operation_id: Annotated[str, typer.Argument(help="An operationId, as `modpack ops` lists it.")],
             params: Annotated[list[str] | None, typer.Argument(
                 help="name=value for each path or query parameter; repeat a name for a list.")] = None,
             body: Annotated[str | None, typer.Option(
                 help="The JSON body: JSON, @file, or - to read it from stdin.")] = None,
             file: Annotated[list[str] | None, typer.Option(
                 "--file", help="field=@path: a file to upload (multipart). Repeatable.")] = None,
             out: Annotated[Path | None, typer.Option(
                 "-o", "--output", help="Write the answer to this file (needed for a file to a terminal).")] = None,
             yes: Annotated[bool, typer.Option("--yes", help="Run an operation marked destructive.")] = False,
             dry_run_: Annotated[bool, typer.Option(
                 "--dry-run", help="Print the request, without the API key, and send nothing.")] = False,
             wait: WaitOption = False, timeout: jobs.TimeoutOption = jobs.DEFAULT_TIMEOUT,
             as_json: JsonOption = False, fields: FieldsOption = None) -> None:
        """Call any operation of the API by its operationId. A list answers one page, as the server sends it: pass
        before=<the last _id> for the next one (the shortcuts, such as `modpack modpacks`, follow every page)."""
        connection = ctx.find_root().obj
        assert isinstance(connection, Connection)
        printer = connection.output(force_json=as_json, fields=fields)
        run(connection, printer, Request(operation_id, params or [], body, file or [], out, yes, dry_run_, wait,
                                         timeout))
