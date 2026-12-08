"""The path parameters several `/v1` routes share, each described once (T10 of
`docs/superpowers/plans/2026-12-07-api-ia-p2.md`).

A MongoDB document's id declares the ObjectId `pattern`, so a malformed one is a 422 before anything is looked up
(`tests/test_parameters.py`). A registered server's id is a document id too, but its routes answer a malformed one with
a 404, as they did before, so it carries no pattern."""
from typing import Annotated, Optional

from fastapi import Path, Query

from src.library.paging import MAX_LIMIT

# An ObjectId as MongoDB and the API write it: 24 lowercase hex characters.
OBJECT_ID = r"^[0-9a-fA-F]{24}$"

# Their descriptions are short: the modpack ones repeat in each of its ~30 operations, and the tag's slice of the
# schema has a size budget (tests/test_llm_docs.py). The pattern already says the form.
ModpackId = Annotated[str, Path(pattern=OBJECT_ID, description="The modpack's id, its `_id`; a malformed one is a 422.")]
NoteId = Annotated[str, Path(pattern=OBJECT_ID, description="The note's id, its `_id`; a malformed one is a 422.")]
KnownIssueId = Annotated[str, Path(pattern=OBJECT_ID, description=(
    "The knowledge entry's id, its `_id`; a malformed one is a 422."))]
JobId = Annotated[str, Path(pattern=OBJECT_ID, description=(
    "The job's id, as the `Location` of the 202 that queued it names it; a malformed one is a 422."))]
ServerId = Annotated[str, Path(description=(
    "The registered server's id here, its `_id` as `server_find` lists it, not its Pterodactyl uuid."))]
BuildNumber = Annotated[int, Path(description="The build's number within the modpack.")]
# The project ids a modpack keeps (its mods, pins, rules) are Modrinth ids: a slug would never match one.
ModProjectId = Annotated[str, Path(description="The mod's Modrinth project id, as `mod_list` names it; not its slug.")]

# The pages of a list that grows (T12, d-7985ee-3560bf): `limit` and the cursor `before`, the same on every list.
PageLimit = Annotated[int, Query(ge=1, le=MAX_LIMIT, description=(
    "How many items, 1 to 200; when more remain, a `Link` header names the next page."))]
PageBefore = Annotated[Optional[str], Query(pattern=OBJECT_ID, description=(
    "The `_id` of the last item read; the page starts after it."))]
