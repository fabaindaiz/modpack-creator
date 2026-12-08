"""The pages of a list (T12 of `docs/superpowers/plans/2026-12-08-api-ia-p3.md`, d-7985ee-3560bf): a list that grows
answers one page, a JSON list, and while more remain a `Link: </v1/...?limit=N&before=X>; rel="next"` header. A
shortcut that lists follows it until an answer has none; `call` answers one page, as the server gave it.

The next page is asked through `fetch_operation`, with `call`'s guards, so only the query of the `Link` is taken: a
`Link` to another server or another list, without a cursor, or with the cursor of the page just read is refused
rather than followed (a server that answered it would page forever, or elsewhere)."""
import re
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx

from modpack_cli.call import fetch_operation
from modpack_cli.errors import CliError, Exit
from modpack_cli.sending import prepare
from modpack_cli.transport import Connection

# One link of a `Link` header (RFC 8288): its URL and its parameters, up to the comma that starts the next link.
LINK = re.compile(r'<(?P<url>[^>]*)>(?P<params>(?:\s*;\s*[^;,]+)*)')
REL = re.compile(r'rel\s*=\s*(?:"(?P<quoted>[^"]*)"|(?P<bare>[^\s;,]+))', re.IGNORECASE)


OBJECT_ID = re.compile(r"[0-9a-fA-F]{24}")


def _next_url(headers: httpx.Headers) -> str | None:
    for header in headers.get_list("Link"):
        for link in LINK.finditer(header):
            rel = REL.search(link["params"])
            if rel is not None and "next" in (rel["quoted"] or rel["bare"] or "").lower().split():
                return link["url"]
    return None


def next_query(headers: httpx.Headers, path: str, before: str | None) -> dict[str, list[str]] | None:
    """The query of the next page of the list at `path`, or None when this page is the last. `before` is the cursor
    of the page just read (None for the first)."""
    url = _next_url(headers)
    if url is None:
        return None
    parts = urlsplit(url)
    if parts.scheme or parts.netloc or parts.path != path:
        raise CliError(Exit.SERVER, f"The next page of {path} is not on the same list: {url}")
    query = parse_qs(parts.query, keep_blank_values=True)
    cursor = query.get("before", [""])[-1]
    # Newest first by `_id`: each cursor is an ObjectId lower than the last, so a walk always ends; equal-length hex
    # compares as the ids do. A cursor that does not go down would repeat pages, or cycle for ever.
    if not OBJECT_ID.fullmatch(cursor) or (before is not None and cursor.lower() >= before.lower()):
        raise CliError(Exit.SERVER, f"The next page of {path} names no new cursor: {url}")
    return query


def fetch_all(connection: Connection, operation_id: str, pairs: list[str]) -> list[Any]:
    """Every item of a list, page after page, through `call`'s guards."""
    path = prepare(connection.schema.operation(operation_id), pairs, None, []).path
    found: list[Any] = []
    asked = list(pairs)
    before: str | None = None
    while True:
        _, headers, body = fetch_operation(connection, operation_id, asked)
        if not isinstance(body, list):
            raise CliError(Exit.SERVER, f"{operation_id} answered something that is not a list")
        found.extend(body)
        query = next_query(headers, path, before)
        if query is None:
            return found
        before = query["before"][-1]
        # The path's own values from the command line, and the query exactly as the `Link` gives it.
        kept = [pair for pair in pairs if pair.partition("=")[0] not in query]
        asked = kept + [f"{name}={value}" for name, values in query.items() for value in values]
