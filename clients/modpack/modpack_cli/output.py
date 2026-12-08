"""What the CLI writes: JSON or a table, `--fields`, `NO_COLOR`, and errors on stderr.

Task 6 of docs/superpowers/plans/2026-12-07-cli.md fills it; until then data is JSON, text goes out as it came, and
an error is its one line on stderr."""
import json
import sys
from collections.abc import Iterable
from typing import Any

import typer

from modpack_cli.errors import CliError


def register(app: typer.Typer) -> None:
    """Add this module's commands to the app: none yet."""


def emit(data: Any) -> None:
    """Write data: JSON, indented."""
    print(json.dumps(data, indent=2, ensure_ascii=False))


def text(page: str) -> None:
    """Write a page (markdown, the guide) exactly as the server sent it."""
    sys.stdout.write(page)


def is_terminal() -> bool:
    """Whether stdout is a terminal, where a person reads (and where bytes are never written)."""
    return sys.stdout.isatty()


def binary(chunks: Iterable[bytes]) -> None:
    """Write bytes to stdout, which is not a terminal."""
    sys.stdout.flush()
    for chunk in chunks:
        sys.stdout.buffer.write(chunk)
    sys.stdout.buffer.flush()


def render_error(error: CliError) -> None:
    """Write an error to stderr; the app then exits with its code."""
    print(error.message, file=sys.stderr)
