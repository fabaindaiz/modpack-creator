"""La revisión visual del panel: siembra datos de demo, levanta la app y captura cada página.

No se corre a mano: lo hace `scripts/visual-sweep.sh`, que antes compila el CSS y levanta un
MongoDB descartable. Corre desde un directorio temporal fuera del repositorio, con configuración
falsa, para que `.env.yaml` nunca se cargue. Modrinth es un servidor local con el sodium grabado de
`tests/fixtures/modrinth/` (ver `ModrinthStub`); Pterodactyl, OIDC y los loaders, un puerto muerto. Sale con 1 si alguna página no da 200, desborda en
horizontal, escribe errores en la consola o viola la CSP, o si falla una de sus verificaciones de
interacción (la ficha en el panel, las pestañas de Mods, el diálogo de build y sus acciones).

La app corre dos veces sobre la misma base (`main`): primero con el worker de trabajos apagado, para
las medidas del rediseño (`measure_fixed`: datos fijos, sin refresco, el reloj del navegador fijo en
la hora de la siembra); después con el worker, para las verificaciones que crean trabajos (`shoot`).
"""
import asyncio
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Iterator, Optional

from pymongo import AsyncMongoClient

from src.model import init_databases
from src.model.audit import AuditEvent, AuditTarget
from src.model.jobs import Job
from src.library.scan import LocalFile, ScanFile, full_reason_text
from src.library.resolution import Lock, LockEntry, ResolveRequest, Target
from src.model.modpack import AvailableUpdate, ModpackBuild, ModpackBundle, ModpackReplacement, ModpackResolution, PackProject, PinOrigin, PinRecord, PinSource, ProjectOrigin, UpdateCheck
from src.model.modpack.known_issue import IssueSide, IssueVersion, KnownIssue
from src.model.modrinth import ModrinthProject, ModrinthVersion
from src.model.pterodactyl import PterodactylServer, ServerScan
from src.model.users.actor import ActorRef
from src.model.utils import MinecraftLoaders
from tests._actors import EDITOR, OPERATOR, session_for
from tests._session import session_cookie

SECRET = "sweep-secret"
WIDTHS = (360, 768, 1280)
# Where the mod's card, the tabs and the build dialog with problems are checked and shot (the
# operator): narrow and wide in light, wide in dark.
MOD_CARD_CONTEXTS = {("light", 360), ("light", 1280), ("dark", 1280)}
# On every page: a CSP violation (an inline style or script the panel must not have) is written as
# a console error, so it fails the run like any other. Playwright adds it outside the page's CSP.
# The sweep waits with selectors, never `wait_for_function`: Playwright polls that one with an eval
# the panel's CSP refuses (a violation of the sweep's own, and a wait that never ends).
CSP_LISTENER = """document.addEventListener('securitypolicyviolation', (e) => {
    console.error('CSP: ' + e.violatedDirective + ' ' + (e.blockedURI || '') + ' ' + (e.sourceFile || '') + ':' + e.lineNumber);
});"""
LONG_NAME = ("Un nombre de servidor exageradamente largo para ver cómo se comporta la interfaz "
             "con textos de ciento veinte caracteres")
OLGA = ActorRef(iss=OPERATOR.iss, sub=OPERATOR.sub, name=OPERATOR.name)
EDDIE = ActorRef(iss=EDITOR.iss, sub=EDITOR.sub, name=EDITOR.name)


FIXTURES = Path(__file__).resolve().parent.parent / "tests" / "fixtures" / "modrinth"
STUB_PROJECT = "AANobbMI"  # sodium, from the recorded fixtures
# 1x1 transparent PNG: what a Modrinth icon answers with, so no request leaves the machine.
PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d4944415478da63f8ffff3f"
                    "0005fe02fea7d6050e0000000049454e44ae426082")


# Three made-up projects, built on sodium's recorded data, for the problems of a resolution:
# NEEDS_BETA (a release that fits, side left open) requires BETA_DEP, which has only a beta that
# fits (an `unresolvable` dependency with an alternative: "Usar la beta …"); PINNED_GONE is pinned
# to GONE_VERSION, which Modrinth no longer has (the pin's problem: "Quitar la fijación", "Fijar otra").
NEEDS_BETA, BETA_DEP, PINNED_GONE, GONE_VERSION = "needs-beta", "beta-dep", "pinned-gone", "pg-old"

# The token migration (d-7985ee-cc655d): the big pack's second mod is pinned to its imported pack's
# version, with a scanned server's version that does not pass, so its card shows «De dónde sale la
# versión» with two origins; the first server's last scan was full, for a reason the page says.
PIN_ORIGINS_MOD, PIN_ORIGINS_VERSION = "mod-001-x", "v4PSXean"
SCAN_FULL_REASON = "restored"


def pin_origins_record() -> PinRecord:
    return PinRecord(selected=PinSource.pack, origins=[
        PinOrigin(source=PinSource.pack, version_id=PIN_ORIGINS_VERSION, version_number="mc26.3-0.6.0",
                  label="Survival Plus 1.2.0", valid=True),
        PinOrigin(source=PinSource.server, version_id="sod-1", version_number="sod-1", label="Survival", valid=False,
                  problem="Modrinth no la marca para 26.3")])


def _made_up(project: dict[str, Any], version: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The made-up projects and their versions, in Modrinth's shape (sodium's, renamed)."""
    def make_version(version_id: str, project_id: str, number: str, channel: str, environment: Optional[str],
                     dependencies: list[dict[str, Any]]) -> dict[str, Any]:
        filename = f"{project_id}-{number}.jar"
        file = {**version["files"][0], "id": f"file-{version_id}", "filename": filename,
                "url": f"https://cdn.modrinth.com/data/{project_id}/versions/{version_id}/{filename}",
                "hashes": {"sha1": hashlib.sha1(version_id.encode()).hexdigest(),
                           "sha512": hashlib.sha512(version_id.encode()).hexdigest()}}
        return {**version, "id": version_id, "project_id": project_id, "name": f"{project_id} {number}",
                "version_number": number, "version_type": channel, "environment": environment,
                "dependencies": dependencies, "files": [file], "changelog": "", "game_versions": ["26.3"],
                "loaders": ["fabric"]}

    versions = [
        make_version("nb-1", NEEDS_BETA, "1.4.0", "release", None,
                     [{"project_id": BETA_DEP, "version_id": None, "file_name": None, "dependency_type": "required"}]),
        make_version("bd-1b", BETA_DEP, "2.0.0-beta.1", "beta", "client_and_server", []),
        make_version("pg-2", PINNED_GONE, "3.1.0", "release", "client_and_server", []),
    ]
    titles = {NEEDS_BETA: ("Necesita una beta", "Un mod que pide una dependencia que solo tiene beta."),
              BETA_DEP: ("Dependencia solo en beta", "Solo publica betas para esta versión de Minecraft."),
              PINNED_GONE: ("Fijado a una versión borrada", "Su versión fijada ya no está en Modrinth.")}
    projects = [{**project, "id": project_id, "slug": project_id, "title": title, "description": description,
                 "versions": [v["id"] for v in versions if v["project_id"] == project_id]}
                for project_id, (title, description) in titles.items()]
    return projects, versions


class ModrinthStub:
    """A tiny local Modrinth with the recorded sodium and the made-up projects (`_made_up`), so the
    pages that need Modrinth (a build, adding a mod, a problem's actions) can be driven offline.
    `/projects` and `/versions` answer the known ones of those asked (an unknown one is simply
    absent, as in the API: GONE_VERSION is gone); `/project/<id>/version` answers sodium's versions
    as listed, with no `environment` (so the mod is "Sin decidir"), the made-up ones' versions, and a
    503 for any other project: the version picker's retry fragment."""

    def __init__(self) -> None:
        self.project = json.loads((FIXTURES / "project-sodium.json").read_text())
        self.versions = json.loads((FIXTURES / "versions-sodium.json").read_text())
        self.extra_projects, self.extra_versions = _made_up(self.project, self.versions[0])
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args: Any) -> None:
                pass

            def _send(self, status: int, body: Any) -> None:
                data = json.dumps(body).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_GET(self) -> None:
                parts = urllib.parse.urlsplit(self.path)
                query = urllib.parse.parse_qs(parts.query)
                path = parts.path.removeprefix("/v2/")
                ref = path.split("/")[1] if path.count("/") >= 1 else ""
                made_up = [v for v in stub.extra_versions if v["project_id"] == ref]
                if path == "projects":
                    asked = set(json.loads(query.get("ids", ["[]"])[0]))
                    self._send(200, [p for p in [stub.project, *stub.extra_projects] if {p["id"], p["slug"]} & asked])
                elif path == "versions":
                    asked = set(json.loads(query.get("ids", ["[]"])[0]))
                    self._send(200, [v for v in stub.extra_versions if v["id"] in asked])
                elif path.startswith("version/"):
                    found = [v for v in stub.extra_versions if v["id"] == ref]
                    if found:
                        self._send(200, found[0])
                    else:
                        self._send(404, {"error": "not_found"})
                elif path.startswith("project/") and path.endswith("/version") and \
                        ref in (stub.project["id"], stub.project["slug"]):
                    self._send(200, [{**v, "environment": None, "version_type": "release"} for v in stub.versions
                                     if "fabric" in v["loaders"] and "26.3" in v["game_versions"]][:5])
                elif path.startswith("project/") and path.endswith("/version") and made_up:
                    self._send(200, made_up)
                elif path == "tag/game_version":  # F09: the releases a new pack chooses from
                    self._send(200, [{"version": v, "version_type": t, "date": "2026-01-01T00:00:00Z", "major": False}
                                     for v, t in (("26.3", "release"), ("26.3-pre1", "snapshot"), ("26.2", "release"))])
                else:
                    self._send(503, {"error": "stub: unavailable"})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v2/"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def app_env(mongo_uri: str, modrinth_url: str, worker: bool = True) -> dict[str, str]:
    """The fake configuration of the app: Pterodactyl and OIDC point at a dead port, Modrinth at
    the local stub (`ModrinthStub`). `worker` False turns the job worker off: no job runs or changes
    state while the redesign's measures read the pages (`measure_fixed`)."""
    return {
        "PATH": os.environ.get("PATH", ""),
        "PYTHONPATH": str(Path(__file__).resolve().parent.parent),
        "SESSION_SECRET": SECRET,
        "SESSION_HTTPS_ONLY": "false",
        "MONGODB_URI": mongo_uri,
        "PTERODACTYL_API_URL": "http://127.0.0.1:1/api/",
        # Nothing the sweep does may reach a real host: Modrinth is the local stub, the loader
        # metadata a dead port.
        "MODRINTH_API_URL": modrinth_url,
        "FABRIC_META_URL": "http://127.0.0.1:1/fabric/",
        "QUILT_META_URL": "http://127.0.0.1:1/quilt/",
        "OIDC_CLIENT_ID": "x",
        "OIDC_CLIENT_SECRET": "x",
        "OIDC_METADATA_URL": "http://127.0.0.1:1/.well-known/openid-configuration",
        "OIDC_ALLOWED_GROUPS": "modpack-admins",
        "OIDC_OPERATOR_GROUPS": "modpack-operators",
        # On for the sweep's checks: builds, imports and the catalog are jobs (spec
        # 2026-10-09-economia-de-requests). The seeded jobs are kept out of its reach (a live lease, a
        # later availability). Off for the redesign's measures (the owner, 2026-12-02: fixed data).
        "JOBS_WORKER": "on" if worker else "off",
    }


def _entry(project_id: str, version_id: str) -> LockEntry:
    return LockEntry(project_id=project_id, origin="pack", version_id=version_id, version_number=version_id,
                     file=None, environment="client_and_server", server="include", reason="en el pack",
                     requested_by=[])


async def seed_builds(bundle: ModpackBundle, now: datetime) -> None:
    """Two builds whose locks differ, and the changelogs of what arrives in the catalog, so the
    comparison page needs no network: one long, one with HTML, one without text."""
    request = ResolveRequest(target=Target(game_version="26.3", loader="fabric", channels=frozenset({"release"})),
                             projects=[])
    locks = {1: [_entry("sodium", "sod-1"), _entry("gone-mod", "gone-1"), _entry("steady", "st-1")],
             2: [_entry("sodium", "sod-2"), _entry("new-mod", "new-1"), _entry("steady", "st-1")]}
    # O8 tanda 1: build 1 starred, build 2 named with its own pin (the explained comparison), build 3 a
    # test (never the latest nor the recommended: the pack's pointers stay on 2).
    locks[3] = list(locks[2])
    marks: dict[int, dict[str, Any]] = {1: {"starred": True}, 2: {"name": "con Sodium 2"},
                                        3: {"test": True, "name": "prueba de un nombre largo para ver cómo se parte"}}
    pinned = request.model_copy(update={"pins": {"sodium": "sod-2"}})
    requests = {1: request, 2: pinned, 3: pinned}
    for number, entries in locks.items():
        await ModpackBuild(bundle_id=bundle.id, number=number, created_at=now,  # type: ignore[arg-type]
                           loader_version="0.16.0", request=requests[number], **marks[number],
                           lock=Lock(entries=entries, problems=[], suggestions=[], needs_projects=set(),
                                     needs_types=set(), needs_versions=set())).insert()
    texts = {"sod-2": "## Arreglos\n" + "- un cambio con un texto bastante largo para ver cómo se parte la línea\n" * 120,
             "new-1": "<script>alert(1)</script> <b>no es HTML</b> " + "x" * 5000, "gone-1": ""}
    for version_id, text in texts.items():
        await ModrinthVersion.parse(
            id=version_id, project_id={"sod": "sodium", "new": "new-mod", "gone": "gone-mod"}[version_id.split("-")[0]], author_id="a", name=version_id,
            version_number=version_id, version_type="release", status="listed", downloads=1,
            game_versions=["26.3"], loaders=["fabric"], featured=False, date_published="2026-01-01T00:00:00Z",
            dependencies=[], files=[], changelog=text).insert()


async def seed_knowledge(bundle: ModpackBundle, now: datetime) -> dict[str, str]:
    """O8 tanda 3: a confirmed pair in build 2's versions (a card, the build's page and the comparison warn of it)
    and a suspicion of a version alone (only in «Conocimiento» and the comparison)."""
    start = IssueVersion(version_id="sod-2", version_number="sod-2", published=datetime(2026, 1, 1, tzinfo=timezone.utc),
                         game_versions=["26.3"], loaders=["fabric"])
    confirmed = await KnownIssue(a=IssueSide(project_id="new-mod", title="Un mod nuevo con un nombre bastante largo"),
                                 b=IssueSide(project_id="sodium", title="Sodium", broken_from=start), status="confirmed",
                                 summary="el mundo carga en negro y el servidor se cae al entrar el segundo jugador",
                                 seen_in=[str(bundle.id), "6ae40b7c8901bede28d46600"], author=EDDIE, at=now,
                                 updated_at=now, key="sweep-1").insert()
    suspected = await KnownIssue(a=IssueSide(project_id="steady", title="Steady"), status="suspected",
                                 summary="se queda colgado al guardar", seen_in=[str(bundle.id)], author=EDDIE,
                                 at=now, updated_at=now, key="sweep-2").insert()
    return {"issue": str(confirmed.id), "suspicion": str(suspected.id)}


async def seed_bridged(sodium: dict[str, Any], now: datetime) -> str:
    """Batch C: a NeoForge 1.21.1 pack with Connector on, two Fabric mods through it (one whose native
    version caught up, one without) and Connector itself, with its saved resolution: the row labels,
    the «Vía puente» tab and its «Pasar a nativa» dialog."""
    bridged = ModpackBundle(name="Con puente", description="", version="1.21.1", loader=MinecraftLoaders.neoforge,
                            projects=[PackProject(project_id=p, origin=ProjectOrigin.admin)
                                      for p in ("fab-minimap", "fab-tweaks", "u58R1TMW")],
                            secondary_loaders=["connector"])
    await bridged.insert()
    for project_id, title in (("fab-minimap", "FabricMiniMap"), ("fab-tweaks", "Fabric Tweaks con un nombre largo"),
                              ("u58R1TMW", "Connector")):
        await ModrinthProject.parse(**{**sodium, "id": project_id, "slug": project_id, "title": title}).insert()
    entries = [_entry(p, f"{p}-1").model_copy(update={"origin": "admin", "via": "connector"})
               for p in ("fab-minimap", "fab-tweaks")] + [_entry("u58R1TMW", "connector-1").model_copy(update={"origin": "admin"})]
    lock = Lock(entries=entries, problems=[], suggestions=[], needs_projects=set(), needs_types=set(), needs_versions=set(),
                native_available={"fab-minimap": "fab-minimap-native"})
    await ModpackResolution(bundle_id=bridged.id, resolved_at=now, request_digest="sweep", lock=lock).insert()  # type: ignore[arg-type]
    return str(bridged.id)


async def seed(mongo_uri: str, now: datetime) -> dict[str, str]:
    """Demo data through the app's own models; returns the ids the sweep visits. Every time it writes is `now` or
    counted from it: the sweep fixes the browser's clock at the same `now` while it measures (check_redesign), so a
    relative date («hace 10 min») reads the same in every context and every run."""
    client: AsyncMongoClient = AsyncMongoClient(mongo_uri)
    await init_databases(client)
    big = ModpackBundle(
        name="Survival Plus — pack con un nombre bastante largo para probar el ancho",
        description="Pack principal", version="26.3", loader=MinecraftLoaders.fabric,
        projects=[PackProject(project_id=f"mod-{i:03d}-{'x' * (i % 40)}", origin=ProjectOrigin.admin if i % 7 == 0 else ProjectOrigin.pack)
                  for i in range(300)],
        server_decisions={"mod-001-x": True},
        pins={PIN_ORIGINS_MOD: PIN_ORIGINS_VERSION},
        pin_origins={PIN_ORIGINS_MOD: pin_origins_record()},
        local_files=[LocalFile(filename="custom-datapack-helper-con-un-nombre-largo.jar", sha512="d" * 128, sha1="e" * 40, size=2_621_440)])
    small = ModpackBundle(name="Creativo", description="", version="26.2", loader=MinecraftLoaders.neoforge)
    # Two packs for the interactions: one with a mod whose side Modrinth leaves open (the build
    # dialog), one empty (adding by slug).
    pending = ModpackBundle(name="Con pendientes", description="", version="26.3", loader=MinecraftLoaders.fabric,
                            projects=[PackProject(project_id=STUB_PROJECT, origin=ProjectOrigin.admin)])
    empty = ModpackBundle(name="Para agregar", description="", version="26.3", loader=MinecraftLoaders.fabric)
    # Two packs with the problems of the made-up projects (ModrinthStub) and two mods to decide
    # (sodium and NEEDS_BETA): one only looked at (the tabs, the cards, the dialog in every
    # context), one whose problems are acted on (once).
    def with_problems(name: str) -> ModpackBundle:
        return ModpackBundle(name=name, description="", version="26.3", loader=MinecraftLoaders.fabric,
                             projects=[PackProject(project_id=p, origin=ProjectOrigin.admin)
                                       for p in (STUB_PROJECT, NEEDS_BETA, PINNED_GONE)],
                             pins={PINNED_GONE: GONE_VERSION})
    problems, fix = with_problems("Con problemas"), with_problems("Para arreglar")
    await big.insert()
    await small.insert()
    await pending.insert()
    await empty.insert()
    await problems.insert()
    await fix.insert()
    # The catalog knows the first mods of the big pack, with an icon (the sweep answers the CDN
    # itself) and a card: description, categories, loaders, versions and links.
    sodium = json.loads((FIXTURES / "project-sodium.json").read_text())
    for i in (1, 2, 3):
        await ModrinthProject.parse(**{**sodium, "id": f"mod-{i:03d}-{'x' * i}", "slug": f"mod-{i}",
                                       "title": f"Mod de ejemplo {i} con un título algo largo",
                                       "downloads": 12_345 * i}).insert()
    await seed_builds(big, now)
    issues = await seed_knowledge(big, now)
    big.latest_build = big.recommended_build = 2
    await big.save()
    # sod-1, the version the servers run, published after sod-2: the comparison, the updates and the
    # server's update dialog mark sodium as a step back (F27).
    await ModrinthVersion.parse(
        id="sod-1", project_id="sod", author_id="a", name="sod-1", version_number="sod-1", version_type="release",
        status="listed", downloads=1, game_versions=["26.3"], loaders=["fabric"], featured=False,
        date_published="2026-02-01T00:00:00Z", dependencies=[], files=[], changelog="").insert()
    # A pack whose saved pin goes back from its build (F27): the list marks it, and pinning it again
    # opens the "Fijar igual" dialog.
    downgrade = ModpackBundle(name="Con baja", description="", version="26.3", loader=MinecraftLoaders.fabric,
                              projects=[PackProject(project_id="jei", origin=ProjectOrigin.admin)], pins={"jei": "jei-1951"})
    await downgrade.insert()
    await ModrinthProject.parse(**{**sodium, "id": "jei", "slug": "jei", "title": "Just Enough Items"}).insert()
    for version_id, number, day in (("jei-1957", "19.57.0.450", 20), ("jei-1951", "19.51.0.418", 10)):
        await ModrinthVersion.parse(
            id=version_id, project_id="jei", author_id="a", name=number, version_number=number, version_type="release",
            status="listed", downloads=1, game_versions=["26.3"], loaders=["fabric"], featured=False,
            date_published=f"2025-09-{day}T00:00:00Z", dependencies=[], files=[], changelog="").insert()
    await ModpackBuild(bundle_id=downgrade.id, number=1, created_at=now, loader_version="0.16.0",  # type: ignore[arg-type]
                       request=ResolveRequest(target=Target(game_version="26.3", loader="fabric", channels=frozenset({"release"})),
                                              projects=[]),
                       lock=Lock(entries=[_entry("jei", "jei-1957").model_copy(update={"version_number": "19.57.0.450"})],
                                 problems=[], suggestions=[], needs_projects=set(), needs_types=set(),
                                 needs_versions=set())).insert()
    downgrade.latest_build = downgrade.recommended_build = 1
    await downgrade.save()
    # A check of the recommended build: two updates (their changelogs are in the catalog, so the page
    # needs no network; sod-2's is the long one) and a pinned one.
    await ModrinthVersion.parse(
        id="lith-2", project_id="lith", author_id="a", name="lith-2", version_number="0.15.2", version_type="release",
        status="listed", downloads=1, game_versions=["26.3"], loaders=["fabric"], featured=False,
        date_published="2026-01-01T00:00:00Z", dependencies=[], files=[], changelog="Un arreglo pequeño").insert()
    await UpdateCheck(bundle_id=big.id, build_number=2, checked_at=now,  # type: ignore[arg-type]
                      updates=[AvailableUpdate(project_id="sodium", title="Sodium", from_version="sod-1", to_version="sod-2",
                                               from_version_id="sod-1", to_version_id="sod-2", kind="leaves_beta"),
                               AvailableUpdate(project_id="lith", title="Lithium con un nombre bastante largo",
                                               from_version="0.15.1", to_version="0.15.2",
                                               from_version_id="lith-1", to_version_id="lith-2", kind="beta"),
                               AvailableUpdate(project_id="iris", title="Iris", from_version="1.0", to_version="1.1",
                                               pinned=True)]).insert()
    await ModpackReplacement(project_id="optifine", replacement="sodium").insert()
    bridged = await seed_bridged(sodium, now)
    servers = []
    for i, (name, bundle) in enumerate([("Survival", big), (LONG_NAME, big), ("Creativo", small)]):
        server = PterodactylServer(
            identifier=f"ab{i}cd", internal_id=i, uuid=f"uuid-{i}", name=name, node="node-1", description="",
            status=None, is_suspended=False, is_installing=False, is_transferring=False, bundle_id=str(bundle.id))
        await server.insert()
        assert server.id is not None
        servers.append(server)
        # Three jars are the ones of the builds' locks (sodium changes, one goes, one stays), so the
        # update preview of the server has something to show.
        known = {1: ("sodium", "sod-1"), 2: ("gone-mod", "gone-1"), 3: ("steady", "st-1")}
        files = [ScanFile(path=f"/mods/mod-{j}.jar", size=1000 + j, modified_at=now,
                          status="identified" if j % 5 else "unknown", sha1="a" * 40, sha512="b" * 128,
                          project_id=known[j][0] if j in known else f"mod-{j:03d}" if j % 5 else None,
                          version_id=known[j][1] if j in known else "v1" if j % 5 else None)
                 for j in range(12)]
        await ServerScan(server_id=server.id, directory="/mods", scanned_at=now - timedelta(hours=i), full=i == 0,
                         full_reason=SCAN_FULL_REASON if i == 0 else None,
                         files=files, drift="2 jars de más y 1 versión distinta" if i == 0 else None).insert()
    # A server without a pack whose scan identified jars of the catalog (fabric, 26.3): the form of
    # "Nuevo modpack para este servidor" deduces the loader and the version from them.
    bare = PterodactylServer(
        identifier="ab9cd", internal_id=9, uuid="uuid-9", name="Sin modpack", node="node-1", description="",
        status=None, is_suspended=False, is_installing=False, is_transferring=False, bundle_id=None)
    await bare.insert()
    assert bare.id is not None
    await ServerScan(
        server_id=bare.id, directory="/mods", scanned_at=now, full=False,
        files=[ScanFile(path=f"/mods/{v}.jar", size=1000, modified_at=now, status="identified", sha1="a" * 40,
                        sha512="b" * 128, project_id=v.split("-")[0], version_id=v) for v in ("sod-2", "new-1", "gone-1")]
        + [ScanFile(path="/mods/raro.jar", size=1000, modified_at=now, status="unknown", sha1="a" * 40, sha512="b" * 128)],
        drift=None).insert()
    survival = str(servers[0].id)
    plan = {"build": 2, "bundle_id": str(big.id), "bundle": big.name, "remove": ["/mods/old-1.jar", "/mods/old-2.jar"],
            "install": [{"project_id": "lithium", "filename": "lithium-fabric-0.15.1+mc26.3.jar",
                         "url": "https://cdn.modrinth.com/x", "sha512": "c" * 128, "size": 1}]}
    failed = Job(kind="server_update", key=f"server:{servers[1].id}",
                 payload={"server_id": str(servers[1].id), "build": 3, "dry_run": False}, status="failed",
                 active=False, error="the server did not stay up for 300 s", created_at=now - timedelta(hours=3),
                 finished_at=now - timedelta(hours=2), requested_by=OLGA,
                 checkpoint={"preflight": plan, "swap": {}, "backup": {"uuid": "b"}})
    jobs = [
        Job(kind="server_update", key=f"server:{survival}",
            payload={"server_id": survival, "build": 2, "dry_run": True}, status="done", active=False,
            created_at=now - timedelta(minutes=10), finished_at=now - timedelta(minutes=9), requested_by=OLGA,
            checkpoint={"preflight": plan, "log": {"lines": ["stage lithium-fabric-0.15.1+mc26.3.jar", "save-all",
                                                              "stop", "backup update-x"]}}),
        Job(kind="server_scan", key=f"server:{servers[2].id}",
            payload={"server_id": str(servers[2].id), "full": False}, status="running", active=True, step="scan",
            created_at=now - timedelta(minutes=1), requested_by=EDDIE,
            # The sweep's worker runs (the build is a job): a live lease keeps it from taking this one.
            owner="seed", lease_until=now + timedelta(days=1)),
        Job(kind="server_scan", key=f"server:{servers[0].id}-queued", payload={"server_id": survival}, status="queued",
            active=True, created_at=now - timedelta(seconds=20), requested_by=EDDIE,
            available_at=now + timedelta(days=1)),  # shown queued, never taken by the sweep's worker
        failed,
        Job(kind="server_scan", key=None, payload={"server_id": survival}, status="done", active=False,
            created_at=now - timedelta(days=1), finished_at=now - timedelta(days=1)),
        # The server's last import (T1): its row says what it did; the server's page, what waits.
        Job(kind="server_import", key=f"server:{survival}", payload={"server_id": survival}, status="done", active=False,
            created_at=now - timedelta(minutes=30), finished_at=now - timedelta(minutes=29), requested_by=OLGA,
            checkpoint={"import": {
                "added": ["sodium", "lithium"], "local": ["/mods/own-helper.jar"], "too_large": [],
                "on_server": ["sodium", "lithium"], "channel_exceptions": {"lithium": "beta"},
                "candidates": [{"path": "/mods/create-addon-con-un-nombre-largo-1.2.3.jar", "sha512": "f" * 128,
                                "metadata": None,
                                "candidates": [{"project_id": "iris", "slug": "iris", "title": "Iris Shaders",
                                                "via": "slug"}]}]}}),
    ]
    for job in jobs:
        await job.insert()
    for k in range(60):
        await AuditEvent(at=now - timedelta(minutes=k), actor=OLGA if k % 3 == 0 else EDDIE,
                         action=["build.create", "bundle.project.add", "server.update", "server.scan.queue"][k % 4],
                         target=AuditTarget(kind="bundle" if k % 2 else "server", id=str(big.id)),
                         details={"refs": ["sodium", "lithium", "iris"], "origin": "admin"} if k % 4 == 1
                         else {"number": k},
                         request_id=f"req-{k:04d}").insert()
    await client.close()
    return {"server": survival, "server_new": str(bare.id), "bundle": str(big.id), "pending": str(pending.id),
            "empty": str(empty.id), "job": str(failed.id), "dryrun": str(jobs[0].id), "problems": str(problems.id),
            "fix": str(fix.id), "import_job": str(jobs[-1].id), "downgrade": str(downgrade.id), "bridged": bridged,
            **issues}


def wait_ready(base: str, app: "subprocess.Popen[bytes]") -> None:
    for _ in range(80):
        if app.poll() is not None:
            raise RuntimeError("la app terminó antes de responder; ver app.log")
        try:
            with urllib.request.urlopen(base + "/health/live", timeout=2):
                return
        except OSError:
            time.sleep(0.5)
    raise RuntimeError("la app no respondió a /health/live")


def pages(ids: dict[str, str]) -> dict[str, str]:
    """Every page the sweep shoots whole, in every context: its name in the capture, and its path."""
    return {"home": "/", "modpacks": "/modpacks", "modpack": f"/modpacks/{ids['bundle']}",
             "compare": f"/modpacks/{ids['bundle']}/builds/compare?de=1&a=2",
             # O8 tanda 2 (T1): a build's page.
             "build": f"/modpacks/{ids['bundle']}/builds/2",
             "updates": f"/modpacks/{ids['bundle']}/actualizaciones",
             "modpack-pending": f"/modpacks/{ids['pending']}", "modpack-downgrade": f"/modpacks/{ids['downgrade']}",
             # Batch A (2026-10-13): the filter bar with a filter on, and the suggestions tab.
             "modpack-filtered": f"/modpacks/{ids['bundle']}?vista=todos&lado=servidor&nombre=s",
             "modpack-suggestions": f"/modpacks/{ids['bundle']}?vista=sugerencias",
             # Batch C: the rows through a bridge and the «Vía puente» tab.
             "modpack-bridged": f"/modpacks/{ids['bridged']}", "modpack-bridge-tab": f"/modpacks/{ids['bridged']}?vista=puente",
             "replacements": "/replacements", "servers": "/servers", "server": f"/servers/{ids['server']}",
             "server-new": f"/servers/{ids['server_new']}",
             "jobs": "/jobs", "job": f"/jobs/{ids['job']}", "dryrun": f"/jobs/{ids['dryrun']}", "audit": "/audit",
             "import": "/modpacks/importar", "import-job": f"/jobs/{ids['import_job']}",
             # The token migration (d-7985ee-cc655d): the help page the «?» link to.
             "help": "/como-funciona",
             # O8 tanda 3: the knowledge base, a confirmed entry and a suspicion.
             "knowledge": "/conocimiento", "knowledge-entry": f"/conocimiento/{ids['issue']}",
             "knowledge-suspicion": f"/conocimiento/{ids['suspicion']}",
             # F1 (d-7985ee-21c25a): the Ajustes page, where the accent is chosen.
             "settings": "/ajustes"}


# F0 of the redesign round (spec 2026-11-30-rediseno-panel-design, «En el barrido»): what only a browser can
# measure. D6: a target is 44 × 44 on touch and 28 × 28 with a desktop pointer.
TARGET_MIN = {360: 44, 1280: 28}
PRIMARY_MAX = 2  # at most two primary buttons visible on a page
# Today's counts per "<context>:<page>:<measure>". A count above its entry is reported «nuevo» as a problem; one
# below it, «bajó» (printed, not failed): the entry shrinks in the same commit.
# Empty until the first run with MongoDB copies the report's counts here: until then everything is reported
# (each entry's "measures") and nothing fails.
# The redesign counts of the sweep of 2026-12-01 (F1 done); the layout shift, the larger of two runs. Only shrinks.
# `truncated` and `wrapped_labels` (added 2026-12-01, after the owner's notes on cut text and split labels) have no
# key yet: their next run reports every count above 0 as «nuevo» (known 0). That is expected: the run's counts
# become their keys here, or the pages get fixed.
# Since 2026-12-02 (fixed data, no refresh) the counts are taken before the sweep's own checks, with the worker off:
# the jobs those checks used to leave (and their running state) are no longer on the pages measured, and a pack's
# catalog job stays queued (its banner; the editor's «en curso», since the warm-up queues them as the editor). The first run after it rebases these keys, both
# ways, on the owner's word: what moved was the measurement, not the pages.
SWEEP_KNOWN: dict[str, int] = {
    'dark-desktop-1280:audit:crowded': 55,
    'dark-desktop-1280:audit:layout_shift_milli': 1,
    'dark-desktop-1280:audit:small_targets': 1,
    'dark-desktop-1280:build:crowded': 6,
    'dark-desktop-1280:build:layout_shift_milli': 2,
    'dark-desktop-1280:build:small_targets': 6,
    'dark-desktop-1280:compare:crowded': 8,
    'dark-desktop-1280:compare:layout_shift_milli': 1,
    'dark-desktop-1280:compare:small_targets': 10,
    'dark-desktop-1280:dryrun:crowded': 6,
    'dark-desktop-1280:dryrun:layout_shift_milli': 144,
    'dark-desktop-1280:dryrun:small_targets': 14,
    'dark-desktop-1280:help:crowded': 13,
    'dark-desktop-1280:help:layout_shift_milli': 19,
    'dark-desktop-1280:help:small_targets': 12,
    'dark-desktop-1280:home:crowded': 25,
    'dark-desktop-1280:home:layout_shift_milli': 2,
    'dark-desktop-1280:home:primaries_over': 3,
    'dark-desktop-1280:home:small_targets': 22,
    'dark-desktop-1280:import-job:crowded': 6,
    'dark-desktop-1280:import-job:layout_shift_milli': 9,
    'dark-desktop-1280:import-job:small_targets': 1,
    'dark-desktop-1280:import:crowded': 6,
    'dark-desktop-1280:import:layout_shift_milli': 1,
    'dark-desktop-1280:import:small_targets': 2,
    'dark-desktop-1280:job:crowded': 6,
    'dark-desktop-1280:job:layout_shift_milli': 1,
    'dark-desktop-1280:job:small_targets': 1,
    'dark-desktop-1280:jobs:crowded': 25,
    'dark-desktop-1280:jobs:layout_shift_milli': 1,
    'dark-desktop-1280:jobs:small_targets': 19,
    'dark-desktop-1280:knowledge-entry:crowded': 7,
    'dark-desktop-1280:knowledge-entry:layout_shift_milli': 2,
    'dark-desktop-1280:knowledge-entry:small_targets': 1,
    'dark-desktop-1280:knowledge-suspicion:crowded': 6,
    'dark-desktop-1280:knowledge-suspicion:layout_shift_milli': 4,
    'dark-desktop-1280:knowledge-suspicion:small_targets': 2,
    'dark-desktop-1280:knowledge:crowded': 6,
    'dark-desktop-1280:knowledge:layout_shift_milli': 1,
    'dark-desktop-1280:knowledge:small_targets': 5,
    'dark-desktop-1280:modpack-bridge-tab:crowded': 10,
    'dark-desktop-1280:modpack-bridge-tab:layout_shift_milli': 91,
    'dark-desktop-1280:modpack-bridge-tab:small_targets': 6,
    'dark-desktop-1280:modpack-bridged:crowded': 16,
    'dark-desktop-1280:modpack-bridged:layout_shift_milli': 93,
    'dark-desktop-1280:modpack-bridged:small_targets': 7,
    'dark-desktop-1280:modpack-downgrade:crowded': 13,
    'dark-desktop-1280:modpack-downgrade:layout_shift_milli': 30,
    'dark-desktop-1280:modpack-downgrade:small_targets': 9,
    'dark-desktop-1280:modpack-filtered:crowded': 19,
    'dark-desktop-1280:modpack-filtered:layout_shift_milli': 89,
    'dark-desktop-1280:modpack-filtered:small_targets': 9,
    'dark-desktop-1280:modpack-pending:crowded': 11,
    'dark-desktop-1280:modpack-pending:layout_shift_milli': 27,
    'dark-desktop-1280:modpack-pending:small_targets': 6,
    'dark-desktop-1280:modpack-suggestions:crowded': 19,
    'dark-desktop-1280:modpack-suggestions:layout_shift_milli': 85,
    'dark-desktop-1280:modpack-suggestions:small_targets': 9,
    'dark-desktop-1280:modpack:crowded': 619,
    'dark-desktop-1280:modpack:layout_shift_milli': 85,
    'dark-desktop-1280:modpack:small_targets': 309,
    'dark-desktop-1280:modpacks:crowded': 6,
    'dark-desktop-1280:modpacks:layout_shift_milli': 5,
    'dark-desktop-1280:modpacks:small_targets': 7,
    'dark-desktop-1280:replacements:crowded': 6,
    'dark-desktop-1280:replacements:layout_shift_milli': 1,
    'dark-desktop-1280:replacements:small_targets': 2,
    'dark-desktop-1280:server-new:crowded': 6,
    'dark-desktop-1280:server-new:layout_shift_milli': 1,
    'dark-desktop-1280:server-new:primaries_over': 1,
    'dark-desktop-1280:server-new:small_targets': 1,
    'dark-desktop-1280:server:crowded': 6,
    'dark-desktop-1280:server:layout_shift_milli': 4,
    'dark-desktop-1280:server:primaries_over': 1,
    'dark-desktop-1280:server:small_targets': 9,
    'dark-desktop-1280:servers:crowded': 6,
    'dark-desktop-1280:servers:layout_shift_milli': 18,
    'dark-desktop-1280:servers:small_targets': 6,
    'dark-desktop-1280:settings:crowded': 6,
    'dark-desktop-1280:settings:layout_shift_milli': 1,
    'dark-desktop-1280:updates:crowded': 6,
    'dark-desktop-1280:updates:layout_shift_milli': 2,
    'dark-desktop-1280:updates:small_targets': 8,
    'dark-green-touch-360:audit:crowded': 49,
    'dark-green-touch-360:audit:small_targets': 7,
    'dark-green-touch-360:build:small_targets': 6,
    'dark-green-touch-360:compare:crowded': 4,
    'dark-green-touch-360:compare:small_targets': 10,
    'dark-green-touch-360:dryrun:small_targets': 14,
    'dark-green-touch-360:help:crowded': 13,
    'dark-green-touch-360:help:small_targets': 12,
    'dark-green-touch-360:home:crowded': 19,
    'dark-green-touch-360:home:primaries_over': 3,
    'dark-green-touch-360:home:small_targets': 25,
    'dark-green-touch-360:import-job:small_targets': 1,
    'dark-green-touch-360:import:small_targets': 5,
    'dark-green-touch-360:job:small_targets': 1,
    'dark-green-touch-360:jobs:crowded': 33,
    'dark-green-touch-360:jobs:small_targets': 30,
    'dark-green-touch-360:knowledge-entry:small_targets': 2,
    'dark-green-touch-360:knowledge-suspicion:small_targets': 2,
    'dark-green-touch-360:knowledge:crowded': 1,
    'dark-green-touch-360:knowledge:small_targets': 6,
    'dark-green-touch-360:modpack-bridge-tab:crowded': 7,
    'dark-green-touch-360:modpack-bridge-tab:small_targets': 14,
    'dark-green-touch-360:modpack-bridged:crowded': 7,
    'dark-green-touch-360:modpack-bridged:overflow_px': 115,
    'dark-green-touch-360:modpack-bridged:small_targets': 22,
    'dark-green-touch-360:modpack-downgrade:crowded': 9,
    'dark-green-touch-360:modpack-downgrade:small_targets': 22,
    'dark-green-touch-360:modpack-filtered:crowded': 17,
    'dark-green-touch-360:modpack-filtered:small_targets': 26,
    'dark-green-touch-360:modpack-pending:crowded': 7,
    'dark-green-touch-360:modpack-pending:small_targets': 19,
    'dark-green-touch-360:modpack-suggestions:crowded': 17,
    'dark-green-touch-360:modpack-suggestions:small_targets': 19,
    'dark-green-touch-360:modpack:crowded': 317,
    'dark-green-touch-360:modpack:small_targets': 241,
    'dark-green-touch-360:modpacks:small_targets': 11,
    'dark-green-touch-360:replacements:small_targets': 4,
    'dark-green-touch-360:server-new:primaries_over': 1,
    'dark-green-touch-360:server-new:small_targets': 5,
    'dark-green-touch-360:server:primaries_over': 1,
    'dark-green-touch-360:server:small_targets': 11,
    'dark-green-touch-360:servers:small_targets': 4,
    'dark-green-touch-360:updates:small_targets': 8,
    'dark-touch-360:audit:crowded': 49,
    'dark-touch-360:audit:small_targets': 7,
    'dark-touch-360:build:small_targets': 6,
    'dark-touch-360:compare:crowded': 4,
    'dark-touch-360:compare:small_targets': 10,
    'dark-touch-360:dryrun:small_targets': 14,
    'dark-touch-360:help:crowded': 13,
    'dark-touch-360:help:small_targets': 12,
    'dark-touch-360:home:crowded': 19,
    'dark-touch-360:home:primaries_over': 3,
    'dark-touch-360:home:small_targets': 25,
    'dark-touch-360:import-job:small_targets': 1,
    'dark-touch-360:import:small_targets': 5,
    'dark-touch-360:job:small_targets': 1,
    'dark-touch-360:jobs:crowded': 19,
    'dark-touch-360:jobs:small_targets': 22,
    'dark-touch-360:knowledge-entry:small_targets': 2,
    'dark-touch-360:knowledge-suspicion:small_targets': 2,
    'dark-touch-360:knowledge:crowded': 1,
    'dark-touch-360:knowledge:small_targets': 6,
    'dark-touch-360:modpack-bridge-tab:crowded': 7,
    'dark-touch-360:modpack-bridge-tab:small_targets': 14,
    'dark-touch-360:modpack-bridged:crowded': 13,
    'dark-touch-360:modpack-bridged:small_targets': 22,
    'dark-touch-360:modpack-downgrade:crowded': 9,
    'dark-touch-360:modpack-downgrade:small_targets': 22,
    'dark-touch-360:modpack-filtered:crowded': 17,
    'dark-touch-360:modpack-filtered:small_targets': 26,
    'dark-touch-360:modpack-pending:crowded': 7,
    'dark-touch-360:modpack-pending:small_targets': 19,
    'dark-touch-360:modpack-suggestions:crowded': 17,
    'dark-touch-360:modpack-suggestions:small_targets': 19,
    'dark-touch-360:modpack:crowded': 317,
    'dark-touch-360:modpack:small_targets': 241,
    'dark-touch-360:modpacks:small_targets': 11,
    'dark-touch-360:replacements:small_targets': 4,
    'dark-touch-360:server-new:primaries_over': 1,
    'dark-touch-360:server-new:small_targets': 5,
    'dark-touch-360:server:primaries_over': 1,
    'dark-touch-360:server:small_targets': 11,
    'dark-touch-360:servers:small_targets': 4,
    'dark-touch-360:updates:small_targets': 8,
    'light-desktop-1280:audit:crowded': 55,
    'light-desktop-1280:audit:small_targets': 1,
    'light-desktop-1280:build:crowded': 6,
    'light-desktop-1280:build:layout_shift_milli': 2,
    'light-desktop-1280:build:small_targets': 6,
    'light-desktop-1280:compare:crowded': 8,
    'light-desktop-1280:compare:layout_shift_milli': 4,
    'light-desktop-1280:compare:small_targets': 10,
    'light-desktop-1280:dryrun:crowded': 6,
    'light-desktop-1280:dryrun:layout_shift_milli': 141,
    'light-desktop-1280:dryrun:small_targets': 14,
    'light-desktop-1280:help:crowded': 13,
    'light-desktop-1280:help:layout_shift_milli': 18,
    'light-desktop-1280:help:small_targets': 12,
    'light-desktop-1280:home:crowded': 25,
    'light-desktop-1280:home:layout_shift_milli': 1,
    'light-desktop-1280:home:primaries_over': 3,
    'light-desktop-1280:home:small_targets': 22,
    'light-desktop-1280:import-job:crowded': 6,
    'light-desktop-1280:import-job:layout_shift_milli': 1,
    'light-desktop-1280:import-job:small_targets': 1,
    'light-desktop-1280:import:crowded': 6,
    'light-desktop-1280:import:layout_shift_milli': 1,
    'light-desktop-1280:import:small_targets': 2,
    'light-desktop-1280:job:crowded': 6,
    'light-desktop-1280:job:small_targets': 1,
    'light-desktop-1280:jobs:crowded': 25,
    'light-desktop-1280:jobs:small_targets': 19,
    'light-desktop-1280:knowledge-entry:crowded': 7,
    'light-desktop-1280:knowledge-entry:layout_shift_milli': 1,
    'light-desktop-1280:knowledge-entry:small_targets': 1,
    'light-desktop-1280:knowledge-suspicion:crowded': 6,
    'light-desktop-1280:knowledge-suspicion:small_targets': 2,
    'light-desktop-1280:knowledge:crowded': 6,
    'light-desktop-1280:knowledge:small_targets': 5,
    'light-desktop-1280:modpack-bridge-tab:crowded': 10,
    'light-desktop-1280:modpack-bridge-tab:layout_shift_milli': 95,
    'light-desktop-1280:modpack-bridge-tab:small_targets': 6,
    'light-desktop-1280:modpack-bridged:crowded': 16,
    'light-desktop-1280:modpack-bridged:layout_shift_milli': 90,
    'light-desktop-1280:modpack-bridged:small_targets': 7,
    'light-desktop-1280:modpack-downgrade:crowded': 13,
    'light-desktop-1280:modpack-downgrade:layout_shift_milli': 30,
    'light-desktop-1280:modpack-downgrade:small_targets': 9,
    'light-desktop-1280:modpack-filtered:crowded': 19,
    'light-desktop-1280:modpack-filtered:layout_shift_milli': 85,
    'light-desktop-1280:modpack-filtered:small_targets': 9,
    'light-desktop-1280:modpack-pending:crowded': 11,
    'light-desktop-1280:modpack-pending:layout_shift_milli': 27,
    'light-desktop-1280:modpack-pending:small_targets': 6,
    'light-desktop-1280:modpack-suggestions:crowded': 19,
    'light-desktop-1280:modpack-suggestions:layout_shift_milli': 88,
    'light-desktop-1280:modpack-suggestions:small_targets': 9,
    'light-desktop-1280:modpack:crowded': 619,
    'light-desktop-1280:modpack:layout_shift_milli': 84,
    'light-desktop-1280:modpack:small_targets': 309,
    'light-desktop-1280:modpacks:crowded': 6,
    'light-desktop-1280:modpacks:layout_shift_milli': 1,
    'light-desktop-1280:modpacks:small_targets': 7,
    'light-desktop-1280:replacements:crowded': 6,
    'light-desktop-1280:replacements:layout_shift_milli': 1,
    'light-desktop-1280:replacements:small_targets': 2,
    'light-desktop-1280:server-new:crowded': 6,
    'light-desktop-1280:server-new:primaries_over': 1,
    'light-desktop-1280:server-new:small_targets': 1,
    'light-desktop-1280:server:crowded': 6,
    'light-desktop-1280:server:layout_shift_milli': 4,
    'light-desktop-1280:server:primaries_over': 1,
    'light-desktop-1280:server:small_targets': 9,
    'light-desktop-1280:servers:crowded': 6,
    'light-desktop-1280:servers:layout_shift_milli': 5,
    'light-desktop-1280:servers:small_targets': 6,
    'light-desktop-1280:settings:crowded': 6,
    'light-desktop-1280:updates:crowded': 6,
    'light-desktop-1280:updates:layout_shift_milli': 2,
    'light-desktop-1280:updates:small_targets': 8,
    'light-editor-touch-360:audit:crowded': 49,
    'light-editor-touch-360:audit:small_targets': 6,
    'light-editor-touch-360:build:small_targets': 6,
    'light-editor-touch-360:compare:crowded': 4,
    'light-editor-touch-360:compare:small_targets': 10,
    'light-editor-touch-360:dryrun:small_targets': 14,
    'light-editor-touch-360:help:crowded': 13,
    'light-editor-touch-360:help:small_targets': 12,
    'light-editor-touch-360:home:crowded': 19,
    'light-editor-touch-360:home:primaries_over': 3,
    'light-editor-touch-360:home:small_targets': 25,
    'light-editor-touch-360:import-job:small_targets': 1,
    'light-editor-touch-360:import:small_targets': 5,
    'light-editor-touch-360:job:small_targets': 1,
    'light-editor-touch-360:jobs:crowded': 23,
    'light-editor-touch-360:jobs:small_targets': 26,
    'light-editor-touch-360:knowledge-entry:small_targets': 2,
    'light-editor-touch-360:knowledge-suspicion:small_targets': 2,
    'light-editor-touch-360:knowledge:crowded': 1,
    'light-editor-touch-360:knowledge:small_targets': 6,
    'light-editor-touch-360:modpack-bridge-tab:crowded': 7,
    'light-editor-touch-360:modpack-bridge-tab:small_targets': 13,
    'light-editor-touch-360:modpack-bridged:crowded': 13,
    'light-editor-touch-360:modpack-bridged:small_targets': 21,
    'light-editor-touch-360:modpack-downgrade:crowded': 9,
    'light-editor-touch-360:modpack-downgrade:small_targets': 21,
    'light-editor-touch-360:modpack-filtered:crowded': 17,
    'light-editor-touch-360:modpack-filtered:small_targets': 24,
    'light-editor-touch-360:modpack-pending:crowded': 7,
    'light-editor-touch-360:modpack-pending:small_targets': 18,
    'light-editor-touch-360:modpack-suggestions:crowded': 17,
    'light-editor-touch-360:modpack-suggestions:small_targets': 17,
    'light-editor-touch-360:modpack:crowded': 317,
    'light-editor-touch-360:modpack:small_targets': 239,
    'light-editor-touch-360:modpacks:small_targets': 11,
    'light-editor-touch-360:replacements:small_targets': 4,
    'light-editor-touch-360:server-new:primaries_over': 1,
    'light-editor-touch-360:server-new:small_targets': 4,
    'light-editor-touch-360:server:primaries_over': 1,
    'light-editor-touch-360:server:small_targets': 10,
    'light-editor-touch-360:servers:small_targets': 4,
    'light-editor-touch-360:updates:small_targets': 8,
    'light-forced-colors-1280:audit:crowded': 55,
    'light-forced-colors-1280:audit:layout_shift_milli': 4,
    'light-forced-colors-1280:audit:small_targets': 1,
    'light-forced-colors-1280:build:crowded': 6,
    'light-forced-colors-1280:build:layout_shift_milli': 2,
    'light-forced-colors-1280:build:small_targets': 6,
    'light-forced-colors-1280:compare:crowded': 8,
    'light-forced-colors-1280:compare:layout_shift_milli': 1,
    'light-forced-colors-1280:compare:small_targets': 10,
    'light-forced-colors-1280:dryrun:crowded': 6,
    'light-forced-colors-1280:dryrun:layout_shift_milli': 143,
    'light-forced-colors-1280:dryrun:small_targets': 14,
    'light-forced-colors-1280:help:crowded': 13,
    'light-forced-colors-1280:help:layout_shift_milli': 19,
    'light-forced-colors-1280:help:small_targets': 12,
    'light-forced-colors-1280:home:crowded': 25,
    'light-forced-colors-1280:home:layout_shift_milli': 1,
    'light-forced-colors-1280:home:primaries_over': 3,
    'light-forced-colors-1280:home:small_targets': 22,
    'light-forced-colors-1280:import-job:crowded': 6,
    'light-forced-colors-1280:import-job:layout_shift_milli': 9,
    'light-forced-colors-1280:import-job:small_targets': 1,
    'light-forced-colors-1280:import:crowded': 6,
    'light-forced-colors-1280:import:layout_shift_milli': 6,
    'light-forced-colors-1280:import:small_targets': 2,
    'light-forced-colors-1280:job:crowded': 6,
    'light-forced-colors-1280:job:layout_shift_milli': 1,
    'light-forced-colors-1280:job:small_targets': 1,
    'light-forced-colors-1280:jobs:crowded': 27,
    'light-forced-colors-1280:jobs:layout_shift_milli': 2,
    'light-forced-colors-1280:jobs:small_targets': 21,
    'light-forced-colors-1280:knowledge-entry:crowded': 7,
    'light-forced-colors-1280:knowledge-entry:layout_shift_milli': 2,
    'light-forced-colors-1280:knowledge-entry:small_targets': 1,
    'light-forced-colors-1280:knowledge-suspicion:crowded': 6,
    'light-forced-colors-1280:knowledge-suspicion:layout_shift_milli': 4,
    'light-forced-colors-1280:knowledge-suspicion:small_targets': 2,
    'light-forced-colors-1280:knowledge:crowded': 6,
    'light-forced-colors-1280:knowledge:layout_shift_milli': 4,
    'light-forced-colors-1280:knowledge:small_targets': 5,
    'light-forced-colors-1280:modpack-bridge-tab:crowded': 10,
    'light-forced-colors-1280:modpack-bridge-tab:layout_shift_milli': 78,
    'light-forced-colors-1280:modpack-bridge-tab:small_targets': 6,
    'light-forced-colors-1280:modpack-bridged:crowded': 16,
    'light-forced-colors-1280:modpack-bridged:layout_shift_milli': 78,
    'light-forced-colors-1280:modpack-bridged:small_targets': 7,
    'light-forced-colors-1280:modpack-downgrade:crowded': 13,
    'light-forced-colors-1280:modpack-downgrade:layout_shift_milli': 29,
    'light-forced-colors-1280:modpack-downgrade:small_targets': 9,
    'light-forced-colors-1280:modpack-filtered:crowded': 19,
    'light-forced-colors-1280:modpack-filtered:layout_shift_milli': 89,
    'light-forced-colors-1280:modpack-filtered:small_targets': 9,
    'light-forced-colors-1280:modpack-pending:crowded': 11,
    'light-forced-colors-1280:modpack-pending:layout_shift_milli': 27,
    'light-forced-colors-1280:modpack-pending:small_targets': 6,
    'light-forced-colors-1280:modpack-suggestions:crowded': 19,
    'light-forced-colors-1280:modpack-suggestions:layout_shift_milli': 86,
    'light-forced-colors-1280:modpack-suggestions:small_targets': 9,
    'light-forced-colors-1280:modpack:crowded': 619,
    'light-forced-colors-1280:modpack:layout_shift_milli': 81,
    'light-forced-colors-1280:modpack:small_targets': 309,
    'light-forced-colors-1280:modpacks:crowded': 6,
    'light-forced-colors-1280:modpacks:layout_shift_milli': 3,
    'light-forced-colors-1280:modpacks:small_targets': 7,
    'light-forced-colors-1280:replacements:crowded': 6,
    'light-forced-colors-1280:replacements:layout_shift_milli': 1,
    'light-forced-colors-1280:replacements:small_targets': 2,
    'light-forced-colors-1280:server-new:crowded': 6,
    'light-forced-colors-1280:server-new:layout_shift_milli': 1,
    'light-forced-colors-1280:server-new:primaries_over': 1,
    'light-forced-colors-1280:server-new:small_targets': 1,
    'light-forced-colors-1280:server:crowded': 6,
    'light-forced-colors-1280:server:layout_shift_milli': 4,
    'light-forced-colors-1280:server:primaries_over': 1,
    'light-forced-colors-1280:server:small_targets': 9,
    'light-forced-colors-1280:servers:crowded': 6,
    'light-forced-colors-1280:servers:layout_shift_milli': 18,
    'light-forced-colors-1280:servers:small_targets': 6,
    'light-forced-colors-1280:settings:crowded': 6,
    'light-forced-colors-1280:settings:layout_shift_milli': 1,
    'light-forced-colors-1280:updates:crowded': 6,
    'light-forced-colors-1280:updates:layout_shift_milli': 2,
    'light-forced-colors-1280:updates:small_targets': 8,
    'light-green-desktop-1280:audit:crowded': 55,
    'light-green-desktop-1280:audit:layout_shift_milli': 4,
    'light-green-desktop-1280:audit:small_targets': 1,
    'light-green-desktop-1280:build:crowded': 6,
    'light-green-desktop-1280:build:layout_shift_milli': 6,
    'light-green-desktop-1280:build:small_targets': 6,
    'light-green-desktop-1280:compare:crowded': 8,
    'light-green-desktop-1280:compare:layout_shift_milli': 4,
    'light-green-desktop-1280:compare:small_targets': 10,
    'light-green-desktop-1280:dryrun:crowded': 6,
    'light-green-desktop-1280:dryrun:layout_shift_milli': 92,
    'light-green-desktop-1280:dryrun:small_targets': 14,
    'light-green-desktop-1280:help:crowded': 13,
    'light-green-desktop-1280:help:layout_shift_milli': 19,
    'light-green-desktop-1280:help:small_targets': 12,
    'light-green-desktop-1280:home:crowded': 25,
    'light-green-desktop-1280:home:layout_shift_milli': 1,
    'light-green-desktop-1280:home:primaries_over': 3,
    'light-green-desktop-1280:home:small_targets': 22,
    'light-green-desktop-1280:import-job:crowded': 6,
    'light-green-desktop-1280:import-job:layout_shift_milli': 2,
    'light-green-desktop-1280:import-job:small_targets': 1,
    'light-green-desktop-1280:import:crowded': 6,
    'light-green-desktop-1280:import:layout_shift_milli': 1,
    'light-green-desktop-1280:import:small_targets': 2,
    'light-green-desktop-1280:job:crowded': 6,
    'light-green-desktop-1280:job:layout_shift_milli': 1,
    'light-green-desktop-1280:job:small_targets': 1,
    'light-green-desktop-1280:jobs:crowded': 32,
    'light-green-desktop-1280:jobs:layout_shift_milli': 3,
    'light-green-desktop-1280:jobs:small_targets': 26,
    'light-green-desktop-1280:knowledge-entry:crowded': 7,
    'light-green-desktop-1280:knowledge-entry:layout_shift_milli': 2,
    'light-green-desktop-1280:knowledge-entry:small_targets': 1,
    'light-green-desktop-1280:knowledge-suspicion:crowded': 6,
    'light-green-desktop-1280:knowledge-suspicion:layout_shift_milli': 1,
    'light-green-desktop-1280:knowledge-suspicion:small_targets': 2,
    'light-green-desktop-1280:knowledge:crowded': 6,
    'light-green-desktop-1280:knowledge:layout_shift_milli': 1,
    'light-green-desktop-1280:knowledge:small_targets': 5,
    'light-green-desktop-1280:modpack-bridge-tab:crowded': 10,
    'light-green-desktop-1280:modpack-bridge-tab:layout_shift_milli': 92,
    'light-green-desktop-1280:modpack-bridge-tab:small_targets': 6,
    'light-green-desktop-1280:modpack-bridged:crowded': 10,
    'light-green-desktop-1280:modpack-bridged:layout_shift_milli': 91,
    'light-green-desktop-1280:modpack-bridged:small_targets': 7,
    'light-green-desktop-1280:modpack-downgrade:crowded': 13,
    'light-green-desktop-1280:modpack-downgrade:layout_shift_milli': 29,
    'light-green-desktop-1280:modpack-downgrade:small_targets': 9,
    'light-green-desktop-1280:modpack-filtered:crowded': 19,
    'light-green-desktop-1280:modpack-filtered:layout_shift_milli': 88,
    'light-green-desktop-1280:modpack-filtered:small_targets': 9,
    'light-green-desktop-1280:modpack-pending:crowded': 11,
    'light-green-desktop-1280:modpack-pending:layout_shift_milli': 27,
    'light-green-desktop-1280:modpack-pending:small_targets': 6,
    'light-green-desktop-1280:modpack-suggestions:crowded': 19,
    'light-green-desktop-1280:modpack-suggestions:layout_shift_milli': 88,
    'light-green-desktop-1280:modpack-suggestions:small_targets': 9,
    'light-green-desktop-1280:modpack:crowded': 619,
    'light-green-desktop-1280:modpack:layout_shift_milli': 85,
    'light-green-desktop-1280:modpack:small_targets': 309,
    'light-green-desktop-1280:modpacks:crowded': 6,
    'light-green-desktop-1280:modpacks:layout_shift_milli': 5,
    'light-green-desktop-1280:modpacks:small_targets': 7,
    'light-green-desktop-1280:replacements:crowded': 6,
    'light-green-desktop-1280:replacements:layout_shift_milli': 1,
    'light-green-desktop-1280:replacements:small_targets': 2,
    'light-green-desktop-1280:server-new:crowded': 6,
    'light-green-desktop-1280:server-new:layout_shift_milli': 1,
    'light-green-desktop-1280:server-new:primaries_over': 1,
    'light-green-desktop-1280:server-new:small_targets': 1,
    'light-green-desktop-1280:server:crowded': 6,
    'light-green-desktop-1280:server:layout_shift_milli': 6,
    'light-green-desktop-1280:server:primaries_over': 1,
    'light-green-desktop-1280:server:small_targets': 9,
    'light-green-desktop-1280:servers:crowded': 6,
    'light-green-desktop-1280:servers:layout_shift_milli': 6,
    'light-green-desktop-1280:servers:small_targets': 6,
    'light-green-desktop-1280:settings:crowded': 6,
    'light-green-desktop-1280:settings:layout_shift_milli': 4,
    'light-green-desktop-1280:updates:crowded': 6,
    'light-green-desktop-1280:updates:layout_shift_milli': 6,
    'light-green-desktop-1280:updates:small_targets': 8,
    'light-reduced-motion-1280:audit:crowded': 55,
    'light-reduced-motion-1280:audit:layout_shift_milli': 1,
    'light-reduced-motion-1280:audit:small_targets': 1,
    'light-reduced-motion-1280:build:crowded': 6,
    'light-reduced-motion-1280:build:layout_shift_milli': 2,
    'light-reduced-motion-1280:build:small_targets': 6,
    'light-reduced-motion-1280:compare:crowded': 8,
    'light-reduced-motion-1280:compare:layout_shift_milli': 1,
    'light-reduced-motion-1280:compare:small_targets': 10,
    'light-reduced-motion-1280:dryrun:crowded': 6,
    'light-reduced-motion-1280:dryrun:layout_shift_milli': 144,
    'light-reduced-motion-1280:dryrun:small_targets': 14,
    'light-reduced-motion-1280:help:crowded': 13,
    'light-reduced-motion-1280:help:layout_shift_milli': 19,
    'light-reduced-motion-1280:help:small_targets': 12,
    'light-reduced-motion-1280:home:crowded': 25,
    'light-reduced-motion-1280:home:layout_shift_milli': 1,
    'light-reduced-motion-1280:home:primaries_over': 3,
    'light-reduced-motion-1280:home:small_targets': 22,
    'light-reduced-motion-1280:import-job:crowded': 6,
    'light-reduced-motion-1280:import-job:layout_shift_milli': 2,
    'light-reduced-motion-1280:import-job:small_targets': 1,
    'light-reduced-motion-1280:import:crowded': 6,
    'light-reduced-motion-1280:import:layout_shift_milli': 6,
    'light-reduced-motion-1280:import:small_targets': 2,
    'light-reduced-motion-1280:job:crowded': 6,
    'light-reduced-motion-1280:job:layout_shift_milli': 4,
    'light-reduced-motion-1280:job:small_targets': 1,
    'light-reduced-motion-1280:jobs:crowded': 29,
    'light-reduced-motion-1280:jobs:layout_shift_milli': 2,
    'light-reduced-motion-1280:jobs:small_targets': 23,
    'light-reduced-motion-1280:knowledge-entry:crowded': 7,
    'light-reduced-motion-1280:knowledge-entry:layout_shift_milli': 2,
    'light-reduced-motion-1280:knowledge-entry:small_targets': 1,
    'light-reduced-motion-1280:knowledge-suspicion:crowded': 6,
    'light-reduced-motion-1280:knowledge-suspicion:layout_shift_milli': 4,
    'light-reduced-motion-1280:knowledge-suspicion:small_targets': 2,
    'light-reduced-motion-1280:knowledge:crowded': 6,
    'light-reduced-motion-1280:knowledge:layout_shift_milli': 1,
    'light-reduced-motion-1280:knowledge:small_targets': 5,
    'light-reduced-motion-1280:modpack-bridge-tab:crowded': 10,
    'light-reduced-motion-1280:modpack-bridge-tab:layout_shift_milli': 91,
    'light-reduced-motion-1280:modpack-bridge-tab:small_targets': 6,
    'light-reduced-motion-1280:modpack-bridged:crowded': 16,
    'light-reduced-motion-1280:modpack-bridged:layout_shift_milli': 95,
    'light-reduced-motion-1280:modpack-bridged:small_targets': 7,
    'light-reduced-motion-1280:modpack-downgrade:crowded': 13,
    'light-reduced-motion-1280:modpack-downgrade:layout_shift_milli': 30,
    'light-reduced-motion-1280:modpack-downgrade:small_targets': 9,
    'light-reduced-motion-1280:modpack-filtered:crowded': 19,
    'light-reduced-motion-1280:modpack-filtered:layout_shift_milli': 89,
    'light-reduced-motion-1280:modpack-filtered:small_targets': 9,
    'light-reduced-motion-1280:modpack-pending:crowded': 11,
    'light-reduced-motion-1280:modpack-pending:layout_shift_milli': 27,
    'light-reduced-motion-1280:modpack-pending:small_targets': 6,
    'light-reduced-motion-1280:modpack-suggestions:crowded': 19,
    'light-reduced-motion-1280:modpack-suggestions:layout_shift_milli': 85,
    'light-reduced-motion-1280:modpack-suggestions:small_targets': 9,
    'light-reduced-motion-1280:modpack:crowded': 619,
    'light-reduced-motion-1280:modpack:layout_shift_milli': 85,
    'light-reduced-motion-1280:modpack:small_targets': 309,
    'light-reduced-motion-1280:modpacks:crowded': 6,
    'light-reduced-motion-1280:modpacks:layout_shift_milli': 1,
    'light-reduced-motion-1280:modpacks:small_targets': 7,
    'light-reduced-motion-1280:replacements:crowded': 6,
    'light-reduced-motion-1280:replacements:layout_shift_milli': 1,
    'light-reduced-motion-1280:replacements:small_targets': 2,
    'light-reduced-motion-1280:server-new:crowded': 6,
    'light-reduced-motion-1280:server-new:layout_shift_milli': 1,
    'light-reduced-motion-1280:server-new:primaries_over': 1,
    'light-reduced-motion-1280:server-new:small_targets': 1,
    'light-reduced-motion-1280:server:crowded': 6,
    'light-reduced-motion-1280:server:layout_shift_milli': 4,
    'light-reduced-motion-1280:server:primaries_over': 1,
    'light-reduced-motion-1280:server:small_targets': 9,
    'light-reduced-motion-1280:servers:crowded': 6,
    'light-reduced-motion-1280:servers:layout_shift_milli': 6,
    'light-reduced-motion-1280:servers:small_targets': 6,
    'light-reduced-motion-1280:settings:crowded': 6,
    'light-reduced-motion-1280:settings:layout_shift_milli': 1,
    'light-reduced-motion-1280:updates:crowded': 6,
    'light-reduced-motion-1280:updates:layout_shift_milli': 2,
    'light-reduced-motion-1280:updates:small_targets': 8,
    'light-text-200-1280:audit:crowded': 49,
    'light-text-200-1280:audit:layout_shift_milli': 6,
    'light-text-200-1280:build:layout_shift_milli': 18,
    'light-text-200-1280:compare:layout_shift_milli': 7,
    'light-text-200-1280:dryrun:layout_shift_milli': 153,
    'light-text-200-1280:help:layout_shift_milli': 9,
    'light-text-200-1280:home:crowded': 19,
    'light-text-200-1280:home:layout_shift_milli': 6,
    'light-text-200-1280:home:overflow_px': 88,
    'light-text-200-1280:home:primaries_over': 3,
    'light-text-200-1280:home:small_targets': 22,
    'light-text-200-1280:import-job:layout_shift_milli': 31,
    'light-text-200-1280:import:layout_shift_milli': 6,
    'light-text-200-1280:job:layout_shift_milli': 19,
    'light-text-200-1280:jobs:crowded': 21,
    'light-text-200-1280:jobs:layout_shift_milli': 6,
    'light-text-200-1280:knowledge-entry:layout_shift_milli': 7,
    'light-text-200-1280:knowledge-suspicion:layout_shift_milli': 6,
    'light-text-200-1280:knowledge:layout_shift_milli': 13,
    'light-text-200-1280:modpack-bridge-tab:crowded': 4,
    'light-text-200-1280:modpack-bridge-tab:layout_shift_milli': 135,
    'light-text-200-1280:modpack-bridged:crowded': 10,
    'light-text-200-1280:modpack-bridged:layout_shift_milli': 158,
    'light-text-200-1280:modpack-downgrade:crowded': 5,
    'light-text-200-1280:modpack-downgrade:layout_shift_milli': 7,
    'light-text-200-1280:modpack-filtered:crowded': 4,
    'light-text-200-1280:modpack-filtered:layout_shift_milli': 77,
    'light-text-200-1280:modpack-pending:crowded': 4,
    'light-text-200-1280:modpack-pending:layout_shift_milli': 7,
    'light-text-200-1280:modpack-suggestions:crowded': 4,
    'light-text-200-1280:modpack-suggestions:layout_shift_milli': 79,
    'light-text-200-1280:modpack:crowded': 604,
    'light-text-200-1280:modpack:layout_shift_milli': 77,
    'light-text-200-1280:modpacks:layout_shift_milli': 8,
    'light-text-200-1280:replacements:layout_shift_milli': 504,
    'light-text-200-1280:server-new:layout_shift_milli': 7,
    'light-text-200-1280:server-new:primaries_over': 1,
    'light-text-200-1280:server:layout_shift_milli': 75,
    'light-text-200-1280:server:primaries_over': 1,
    'light-text-200-1280:servers:layout_shift_milli': 57,
    'light-text-200-1280:settings:layout_shift_milli': 8,
    'light-text-200-1280:updates:layout_shift_milli': 9,
    'light-touch-360:audit:crowded': 49,
    'light-touch-360:audit:small_targets': 7,
    'light-touch-360:build:small_targets': 6,
    'light-touch-360:compare:crowded': 4,
    'light-touch-360:compare:small_targets': 10,
    'light-touch-360:dryrun:small_targets': 14,
    'light-touch-360:help:crowded': 13,
    'light-touch-360:help:small_targets': 12,
    'light-touch-360:home:crowded': 19,
    'light-touch-360:home:primaries_over': 3,
    'light-touch-360:home:small_targets': 25,
    'light-touch-360:import-job:small_targets': 1,
    'light-touch-360:import:small_targets': 5,
    'light-touch-360:job:small_targets': 1,
    'light-touch-360:jobs:crowded': 17,
    'light-touch-360:jobs:small_targets': 20,
    'light-touch-360:knowledge-entry:small_targets': 2,
    'light-touch-360:knowledge-suspicion:small_targets': 2,
    'light-touch-360:knowledge:crowded': 1,
    'light-touch-360:knowledge:small_targets': 6,
    'light-touch-360:modpack-bridge-tab:crowded': 7,
    'light-touch-360:modpack-bridge-tab:small_targets': 14,
    'light-touch-360:modpack-bridged:crowded': 13,
    'light-touch-360:modpack-bridged:small_targets': 22,
    'light-touch-360:modpack-downgrade:crowded': 9,
    'light-touch-360:modpack-downgrade:small_targets': 22,
    'light-touch-360:modpack-filtered:crowded': 17,
    'light-touch-360:modpack-filtered:small_targets': 26,
    'light-touch-360:modpack-pending:crowded': 7,
    'light-touch-360:modpack-pending:small_targets': 19,
    'light-touch-360:modpack-suggestions:crowded': 17,
    'light-touch-360:modpack-suggestions:small_targets': 19,
    'light-touch-360:modpack:crowded': 317,
    'light-touch-360:modpack:small_targets': 241,
    'light-touch-360:modpacks:small_targets': 11,
    'light-touch-360:replacements:small_targets': 4,
    'light-touch-360:server-new:primaries_over': 1,
    'light-touch-360:server-new:small_targets': 5,
    'light-touch-360:server:primaries_over': 1,
    'light-touch-360:server:small_targets': 11,
    'light-touch-360:servers:small_targets': 4,
    'light-touch-360:updates:small_targets': 8,
}
# The layout shift varies run to run (9 and 52 thousandths on the same page, 2026-12-01): it is new only above its
# known value plus this margin. Half of 0.1, the threshold of a good shift, so one that crosses it is still seen.
SHIFT_MARGIN_MILLI = 50
TEXT_ZOOM = "light-text-200-1280"
TEXT_ZOOM_NOTE = ("texto al 200 %: este contexto salta el chequeo de CSP (bypass_csp, para inyectar el estilo), "
                  "así que una violación de CSP aquí no se ve; la miden los demás contextos")
# The 200 %, an init script: set on the root as soon as it exists, so the first paint is already zoomed and the
# zoom's own reflow is never counted as the page's layout shift.
TEXT_ZOOM_INIT = """(() => {
    const zoom = () => {
        if (!document.documentElement) return false;
        document.documentElement.style.fontSize = '200%';
        return true;
    };
    if (zoom()) return;
    new MutationObserver((records, observer) => { if (zoom()) observer.disconnect(); })
        .observe(document, {childList: true});
})();"""
DETAIL_LIMIT = 25  # items of each list kept in the report
MACROS = Path(__file__).resolve().parent.parent / "src" / "web" / "templates" / "_macros.html"

# Shared by MEASURE_JS and FOCUS_WALK_JS. Computed colours come in any notation (rgb, oklch, color(srgb …)):
# a 1×1 canvas turns each into sRGB bytes, converted and clipped to the gamut as the browser paints it.
_COLOUR_HELPERS = """
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = 1;
    const paint = canvas.getContext('2d', {willReadFrequently: true});
    const parsed = new Map();
    const rgba = (css) => {
        if (!parsed.has(css)) {
            paint.clearRect(0, 0, 1, 1);
            paint.fillStyle = 'rgba(0, 0, 0, 0)';
            paint.fillStyle = css;
            paint.fillRect(0, 0, 1, 1);
            const [r, g, b, a] = paint.getImageData(0, 0, 1, 1).data;
            parsed.set(css, [r, g, b, a / 255]);
        }
        return parsed.get(css);
    };
    const over = (top, bottom) => {
        const alpha = top[3] + bottom[3] * (1 - top[3]);
        if (alpha === 0) return [0, 0, 0, 0];
        const mix = (i) => (top[i] * top[3] + bottom[i] * bottom[3] * (1 - top[3])) / alpha;
        return [mix(0), mix(1), mix(2), alpha];
    };
    // A colour painted inside `el` (over its background), as it reaches the screen: composed over each
    // background from `el` up, and faded by each one's `opacity` (a group: what it holds, then the fade), over
    // white past the root (the panel's body paints bg-surface). Background images are not seen.
    const painted = (el, top) => {
        let result = top;
        for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
            const style = getComputedStyle(node);
            result = over(result, rgba(style.backgroundColor));
            const fade = parseFloat(style.opacity);
            if (fade < 1) result = [result[0], result[1], result[2], result[3] * fade];
        }
        return over(result, [255, 255, 255, 1]);
    };
    // What is painted behind an element's content: its own background and its parents', as painted.
    const background = (el) => painted(el, [0, 0, 0, 0]);
    const luminance = ([r, g, b]) => {
        const lin = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
        return 0.2126 * lin(r) + 0.7152 * lin(g) + 0.0722 * lin(b);
    };
    // WCAG's ratio, the foreground composed over its background first (a translucent colour is not its opaque
    // self). With `painted` both come opaque, faded by opacity already.
    const contrast = (fg, bg) => {
        const [hi, lo] = [luminance(over(fg, bg)), luminance(bg)].sort((x, y) => y - x);
        return (hi + 0.05) / (lo + 0.05);
    };
    // Rendered and bigger than a pixel (a .sr-only text is 1×1 and clipped).
    const visible = (el) => {
        const box = el.getBoundingClientRect();
        if (box.width <= 1 || box.height <= 1) return false;
        return el.checkVisibility ? el.checkVisibility({opacityProperty: true, visibilityProperty: true}) : true;
    };
    // A readable name for the report, not a selector to query: the tag, its id or two classes, its text.
    const describe = (el) => {
        let name = el.tagName.toLowerCase();
        if (el.id) return name + '#' + el.id;
        const classes = [...el.classList].slice(0, 2);
        if (classes.length) name += '.' + classes.join('.');
        const text = (el.innerText || el.value || el.getAttribute('aria-label') || '').trim().replace(/\\s+/g, ' ').slice(0, 30);
        return text ? name + ' «' + text + '»' : name;
    };
"""

# Measured once per page, after it settles: targets under the context's minimum, neighbours closer than 8 px,
# the visible primary buttons, and text under 4.5:1 against the background it is really painted on.
MEASURE_JS = """({min, primary}) => {""" + _COLOUR_HELPERS + """
    const TARGETS = 'a, button, select, input:not([type=hidden]), summary, [role=button]';
    // D6: what takes a touch is the larger of a control's box and its `::after` (.touch-target grows the area to
    // 28 × 28 that way, and what is seen stays), centred on the box. A box that clips its overflow (hidden, clip,
    // auto, scroll) cuts the `::after`, the control's own first (its `::after` is its child), then each ancestor:
    // a clipped part takes no touch (F1, Review Focus 3). A `::after` that does not resolve to pixels
    // (not rendered: a <select> or an <input> may draw none) counts as nothing.
    const reach = (el, box) => {
        const after = getComputedStyle(el, '::after');
        const aw = parseFloat(after.width), ah = parseFloat(after.height);
        if (after.content === 'none' || after.position !== 'absolute' || !(aw > 0) || !(ah > 0)) {
            return [box.width, box.height];
        }
        const cx = (box.left + box.right) / 2, cy = (box.top + box.bottom) / 2;
        let [left, right, top, bottom] = [cx - aw / 2, cx + aw / 2, cy - ah / 2, cy + ah / 2];
        for (let node = el; node && node !== document.documentElement; node = node.parentElement) {
            const style = getComputedStyle(node);
            if (style.overflowX === 'visible' && style.overflowY === 'visible') continue;
            const clip = node.getBoundingClientRect();
            if (style.overflowX !== 'visible') { left = Math.max(left, clip.left); right = Math.min(right, clip.right); }
            if (style.overflowY !== 'visible') { top = Math.max(top, clip.top); bottom = Math.min(bottom, clip.bottom); }
        }
        return [Math.max(box.width, right - left), Math.max(box.height, bottom - top)];
    };
    // The box whose line a node sits on: its nearest ancestor that is not inline (a flex or grid item is
    // blockified, so a link alone in a flex row is not in a sentence).
    const blockOf = (node) => {
        let block = node.parentElement;
        while (block && ['inline', 'contents'].includes(getComputedStyle(block).display)) block = block.parentElement;
        return block;
    };
    // WCAG 2.5.8 exempts a target in a sentence: a link computed `display: inline`, not dressed as a control
    // (`.touch-target`, padding), with visible words of its own block beside it. A «·» or a «,» between links is
    // not a sentence, and another control's text is not either. A row's control is not in a sentence: a link whose
    // block is a <summary> or a table cell (beside the row's metadata), in an ARIA row or grid cell, or the first
    // content of a list item in a nav or in a list whose every item holds a link.
    const inSentence = (el) => {
        if (el.tagName !== 'A' || el.classList.contains('touch-target')) return false;
        const style = getComputedStyle(el);
        if (style.display !== 'inline') return false;
        const padding = ['Top', 'Right', 'Bottom', 'Left'].some((side) => parseFloat(style['padding' + side]) > 0);
        if (padding) return false;
        const block = blockOf(el);
        if (!block) return false;
        if (block.matches('summary, td, th') || block.closest('[role="row"], [role="gridcell"]')) return false;
        const item = el.closest('li');
        if (item) {
            const content = (node) => /[\\p{L}\\p{N}]/u.test(node.textContent) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
            const first = document.createTreeWalker(item, NodeFilter.SHOW_TEXT, {acceptNode: content}).nextNode();
            const links = item.closest('nav') || [...item.parentElement.children].every((li) => li.querySelector('a'));
            if (first && el.contains(first) && links) return false;
        }
        const words = document.createTreeWalker(block, NodeFilter.SHOW_TEXT);
        for (let node = words.nextNode(); node; node = words.nextNode()) {
            if (el.contains(node) || !/[\\p{L}\\p{N}]/u.test(node.textContent)) continue;
            const holder = node.parentElement;
            if (!holder || blockOf(node) !== block || !visible(holder)) continue;
            // In another control (not one that holds the link too, as a <summary> holds a mod's name).
            const owner = holder.closest(TARGETS);
            if (owner && !owner.contains(el)) continue;
            return true;
        }
        return false;
    };
    // WCAG 2.5.8: a click on its label checks a radio or a checkbox, so its target is the larger of its own reach and
    // its label's (the <label> that wraps it, else its first `labels`). Only the size: where it sits, for `crowded`,
    // stays its own box («Ajustes»' radios, 13 × 13 in a `.touch-target` label; F2 sweep).
    const labelOf = (el) => el.matches('input[type=radio], input[type=checkbox]')
        ? (el.closest('label') || (el.labels && el.labels[0]) || null) : null;
    const targets = [...document.querySelectorAll(TARGETS)].filter((el) => visible(el) && !inSentence(el)).map((el) => {
        const box = el.getBoundingClientRect();
        let [w, h] = reach(el, box);
        const label = labelOf(el);
        if (label && visible(label)) {
            const [lw, lh] = reach(label, label.getBoundingClientRect());
            w = Math.max(w, lw);
            h = Math.max(h, lh);
        }
        return {el, w, h, top: box.top + scrollY, bottom: box.bottom + scrollY,
                left: box.left + scrollX, right: box.right + scrollX};
    });
    const small_targets = targets.filter((t) => t.w < min || t.h < min)
        .map((t) => ({selector: describe(t.el), w: Math.round(t.w), h: Math.round(t.h)}));
    // Sorted by top, each target is compared with the ones that start less than 8 px under its bottom.
    // One inside the other (a link in a summary) are not neighbours.
    const crowded = [];
    const byTop = [...targets].sort((a, b) => a.top - b.top);
    for (let i = 0; i < byTop.length; i++) {
        const a = byTop[i];
        for (let j = i + 1; j < byTop.length && byTop[j].top < a.bottom + 8; j++) {
            const b = byTop[j];
            if (a.el.contains(b.el) || b.el.contains(a.el)) continue;
            const dx = Math.max(0, b.left - a.right, a.left - b.right);
            const dy = Math.max(0, b.top - a.bottom, a.top - b.bottom);
            const gap = Math.hypot(dx, dy);
            if (gap < 8) crowded.push({a: describe(a.el), b: describe(b.el), gap: Math.round(gap)});
        }
    }
    const primaries = [...document.querySelectorAll('button, a')]
        .filter((el) => el.classList.contains(primary) && visible(el)).length;
    // Every element with text of its own, once. WCAG 1.4.3 exempts the text of an inactive component: a disabled
    // form control (`:disabled` matches too the controls a disabled fieldset disables, not its first <legend>'s) or
    // one marked aria-disabled. The text beside it (a disabled fieldset's legend, hints, errors) is not exempt, so
    // `:disabled` is asked of controls only: a disabled <fieldset> matches it too.
    const inactive = (el) => Boolean(el.closest(':is(button, input, select, textarea, optgroup, option):disabled, [aria-disabled="true"]'));
    const low_contrast = [];
    const seen = new Set();
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let node = walker.nextNode(); node; node = walker.nextNode()) {
        const el = node.parentElement;
        if (!el || seen.has(el) || !node.textContent.trim()) continue;
        seen.add(el);
        if (!visible(el) || inactive(el)) continue;
        const ratio = contrast(painted(el, rgba(getComputedStyle(el).color)), background(el));
        if (ratio < 4.5) low_contrast.push({selector: describe(el), ratio: Math.round(ratio * 100) / 100});
    }
    // Text cut with «…» (the owner, 2026-12-01; HIG typography: avoid truncating): a visible element whose computed
    // `text-overflow` is `ellipsis`, or that clamps its lines, and whose content does not fit. Exempt only when its
    // own `title`, or that of the element it sits in, holds its whole text (`middle_ellipsis` cuts in the template, not in CSS).
    const truncated = [];
    for (const el of [...document.body.querySelectorAll('*')]) {
        const style = getComputedStyle(el);
        const clamp = style.getPropertyValue('-webkit-line-clamp');
        if (style.textOverflow !== 'ellipsis' && !(clamp !== '' && clamp !== 'none')) continue;
        if (!visible(el)) continue;
        // An ellipsis cuts across, a clamp cuts down: each on its own axis.
        const clamped = clamp !== '' && clamp !== 'none';
        const cut = clamped ? el.scrollHeight > el.clientHeight + 1 : el.scrollWidth > el.clientWidth + 1;
        if (!cut) continue;
        const full = el.textContent.trim().replace(/\\s+/g, ' ');
        // Its own title, or that of the link or button it sits in (the person's name in the header).
        const holder = el.closest('[title]');
        if (full && holder && (holder.getAttribute('title') || '').trim().replace(/\\s+/g, ' ') === full) continue;
        truncated.push({selector: describe(el), text: full.slice(0, 60), scrollWidth: el.scrollWidth,
                        clientWidth: el.clientWidth});
    }
    // Short labels split over lines (the owner, 2026-12-01): a badge or pill (an inline `rounded-full`), the jobs
    // indicator, a nav link or a button, with at most 24 characters of visible text, whose text spans more than
    // 1.6 × its line-height. The span is the union of its visible text nodes' client rects: a padding or a
    // min-height is not a second line, and a 1 px `.sr-only` text (which wraps on every word) is not seen.
    const LABELS = '[class*="rounded-full"], #my-jobs *, nav a, button, [role=button]';
    const wrapped_labels = [];
    for (const el of document.querySelectorAll(LABELS)) {
        if (!visible(el)) continue;
        if (el.matches('[class*="rounded-full"]') && !getComputedStyle(el).display.startsWith('inline')) continue;
        let top = Infinity, bottom = -Infinity, line = 0;
        const words = [];
        const texts = document.createTreeWalker(el, NodeFilter.SHOW_TEXT);
        for (let node = texts.nextNode(); node; node = texts.nextNode()) {
            if (!node.textContent.trim()) continue;
            if (!visible(node.parentElement)) continue;
            words.push(node.textContent.trim());
            const style = getComputedStyle(node.parentElement);
            // `line-height: normal` resolves to no pixels: 1.2 × the font size stands in.
            line = Math.max(line, style.lineHeight === 'normal' ? 1.2 * parseFloat(style.fontSize) : parseFloat(style.lineHeight));
            const range = document.createRange();
            range.selectNodeContents(node);
            for (const rect of range.getClientRects()) {
                if (rect.width <= 0 || rect.height <= 0) continue;
                top = Math.min(top, rect.top);
                bottom = Math.max(bottom, rect.bottom);
            }
        }
        const text = words.join(' ').replace(/\\s+/g, ' ');
        if (text.length === 0 || text.length > 24 || !(bottom > top)) continue;
        if (bottom - top > 1.6 * line) {
            wrapped_labels.push({selector: describe(el), text, height: Math.round(bottom - top), line: Math.round(line)});
        }
    }
    return {small_targets, crowded, primaries, low_contrast, truncated, wrapped_labels};
}"""

# One step of the Tab walk, on document.activeElement: its problems, as lines for the report.
FOCUS_WALK_JS = """() => {""" + _COLOUR_HELPERS + """
    const el = document.activeElement;
    if (!el || el === document.body || el === document.documentElement) return [];
    // A transition (of the outline's colour, say) would be read halfway: jump to where it ends.
    for (const animation of el.getAnimations()) animation.finish();
    const style = getComputedStyle(el);
    const name = describe(el);
    const problems = [];
    // The indicator: an outline, or a ring (a box-shadow layer with a spread). An inset layer is not one:
    // the secondary button's inset ring is there with or without focus.
    // `outline-style: auto` is Chromium's own two-tone ring (dark and light): seen on any background, so it has
    // no single colour to measure.
    let indicator = null;
    let inside = false;
    const auto = style.outlineStyle === 'auto';
    if (auto) {
        indicator = [0, 0, 0, 1];
    } else if (style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) >= 1) {
        indicator = rgba(style.outlineColor);
        inside = parseFloat(style.outlineOffset) < 0;
    } else if (style.boxShadow !== 'none') {
        for (const layer of style.boxShadow.split(/,(?![^(]*\\))/)) {
            if (/\\binset\\b/.test(layer)) continue;
            const colour = layer.match(/(?:rgba?|hsla?|oklch|oklab|lab|lch|color)\\([^)]*\\)|#[0-9a-f]+/i);
            const lengths = layer.replace(colour ? colour[0] : '', '').match(/-?[\\d.]+px/g) || [];
            if (colour && parseFloat(lengths[3] || '0') >= 1) { indicator = rgba(colour[0]); break; }
        }
    }
    if (!indicator || indicator[3] === 0) {
        problems.push(name + ': el foco no tiene contorno visible (outline ' + style.outlineStyle + ' '
            + style.outlineWidth + ' ' + style.outlineColor + '; box-shadow ' + style.boxShadow + ')');
    } else if (!auto) {
        // An outline is drawn outside the element (on its parent's background) unless its offset is negative;
        // either way it is the element's, so faded by its opacity.
        const parent = el.parentElement || el;
        const fade = parseFloat(style.opacity);
        const ring = inside ? painted(el, indicator)
            : painted(parent, [indicator[0], indicator[1], indicator[2], indicator[3] * fade]);
        const ratio = contrast(ring, background(inside ? el : parent));
        if (ratio < 3) problems.push(name + ': el contorno del foco tiene ' + ratio.toFixed(2) + ':1 contra su fondo');
    }
    // Covered: what is at its centre belongs to a position: fixed element (a notice) that does not hold it.
    const box = el.getBoundingClientRect();
    const x = box.left + box.width / 2, y = box.top + box.height / 2;
    if (x >= 0 && y >= 0 && x < innerWidth && y < innerHeight) {
        const hit = document.elementFromPoint(x, y);
        if (hit && hit !== el && !el.contains(hit)) {
            for (let node = hit; node && node.nodeType === 1; node = node.parentElement) {
                if (getComputedStyle(node).position === 'fixed') {
                    if (!node.contains(el)) problems.push(name + ': lo tapa ' + describe(node));
                    break;
                }
            }
        }
    }
    return problems;
}"""

# Added to every document before its scripts: the page's layout shifts add up while it loads and its lazy
# fragments and htmx indicators come and go. A shift right after input (a click, a key) is not counted.
# Each shift also keeps when it happened, its size and what moved (each source's node and its rect before and after,
# x, y, width, height), and the page its first contentful paint: the dry run's shift came in two sizes, about 92 or
# 145 thousandths (2026-12-01), and the report said nothing of why (SHIFT_DETAIL_JS, check_redesign's details).
LAYOUT_SHIFT_INIT = """window.__sweepShift = 0;
window.__sweepShifts = [];
window.__sweepFirstPaint = null;
try {
    const rect = (r) => [Math.round(r.x), Math.round(r.y), Math.round(r.width), Math.round(r.height)];
    const named = (node) => {
        if (!node) return null;
        const el = node.nodeType === 1 ? node : node.parentElement;
        if (!el) return '#text';
        let name = el.tagName.toLowerCase();
        if (el.id) name += '#' + el.id;
        else if (el.classList.length) name += '.' + [...el.classList].slice(0, 3).join('.');
        return node.nodeType === 1 ? name : '#text en ' + name;
    };
    new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
            if (!entry.hadRecentInput) {
                window.__sweepShift += entry.value;
                window.__sweepShifts.push({milli: Math.round(entry.value * 1000), at: Math.round(entry.startTime),
                    sources: (entry.sources || []).map((s) => ({node: named(s.node), from: rect(s.previousRect),
                                                               to: rect(s.currentRect)}))});
            }
        }
    }).observe({type: 'layout-shift', buffered: true});
    new PerformanceObserver((list) => {
        for (const entry of list.getEntries()) {
            if (entry.name === 'first-contentful-paint') window.__sweepFirstPaint = Math.round(entry.startTime);
        }
    }).observe({type: 'paint', buffered: true});
} catch (e) {}"""
# What a page's report keeps of its shifts (LAYOUT_SHIFT_INIT): the first paint and every shift, in milliseconds
# since the navigation started.
SHIFT_DETAIL_JS = "({first_paint: window.__sweepFirstPaint, entries: window.__sweepShifts || []})"

# No refresh while measuring (the owner, 2026-12-02): every poll of the panel (an `hx-trigger` of `every <n>s`: the
# bar's jobs, a pack's banner, a job's row, card and summary, an import) is cancelled before its request in the
# redesign's contexts, from the first document; what loads with the page (`load`, `intersect once`) still loads.
# htmx documents `htmx:beforeRequest` as cancellable: no request, no swap, no console error. The polls held on a page
# are in its report. The sweep's own checks (shoot) keep their polls: they wait for a banner to leave.
POLL_TRIGGER = r"(^|,)\s*every\s"
HOLD_POLLS_INIT = """window.__sweepPollsHeld = 0;
document.addEventListener('htmx:beforeRequest', (event) => {
    const elt = event.detail && event.detail.elt ? event.detail.elt : event.target;
    const trigger = elt && elt.getAttribute ? (elt.getAttribute('hx-trigger') || '') : '';
    if (new RegExp(%s).test(trigger)) {
        event.preventDefault();
        window.__sweepPollsHeld += 1;
    }
});""" % json.dumps(POLL_TRIGGER)
POLLS_HELD_JS = "window.__sweepPollsHeld || 0"


def walk_focus(page: Any, steps: int = 40) -> list[str]:
    """Press Tab `steps` times; each focus without a visible indicator, with one under 3:1 against its
    background, or covered by a fixed element, is a problem (once each)."""
    problems: list[str] = []
    for _ in range(steps):
        page.keyboard.press("Tab")
        for problem in page.evaluate(FOCUS_WALK_JS):
            if problem not in problems:
                problems.append(problem)
    return problems


def layout_shift(page: Any) -> float:
    """The sum of the page's layout shifts so far (LAYOUT_SHIFT_INIT must be one of its init scripts)."""
    return float(page.evaluate("window.__sweepShift || 0"))


def primary_class() -> str:
    """The first class of the primary button (`BUTTON_KINDS["primary"]` in _macros.html): what MEASURE_JS counts."""
    found = re.search(r'"primary":\s*"([^"]+)"', MACROS.read_text())
    if not found:
        raise RuntimeError(f"{MACROS} no define BUTTON_KINDS['primary']")
    return found.group(1).split()[0]


def _new_counts(where: str, counts: dict[str, int]) -> list[str]:
    """The counts above their known value, as «nuevo» problems. With SWEEP_KNOWN empty (no baseline yet),
    none: the counts are only reported."""
    if not SWEEP_KNOWN:
        return []
    def allowed(measure: str) -> int:
        known = SWEEP_KNOWN.get(f"{where}:{measure}", 0)
        return known + SHIFT_MARGIN_MILLI if measure == "layout_shift_milli" else known
    return [f"nuevo: {measure} {count} (conocido {SWEEP_KNOWN.get(f'{where}:{measure}', 0)})"
            for measure, count in counts.items() if count > allowed(measure)]


def _lower_counts(where: str, counts: dict[str, int]) -> list[str]:
    """The counts below their known value: reported, not failed, so SWEEP_KNOWN is shrunk like the static
    ratchets. With SWEEP_KNOWN empty, none."""
    return [f"bajó: {where}:{measure} {count} (conocido {SWEEP_KNOWN[f'{where}:{measure}']}): achica SWEEP_KNOWN"
            for measure, count in counts.items() if count < SWEEP_KNOWN.get(f"{where}:{measure}", 0)]


# The redesign round's contexts (F0): name, colour scheme, width and the browser context's options. Always at 360 on
# touch and at 1280, light and dark; once, in light at 1280, with reduced motion, with forced colours and with text
# at 200 %; and the green accent. Every name has keys in SWEEP_KNOWN (tests/test_visual_sweep.py).
REDESIGN_CONTEXTS: list[tuple[str, str, int, dict[str, Any]]] = [
    ("light-touch-360", "light", 360, dict(has_touch=True, is_mobile=True)),
    ("light-desktop-1280", "light", 1280, {}),
    ("dark-touch-360", "dark", 360, dict(has_touch=True, is_mobile=True)),
    ("dark-desktop-1280", "dark", 1280, {}),
    ("light-reduced-motion-1280", "light", 1280, dict(reduced_motion="reduce")),
    ("light-forced-colors-1280", "light", 1280, dict(forced_colors="active")),
    # The 200 % is injected before the page's own CSP could refuse it: this context bypasses the CSP
    # (TEXT_ZOOM_NOTE).
    (TEXT_ZOOM, "light", 1280, dict(bypass_csp=True)),
    # The green accent (d-7985ee-21c25a), through its cookie: light at 1280, dark at 360 on touch.
    ("light-green-desktop-1280", "light", 1280, {}),
    ("dark-green-touch-360", "dark", 360, dict(has_touch=True, is_mobile=True)),
    # The editor's top bar (its role badge, the jobs it starts), at 360 on touch: the F1 review found it could wrap.
    ("light-editor-touch-360", "light", 360, dict(has_touch=True, is_mobile=True)),
]


def check_redesign(browser: Any, base: str, out: Path, ids: dict[str, str], cookies: dict[str, str],
                   frozen_at: datetime, only_page: Optional[str] = None,
                   only_context: Optional[str] = None) -> dict[str, dict[str, Any]]:
    """The redesign round's measures (F0), as the operator, on every page of `pages(ids)`, in every context of
    REDESIGN_CONTEXTS (`only_page` and `only_context`, when given, keep just that page and that context: the
    probe, scripts/visual-probe.sh). Each page: MEASURE_JS, the layout shift, a capture with the context's name, then the Tab
    walk. On fixed data (measure_fixed: the app's worker off) and without refresh: every poll is held
    (HOLD_POLLS_INIT) and the browser's clock is `frozen_at`, the seed's time, so a relative date reads the same in
    every context and run (Playwright's `clock.set_fixed_time`: `Date` is fixed, the timers keep running)."""
    primary = primary_class()
    report: dict[str, dict[str, Any]] = {}
    for context, scheme, width, options in REDESIGN_CONTEXTS:
        if only_context is not None and context != only_context:
            continue
        ctx = browser.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme, **options)
        ctx.add_cookies([{"name": "session", "value": cookies["editor" if "-editor-" in context else "operator"],
                          "url": base}])
        if "-green-" in context:
            ctx.add_cookies([{"name": "accent", "value": "green", "url": base}])
        ctx.route("https://cdn.modrinth.com/**", lambda route: route.fulfill(status=200, content_type="image/png", body=PNG))
        ctx.clock.set_fixed_time(frozen_at)
        ctx.add_init_script(CSP_LISTENER)
        ctx.add_init_script(HOLD_POLLS_INIT)
        if context == TEXT_ZOOM:
            ctx.add_init_script(TEXT_ZOOM_INIT)
        ctx.add_init_script(LAYOUT_SHIFT_INIT)
        page = ctx.new_page()
        errors: list[str] = []
        page.on("console", lambda m, errors=errors: errors.append(m.text) if m.type == "error" else None)
        try:
            for name, path in pages(ids).items():
                if only_page is not None and name != only_page:
                    continue
                response = page.goto(base + path)
                page.wait_for_load_state("networkidle")
                page.wait_for_timeout(300)
                shift = layout_shift(page)
                shifts = page.evaluate(SHIFT_DETAIL_JS)
                found = page.evaluate(MEASURE_JS, {"min": TARGET_MIN[width], "primary": primary})
                overflow = _overflow(page)
                key = f"redesign-{context}-{name}"
                page.screenshot(path=str(out / f"{key}.png"), full_page=width != 1280 or name != "modpack")
                focus = walk_focus(page)
                # Every measure is a count, so SWEEP_KNOWN compares them all; the shift in thousandths.
                counts = {"small_targets": len(found["small_targets"]), "crowded": len(found["crowded"]),
                          "primaries_over": max(0, found["primaries"] - PRIMARY_MAX),
                          "low_contrast": len(found["low_contrast"]), "focus": len(focus),
                          "layout_shift_milli": round(shift * 1000), "overflow_px": overflow,
                          "truncated": len(found["truncated"]),
                          # HIG: with text at 200 % a label may use the lines it needs.
                          "wrapped_labels": 0 if context == TEXT_ZOOM else len(found["wrapped_labels"])}
                entry = _report(response, errors, _new_counts(f"{context}:{name}", counts))
                entry["measures"] = counts
                entry["lowered"] = _lower_counts(f"{context}:{name}", counts)
                entry["details"] = {"small_targets": found["small_targets"][:DETAIL_LIMIT],
                                    "crowded": found["crowded"][:DETAIL_LIMIT], "primaries": found["primaries"],
                                    "low_contrast": found["low_contrast"][:DETAIL_LIMIT],
                                    "focus": focus[:DETAIL_LIMIT],
                                    "truncated": found["truncated"][:DETAIL_LIMIT],
                                    "wrapped_labels": found["wrapped_labels"][:DETAIL_LIMIT],
                                    "layout_shift": {"first_paint": shifts["first_paint"],
                                                     "entries": shifts["entries"][:DETAIL_LIMIT]},
                                    # Read after the Tab walk: every poll the page would have sent while it was
                                    # measured.
                                    "polls_held": page.evaluate(POLLS_HELD_JS)}
                if context == TEXT_ZOOM:
                    entry["note"] = TEXT_ZOOM_NOTE
                report[key] = entry
        finally:
            ctx.close()
    return report


def shoot(base: str, out: Path, ids: dict[str, str], cookies: dict[str, str]) -> dict[str, dict[str, Any]]:
    # Imported here: playwright lives only in the `visual` hatch env, not in the gate's.
    from playwright.sync_api import sync_playwright

    report: dict[str, dict[str, Any]] = {}
    chromium = os.environ.get("PLAYWRIGHT_CHROMIUM") or None
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium)
        try:
            for who in ("operator", "editor"):
                for scheme in ("light", "dark"):
                    for width in WIDTHS:
                        if who == "editor" and (scheme == "dark" or width != 1280):
                            continue
                        ctx = browser.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme)
                        ctx.add_cookies([{"name": "session", "value": cookies[who], "url": base}])
                        # Icons come from Modrinth's CDN: answered here, nothing leaves the machine.
                        ctx.route("https://cdn.modrinth.com/**",
                                  lambda route: route.fulfill(status=200, content_type="image/png", body=PNG))
                        ctx.add_init_script(CSP_LISTENER)
                        page = ctx.new_page()
                        errors: list[str] = []
                        page.on("console", lambda m, errors=errors: errors.append(m.text) if m.type == "error" else None)
                        for name, path in pages(ids).items():
                            response = page.goto(base + path)
                            if not page.url.split("?")[0].endswith(path.split("?")[0]):
                                raise RuntimeError(f"{path} terminó en {page.url}: una redirección no es una página revisada")
                            page.wait_for_load_state("networkidle")  # lazy fragments (change previews) swap in
                            page.wait_for_timeout(300)
                            overflow = page.evaluate(
                                "document.documentElement.scrollWidth - document.documentElement.clientWidth")
                            key = f"{who}-{scheme}-{width}-{name}"
                            page.screenshot(path=str(out / f"{key}.png"), full_page=width != 1280 or name != "modpack")
                            # B4 (d-7985ee-937ca8): at 360 px a table stacks its rows; one that still
                            # scrolls sideways inside its box does not widen the page, so it is counted here.
                            tables = page.evaluate(
                                "[...document.querySelectorAll('main table')]"
                                ".filter(t => t.parentElement.scrollWidth > t.parentElement.clientWidth + 1).length")
                            report[key] = {"status": response.status if response else None, "overflow_px": overflow,
                                           "console_errors": list(errors),
                                           "problems": [f"{tables} tablas desbordan su caja"] if width == 360 and tables else []}
                            if name == "modpack":
                                # O8 tanda 1: the builds' table (a star, a name, a test's buttons) fits its
                                # column at every width; at 1280 the page shot stops at the fold, so the
                                # section gets its own.
                                page.locator("#builds").screenshot(path=str(out / f"{key}-builds.png"))
                                if page.evaluate("[...document.querySelectorAll('#builds table')]"
                                                 ".some(t => t.parentElement.scrollWidth > t.parentElement.clientWidth + 1)"):
                                    report[key]["problems"].append("la tabla de builds se desplaza de lado")
                            errors.clear()
                        report.update(shoot_open_card(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                        report.update(shoot_open_cards(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                        report.update(check_live_refresh(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                        for shot in TOKEN_SHOTS.values():
                            report.update(shot(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                        if who == "operator":
                            report.update(shoot_update_dialog(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                            report.update(shoot_build_dialog(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                            report.update(shoot_pin_dialog(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                            report.update(shoot_via_dialog(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                            report.update(check_notes(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                            report.update(check_knowledge(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                            if (scheme, width) in MOD_CARD_CONTEXTS:
                                prefix = f"{who}-{scheme}-{width}"
                                # The tabs first: they resolve the pack, so the catalog has the
                                # made-up projects the card and the dialog show.
                                report.update(check_tabs(page, base, out, ids, prefix, errors))
                                report.update(check_mod_drawer(page, base, out, ids, prefix, errors))
                                report.update(shoot_mod_page(page, base, out, ids, prefix, errors))
                                report.update(shoot_problem_dialog(page, base, out, ids, prefix, errors))
                            if scheme == "light" and width == 1280:
                                # These change data (a mod is added, a pin is set): once, not in every context.
                                report.update(check_notices(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                                report.update(check_problem_actions(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                                report.update(check_row_selects(page, base, out, ids, f"{who}-{scheme}-{width}", errors))
                        ctx.close()
            report.update(check_jobs_in_place(browser, base, out, ids, cookies))
        finally:
            browser.close()
    return report


def warm_up(browser: Any, base: str, ids: dict[str, str], cookies: dict[str, str]) -> None:
    """Visit every page of `pages(ids)` once, measuring nothing: what a page queues when it loads (a pack's catalog
    job, O9 D2) is queued before the first measure, and with the worker off it stays queued. Every context then
    measures the same data, the first one too. As the editor: the jobs it queues are theirs, so the operator's bar
    shows no «en curso» of its own (the editor's already shows the seeded scans)."""
    ctx = browser.new_context(viewport={"width": 1280, "height": 900})
    ctx.add_cookies([{"name": "session", "value": cookies["editor"], "url": base}])
    ctx.route("https://cdn.modrinth.com/**", lambda route: route.fulfill(status=200, content_type="image/png", body=PNG))
    page = ctx.new_page()
    try:
        for path in pages(ids).values():
            page.goto(base + path)
            page.wait_for_load_state("networkidle")
    finally:
        ctx.close()


def measure_fixed(base: str, out: Path, ids: dict[str, str], cookies: dict[str, str],
                  frozen_at: datetime, only_page: Optional[str] = None,
                  only_context: Optional[str] = None) -> dict[str, dict[str, Any]]:
    """The redesign's measures on fixed data (the owner, 2026-12-02, «Datos fijos y sin refresco»): `base` is an app
    with its worker off, on the seeded data alone, before any of the sweep's checks starts a job. A warm-up first,
    then check_redesign (only the page and the context named, when given: the probe)."""
    # Imported here: playwright lives only in the `visual` hatch env, not in the gate's.
    from playwright.sync_api import sync_playwright

    chromium = os.environ.get("PLAYWRIGHT_CHROMIUM") or None
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chromium)
        try:
            warm_up(browser, base, ids, cookies)
            if only_page is None and only_context is None:
                return check_redesign(browser, base, out, ids, cookies, frozen_at)
            return check_redesign(browser, base, out, ids, cookies, frozen_at, only_page, only_context)
        finally:
            browser.close()


@contextmanager
def serving(mongo_uri: str, modrinth_url: str, log: Any, worker: bool) -> Iterator[str]:
    """The app on a free port, with the fake configuration (`app_env`) and its worker on or off; its base URL while
    it runs, stopped on the way out."""
    port = free_port()
    base = f"http://127.0.0.1:{port}"
    app = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
                            "--no-access-log"], env=app_env(mongo_uri, modrinth_url, worker=worker), stdout=log,
                           stderr=subprocess.STDOUT)
    try:
        wait_ready(base, app)
        yield base
    finally:
        app.terminate()
        try:
            app.wait(timeout=10)
        except subprocess.TimeoutExpired:
            app.kill()


def check_jobs_in_place(browser: Any, base: str, out: Path, ids: dict[str, str],
                        cookies: dict[str, str]) -> dict[str, dict[str, Any]]:
    """What starts a job keeps its answer where the person sees it (O9 user-walk): last and once,
    at 360 px, since both queue jobs that change what the other contexts capture."""
    ctx = browser.new_context(viewport={"width": 360, "height": 900}, color_scheme="light")
    ctx.add_cookies([{"name": "session", "value": cookies["operator"], "url": base}])
    ctx.route("https://cdn.modrinth.com/**", lambda route: route.fulfill(status=200, content_type="image/png", body=PNG))
    ctx.add_init_script(CSP_LISTENER)
    page = ctx.new_page()
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    try:
        # Importing into a pack is the import page's since O9 D5: nothing reloads under it there.
        report = check_job_reveal(page, base, out, ids, "operator-light-360", errors)
    finally:
        ctx.close()
    return report


def check_job_reveal(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                     errors: list[str]) -> dict[str, dict[str, Any]]:
    """«Escanear ahora» answers under itself (O9 D7) and the answer is brought into view (A13)."""
    response = page.goto(base + f"/servers/{ids['server_new']}")
    page.wait_for_load_state("networkidle")
    button = page.locator("#escaneo button:has-text('Escanear ahora')")
    button.scroll_into_view_if_needed()
    problems: list[str] = []
    button.click()
    page.wait_for_selector("#scan-job > *", state="attached", timeout=10_000)
    page.wait_for_timeout(500)
    seen = page.evaluate("""() => {
        const box = document.getElementById('scan-job').getBoundingClientRect();
        return box.top < window.innerHeight && box.bottom > 0;
    }""")
    if not seen:
        problems.append("la respuesta del escaneo llegó fuera de la vista")
    key = f"{prefix}-server-job-reveal"
    page.screenshot(path=str(out / f"{key}.png"))
    return {key: _report(response, errors, problems)}


def _report(response: Any, errors: list[str], problems: list[str]) -> dict[str, Any]:
    entry = {"status": response.status if response else None, "overflow_px": 0, "console_errors": list(errors),
             "problems": problems}
    errors.clear()
    return entry


def shoot_open_card(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                    errors: list[str]) -> dict[str, dict[str, Any]]:
    """The first mod's card opened (a <details>, so no JS of ours): the catalog data shows, and the
    version picker, which loads on open (`toggle once`), answers its retry fragment because the
    stub has no versions for that mod, never a console error."""
    response = page.goto(base + f"/modpacks/{ids['bundle']}")
    page.wait_for_load_state("networkidle")
    first = page.locator("#mods details").first
    first.locator(":scope > summary").click()
    page.wait_for_selector("#mods details[open] [id^=versions-] :text('Modrinth no respondió')", timeout=10_000)
    key = f"{prefix}-modpack-card"
    page.screenshot(path=str(out / f"{key}.png"))
    overflow = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    problems = [p for p, bad in (("la ficha no se abrió", not first.evaluate("d => d.open")),
                                 ("la ficha no muestra la descripción", not first.locator("p.break-words").count()),
                                 ("la página desborda", overflow > 0)) if bad]
    return {key: _report(response, errors, problems)}


def shoot_open_cards(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                     errors: list[str]) -> dict[str, dict[str, Any]]:
    """Batch A (A8, A13): the first audit card and the first job card opened. The audit card's
    details are in the page; the job card loads its fragment when it opens. Neither may widen the
    page."""
    found: dict[str, dict[str, Any]] = {}
    for name, path in (("audit-card", "/audit"), ("job-card", "/jobs")):
        response = page.goto(base + path)
        page.wait_for_load_state("networkidle")
        card = page.locator("main details").first
        card.locator(":scope > summary").click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(300)
        key = f"{prefix}-{name}"
        page.screenshot(path=str(out / f"{key}.png"))
        problems = [p for p, bad in (("la tarjeta no se abrió", not card.evaluate("d => d.open")),
                                     ("la página desborda", _overflow(page) > 0)) if bad]
        found[key] = _report(response, errors, problems)
    return found


def shoot_help_open(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                    errors: list[str]) -> dict[str, dict[str, Any]]:
    """A section's «?» opened (a <details data-help>, no JS of ours): the Mods section of the big
    pack, its explanation under the title and the link to «Cómo funciona»."""
    response = page.goto(base + f"/modpacks/{ids['bundle']}")
    page.wait_for_load_state("networkidle")
    toggle = page.locator("#mods-section > div > details[data-help]").first
    # Owner, 2026-10-30: closed, its text is hidden; open, the «?» stays in the title's row and the text goes below.
    hidden_closed = not toggle.locator("p").is_visible()
    toggle.locator("summary").click()
    page.wait_for_selector("#mods-section > div > details[data-help][open] a[href^='/como-funciona#']", timeout=10_000)
    toggle.scroll_into_view_if_needed()
    page.wait_for_timeout(200)
    key = f"{prefix}-help-open"
    page.screenshot(path=str(out / f"{key}.png"))
    title = toggle.locator("xpath=preceding-sibling::*[1]").bounding_box()
    mark, text = toggle.locator("summary").bounding_box(), toggle.locator("p").bounding_box()
    moved = not (title and mark and abs((mark["y"] + mark["height"] / 2) - (title["y"] + title["height"] / 2)) < 8)
    below = bool(mark and text and text["y"] >= mark["y"] + mark["height"] - 1)
    problems = [p for p, bad in (("el «?» no se abrió", not toggle.evaluate("d => d.open")),
                                 ("la página desborda", _overflow(page) > 0),
                                 ("cerrado, su texto se ve", not hidden_closed),
                                 ("al abrirlo, el «?» bajó de la fila del título", moved),
                                 ("la explicación no quedó debajo", not below)) if bad]
    return {key: _report(response, errors, problems)}


def shoot_pin_origins(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                      errors: list[str]) -> dict[str, dict[str, Any]]:
    """The card of a mod whose pin has origins (O2): «De dónde sale la versión», each origin, the one
    in use marked, and why the server's does not pass. Only the mod's row is shot (the pack is long)."""
    response = page.goto(base + f"/modpacks/{ids['bundle']}")
    page.wait_for_load_state("networkidle")
    row = page.locator(f"#mod-row-{PIN_ORIGINS_MOD}")
    # On the summary's own padding: its middle may be the mod's link, which opens the side panel.
    row.locator("details > summary").first.click(position={"x": 6, "y": 6})
    page.wait_for_selector(f"#mod-row-{PIN_ORIGINS_MOD} details[open] [data-pin-origins]", timeout=10_000)
    page.wait_for_load_state("networkidle")  # the version picker loads on open
    page.wait_for_timeout(300)
    key = f"{prefix}-pin-origins"
    row.screenshot(path=str(out / f"{key}.png"))
    origins = row.locator("[data-pin-origins] li")
    problems = [p for p, bad in (("la ficha no dice «De dónde sale la versión»",
                                  "De dónde sale la versión" not in row.inner_text()),
                                 ("la ficha no muestra dos orígenes", origins.count() < 2),
                                 ("la página desborda", _overflow(page) > 0)) if bad]
    return {key: _report(response, errors, problems)}


def shoot_scan_reason(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                      errors: list[str]) -> dict[str, dict[str, Any]]:
    """The server's «Último escaneo» after a full scan: the line that says why it was full."""
    response = page.goto(base + f"/servers/{ids['server']}")
    page.wait_for_load_state("networkidle")
    section = page.locator("#escaneo")
    section.scroll_into_view_if_needed()
    page.wait_for_timeout(200)
    key = f"{prefix}-server-scan-reason"
    section.screenshot(path=str(out / f"{key}.png"))
    reason = full_reason_text(SCAN_FULL_REASON) or ""
    problems = [p for p, bad in (("«Último escaneo» no dice por qué fue completo", reason not in section.inner_text()),
                                 ("la página desborda", _overflow(page) > 0)) if bad]
    return {key: _report(response, errors, problems)}


# Shot in every context (both people, every width and scheme), after the whole pages.
TOKEN_SHOTS = {"help-open": shoot_help_open, "pin-origins": shoot_pin_origins, "server-scan-reason": shoot_scan_reason}


def check_row_selects(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                      errors: list[str]) -> dict[str, dict[str, Any]]:
    """Batch A (A1, A14): a row's select that fails goes back to its saved value; «Quitar fijación»
    from the card (O9 D4) unpins and offers "Deshacer"; undoing back to a version before the floor opens the
    confirmation, and cancelling it leaves the row as saved. The pin is set again at the end, so
    the pack is as seeded for the contexts after this one."""
    problems: list[str] = []
    pack = ids["downgrade"]
    response = page.goto(base + f"/modpacks/{pack}")
    page.wait_for_load_state("networkidle")
    side = "#mod-row-jei select[name=server]"
    before = page.eval_on_selector(side, "s => s.value")
    page.route("**/decisions", lambda route: route.fulfill(status=500, body="no"))
    page.select_option(side, "no")
    page.wait_for_timeout(800)
    page.unroute("**/decisions")
    if page.eval_on_selector(side, "s => s.value") != before:
        problems.append("el select de lado no volvió a su valor tras el error")
    errors[:] = [e for e in errors if "500" not in e]  # the failure we asked for
    page.goto(base + f"/modpacks/{pack}")
    page.wait_for_load_state("networkidle")
    # The pin changes in the card's «Versión» block (O9 D4): «Quitar fijación» there, with «Deshacer».
    page.locator("#mod-row-jei summary").first.click()
    page.locator("#mod-row-jei [data-version-block] button:text('Quitar fijación')").click()
    page.wait_for_selector("#notices [data-notice] button:text('Deshacer')", timeout=10_000)
    page.wait_for_timeout(300)
    page.screenshot(path=str(out / f"{prefix}-row-undo.png"))
    page.click("#notices [data-notice] button:text('Deshacer')")
    page.wait_for_selector("#pin-dialog dialog[open]", timeout=10_000)
    page.locator("#pin-dialog dialog button[data-dialog-close]").click()
    page.wait_for_timeout(300)
    if "fijado " in page.inner_text("#mod-row-jei"):  # the row's mark, lowercase; the card says «Fijado:»
        problems.append("al cancelar la baja, la fila no quedó en lo guardado (sin fijar)")
    page.evaluate(f"htmx.ajax('POST', '/modpacks/{pack}/pins', {{target: '#mods', swap: 'outerHTML', "
                  "values: {project_id: 'jei', version_id: 'jei-1951', confirm_downgrade: '1'}})")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    if not page.locator("#mods :text('baja (piso 19.57.0.450)')").count():
        problems.append("el pin no quedó como estaba sembrado")
    return {f"{prefix}-row-selects": _report(response, errors, problems)}


def shoot_build_dialog(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                       errors: list[str]) -> dict[str, dict[str, Any]]:
    """"Crear build" on a pack with a mod left undecided: the stub resolves it, the build is
    refused, and the answer is the decision dialog in #build-dialog. Submitted with no decision
    it is answered again and must stay open: the form that sent it is gone from the page by then
    (app.js closes the dialog of the form that sent the request, not the new one)."""
    response = page.goto(base + f"/modpacks/{ids['pending']}")
    page.wait_for_load_state("networkidle")
    page.click('#build-create')
    page.wait_for_selector("#build-dialog dialog[open]", timeout=10_000)
    page.wait_for_timeout(300)
    opened = page.evaluate("document.querySelector('#build-dialog dialog')?.open === true")
    page.screenshot(path=str(out / f"{prefix}-build-dialog.png"))
    page.locator("#build-dialog dialog button[type=submit]").click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)
    stays = page.evaluate("document.querySelector('#build-dialog dialog')?.open === true")
    key = f"{prefix}-build-dialog-again"
    page.screenshot(path=str(out / f"{key}.png"))
    problems = [p for p, bad in (("el diálogo de decisiones no se abrió", not opened),
                                 ("el diálogo se cerró al enviarlo sin decidir", not stays)) if bad]
    return {key: _report(response, errors, problems)}


def shoot_pin_dialog(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                     errors: list[str]) -> dict[str, dict[str, Any]]:
    """F27: pinning a version before the build's opens the "Fijar igual" dialog in #pin-dialog
    (the pin is not saved), and "Cancelar" closes it. The pin is sent as the version picker sends it."""
    response = page.goto(base + f"/modpacks/{ids['downgrade']}")
    page.wait_for_load_state("networkidle")
    marked = page.locator("#mods :text('baja (piso 19.57.0.450)')").count() > 0
    page.evaluate(f"htmx.ajax('POST', '/modpacks/{ids['downgrade']}/pins', "
                  "{target: '#mods', swap: 'outerHTML', values: {project_id: 'jei', version_id: 'jei-1951'}})")
    page.wait_for_selector("#pin-dialog dialog[open]", timeout=10_000)
    page.wait_for_timeout(300)
    key = f"{prefix}-pin-dialog"
    page.screenshot(path=str(out / f"{key}.png"))
    page.locator("#pin-dialog dialog button[data-dialog-close]").click()
    page.wait_for_timeout(300)
    closed = page.evaluate("document.querySelector('#pin-dialog dialog')?.open === false")
    problems = [p for p, bad in (("la lista no marca el pin que baja", not marked),
                                 ("«Cancelar» no cerró el diálogo", not closed)) if bad]
    return {key: _report(response, errors, problems)}


def shoot_via_dialog(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                     errors: list[str]) -> dict[str, dict[str, Any]]:
    """Batch C (d-7985ee-7e602f): «Pasar a nativa» in the «Vía puente» tab opens the dialog in
    #pin-dialog (nothing is saved), and "Cancelar" closes it."""
    response = page.goto(base + f"/modpacks/{ids['bridged']}?vista=puente")
    page.wait_for_load_state("networkidle")
    labelled = page.locator("#mods :text('vía Connector (Fabric)')").count() > 0
    page.locator("#mods button:has-text('Pasar a nativa')").first.click()
    page.wait_for_selector("#pin-dialog dialog[open]", timeout=10_000)
    page.wait_for_timeout(300)
    key = f"{prefix}-via-dialog"
    page.screenshot(path=str(out / f"{key}.png"))
    page.locator("#pin-dialog dialog button[data-dialog-close]").click()
    page.wait_for_timeout(300)
    closed = page.evaluate("document.querySelector('#pin-dialog dialog')?.open === false")
    problems = [p for p, bad in (("la pestaña no rotula la vía", not labelled),
                                 ("«Cancelar» no cerró el diálogo", not closed)) if bad]
    return {key: _report(response, errors, problems)}


def check_live_refresh(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                       errors: list[str]) -> dict[str, dict[str, Any]]:
    """A job ending (`job-finished`) reloads #server-main of a server without a modpack, whose form
    has inputs with ids. An input that got a style from outside (autofill, an extension: here set
    through the CSSOM, which the CSP allows) must not have it copied by htmx's settle step: that is
    an inline style attribute the CSP refuses, and it shows as a console error."""
    response = page.goto(base + f"/servers/{ids['server_new']}")
    page.wait_for_load_state("networkidle")
    page.evaluate("""() => {
        document.getElementById('server-main').dataset.old = '1';
        document.getElementById('new-modpack-name').style.outline = '0px';
    }""")
    page.evaluate("htmx.trigger(document.body, 'job-finished')")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(500)
    reloaded = page.evaluate("!document.querySelector('#server-main[data-old]') && !!document.getElementById('new-modpack-name')")
    key = f"{prefix}-server-new-refresh"
    page.screenshot(path=str(out / f"{key}.png"))
    return {key: _report(response, errors, ["#server-main no se recargó al terminar un trabajo"] if not reloaded else [])}


def check_notices(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                  errors: list[str]) -> dict[str, dict[str, Any]]:
    """The two places of a notice: an error goes right after the form that sent it (inside
    `[data-form-notice]`, not in the corner), and a success in the corner goes by itself in 6 s."""
    problems: list[str] = []
    response = page.goto(base + f"/modpacks/{ids['empty']}")
    page.wait_for_load_state("networkidle")
    form = page.locator("form:has(#add-ref)")
    page.fill("#add-ref", "no-existe-zz")
    form.locator("button[type=submit]").click()
    page.wait_for_selector("[data-form-notice] [data-notice]", timeout=10_000)
    page.screenshot(path=str(out / f"{prefix}-notice-form.png"))
    # The 404 we asked for is logged by the browser and by htmx: expected, anything else is not.
    errors[:] = [e for e in errors if "404" not in e]
    after_form = page.evaluate("""() => {
        const form = document.querySelector('#add-ref').closest('form');
        const slot = form.nextElementSibling;
        return !!slot && slot.hasAttribute('data-form-notice') && slot.textContent.includes('no-existe-zz');
    }""")
    if not after_form:
        problems.append("el aviso de error no quedó junto al formulario")
    if page.locator("#notices [data-notice]").count():
        problems.append("el aviso de error también salió en la esquina")

    page.fill("#add-ref", "sodium")
    form.locator("button[type=submit]").click()
    page.wait_for_selector('#notices [data-notice-tone="success"]', timeout=10_000)
    page.screenshot(path=str(out / f"{prefix}-notice-success.png"))
    started = time.monotonic()
    try:
        page.wait_for_selector('#notices [data-notice-tone="success"]', state="detached", timeout=6_000)
    except Exception:
        problems.append("el aviso de éxito siguió a los 6 s")
    print(f"  aviso de éxito: se fue a los {time.monotonic() - started:.1f} s", file=sys.stderr)
    return {f"{prefix}-notices": _report(response, errors, problems)}


def shoot_update_dialog(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                        errors: list[str]) -> dict[str, dict[str, Any]]:
    """The direct update dialog, opened: its preview loads only then (`intersect once`), and the
    dialog must stay open when the preview answers (app.js closes it only for its own form)."""
    path = f"/servers/{ids['server']}"
    response = page.goto(base + path)
    page.wait_for_load_state("networkidle")
    loaded_before = page.evaluate("!document.querySelector('#update-preview')?.textContent.includes('Cargando cambios')")
    page.click('[data-dialog-open="update-dialog-direct"]')
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    still_open = page.evaluate("document.getElementById('update-dialog-direct').open")
    loaded = page.evaluate("!document.querySelector('#update-preview').textContent.includes('Cargando cambios')")
    key = f"{prefix}-server-dialog"
    page.screenshot(path=str(out / f"{key}.png"))
    problems = [p for p, bad in (("la vista previa cargó con la página", loaded_before),
                                 ("el diálogo se cerró", not still_open),
                                 ("la vista previa no cargó al abrir", not loaded)) if bad]
    entry = {"status": response.status if response else None, "overflow_px": 0, "console_errors": list(errors),
             "problems": problems}
    errors.clear()
    return {key: entry}


def _mods_swapped(page: Any) -> None:
    """Mark #mods, so a wait for `#mods:not([data-old])` sees it drawn again."""
    page.evaluate("document.getElementById('mods').dataset.old = '1'")


def _overflow(page: Any) -> int:
    return int(page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth"))


def check_tabs(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
               errors: list[str]) -> dict[str, dict[str, Any]]:
    """The pack's three views (spec §3), resolved as the page loads (O9 D2: no «Resolver»): each tab
    redraws #mods without reloading the page and puts its `?vista=` in the URL. In "Por decidir",
    "Todos al servidor" marks every select and sends nothing: the form's own button saves."""
    response = page.goto(base + f"/modpacks/{ids['problems']}")
    page.wait_for_load_state("networkidle")
    page.wait_for_selector("#mods [data-pending-summary]", timeout=15_000)
    page.wait_for_load_state("networkidle")
    page.evaluate("window.sweepSamePage = true")
    problems: list[str] = []
    for tab in ("decidir", "problemas", "todos"):
        _mods_swapped(page)
        page.click(f'#mods [data-tab="{tab}"]')
        try:
            page.wait_for_selector(f'#mods:not([data-old]) [data-vista="{tab}"]', timeout=10_000)
        except Exception:
            problems.append(f"la pestaña {tab} no redibujó #mods")
            continue
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(200)
        same_page, search = page.evaluate("[window.sweepSamePage === true, location.search]")
        if not same_page:
            problems.append(f"la pestaña {tab} recargó la página")
        if f"vista={tab}" not in search:
            problems.append(f"la pestaña {tab} no puso ?vista={tab} en la URL ({search or 'sin query'})")
        if tab == "decidir":
            problems += _set_all_sends_nothing(page)
        page.screenshot(path=str(out / f"{prefix}-tab-{tab}.png"), full_page=True)
        if _overflow(page) > 0:
            problems.append(f"la pestaña {tab} desborda")
    return {f"{prefix}-tabs": _report(response, errors, problems)}


def _set_all_sends_nothing(page: Any) -> list[str]:
    """"Todos al servidor" in "Por decidir": every select says "si" and no request leaves (an icon
    scrolled into view aside)."""
    sent: list[str] = []

    def on_request(request: Any) -> None:
        # The bar's and the banner's polls run on their own timer (E8): not the button's doing.
        if request.resource_type != "image" and "/trabajos/mios" not in request.url and "/trabajo?" not in request.url \
                and not request.url.endswith("/trabajo"):
            sent.append(f"{request.method} {request.url}")
    page.on("request", on_request)
    page.click('#mods [data-vista="decidir"] [data-set-all="si"]')
    page.wait_for_timeout(500)
    page.remove_listener("request", on_request)
    values = page.evaluate("Array.from(document.querySelectorAll('#mods [data-vista=\"decidir\"] select'), s => s.value)")
    problems = []
    if len(values) < 2 or any(v != "si" for v in values):
        problems.append(f"«Todos al servidor» no marcó los selectores: {values}")
    if sent:
        problems.append(f"«Todos al servidor» hizo peticiones: {sent}")
    return problems


def check_notes(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                errors: list[str]) -> dict[str, dict[str, Any]]:
    """O8 tanda 2: «Agregar nota» on a build's page opens its dialog; what is typed there comes back after a
    reload (the draft, P1); and a mod's history opens in its card in the pack (T2). Nothing is saved."""
    report: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    response = page.goto(base + f"/modpacks/{ids['bundle']}/builds/2")
    page.wait_for_load_state("networkidle")
    page.locator('button[hx-get*="/notas/nueva"]').first.click()
    page.wait_for_selector("#note-dialog dialog[open]", timeout=10_000)
    page.locator('#note-dialog textarea[name="text"]').fill("borrador del barrido")
    key = f"{prefix}-note-dialog"
    page.screenshot(path=str(out / f"{key}.png"))
    report[key] = {"status": response.status if response else None, "overflow_px": page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth"), "console_errors": list(errors),
        "problems": []}
    page.reload()
    page.wait_for_load_state("networkidle")
    page.locator('button[hx-get*="/notas/nueva"]').first.click()
    page.wait_for_selector("#note-dialog dialog[open]", timeout=10_000)
    if page.locator('#note-dialog textarea[name="text"]').input_value() != "borrador del barrido":
        problems.append("el borrador de la nota no volvió al recargar")
    page.keyboard.press("Escape")
    response = page.goto(base + f"/modpacks/{ids['bundle']}?vista=todos")
    page.wait_for_load_state("networkidle")
    row = page.locator("#mods li[data-project] > details").first
    row.locator(":scope > summary").click()
    history = row.locator('details[hx-get$="/historia"]').first
    if history.count():
        history.locator(":scope > summary").click()
        try:
            history.locator("[data-mod-history]").wait_for(timeout=10_000)
        except Exception:
            problems.append("la historia del mod no se cargó al abrirla")
    else:
        problems.append("la tarjeta no ofrece su historia")
    key = f"{prefix}-mod-history"
    page.screenshot(path=str(out / f"{key}.png"), full_page=True)
    report[key] = {"status": response.status if response else None, "overflow_px": page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth"), "console_errors": list(errors),
        "problems": problems}
    errors.clear()
    return report


def check_knowledge(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                    errors: list[str]) -> dict[str, dict[str, Any]]:
    """O8 tanda 3: a build's page warns of the confirmed pair; «Marcar como sospechoso» opens its dialog from the
    comparison; «Editar» opens «Arreglado en» on an entry. Nothing is saved."""
    report: dict[str, dict[str, Any]] = {}
    problems: list[str] = []
    response = page.goto(base + f"/modpacks/{ids['bundle']}/builds/2")
    page.wait_for_load_state("networkidle")
    # The demo pack's cards are other mods; build 2 carries the confirmed pair (its cards: the HTML tests).
    if not page.locator("[data-known]").count():
        problems.append("el build 2 no avisa de la combinación confirmada")
    key = f"{prefix}-known-build"
    page.screenshot(path=str(out / f"{key}.png"), full_page=True)
    report[key] = {"status": response.status if response else None, "overflow_px": _overflow(page),
                   "console_errors": list(errors), "problems": problems}
    errors.clear()
    for name, path, button in (("mark-dialog", f"/modpacks/{ids['bundle']}/builds/compare?de=1&a=2", 'button[hx-get*="/conocimiento/marcar"]'),
                               ("edit-issue-dialog", f"/conocimiento/{ids['issue']}", 'button[hx-get$="/editar"]')):
        problems = []
        response = page.goto(base + path)
        page.wait_for_load_state("networkidle")
        if page.locator(button).count():
            page.locator(button).first.click()
            try:
                page.wait_for_selector("#note-dialog dialog[open]", timeout=10_000)
            except Exception:
                problems.append("el diálogo no se abrió")
        else:
            problems.append("falta el botón que abre el diálogo")
        key = f"{prefix}-{name}"
        page.screenshot(path=str(out / f"{key}.png"))
        report[key] = {"status": response.status if response else None, "overflow_px": _overflow(page),
                       "console_errors": list(errors), "problems": problems}
        page.keyboard.press("Escape")
        errors.clear()
    return report


# The pack's banner while a job of it is queued or running (it polls every 2 s); empty otherwise.
JOB_POLLING = "#job-banner [hx-trigger^='every']"


def _pack_quiet(page: Any, problems: list[str]) -> None:
    """Wait until the pack has no job in its banner, then for what its end sends: `job-finished` redraws
    #pack-main and the banner leaves, which moves everything under it. networkidle alone is reached between
    two polls, while the job still runs. A job still there after a minute is a problem, and the check goes on."""
    try:
        page.wait_for_function(f"() => !document.querySelector(\"{JOB_POLLING}\")", timeout=60_000)
    except Exception:
        problems.append("el pack siguió con un trabajo activo más de un minuto")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)


def check_mod_drawer(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                     errors: list[str]) -> dict[str, dict[str, Any]]:
    """A mod's name in the pack's list (spec §2): Ctrl/Cmd+click and the middle button open its
    page in another tab and leave the panel closed; a plain click opens #mod-drawer as a modal with
    its card; a mod clicked inside it replaces the card and offers "← {the first}"; Escape closes it
    and the focus goes back to the name clicked. Each click waits for the pack to be quiet: the tabs just
    before resolve it and may queue its catalog job, whose end redraws the list (it failed at random widths
    when the link moved under a click)."""
    path = f"/modpacks/{ids['problems']}?vista=todos"
    response = page.goto(base + path)
    page.wait_for_load_state("networkidle")
    link = page.locator(f'#mod-row-{NEEDS_BETA} summary a[data-mod-link]')
    problems: list[str] = []
    clicks: tuple[tuple[str, dict[str, Any]], ...] = (("Ctrl/Cmd+clic", {"modifiers": ["ControlOrMeta"]}),
                                                      ("el clic central", {"button": "middle"}))
    for label, options in clicks:
        _pack_quiet(page, problems)
        try:
            with page.context.expect_page(timeout=10_000) as opened:
                link.click(**options)
            tab = opened.value
            # A tab opened by a click can still be about:blank when its first load ends: wait for its own URL.
            # If it never comes, the check below names the URL where the tab stayed.
            try:
                tab.wait_for_url(f"**/mods/{NEEDS_BETA}*", timeout=10_000)
            except Exception:
                pass
            tab.wait_for_load_state()
            if urllib.parse.urlsplit(tab.url).path != f"/mods/{NEEDS_BETA}" or \
                    not tab.locator(f'[data-mod-card="{NEEDS_BETA}"]').count():
                problems.append(f"{label} abrió {tab.url}, no la ficha de /mods/{NEEDS_BETA}")
            tab.close()
        except Exception:
            problems.append(f"{label} no abrió /mods/{NEEDS_BETA} en otra pestaña")
        page.wait_for_timeout(500)
        if page.evaluate("document.getElementById('mod-drawer').open"):
            problems.append(f"{label} abrió el panel")
            page.keyboard.press("Escape")
        if page.url != base + path:
            problems.append(f"{label} cambió la página a {page.url}")

    _pack_quiet(page, problems)
    link.click()
    page.wait_for_selector(f'#mod-drawer[open] [data-mod-card="{NEEDS_BETA}"]', timeout=10_000)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    if not page.evaluate("document.getElementById('mod-drawer').matches(':modal')"):
        problems.append("el panel no se abrió como modal")
    page.screenshot(path=str(out / f"{prefix}-mod-drawer.png"))

    page.locator(f'#mod-drawer-body a[data-mod-link][href^="/mods/{BETA_DEP}"]').first.click()
    try:
        page.wait_for_selector(f'#mod-drawer[open] [data-mod-card="{BETA_DEP}"]', timeout=10_000)
    except Exception:
        problems.append("un mod abierto dentro del panel no reemplazó la ficha")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    back = page.locator("#mod-drawer-body button", has_text="←")
    if not back.count() or "Necesita una beta" not in back.first.inner_text():
        problems.append("el panel no ofrece «← volver» a la ficha anterior")
    page.screenshot(path=str(out / f"{prefix}-mod-drawer-back.png"))

    page.keyboard.press("Escape")
    try:
        page.wait_for_selector("#mod-drawer[open]", state="detached", timeout=5_000)
    except Exception:
        problems.append("Escape no cerró el panel")
    page.wait_for_timeout(200)
    if not link.evaluate("el => el === document.activeElement"):
        focused = page.evaluate("document.activeElement?.outerHTML.slice(0, 120)")
        problems.append(f"al cerrar el panel el foco no volvió al nombre del mod (está en {focused})")
    return {f"{prefix}-mod-drawer": _report(response, errors, problems)}


def shoot_mod_page(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                   errors: list[str]) -> dict[str, dict[str, Any]]:
    """A mod's own page, opened from a pack: its card, where it is used and its versions."""
    response = page.goto(base + f"/mods/{NEEDS_BETA}?pack={ids['problems']}")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    key = f"{prefix}-mod-page"
    page.screenshot(path=str(out / f"{key}.png"), full_page=True)
    problems = [p for p, bad in (("la ficha no se dibujó", not page.locator(f'[data-mod-card="{NEEDS_BETA}"]').count()),
                                 ("la página desborda", _overflow(page) > 0)) if bad]
    return {key: _report(response, errors, problems)}


def _dialog_state(page: Any) -> dict[str, Any]:
    return dict(page.evaluate("""() => {
        const d = document.querySelector('#build-dialog dialog');
        const beta = d?.querySelector('[data-problem="%s"]');
        return {open: !!d && d.open, modal: !!d && d.matches(':modal'),
                problems: d ? d.querySelectorAll('[data-problem]').length : 0,
                beta: !!beta && Array.from(beta.querySelectorAll('button')).some(b => b.textContent.includes('Usar la beta')),
                pinned: !!d?.querySelector('[data-problem="%s"]'), text: d ? d.textContent : ''};
    }""" % (BETA_DEP, PINNED_GONE)))


def _escape_to_build_create(page: Any, when: str) -> list[str]:
    """Escape closes the build dialog and leaves the focus on "Crear build" (#build-create)."""
    page.keyboard.press("Escape")
    try:
        page.wait_for_selector("#build-dialog dialog[open]", state="detached", timeout=5_000)
    except Exception:
        return [f"Escape no cerró el diálogo de build ({when})"]
    page.wait_for_timeout(200)
    focused = page.evaluate("document.activeElement?.id || document.activeElement?.tagName")
    return [] if focused == "build-create" else [f"al cerrar el diálogo ({when}) el foco quedó en {focused}, no en #build-create"]


def shoot_problem_dialog(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                         errors: list[str]) -> dict[str, dict[str, Any]]:
    """"Crear build" on a pack with problems: the build dialog opens as a modal with each problem's
    card, the dependency that only has a beta offering "Usar la beta …" and the pinned version that
    is gone offering "Fijar otra"; Escape closes it with the focus on #build-create. Nothing is
    changed here (see check_problem_actions)."""
    response = page.goto(base + f"/modpacks/{ids['problems']}?vista=todos")
    page.wait_for_load_state("networkidle")
    page.click("#build-create")
    page.wait_for_selector("#build-dialog dialog[open]", timeout=15_000)
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    state = _dialog_state(page)
    key = f"{prefix}-build-dialog-problems"
    page.screenshot(path=str(out / f"{key}.png"))
    problems = [p for p, bad in (("el diálogo de build no se abrió como modal", not state["modal"]),
                                 ("la dependencia con beta no ofrece «Usar la beta …»", not state["beta"]),
                                 ("falta la tarjeta de la versión fijada que ya no está", not state["pinned"]),
                                 ("el diálogo no ofrece «Fijar otra»", "Fijar otra" not in state["text"])) if bad]
    problems += _escape_to_build_create(page, "sin acciones")
    return {key: _report(response, errors, problems)}


def check_problem_actions(page: Any, base: str, out: Path, ids: dict[str, str], prefix: str,
                          errors: list[str]) -> dict[str, dict[str, Any]]:
    """The build dialog's actions, on a pack of its own (they change it; once). "Usar la beta …"
    pins the dependency: the dialog stays open as a modal, recalculated without that problem, with
    #mods redrawn behind it, and Escape leaves the focus on the new #build-create. Then, on a page
    that already is `?vista=todos`, "Fijar otra" closes the dialog and opens that mod's row
    (#mod-row-<id>) with the focus on its summary (the fix of cdf5890: hashchange)."""
    path = f"/modpacks/{ids['fix']}?vista=todos"
    response = page.goto(base + path)
    page.wait_for_load_state("networkidle")
    problems: list[str] = []
    page.click("#build-create")
    page.wait_for_selector(f'#build-dialog dialog[open] [data-problem="{BETA_DEP}"]', timeout=15_000)
    page.wait_for_load_state("networkidle")
    before = _dialog_state(page)
    _mods_swapped(page)
    page.locator(f'#build-dialog [data-problem="{BETA_DEP}"] button', has_text="Usar la beta").click()
    try:
        page.wait_for_selector(f'#build-dialog [data-problem="{BETA_DEP}"]', state="detached", timeout=15_000)
    except Exception:
        problems.append("«Usar la beta …» no recalculó el diálogo (la dependencia sigue como problema)")
    page.wait_for_load_state("networkidle")
    after = _dialog_state(page)
    page.screenshot(path=str(out / f"{prefix}-build-dialog-after-action.png"))
    if not after["modal"]:
        problems.append("después de la acción el diálogo no sigue abierto como modal")
    if after["problems"] != before["problems"] - 1 or not after["pinned"]:
        problems.append(f"el diálogo recalculado tiene {after['problems']} problemas (antes {before['problems']})")
    if "Beta aceptada para este mod" not in after["text"]:
        problems.append("el diálogo recalculado no dice «Beta aceptada para este mod»")
    if page.locator("#mods[data-old]").count() or not page.locator("#mods").count():
        problems.append("#mods no se redibujó detrás del diálogo")
    problems += _escape_to_build_create(page, "después de «Usar la beta»")

    page.click("#build-create")
    page.wait_for_selector(f'#build-dialog dialog[open] [data-problem="{PINNED_GONE}"]', timeout=15_000)
    page.wait_for_load_state("networkidle")
    page.locator(f'#build-dialog [data-problem="{PINNED_GONE}"] a', has_text="Fijar otra").click()
    try:
        page.wait_for_selector(f"#mod-row-{PINNED_GONE} details[open]", timeout=10_000)
    except Exception:
        problems.append("«Fijar otra» no abrió la fila del mod")
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(300)
    state = page.evaluate(f"""() => ({{
        dialog: !!document.querySelector('dialog[open]'),
        focus: document.activeElement === document.querySelector('#mod-row-{PINNED_GONE} summary'),
        focused: document.activeElement?.outerHTML.slice(0, 120),
        url: location.pathname + location.search + location.hash}})""")
    page.screenshot(path=str(out / f"{prefix}-fijar-otra.png"))
    if state["dialog"]:
        problems.append("«Fijar otra» dejó el diálogo abierto")
    if not state["focus"]:
        problems.append(f"«Fijar otra» no dejó el foco en la fila del mod (está en {state['focused']})")
    if state["url"] != f"{path}#mod-row-{PINNED_GONE}":
        problems.append(f"«Fijar otra» terminó en {state['url']}")
    return {f"{prefix}-problem-actions": _report(response, errors, problems)}


def demo(mongo_uri: str, port: int) -> int:
    """The local demo (`scripts/demo.sh`): the same demo data, fake configuration and Modrinth stub
    as the sweep, the app left running at 127.0.0.1:<port>, and a Chromium window already signed in
    as the operator. Nothing writes to a game server (Pterodactyl writes stay off). Ends when the
    window closes or on Ctrl+C."""
    from playwright.sync_api import sync_playwright

    ids = asyncio.run(seed(mongo_uri, datetime.now(timezone.utc)))
    base = f"http://127.0.0.1:{port}"
    stub = ModrinthStub()
    stub.start()
    app = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
                            "--no-access-log"], env=app_env(mongo_uri, stub.url))
    try:
        wait_ready(base, app)
        print(f"demo en {base} (operador; packs: /modpacks/{ids['bundle']}, servidor: /servers/{ids['server']})",
              file=sys.stderr)
        print("cierra la ventana o Ctrl+C para terminar", file=sys.stderr)
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False, executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM") or None)
            context = browser.new_context(viewport=None)
            context.add_cookies([{"name": "session", "url": base,
                                  "value": session_cookie(session_for(OPERATOR), secret=SECRET)}])
            context.route("https://cdn.modrinth.com/**",
                          lambda route: route.fulfill(status=200, content_type="image/png", body=PNG))
            page = context.new_page()
            page.goto(base + "/")
            while browser.is_connected() and context.pages:
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        stub.stop()
        app.terminate()
        try:
            app.wait(timeout=10)
        except subprocess.TimeoutExpired:
            app.kill()
    return 0


DEFAULT_PROBE_CONTEXT = "light-desktop-1280"


def probe_args(args: list[str]) -> tuple[str, str]:
    """The probe's arguments (`<page> [<context>]`), untrusted: each must equal, exactly, a name of the sweep's own
    lists (the keys of `pages`, the names of REDESIGN_CONTEXTS). Never interpolated into a command or a path before
    this passes; raises ValueError, whose message lists the valid names, when it does not."""
    page_names = list(pages(defaultdict(str)))
    context_names = [context[0] for context in REDESIGN_CONTEXTS]
    if len(args) not in (1, 2):
        raise ValueError("uso: visual-probe.sh <página> [<contexto>]\n"
                         f"páginas: {' '.join(page_names)}\ncontextos: {' '.join(context_names)}")
    page, context = args[0], args[1] if len(args) == 2 else DEFAULT_PROBE_CONTEXT
    if page not in page_names:
        raise ValueError(f"página desconocida; las válidas: {' '.join(page_names)}")
    if context not in context_names:
        raise ValueError(f"contexto desconocido; los válidos: {' '.join(context_names)}")
    return page, context


def probe(mongo_uri: str, out: Path, page: str, context: str) -> int:
    """One page in one context, on the sweep's fixed data (the app's worker off): its capture
    `redesign-<context>-<page>.png` and `probe.json` with that entry's measures, `details.layout_shift` included."""
    out.mkdir(parents=True, exist_ok=True)
    seeded_at = datetime.now(timezone.utc)
    ids = asyncio.run(seed(mongo_uri, seeded_at))
    cookies = {"operator": session_cookie(session_for(OPERATOR), secret=SECRET),
               "editor": session_cookie(session_for(EDITOR), secret=SECRET)}
    log = open(out / "app.log", "wb")
    stub = ModrinthStub()
    stub.start()
    try:
        with serving(mongo_uri, stub.url, log, worker=False) as base:
            report = measure_fixed(base, out, ids, cookies, seeded_at, only_page=page, only_context=context)
    finally:
        stub.stop()
        log.close()
    (out / "probe.json").write_text(json.dumps(report, indent=1, ensure_ascii=False))
    print(json.dumps({key: {"status": value["status"], "measures": value["measures"]} for key, value in report.items()}))
    return 0


def main() -> int:
    if len(sys.argv) > 1 and sys.argv[1] == "--probe-check":
        # Validation only: nothing starts. Exit 2 with the valid names on a bad argument.
        try:
            probe_args(sys.argv[2:])
        except ValueError as error:
            print(f"visual-probe.sh: {error}", file=sys.stderr)
            return 2
        return 0
    # The app runs from this directory and must never load the repository's `.env.yaml`.
    repo = Path(__file__).resolve().parent.parent
    if Path.cwd().resolve() == repo or Path(".env.yaml").exists():
        print("visual_sweep.py: se corre con `scripts/visual-sweep.sh` o `scripts/demo.sh`, desde un directorio "
              "fuera del repositorio y sin `.env.yaml`", file=sys.stderr)
        return 2
    if sys.argv[1] == "--demo":
        return demo(sys.argv[2], int(sys.argv[3]))
    if sys.argv[1] == "--probe":
        # The shell validated the names with --probe-check; checked again here, before anything starts.
        page, context = probe_args(sys.argv[4:])
        return probe(sys.argv[2], Path(sys.argv[3]), page, context)
    mongo_uri, out_arg = sys.argv[1], sys.argv[2]
    out = Path(out_arg)
    out.mkdir(parents=True, exist_ok=True)
    # One clock for the data and the measures: the seed writes every time from it, and the browser reads it.
    seeded_at = datetime.now(timezone.utc)
    ids = asyncio.run(seed(mongo_uri, seeded_at))
    cookies = {"operator": session_cookie(session_for(OPERATOR), secret=SECRET),
               "editor": session_cookie(session_for(EDITOR), secret=SECRET)}
    log = open(out / "app.log", "wb")
    stub = ModrinthStub()
    stub.start()
    try:
        # The measures first, on the seeded data, with the worker off: no job runs or changes state while they read
        # the pages. Then the sweep's own checks, which need it (builds, imports and the catalog are jobs).
        with serving(mongo_uri, stub.url, log, worker=False) as base:
            report = measure_fixed(base, out, ids, cookies, seeded_at)
        with serving(mongo_uri, stub.url, log, worker=True) as base:
            report.update(shoot(base, out, ids, cookies))
    finally:
        stub.stop()
        log.close()
    (out / "report.json").write_text(json.dumps(report, indent=1))
    bad = {k: v for k, v in report.items()
           if v["status"] != 200 or v["overflow_px"] > 0 or v["console_errors"] or v.get("problems")}
    print(f"{len(report)} capturas; {len(bad)} con problemas")
    if not SWEEP_KNOWN:
        print("  las medidas del rediseño (redesign-*) no tienen línea base: SWEEP_KNOWN está vacío; "
              "sus conteos están en report.json, en \"measures\"")
    for key, value in bad.items():
        print(f"  {key}: {json.dumps(value, ensure_ascii=False)}")
    # Below the baseline: not a failure, but SWEEP_KNOWN shrinks in the same commit.
    lowered = [line for value in report.values() for line in value.get("lowered", [])]
    if lowered:
        print(f"{len(lowered)} medidas bajaron de SWEEP_KNOWN:")
        for line in lowered:
            print(f"  {line}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
