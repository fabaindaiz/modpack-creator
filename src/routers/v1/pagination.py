"""The `Link` header of a page (T12, d-7985ee-3560bf): the body stays the page's items, a JSON list, and when more
remain the answer carries `Link: <path?…&limit=N&before=X>; rel="next"`. The URL is relative (the request's own path)
and keeps every other query parameter, so following it reads the same list with the same filters."""
from typing import TypeVar
from urllib.parse import urlencode

from fastapi import Request, Response

from src.library.paging import Page

T = TypeVar("T")


def next_link(request: Request, response: Response, page: Page[T], limit: int) -> list[T]:
    """The page's items; with a next page, its `Link` set on `response`."""
    if page.next is not None:
        kept = [(name, value) for name, value in request.query_params.multi_items() if name not in ("limit", "before")]
        query = urlencode([*kept, ("limit", str(limit)), ("before", page.next)])
        response.headers["Link"] = f'<{request.url.path}?{query}>; rel="next"'
    return list(page)
