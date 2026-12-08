"""A page of a Beanie query, newest first by `_id` (T12, d-7985ee-3560bf).

`_id` is unique, so the cursor (the `_id` of the last item read) never skips nor repeats an item that existed when
the walk began, whatever else changes between two pages. An ObjectId grows with time, but not strictly across
processes within one second: "newest first" is by creation, roughly, and an item inserted during a walk may or may not
show up. One item more than the limit is read to know whether a next page
exists."""
from typing import Optional, TypeVar

from beanie import Document, PydanticObjectId
from beanie.odm.enums import SortDirection
from beanie.odm.queries.find import FindMany

from src.exceptions import HTTP_422_UNPROCESSABLE_ENTITY
from src.library.paging import Page

D = TypeVar("D", bound=Document)


async def page_of(query: FindMany[D], before: Optional[str], limit: int) -> Page[D]:
    """The `limit` documents of `query` after the cursor `before`, newest first, with the next page's cursor."""
    if before is not None:
        # A cursor that is not an id is a bad request, not an empty page (as the audit's and the knowledge's).
        if not PydanticObjectId.is_valid(before):
            raise HTTP_422_UNPROCESSABLE_ENTITY(f"'{before}' is not a page cursor")
        query = query.find({"_id": {"$lt": PydanticObjectId(before)}})
    found = await query.sort(("_id", SortDirection.DESCENDING)).limit(limit + 1).to_list()
    return Page.of(found, limit)
