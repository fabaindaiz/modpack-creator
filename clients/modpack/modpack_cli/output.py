"""What the CLI writes (docs/superpowers/specs/2026-12-07-cli-design.md, «Salida»).

- JSON when stdout is not a terminal, or with `--json`: the answer's body as it came.
- In a terminal, for a person: a table for a list of objects, `key: value` lines for an object. A cell holds one line:
  a nested value is compact JSON, and a long one is cut with «…».
- `--fields a,b.c`: only those fields, dots for nesting, in both outputs. A list on the way is followed into.
- In a terminal, control characters of the data are dropped: a name from Modrinth could hold an escape sequence.
- Colour (the table's header, the keys) only in a terminal, and never with `NO_COLOR` set
  (https://no-color.org).
- Errors on stderr: in JSON, the API's error body as it came, or `{"detail", "code"}` for the CLI's own (the code is
  the exit code's name: `usage`, `forbidden`, …); in a terminal, `code: detail`. The API's `code` is never
  translated.

Pages (markdown, the guide) are written as the server sent them, whatever the mode; bytes never go to a terminal."""
import json
import os
import re
import sys
from collections.abc import Iterable
from typing import Annotated, Any

import typer

from modpack_cli.errors import CliError

CELL_WIDTH = 48
# What a terminal would run rather than show (escape sequences, C0 and C1 controls), kept from the data a person
# reads there: names and descriptions come from Modrinth and other people. A page keeps its newlines and tabs.
# The bidirectional overrides and isolates go too: they make a name read as another.
_CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")
BOLD, RESET = "\x1b[1m", "\x1b[0m"

JsonOption = Annotated[bool, typer.Option("--json", help="Write JSON, also in a terminal.")]
FieldsOption = Annotated[str | None, typer.Option(
    help="Only these fields, comma-separated; dots for nesting (projects.project_id).")]


def register(app: typer.Typer) -> None:
    """The output adds no command: `--json` and `--fields` are options of the commands that write data."""


def is_terminal() -> bool:
    """Whether stdout is a terminal, where a person reads (and where bytes are never written)."""
    return sys.stdout.isatty()


def pick(data: Any, fields: list[str]) -> Any:
    """`data` with only `fields` (dotted paths); a list is cut item by item."""
    if isinstance(data, list):
        return [pick(item, fields) for item in data]
    if not isinstance(data, dict):
        return data
    kept: dict[str, Any] = {}
    for field in fields:
        head, _, rest = field.partition(".")
        if head not in data:
            continue
        value = pick(data[head], [rest]) if rest else data[head]
        if rest and isinstance(kept.get(head), dict) and isinstance(value, dict):
            kept[head] = {**kept[head], **value}
        elif rest and isinstance(kept.get(head), list) and isinstance(value, list):
            kept[head] = [{**a, **b} if isinstance(a, dict) and isinstance(b, dict) else b
                          for a, b in zip(kept[head], value)]
        else:
            kept[head] = value
    return kept


class Printer:
    """Writes data, pages and errors in the mode of the command that runs: JSON or for a person, cut to `fields`.
    `terminal` and `color` are decided when writing unless given (the tests give them)."""

    def __init__(self, *, force_json: bool = False, fields: str | None = None, terminal: bool | None = None,
                 color: bool | None = None) -> None:
        self.force_json = force_json
        self.fields = [f.strip() for f in fields.split(",") if f.strip()] if fields else None
        self._terminal = terminal
        self._color = color

    @property
    def terminal(self) -> bool:
        return is_terminal() if self._terminal is None else self._terminal

    @property
    def json_mode(self) -> bool:
        return self.force_json or not self.terminal

    @property
    def color(self) -> bool:
        if self._color is not None:
            return self._color
        return self.terminal and not os.environ.get("NO_COLOR")

    def emit(self, data: Any) -> None:
        if self.fields is not None:
            data = pick(data, self.fields)
        if self.json_mode:
            print(json.dumps(data, indent=2, ensure_ascii=False))
        elif isinstance(data, list) and data and all(isinstance(item, dict) for item in data):
            print(self._table(data))
        elif isinstance(data, list) and not data:
            print("(none)")
        elif isinstance(data, dict):
            print(self._pairs(data))
        else:
            print(_cell(data))

    def text(self, page: str) -> None:
        """A page (markdown, the guide), as the server sent it; in a terminal without control characters."""
        sys.stdout.write(_CONTROL.sub("", page) if self.terminal else page)

    def binary(self, chunks: Iterable[bytes]) -> None:
        """Bytes to stdout, which is not a terminal."""
        sys.stdout.flush()
        for chunk in chunks:
            sys.stdout.buffer.write(chunk)
        sys.stdout.buffer.flush()

    def error(self, error: CliError) -> None:
        if self.json_mode:
            body = error.body if isinstance(error.body, dict) else {"detail": error.message,
                                                                     "code": self.error_code(error)}
            print(json.dumps(body, ensure_ascii=False), file=sys.stderr)
        else:
            lines = [error.message]
            body = error.body if isinstance(error.body, dict) else {}
            # The id to quote to an operator, and an operator's trace when the API sent it (d-7985ee-4a7337).
            if isinstance(body.get("request_id"), str):
                lines.append(f"request id: {body['request_id']}")
            debug = body.get("debug")
            if isinstance(debug, dict) and isinstance(debug.get("traceback"), str):
                lines.append(debug["traceback"])
            print(_CONTROL.sub("", "\n".join(lines)), file=sys.stderr)

    def warning(self, message: str, code: str) -> None:
        """A warning on stderr that does not stop the command: a JSON line in JSON mode."""
        if self.json_mode:
            print(json.dumps({"warning": message, "code": code}, ensure_ascii=False), file=sys.stderr)
        else:
            print(f"warning: {message}", file=sys.stderr)

    @staticmethod
    def error_code(error: CliError) -> str:
        """The `code` of an error the CLI raised itself: its exit code's name."""
        return error.exit.name.lower()

    def _bold(self, text: str) -> str:
        return f"{BOLD}{text}{RESET}" if self.color else text

    def _table(self, rows: list[dict[str, Any]]) -> str:
        columns = list(dict.fromkeys(self.fields or [key for row in rows for key in row]))
        cells = [[_cell(_lookup(row, column)) for column in columns] for row in rows]
        names = [_cell(column) for column in columns]
        widths = [max(len(name), *(len(line[i]) for line in cells)) for i, name in enumerate(names)]
        header = "  ".join(self._bold(name.ljust(width)) for name, width in zip(names, widths)).rstrip()
        body = ["  ".join(cell.ljust(width) for cell, width in zip(line, widths)).rstrip() for line in cells]
        return "\n".join([header, *body])

    def _pairs(self, data: dict[str, Any]) -> str:
        if not data:
            return "(none)"
        keys = {key: _cell(key) for key in data}
        width = max(len(shown) for shown in keys.values())
        return "\n".join(f"{self._bold((keys[key] + ':').ljust(width + 1))} {_cell(value)}"
                         for key, value in data.items())


def _lookup(row: dict[str, Any], dotted: str) -> Any:
    value: Any = row
    for part in dotted.split("."):
        if isinstance(value, list):
            value = [item.get(part) if isinstance(item, dict) else None for item in value]
        elif isinstance(value, dict):
            value = value.get(part)
        else:
            return None
    return value


def _cell(value: Any) -> str:
    if value is None:
        text = ""
    elif isinstance(value, str):
        text = value
    elif isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, (int, float)):
        text = str(value)
    else:
        text = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    text = " ".join(_CONTROL.sub("", text).split())
    return text if len(text) <= CELL_WIDTH else text[:CELL_WIDTH - 1] + "…"
