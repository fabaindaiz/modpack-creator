"""Success examples of the operations of the workflow (T14 of `docs/superpowers/plans/2026-12-08-api-ia-p3.md`):
`bundle_find`, `bundle_get`, `modpack_resolve`, `build_create`, `job_get` and `mod_list`. What a client copies to learn
the shape of an answer, so tests/test_openapi.py builds each route's own model from its example and checks that the
model gives back what the example says. Mod ids are real Modrinth ids (Sodium, Lithium, Fabric API, Mod Menu); version
ids, hashes and dates are made up. Texts inside the data (a lock's `reason`, a problem's `detail`, a job's
`progress` label) are the resolver's and the worker's, in Spanish, as the API answers them.

An example holds every field without a default and the fields that say something; an empty list or a false left out
is still in the answer. FastAPI writes the schema with `exclude_none`, which drops every null, also inside an example:
so none is written here, and a field without a default (`icon_url`, `newer_version`, `file`...) holds a value. The
tag's schema has a size budget (tests/test_llm_docs.py): an example stays short."""
from typing import Any

PACK_ID = "65f0c0ffee0000000000abcd"
SODIUM, LITHIUM, FABRIC_API, MOD_MENU = "AANobbMI", "gvQqBUqZ", "P7dR8mSH", "mOgUt4GM"
NOW = "2026-12-03T12:00:00Z"

BUNDLE: dict[str, Any] = {
    "_id": PACK_ID, "name": "Survival", "description": "Our survival server", "version": "1.21.1",
    "loader": "fabric", "loader_version": "0.16.9",
    "projects": [{"project_id": SODIUM, "origin": "admin"}, {"project_id": LITHIUM, "origin": "admin"},
                 {"project_id": MOD_MENU, "origin": "pack"}],
    "channels": ["release"], "pins": {MOD_MENU: "YJ8pqEbT"}, "server_decisions": {MOD_MENU: False},
    "modrinth_checked_at": NOW, "latest_build": 3, "recommended_build": 2,
}


def _entry(project_id: str, version_id: str, number: str, environment: str, server: str, reason: str,
           requested_by: list[str]) -> dict[str, Any]:
    return {"project_id": project_id, "version_id": version_id, "version_number": number,
            "file": {"filename": f"{project_id.lower()}-{number}.jar",
                     "url": f"https://cdn.modrinth.com/data/{project_id}/versions/{version_id}/{number}.jar",
                     "sha1": "3f786850e387550fdab836ed7e6dc881de23001b", "sha512": "9e1f" * 32, "size": 1048576},
            "environment": environment, "server": server, "reason": reason, "requested_by": requested_by}


SODIUM_ENTRY = _entry(SODIUM, "Yp8wLY1P", "mc1.21.1-0.6.2-fabric", "client_only", "exclude", "pedido por el admin", [])

# A lock: what the resolver chose, and the problems it found. Lithium has no release for the target, only a beta: the
# problem names it as the `alternative`.
LOCK: dict[str, Any] = {
    "entries": [
        SODIUM_ENTRY,
        _entry(MOD_MENU, "YJ8pqEbT", "11.0.3", "client_only", "exclude", "pedido por el admin", []),
        _entry(FABRIC_API, "Lwa2Bkp5", "0.110.0+1.21.1", "client_and_server", "include",
               f"requerida por {MOD_MENU}", [MOD_MENU]),
    ],
    "problems": [{"kind": "unresolvable", "project_id": LITHIUM,
                  "detail": "sin versión para 1.21.1 con fabric en los canales release; pedido por admin",
                  "alternative": {"version_id": "ZSNsJrPI", "version_number": "mc1.21.1-0.14.3-beta.1-fabric",
                                  "channel": "beta", "published": "2026-11-20T09:30:00Z"}}],
    "suggestions": [], "needs_projects": [], "needs_types": [], "needs_versions": [],
}

# A build job as `build_create` answers it, queued by an API key.
JOB_QUEUED: dict[str, Any] = {
    "_id": "65f0c0ffee0000000000b001", "kind": "build_create", "key": f"build:{PACK_ID}",
    "payload": {"bundle_id": PACK_ID}, "status": "queued", "active": True, "attempts": 0, "max_attempts": 3,
    "created_at": NOW, "updated_at": NOW,
    "requested_by": {"iss": "https://idp.example.com/", "sub": "u-1234", "name": "Ana",
                     "key_id": "65f0c0ffee0000000000d001", "key_name": "ci-script"},
}

# The same job as `job_get` answers it once it ended: `done`, with the build's number in its `checkpoint`.
JOB_DONE: dict[str, Any] = {
    **JOB_QUEUED, "status": "done", "active": False, "attempts": 1, "owner": "app-1-7f3a9c2e",
    "lease_until": "2026-12-03T12:02:00Z", "step": "build", "checkpoint": {"build": {"number": 4}},
    "finished_at": "2026-12-03T12:00:41Z", "progress": {"label": "Versiones de los mods", "done": 40, "total": 40},
    "updated_at": "2026-12-03T12:00:41Z",
}

# The catalog job `modpack_resolve` answers with 202 when the catalog lacks something.
CATALOG_JOB: dict[str, Any] = {
    **JOB_QUEUED, "_id": "65f0c0ffee0000000000b002", "kind": "modpack_catalog", "key": f"catalog:{PACK_ID}",
}

# `mod_list` with one row, Sodium: in the latest build, with the newer version the last update check found. Its saved
# resolution is shown with Sodium's entry alone.
MOD_LIST: dict[str, Any] = {
    "rows": [{
        "project_id": SODIUM, "title": "Sodium", "icon_url": f"https://cdn.modrinth.com/data/{SODIUM}/icon.png",
        "description": "The fastest and most compatible rendering optimization mod for Minecraft.",
        "downloads": 70000000, "categories": ["optimization"], "loaders": ["fabric", "neoforge", "quilt"],
        "game_versions": ["1.21.1"], "supports_loader": True, "supports_version": True, "origin": "admin",
        "required_by": [], "side": "exclude", "build_version": "mc1.21.1-0.6.2-fabric",
        "newer_version": "mc1.21.1-0.6.3-fabric", "pinned": False,
    }],
    "resolution": {"_id": "65f0c0ffee0000000000c001", "bundle_id": PACK_ID, "resolved_at": NOW,
                   "request_digest": "9b2d5c0e7a41",
                   "lock": {"entries": [SODIUM_ENTRY], "problems": [], "suggestions": [], "needs_projects": [],
                            "needs_types": [], "needs_versions": []}},
    "stale": False, "icons_missing": 0,
}
