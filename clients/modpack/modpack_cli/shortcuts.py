"""The shortcuts (docs/superpowers/specs/2026-12-07-cli-design.md, «Los atajos»): the flow of `/llms.txt` in a few
words. Each calls the operations `SHORTCUTS` names, through `call`'s guards (tests/test_cli_shortcuts.py keeps those
names in the schema). A modpack can be on several servers (the owner, 2026-12-07): no shortcut assumes one."""
import json
from typing import Annotated, Any

import typer

from modpack_cli import call, jobs, paging
from modpack_cli.call import Request, WaitOption, fetch_operation
from modpack_cli.errors import CliError, Exit
from modpack_cli.summary import summarize
from modpack_cli.output import FieldsOption, JsonOption, Printer
from modpack_cli.transport import Connection

# Each shortcut and the operations it calls. `job` lives in jobs.py, with the waits.
SHORTCUTS: dict[str, tuple[str, ...]] = {
    "modpacks": ("bundle_find",),
    "modpack": ("bundle_get", "server_find"),
    "mods": ("mod_list",),
    "resolve": ("modpack_resolve", "job_get", "mod_list"),
    "add": ("project_add",),
    "build": ("build_create", "job_get"),
    "job": ("job_get",),
    "servers": ("server_find",),
    "error": ("error_find",),
}

ModpackId = Annotated[str, typer.Argument(help="The modpack's _id, as `modpack modpacks` lists it.")]


def _start(ctx: typer.Context, as_json: bool, fields: str | None) -> tuple[Connection, Printer]:
    connection = ctx.find_root().obj
    assert isinstance(connection, Connection)
    return connection, connection.output(force_json=as_json, fields=fields)


def servers_of(connection: Connection, modpack_id: str | None) -> list[Any]:
    """Every server, or every one the modpack is on."""
    _, _, found = fetch_operation(connection, "server_find", [])
    return _linked(found, modpack_id)


def _linked(found: Any, modpack_id: str | None) -> list[Any]:
    servers = found if isinstance(found, list) else []
    return [s for s in servers if modpack_id is None or (isinstance(s, dict) and s.get("bundle_id") == modpack_id)]


def resolve(connection: Connection, modpack_id: str, wait: bool, timeout: float) -> Any:
    """Resolve; with `wait`, a 202 (the catalog lacks something) is followed and the modpack resolved again, until
    an answer or the timeout. A server that answers 202 again with its job already done is asked again only after a
    pause, and never past the timeout: each ask is a write."""
    deadline = connection.clock() + timeout
    while True:
        status, headers, body = fetch_operation(connection, "modpack_resolve", [f"id={modpack_id}"])
        if status != 202 or not wait:
            return body
        job_id = jobs.job_id_of(headers, body)
        jobs.wait(connection, job_id, max(0.0, deadline - connection.clock()))
        left = deadline - connection.clock()
        if left < jobs.POLL_EVERY:
            detail = (f"{modpack_id} still waits on the catalog after {timeout:g} s: its job {job_id} is done, "
                      f"resolve again later")
            raise CliError(Exit.TIMEOUT, detail, body={"detail": detail, "code": "timeout", "job_id": job_id})
        connection.sleep(jobs.POLL_EVERY)


def register(app: typer.Typer) -> None:
    """Add the shortcuts to the app."""

    @app.command("error")
    def error(ctx: typer.Context, request_id: Annotated[str, typer.Argument(
                  help="The request id an error answered (`request id:` in its line, `request_id` in JSON).")],
              as_json: JsonOption = False, fields: FieldsOption = None) -> None:
        """Show what was recorded under a request id: the request, its error with the trace, and the jobs it
        queued. Needs a key marked as operator."""
        connection, printer = _start(ctx, as_json, fields)
        _, _, found = fetch_operation(connection, "error_find", [f"request_id={request_id}"])
        printer.emit(found)

    @app.command("modpacks")
    def modpacks(ctx: typer.Context, as_json: JsonOption = False, fields: FieldsOption = None) -> None:
        """List every modpack the key reaches, following the pages to the last one."""
        connection, printer = _start(ctx, as_json, fields)
        printer.emit(paging.fetch_all(connection, "bundle_find", []))

    @app.command("modpack")
    def modpack(ctx: typer.Context, modpack_id: ModpackId, as_json: JsonOption = False,
                fields: FieldsOption = None) -> None:
        """Show a modpack, with every server it is on."""
        connection, printer = _start(ctx, as_json, fields)
        _, _, bundle = fetch_operation(connection, "bundle_get", [f"id={modpack_id}"])
        if not isinstance(bundle, dict):
            raise CliError(Exit.ERROR, f"bundle_get answered no modpack for {modpack_id}")
        try:
            servers: list[Any] | None = servers_of(connection, modpack_id)
        except CliError as refused:
            if refused.exit != Exit.FORBIDDEN:
                raise
            servers = None
            printer.warning("the API key does not read Servers; the modpack's servers are left out (servers: null)",
                            "forbidden")
        printer.emit({**bundle, "servers": servers})

    @app.command("mods")
    def mods(ctx: typer.Context, modpack_id: ModpackId, as_json: JsonOption = False,
             fields: FieldsOption = None) -> None:
        """List a modpack's mods, with their versions and the problems found."""
        connection, printer = _start(ctx, as_json, fields)
        call.run(connection, printer, Request("mod_list", [f"id={modpack_id}"]))

    @app.command("resolve")
    def resolve_(ctx: typer.Context, modpack_id: ModpackId, wait: WaitOption = False,
                 timeout: jobs.TimeoutOption = jobs.DEFAULT_TIMEOUT,
                 summary: Annotated[bool, typer.Option(
                     "--summary", help="Print the problems, the mods waiting for a server decision and the "
                     "suggestions by title, and whether it is ready to build, instead of the lock.")] = False,
                 as_json: JsonOption = False, fields: FieldsOption = None) -> None:
        """Resolve a modpack from the catalog. With --wait, when the catalog lacks something, follow the job that
        brings it and resolve again."""
        connection, printer = _start(ctx, as_json, fields)
        lock = resolve(connection, modpack_id, wait, timeout)
        if summary and isinstance(lock, dict) and "entries" in lock:
            _, _, listed = fetch_operation(connection, "mod_list", [f"id={modpack_id}"])
            titles = listed.get("titles") if isinstance(listed, dict) else None
            lock = summarize(lock, titles if isinstance(titles, dict) else {})
        printer.emit(lock)

    @app.command("add")
    def add(ctx: typer.Context, modpack_id: ModpackId,
            refs: Annotated[list[str], typer.Argument(help="Modrinth projects, by slug or id.")],
            as_json: JsonOption = False, fields: FieldsOption = None) -> None:
        """Add Modrinth projects to a modpack; all or nothing. Resolve again to see the result. A ref may hold several,
        split by spaces or commas."""
        connection, printer = _start(ctx, as_json, fields)
        # A shell that does not split a variable (zsh) hands a whole list as one argument; no slug or id holds a
        # space or a comma.
        split = [part for ref in refs for part in ref.replace(",", " ").split()]
        if not split:
            raise CliError(Exit.USAGE, "add needs at least one Modrinth project, by slug or id")
        call.run(connection, printer, Request("project_add", [f"id={modpack_id}"], body=json.dumps(split)))

    @app.command("build")
    def build(ctx: typer.Context, modpack_id: ModpackId, wait: WaitOption = False,
              timeout: jobs.TimeoutOption = jobs.DEFAULT_TIMEOUT, as_json: JsonOption = False,
              fields: FieldsOption = None) -> None:
        """Build a modpack (a job). With --wait, follow it to its end."""
        connection, printer = _start(ctx, as_json, fields)
        call.run(connection, printer, Request("build_create", [f"id={modpack_id}"], wait=wait, timeout=timeout))

    @app.command("servers")
    def servers(ctx: typer.Context,
                modpack_id: Annotated[str | None, typer.Option(
                    "--modpack", help="Only the servers this modpack is on (all of them).")] = None,
                as_json: JsonOption = False, fields: FieldsOption = None) -> None:
        """List the servers, or every server a modpack is on."""
        connection, printer = _start(ctx, as_json, fields)
        printer.emit(servers_of(connection, modpack_id))
