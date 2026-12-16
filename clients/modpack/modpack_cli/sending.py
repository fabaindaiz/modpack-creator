"""An operation of the schema made into a request and sent (docs/superpowers/specs/2026-12-07-cli-design.md, «El
núcleo genérico» and «Seguridad de las acciones»), for `call`, the waits and the shortcuts.

- `prepare`: each `name=value` goes to the operation's path or query parameter of that name (a repeated name is a
  list); a name it lacks, a path parameter missing or a required query missing is a usage error. The body is JSON,
  `@file` or `-` (stdin), for an operation that takes a JSON body; a file is `field=@path`, for one that takes a
  multipart upload.
- `send`: a read (`read-only`) answered 429 waits `Retry-After` and tries again, three times at most; anything else
  is sent once (a lost answer does not say whether a write happened).
- `write_answer`: to `-o`'s file, or JSON, text, or bytes to a stdout that is not a terminal."""
import json
import sys
from collections.abc import Iterator
from contextlib import ExitStack, suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from modpack_cli.output import Printer
from modpack_cli.errors import CliError, Exit, from_response
from modpack_cli.schema import Operation
from modpack_cli.transport import Connection

READ_RETRIES = 3
# The wait when a 429 names none (the server always does; a proxy in front of it may not), and the longest one
# honoured: a read that must wait longer ends with its 429 (exit code 8) rather than hang.
DEFAULT_RETRY_AFTER = 1.0
RETRY_AFTER_CAP = 60.0
# A path value that is a dot segment: httpx removes it, and the request reaches another route than the one named.
DOT_SEGMENTS = (".", "..")
JSON = "application/json"
MULTIPART = "multipart/form-data"


@dataclass
class Prepared:
    """What `call` sends: the path with its values, the query, and the JSON body or the files."""
    path: str
    query: dict[str, list[str]] = field(default_factory=dict)
    body: bytes | None = None
    files: dict[str, Path] = field(default_factory=dict)


def prepare(op: Operation, pairs: list[str], body: str | None, files: list[str]) -> Prepared:
    """The request `op` takes from the command line, or a usage error naming what is wrong."""
    path, query = _parameters(op, pairs)
    return Prepared(path, query, _body(op, body), _files(op, files))


def _parameters(op: Operation, pairs: list[str]) -> tuple[str, dict[str, list[str]]]:
    declared = {p["name"]: p for p in op.spec.get("parameters", []) if p.get("in") in ("path", "query")}
    given: dict[str, list[str]] = {}
    for pair in pairs:
        name, equals, value = pair.partition("=")
        if not equals:
            raise CliError(Exit.USAGE, f"'{pair}' is not name=value")
        if name not in declared:
            known = ", ".join(declared) or "none"
            raise CliError(Exit.USAGE, f"{op.id} has no parameter '{name}' (it takes: {known})")
        given.setdefault(name, []).append(value)
    path, query = op.path, {}
    for name, parameter in declared.items():
        values = given.get(name)
        if parameter["in"] == "path":
            if values is None:
                raise CliError(Exit.USAGE, f"{op.id} needs {name}=…")
            if len(values) > 1:
                raise CliError(Exit.USAGE, f"{name} is part of the path: give it once")
            if values[0] in DOT_SEGMENTS:
                raise CliError(Exit.USAGE, f"{name}={values[0]} is not a value: it would reach another route")
            path = path.replace(f"{{{name}}}", quote(values[0], safe=""))
        elif values is not None:
            query[name] = values
        elif parameter.get("required"):
            raise CliError(Exit.USAGE, f"{op.id} needs {name}=…")
    return path, query


def _content(op: Operation) -> dict[str, Any]:
    return dict(op.spec.get("requestBody", {}).get("content", {}))


def _body(op: Operation, body: str | None) -> bytes | None:
    takes_json = JSON in _content(op)
    if body is None:
        if takes_json and op.spec["requestBody"].get("required"):
            raise CliError(Exit.USAGE, f"{op.id} needs a body: --body JSON, --body @file or --body - (stdin)")
        return None
    if not takes_json:
        raise CliError(Exit.USAGE, f"{op.id} takes no JSON body")
    if body == "-":
        if stdin_is_terminal():
            raise CliError(Exit.USAGE, "--body - reads the body from stdin, which is a terminal: pipe the JSON in, or "
                                       "use --body @file")
        text = sys.stdin.read()
    elif body.startswith("@"):
        try:
            text = Path(body[1:]).expanduser().read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            reason = error.strerror if isinstance(error, OSError) else "not UTF-8 text"
            # The absolute path too: a relative one is read against the directory the command ran in.
            where = Path(body[1:]).expanduser().absolute()
            raise CliError(Exit.USAGE, f"Cannot read the body file {body[1:]} ({where}): {reason}") from None
    else:
        text = body
    try:
        value = json.loads(text)
    except ValueError as error:
        raise CliError(Exit.USAGE, f"The body is not JSON: {error}") from None
    return json.dumps(value).encode()


def _files(op: Operation, files: list[str]) -> dict[str, Path]:
    form = _content(op).get(MULTIPART)
    if form is None:
        if files:
            raise CliError(Exit.USAGE, f"{op.id} takes no file")
        return {}
    schema = form.get("schema", {})
    fields = {name for name, prop in schema.get("properties", {}).items() if prop.get("format") == "binary"}
    found: dict[str, Path] = {}
    for item in files:
        name, equals, at_path = item.partition("=")
        if not equals or not at_path.startswith("@"):
            raise CliError(Exit.USAGE, f"'{item}' is not field=@path")
        if name not in fields:
            raise CliError(Exit.USAGE, f"{op.id} has no file field '{name}' (it takes: {', '.join(sorted(fields))})")
        path = Path(at_path[1:])
        if not path.is_file():
            raise CliError(Exit.USAGE, f"No file at {path}")
        found[name] = path
    missing = [name for name in schema.get("required", []) if name in fields and name not in found]
    if missing:
        raise CliError(Exit.USAGE, f"{op.id} needs --file {missing[0]}=@path")
    return found


def answers_binary(op: Operation) -> bool:
    """Whether a success of `op` answers bytes that are neither JSON nor text."""
    for status, answer in op.spec.get("responses", {}).items():
        if status.startswith("2"):
            for media in answer.get("content", {}):
                if not _is_json(media) and not media.startswith("text/"):
                    return True
    return False


def _is_json(media: str) -> bool:
    return media == JSON or media.endswith("+json")


def dry_run(connection: Connection, op: Operation, prepared: Prepared) -> dict[str, Any]:
    """The request as it would go, without the key: the method, the URL, and the body or the files."""
    request = connection.client.build(op.method, prepared.path, params=prepared.query or None)
    shown: dict[str, Any] = {"method": op.method, "url": str(request.url)}
    if prepared.body is not None:
        shown["body"] = json.loads(prepared.body)
    if prepared.files:
        shown["files"] = {name: {"name": path.name, "bytes": path.stat().st_size}
                          for name, path in prepared.files.items()}
    return shown


def stdin_is_terminal() -> bool:
    return sys.stdin.isatty()


def send(connection: Connection, op: Operation, prepared: Prepared, *,
         deadline: float | None = None) -> httpx.Response:
    """Send `prepared`, streamed; a read answered 429 waits and tries again. An answer that is not a success raises
    `CliError` with the API's body."""
    client = connection.client
    retries = 0
    while True:
        with ExitStack() as files:
            opened = {name: (path.name, files.enter_context(path.open("rb")))
                      for name, path in prepared.files.items()}
            request = client.build(op.method, prepared.path, params=prepared.query or None,
                                   content=prepared.body, files=opened or None,
                                   headers={"Content-Type": JSON} if prepared.body is not None else None)
            response = client.send(request, stream=True)
        if response.status_code == 429 and "read-only" in op.safety and retries < READ_RETRIES:
            wait = _retry_after(response)
            response.close()
            if deadline is not None and connection.clock() + wait > deadline:
                # The wait would pass the deadline of what is waiting: that is its timeout, not a rate limit.
                detail = f"{op.id} is rate limited for {wait:g} s more, past the time left to wait"
                raise CliError(Exit.TIMEOUT, detail, body={"detail": detail, "code": "timeout"})
            connection.sleep(wait)
            retries += 1
            continue
        if not response.is_success:
            try:
                client.read(response)
            finally:
                response.close()
            raise from_response(response)
        return response


def fetch(connection: Connection, op: Operation, prepared: Prepared, *,
          deadline: float | None = None) -> tuple[int, httpx.Headers, Any]:
    """Send and read a JSON answer whole: its status, its headers and its body (None when it has none)."""
    response = send(connection, op, prepared, deadline=deadline)
    try:
        content = connection.client.read(response)
    finally:
        response.close()
    return response.status_code, response.headers, parse_json(connection, content) if content else None


def parse_json(connection: Connection, content: bytes) -> Any:
    """An answer that says it is JSON; one that is not came from something between the CLI and the server."""
    try:
        return json.loads(content)
    except ValueError:
        raise CliError(Exit.SERVER, f"{connection.config.url} answered something that is not JSON") from None


def _retry_after(response: httpx.Response) -> float:
    value = response.headers.get("Retry-After", "")
    return min(float(value), RETRY_AFTER_CAP) if value.isdigit() else DEFAULT_RETRY_AFTER


def write_answer(connection: Connection, printer: Printer, response: httpx.Response, out: Path | None) -> None:
    """The answer: to `out` when given; else JSON, text, or bytes to a stdout that is not a terminal."""
    client = connection.client
    try:
        if out is not None:
            printer.emit({"file": str(out), "bytes": _download(client.chunks(response), out)})
            return
        media = response.headers.get("Content-Type", "").split(";")[0].strip()
        if _is_json(media) or media.startswith("text/") or not media:
            content = client.read(response)
            if not content:
                return
            if _is_json(media):
                printer.emit(parse_json(connection, content))
            else:
                printer.text(response.text)
            return
        if printer.terminal:
            raise CliError(Exit.USAGE, "The answer is a file: save it with -o PATH")
        printer.binary(client.chunks(response))
    finally:
        response.close()


def _download(chunks: Iterator[bytes], out: Path) -> int:
    """Write `chunks` to `out`. A file that cannot be opened is left as it was; a download that fails part way
    removes the regular file it started (never a device such as /dev/null)."""
    try:
        target = out.open("wb")
    except OSError as error:
        raise CliError(Exit.ERROR, f"Cannot write {out}: {error.strerror}") from None
    written = 0
    try:
        with target:
            for chunk in chunks:
                target.write(chunk)
                written += len(chunk)
    except OSError as error:
        _discard(out)
        raise CliError(Exit.ERROR, f"Cannot write {out}: {error.strerror}") from None
    except BaseException:
        _discard(out)
        raise
    return written


def _discard(out: Path) -> None:
    if out.is_file():
        with suppress(OSError):
            out.unlink()
