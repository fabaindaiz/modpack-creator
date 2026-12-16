"""The schema in cache (docs/superpowers/specs/2026-12-07-cli-design.md, «El núcleo genérico»): the server's
`/openapi.json` and `/llms.txt`, kept per server under `~/.cache/modpack/` (XDG) for an hour.

- One file per server, named by a hash of its URL; it holds the URL, when it was downloaded, the schema and the
  guide, never the key. It is written whole or not at all, readable by its owner only.
- A file that cannot be read or parsed, another user's, or one others may write is downloaded again, never an error.
- `operation(id)` and `operations(tag)` download once more before they fail: an operation the server gained after the
  download is found. They fail with a usage error (exit code 2).
- Without a cache directory (`Config.cache_dir` None) the schema lives for the run only.

The commands that read it (`ops`, `describe`, `guide`, `schema`, `refresh`, `help`) are in `introspect.py`."""
import copy
import hashlib
import json
import os
import re
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import httpx
import typer

from modpack_cli.errors import CliError, Exit

MAX_AGE = 3600.0
SCHEMA_PATH = "/openapi.json"
GUIDE_PATH = "/llms.txt"
# Where the server's pages are when `/llms.txt` links none: its `DOCS_PATH` by default.
DEFAULT_DOCS = "/docs"
METHODS = ("get", "post", "put", "patch", "delete")
_PAGE_LINK = re.compile(r"\]\((/[^)\s]*?)/op/[^)\s]+\.md\)")


class Requester(Protocol):
    def request(self, method: str, path: str, **kwargs: Any) -> httpx.Response: ...


@dataclass(frozen=True)
class Download:
    url: str
    fetched_at: float
    schema: dict[str, Any]
    guide: str

    def as_json(self) -> dict[str, Any]:
        return {"url": self.url, "fetched_at": self.fetched_at, "schema": self.schema, "guide": self.guide}


_SCHEMA_REF = re.compile(r'"\$ref":\s*"#/components/schemas/([^"]+)"')
_RESPONSE_REF = re.compile(r'"\$ref":\s*"#/components/responses/([^"]+)"')


def cut(schema: dict[str, Any], tag: str | None = None, operation: str | None = None) -> dict[str, Any] | None:
    """The schema with only the operations of `tag` (or the one `operation`), as the server's `?tag=`/`?operation=`
    cuts it (`src/routers/v1/llm_docs.py::tag_schema`; `tests/test_cli_schema.py` keeps the two equal); None when no
    operation matches. An older server ignores the query and sends the whole schema: the CLI cuts it here."""
    def refs(value: Any) -> set[str]:
        return set(_SCHEMA_REF.findall(json.dumps(value)))

    def wanted(op: dict[str, Any]) -> bool:
        return (tag is None or tag in op.get("tags", [])) and (operation is None or op.get("operationId") == operation)

    paths: dict[str, Any] = {}
    for path, item in schema.get("paths", {}).items():
        kept = {method: op for method, op in item.items() if method in METHODS and wanted(op)}
        if kept:
            paths[path] = kept
    if not paths:
        return None
    every = schema.get("components", {}).get("schemas", {})
    answers = schema.get("components", {}).get("responses", {})
    shared = {name: answers[name] for name in sorted(set(_RESPONSE_REF.findall(json.dumps(paths)))) if name in answers}
    if operation is not None:
        # One operation shares with nothing: its answers go back in place.
        paths = {path: {method: {**op, "responses": {status: shared.get(str(answer.get("$ref", "")).rsplit("/", 1)[-1],
                                                                         answer)
                                                     for status, answer in op.get("responses", {}).items()}}
                        for method, op in item.items()}
                 for path, item in paths.items()}
        shared = {}
    needed: set[str] = set()
    todo = refs(paths) | refs(shared)
    while todo:
        name = todo.pop()
        if name in needed or name not in every:
            continue
        needed.add(name)
        todo |= refs(every[name])
    part = {key: value for key, value in schema.items() if key not in ("paths", "components", "tags")}
    part["paths"] = copy.deepcopy(paths)
    components = {key: value for key, value in schema.get("components", {}).items()
                  if key not in ("schemas", "responses")}
    components["schemas"] = {name: every[name] for name in sorted(needed)}
    if shared:
        components["responses"] = shared
    part["components"] = copy.deepcopy(components)
    used = {name for item in paths.values() for op in item.values() for name in op.get("tags", [])}
    known = [t for t in schema.get("tags", []) if t.get("name") in used]
    part["tags"] = known or [{"name": name} for name in sorted(used)]
    return part


def docs_prefix(guide: str) -> str:
    """The path of the server's docs, read from the first operation page `/llms.txt` links (`<docs>/op/<id>.md`)."""
    found = _PAGE_LINK.search(guide)
    return found.group(1) if found else DEFAULT_DOCS


@dataclass(frozen=True)
class Operation:
    """One operation of the schema: its path template, its method (upper case) and its OpenAPI object."""
    path: str
    method: str
    spec: dict[str, Any]

    @property
    def id(self) -> str:
        return str(self.spec.get("operationId", ""))

    @property
    def safety(self) -> list[str]:
        return list(self.spec.get("x-safety", []))

    def row(self) -> dict[str, Any]:
        """What `ops` lists: the method, path and marks."""
        op = self.spec
        return {"operationId": self.id, "method": self.method, "path": self.path, "summary": op.get("summary", ""),
                "tags": op.get("tags", []), "x-access": op.get("x-access", ""), "x-areas": op.get("x-areas", {}),
                "x-safety": self.safety, "x-dangerous-for-key": op.get("x-dangerous-for-key", [])}


def operations_of(schema: dict[str, Any]) -> list[Operation]:
    """Each operation of the schema, in its order."""
    return [Operation(path, method.upper(), op) for path, item in schema.get("paths", {}).items()
            for method, op in item.items() if method in METHODS]


class SchemaCache:
    """The schema of one server, from the cache file or downloaded."""

    def __init__(self, client: Requester, url: str, cache_dir: Path | None, clock: Callable[[], float]) -> None:
        self._client = client
        self._url = url
        self._file = cache_dir / f"{hashlib.sha256(url.encode()).hexdigest()[:16]}.json" if cache_dir else None
        self._clock = clock
        self._held: Download | None = None
        self._downloaded = False

    @property
    def url(self) -> str:
        return self._url

    def current(self) -> Download:
        """The schema younger than an hour: held, then from the file, else downloaded."""
        if self._held is None or self._stale(self._held):
            stored = self._read()
            self._held = stored if stored is not None and not self._stale(stored) else self.refresh()
        return self._held

    def refresh(self) -> Download:
        """Download the schema and the guide again, and keep them."""
        try:
            schema = json.loads(self._client.request("GET", SCHEMA_PATH).content)
        except ValueError:
            raise CliError(Exit.SERVER, f"{self._url} answered a schema that is not JSON (a proxy page?)") from None
        if not isinstance(schema, dict):
            raise CliError(Exit.SERVER, f"{self._url} answered a schema that is not a JSON object")
        guide = self._client.request("GET", GUIDE_PATH).text
        self._held = Download(self._url, self._clock(), schema, guide)
        self._downloaded = True
        self._write(self._held)
        return self._held

    def operations(self, tag: str | None = None) -> list[Operation]:
        """Every operation, or those of `tag`; a tag none has downloads once more, then is a usage error."""
        found = self._found(lambda d: [o for o in operations_of(d.schema)
                                       if tag is None or tag in o.spec.get("tags", [])])
        if not found:
            raise CliError(Exit.USAGE, f"No operation on {self._url} has the tag '{tag}': `modpack ops` lists the "
                                       f"operations and their tags")
        return found

    def operation(self, operation_id: str) -> Operation:
        """One operation; one the server lacks downloads once more, then is a usage error."""
        found = self._found(lambda d: [o for o in operations_of(d.schema) if o.id == operation_id])
        if not found:
            raise CliError(Exit.USAGE, f"No operation '{operation_id}' on {self._url}: `modpack ops` lists them")
        return found[0]

    def _found(self, pick: Callable[[Download], list[Operation]]) -> list[Operation]:
        rows = pick(self.current())
        if not rows and not self._downloaded:
            rows = pick(self.refresh())
        return rows

    def _stale(self, download: Download) -> bool:
        age = self._clock() - download.fetched_at
        return not 0 <= age < MAX_AGE

    def _read(self) -> Download | None:
        if self._file is None:
            return None
        try:
            # A file another user owns, or one others may write, could hold anything: it is downloaded again.
            mode = self._file.stat()
            # Where there are no user ids (Windows) there is no owner to compare, nor POSIX modes.
            getuid = getattr(os, "getuid", None)
            if getuid is not None and (mode.st_uid != getuid() or mode.st_mode & 0o022):
                return None
            data = json.loads(self._file.read_text(encoding="utf-8"))
            download = Download(data["url"], float(data["fetched_at"]), data["schema"], data["guide"])
        except (OSError, ValueError, KeyError, TypeError):
            return None
        if download.url != self._url or not isinstance(download.schema, dict) or not isinstance(download.guide, str):
            return None
        return download

    def _write(self, download: Download) -> None:
        """Write the file whole (a temporary file renamed over it), readable by its owner only. A cache that cannot
        be written is no error: the run goes on with what it downloaded."""
        if self._file is None:
            return
        try:
            self._file.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            handle, temporary = tempfile.mkstemp(dir=self._file.parent, prefix=".", suffix=".tmp")
            try:
                with os.fdopen(handle, "w", encoding="utf-8") as out:
                    json.dump(download.as_json(), out)
                os.replace(temporary, self._file)
            except BaseException:
                os.unlink(temporary)
                raise
        except OSError:
            pass


def register(app: typer.Typer) -> None:
    """The cache adds no command of its own: `introspect.py` has `refresh` and the commands that read it."""
