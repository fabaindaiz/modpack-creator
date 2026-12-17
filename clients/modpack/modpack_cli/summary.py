"""`modpack resolve --summary`: a resolution named by titles. The lock names each problem, suggestion and mod waiting
for a server decision by its Modrinth project id only; `mod_list` answers a title for every id the resolution names
(`titles`). The summary joins the two and says whether the modpack is ready to build: no problem, no mod waiting for a
person, nothing the catalog still lacks (what `build_create` checks before it answers 409 `build_blocked`). It lists
too the dependencies the resolution left out with a notice, which do not block."""
from typing import Any


def summarize(lock: dict[str, Any], titles: dict[str, str]) -> dict[str, Any]:
    """The summary of a lock as `modpack_resolve` answers it; an id `titles` lacks has a null title."""
    def named(project_id: Any) -> dict[str, Any]:
        return {"project_id": project_id, "title": titles.get(project_id) if isinstance(project_id, str) else None}

    def requesters(item: dict[str, Any]) -> list[dict[str, Any]]:
        return [named(r) for r in item.get("requested_by") or []]

    entries = [e for e in lock.get("entries") or [] if isinstance(e, dict)]
    problems = []
    for problem in lock.get("problems") or []:
        alternative = problem.get("alternative")
        problems.append({**named(problem.get("project_id")), "kind": problem.get("kind"),
                         "detail": problem.get("detail"), "requested_by": requesters(problem),
                         "alternative": {key: alternative.get(key) for key in ("version_id", "version_number",
                                                                               "channel")}
                         if isinstance(alternative, dict) else None})
    undecided = [{**named(e.get("project_id")), "environment": e.get("environment"), "requested_by": requesters(e)}
                 for e in entries if e.get("server") == "admin"]
    suggestions = [{**named(s.get("project_id")), "requested_by": requesters(s)}
                   for s in lock.get("suggestions") or []]
    # Required dependencies left out because they exist for no loader the pack accepts: a notice, not a problem
    # (d-7985ee-91fca5). A server older than that answers no `omitted`.
    omitted = [{**named(o.get("project_id")), "detail": o.get("detail"), "requested_by": requesters(o)}
               for o in lock.get("omitted") or []]
    # `needs_bridged` too: the lock is not complete while it waits, and a build refuses it (the branch's review).
    pending = {kind: len(lock.get(f"needs_{kind}") or []) for kind in ("projects", "types", "versions", "bridged")}
    return {"ready": not problems and not undecided and not any(pending.values()), "entries": len(entries),
            "problems": problems, "undecided": undecided, "omitted": omitted, "suggestions": suggestions,
            "pending": pending}
