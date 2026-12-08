"""A page of a `/v1` list that grows (T12, d-7985ee-3560bf).

The body stays a JSON list: a `Page` is the list of its items, newest first by `_id`, with `next`, the cursor of the
following page (the `_id` of its last item), or None when it is the last. A database reads one item more than the
limit to know whether another page exists (`Page.of`); the router turns `next` into a `Link` header
(`src/routers/v1/pagination.py`)."""
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Optional, TypeVar

T = TypeVar("T")

DEFAULT_LIMIT = 100
MAX_LIMIT = 200


def _id_of(item: Any) -> str:
    return str(item.id)


class Page(list[T]):
    """Items of one page, in order, and the cursor of the next page."""

    def __init__(self, items: Iterable[T] = (), next: Optional[str] = None) -> None:
        super().__init__(items)
        self.next = next

    @classmethod
    def of(cls, found: Sequence[T], limit: int, cursor: Callable[[T], str] = _id_of) -> "Page[T]":
        """The page from what a read with `limit + 1` found: `limit` items, and `next` when there was one more."""
        if len(found) > limit:
            return cls(found[:limit], cursor(found[limit - 1]))
        return cls(found)


def clamp(limit: int) -> int:
    """`limit` held to 1..MAX_LIMIT, for a caller that is not a route (a route refuses it out of range)."""
    return max(1, min(limit, MAX_LIMIT))
