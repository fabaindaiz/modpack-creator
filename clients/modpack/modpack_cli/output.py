"""What the CLI writes: JSON or a table, `--fields`, `NO_COLOR`, and errors on stderr.

Task 6 of docs/superpowers/plans/2026-12-07-cli.md fills it; until then it adds no command, and an error is its one
line on stderr."""
import sys

import typer

from modpack_cli.errors import CliError


def register(app: typer.Typer) -> None:
    """Add this module's commands to the app: none yet."""


def render_error(error: CliError) -> None:
    """Write an error to stderr; the app then exits with its code."""
    print(error.message, file=sys.stderr)
