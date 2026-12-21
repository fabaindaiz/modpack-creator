from fastapi import FastAPI
from src.exceptions import add_error_handlers
import src.routers.v1.auth as auth
import src.routers.v1.diagnostics as diagnostics
import src.routers.v1.jobs as jobs
import src.routers.v1.knowledge as knowledge
import src.routers.v1.modpack as modpack
import src.routers.v1.modrinth as modrinth
import src.routers.v1.notes as notes
import src.routers.v1.pterodactyl as pterodactyl
import src.routers.v1.users as users

MODULES_V1 = [
    auth,
    diagnostics,
    jobs,
    knowledge,
    modpack,
    modrinth,
    notes,
    pterodactyl,
    users,
]

ROUTE_PREFIX = "/v1"
def include_routers_v1(app: FastAPI) -> None:
    # Every /v1 error answers {detail, code} (d-7985ee-ca8f3c), also on an app a test builds.
    add_error_handlers(app)
    app.include_router(auth.router, prefix=ROUTE_PREFIX, include_in_schema=False)
    app.include_router(diagnostics.router, prefix=ROUTE_PREFIX)
    app.include_router(jobs.router, prefix=ROUTE_PREFIX)
    app.include_router(knowledge.router, prefix=ROUTE_PREFIX)
    app.include_router(modpack.router, prefix=ROUTE_PREFIX)
    app.include_router(modrinth.router, prefix=ROUTE_PREFIX)
    app.include_router(notes.router, prefix=ROUTE_PREFIX)
    app.include_router(pterodactyl.router, prefix=ROUTE_PREFIX)
    app.include_router(users.router, prefix=ROUTE_PREFIX)

# The tags of /v1, in the order the docs page shows them. A tag's name is part of each operation's deep link
# (`/docs#/<tag>/<operationId>`, which `/llms.txt` uses), so it is not renamed; the description says which areas of an
# API key its operations need (d-7985ee-949803, d-7985ee-8b8143). `tests/test_openapi.py` fails on a tag in use that
# is not here, and on one here that no operation uses.
tags_metadata = [
    {
        "name": "modpack",
        "description": "Modpacks, their mods, builds, replacement rules and imports. Reading a modpack needs the "
                       "**Modpacks** area at read and changing it at edit; making, approving and recommending builds "
                       "needs **Publish builds**; importing needs **Import**; the global replacement rules need "
                       "**Global replacements**. A key limited to some modpacks sees only those, and gets 404 for "
                       "the rest. Dangerous changes (a loader, a Minecraft version, a bridge, a step back) answer "
                       "403 `dangerous_action` to every key: they stay in the panel.",
    },
    {
        "name": "notes",
        "description": "Notes on a build or on a mod's version of a modpack: whether it works, with an error pasted. "
                       "Reading needs the **Notes** area at read and writing at edit. Only its author edits a note; "
                       "archiving is deleting.",
    },
    {
        "name": "knowledge",
        "description": "The knowledge base: mods that fail together, or one version alone, seen in some modpacks. "
                       "Reading needs the **Knowledge** area at read and marking or editing at edit. Confirming or "
                       "rejecting an entry is the operator's: only an API key marked as operator does it.",
    },
    {
        "name": "modrinth",
        "description": "The catalog of Modrinth projects this installation keeps. Reading needs the **Modpacks** area "
                       "at read; bringing projects from Modrinth into the catalog needs it at edit.",
    },
    {
        "name": "pterodactyl",
        "description": "Servers: the Pterodactyl servers of the panel, their scans and how they compare with a build "
                       "(the **Servers** area, read only). Unless marked as operator, no API key writes to a "
                       "server, lists its files, or queues a scan, an import, an update or a rollback, whatever its "
                       "permissions: those are the panel's, and updating or rolling back is the operator's.",
    },
    {
        "name": "jobs",
        "description": "The jobs the worker runs: builds, catalog checks, imports, scans, updates. A job answers to a "
                       "key that reads the area of its kind and reaches its modpack; otherwise it is a 404.",
    },
    {
        "name": "users",
        "description": "The caller's own user. Any session or API key reads it, whatever its permissions.",
    },    {
        "name": "diagnostics",
        "description": "What was recorded under the request id an error answered, for an operator to find its cause. "
                       "Only the operator role reads it: a session's, or an API key marked as operator.",
    },
]