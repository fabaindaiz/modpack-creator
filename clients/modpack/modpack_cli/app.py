"""The `modpack` command: the Typer app. Each command module adds its commands with `register(app)`; this file does
not change when one is filled in.

A `CliError` raised by any command is written by the command's `Printer` (`output.py`) and ends the process with its
exit code, also under Typer's test runner (the group's `invoke`, not `main`, catches it)."""
from typing import Any

import typer
from typer.core import TyperGroup

from modpack_cli import call, introspect, jobs, output, schema, shortcuts
from modpack_cli.errors import EXIT_CODES, CliError
from modpack_cli.transport import Connection


class ModpackGroup(TyperGroup):
    # `ctx` is the Click context of Typer's own copy of Click (`typer._click`, private): Click itself is not a
    # dependency of the CLI, so it is not imported, and the annotation stays `Any`.
    def invoke(self, ctx: Any) -> Any:
        try:
            return super().invoke(ctx)
        except CliError as error:
            printer = ctx.obj.printer if isinstance(ctx.obj, Connection) else output.Printer()
            printer.error(error)
            ctx.exit(int(error.exit))


# Typer's help keeps the epilog's lines as they are (tests/test_cli_package.py reads every code in it).
EPILOG = "Exit codes:\n" + "\n".join(f"  {int(code):>2}  {text}" for code, text in EXIT_CODES.items())

app = typer.Typer(
    name="modpack",
    cls=ModpackGroup,
    help="The modpack-creator API from a terminal, for AI agents and people. Set MODPACK_URL, and MODPACK_API_KEY_FILE "
         "(or MODPACK_API_KEY) with an API key. Output is JSON when stdout is not a terminal.",
    epilog=EPILOG,
    no_args_is_help=True,
    # No `--install-completion`: it writes to the shell's startup files.
    add_completion=False,
    # A traceback with its local variables would print the request's headers, the key among them.
    pretty_exceptions_show_locals=False,
)


@app.callback()
def root(ctx: typer.Context) -> None:
    if not isinstance(ctx.obj, Connection):
        ctx.obj = Connection()


for module in (schema, introspect, call, output, jobs, shortcuts):
    module.register(app)


def main() -> None:
    app(prog_name="modpack")
