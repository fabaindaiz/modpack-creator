"""What the server and the CLI offer (docs/superpowers/specs/2026-12-07-cli-design.md, «El núcleo genérico» and
«Introspección»): `ops`, `describe`, `guide`, `schema`, `refresh`, and `help --json`.

`help --json` has no standard to follow (the research, §4); its form is this module's, documented in the README:
`{"name", "help", "exit_codes": {code: meaning}, "commands": [{"name", "help", "params": [{"name", "kind",
"flags", "required", "type", "multiple", "default", "help"}]}]}`."""
from typing import Annotated, Any

import typer

from modpack_cli import output
from modpack_cli.errors import EXIT_CODES
from modpack_cli.schema import SCHEMA_PATH, docs_prefix
from modpack_cli.transport import Connection


def register(app: typer.Typer) -> None:
    """Add this module's commands to the app."""

    @app.command("ops")
    def ops(ctx: typer.Context,
            tag: Annotated[str | None, typer.Option(help="Only the operations of this tag.")] = None) -> None:
        """List the API's operations with their marks: who may call them (x-access) and what they do (x-safety)."""
        output.emit([op.row() for op in _connection(ctx).schema.operations(tag)])

    @app.command("describe")
    def describe(ctx: typer.Context,
                 operation_id: Annotated[str, typer.Argument(help="An operationId, as `modpack ops` lists it.")]
                 ) -> None:
        """Print one operation's page from the server: parameters, body, answers, errors and marks."""
        connection = _connection(ctx)
        connection.schema.operation(operation_id)
        prefix = docs_prefix(connection.schema.current().guide)
        output.text(connection.client.request("GET", f"{prefix}/op/{operation_id}.md").text)

    @app.command("guide")
    def guide(ctx: typer.Context) -> None:
        """Print the server's guide for agents (/llms.txt): the flow to follow, and each operation's page."""
        output.text(_connection(ctx).schema.current().guide)

    @app.command("schema")
    def schema(ctx: typer.Context,
               tag: Annotated[str | None, typer.Option(help="Only this tag's operations.")] = None,
               operation: Annotated[str | None, typer.Option(help="Only this operationId.")] = None) -> None:
        """Print the OpenAPI schema, whole or cut to a tag or an operation with the types they use."""
        connection = _connection(ctx)
        if tag is None and operation is None:
            output.emit(connection.schema.current().schema)
            return
        params = {name: value for name, value in (("tag", tag), ("operation", operation)) if value is not None}
        output.emit(connection.client.request("GET", SCHEMA_PATH, params=params).json())

    @app.command("refresh")
    def refresh(ctx: typer.Context) -> None:
        """Download the schema and the guide again (they are kept for an hour)."""
        cache = _connection(ctx).schema
        cache.refresh()
        output.emit({"url": cache.url, "operations": len(cache.operations())})

    @app.command("help")
    def help_(ctx: typer.Context,
              as_json: Annotated[bool, typer.Option("--json", help="The commands and their arguments as JSON.")]
              = False) -> None:
        """Show this help; with --json, every command and its arguments, for a program."""
        root = ctx.find_root()
        if as_json:
            output.emit(describe_commands(root.command, root))
        else:
            output.text(root.get_help() + "\n")


def describe_commands(group: Any, ctx: Any) -> dict[str, Any]:
    """The CLI's commands as `help --json` writes them. `group` and `ctx` are Click objects of Typer's own copy of
    Click (see app.py), hence `Any`."""
    commands = []
    for name in group.list_commands(ctx):
        command = group.get_command(ctx, name)
        if command is None or command.hidden:
            continue
        commands.append({"name": name, "help": (command.help or "").strip(),
                         "params": [_param(p) for p in command.params]})
    return {"name": "modpack", "help": (group.help or "").strip(),
            "exit_codes": {str(int(code)): meaning for code, meaning in EXIT_CODES.items()},
            "commands": commands}


def _param(param: Any) -> dict[str, Any]:
    default = param.default
    # Typer 0.29 keeps a parameter's Python type in `type_descriptor` (its Click copy has no `type` here).
    annotation = param.type_descriptor.annotation
    return {"name": param.name, "kind": param.param_type_name,
            "flags": [*param.opts, *param.secondary_opts] if param.param_type_name == "option" else [],
            "required": bool(param.required), "type": getattr(annotation, "__name__", str(annotation)),
            "multiple": bool(param.multiple), "default": default if isinstance(default, (str, int, float, bool))
            else None, "help": (getattr(param, "help", None) or "").strip()}


def _connection(ctx: typer.Context) -> Connection:
    connection = ctx.find_root().obj
    assert isinstance(connection, Connection)
    return connection
