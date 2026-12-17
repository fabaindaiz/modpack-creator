"""Un datapack del build va al mundo, no a mods/ (i-7985ee-95f006, d-7985ee-af0efd opción 1).

Fabric no carga un `.zip` desde mods/: el datapack va a `world/datapacks`, la misma carpeta que le da
el .mrpack (d-7985ee-94848e), y el escaneo lo busca ahí. Sin MongoDB: el panel falso con estado y los
pasos de la actualización que mueven archivos.
"""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any, Optional, cast

import pytest

from src.library.resolution import CandidateFile, LockEntry
from src.library.scan import ScanFile, ScanStatus
from src.services.jobs import JobFailed
from src.services.pterodactyl import PterodactylService
from src.services.update import Ops, UpdateService, install_item, rescan_seeds
from tests._panel import StatefulPanel

JOB = cast(Any, SimpleNamespace(id="j1"))


def entry(project: str, filename: str, project_type: str = "mod") -> LockEntry:
    return LockEntry(project_id=project, version_id=f"v-{project}", server="include", project_type=project_type,
                     version_number="1", environment="server_only", reason="pack", requested_by=[],
                     file=CandidateFile(filename=filename, url=f"https://cdn.modrinth.com/{filename}", sha1="s1",
                                        sha512="s512", size=3))


def service(panel: StatefulPanel) -> UpdateService:
    none = cast(Any, None)
    return UpdateService(pterodactylAPI=cast(Any, panel), pterodactylService=none, pterodactylDB=none, modpackDB=none,
                         downloader=none, jobDB=none, audit=none)


def test_a_datapack_is_planned_for_world_datapacks_and_a_mod_for_mods() -> None:
    assert install_item(entry("D", "d.zip", "datapack"))["folder"] == "world/datapacks"
    assert install_item(entry("A", "a.jar"))["folder"] == "mods"


def test_the_swap_puts_a_datapack_in_world_datapacks_and_a_mod_in_mods() -> None:
    panel = StatefulPanel({"/mods.staging/j1/d.zip": b"zip", "/mods.staging/j1/a.jar": b"jar"})
    plan = {"remove": [], "install": [install_item(entry("D", "d.zip", "datapack")), install_item(entry("A", "a.jar"))]}
    asyncio.run(service(panel)._swap(JOB, "1a2b", plan, Ops(dry_run=False)))
    assert "/world/datapacks/d.zip" in panel.files and "/mods/a.jar" in panel.files
    assert "/mods/d.zip" not in panel.files


def test_the_swap_takes_a_dropped_datapack_out_of_world_datapacks_and_rollback_a_puts_it_back() -> None:
    panel = StatefulPanel({"/world/datapacks/old.zip": b"old", "/mods.staging/j1/new.zip": b"new"})
    plan = {"remove": ["/world/datapacks/old.zip"], "install": [install_item(entry("N", "new.zip", "datapack"))]}
    swap = asyncio.run(service(panel)._swap(JOB, "1a2b", plan, Ops(dry_run=False)))
    assert "/world/datapacks/old.zip" not in panel.files and "/mods.old/j1/old.zip" in panel.files
    assert "/world/datapacks/new.zip" in panel.files
    update = cast(Any, SimpleNamespace(checkpoint={"swap": swap}))
    asyncio.run(service(panel)._rollback_files("1a2b", update, Ops(dry_run=False)))
    assert "/world/datapacks/old.zip" in panel.files and "/world/datapacks/new.zip" not in panel.files
    assert "/mods.old/j1/new/new.zip" in panel.files


def test_rollback_a_of_a_swap_recorded_before_datapacks_works_in_mods() -> None:
    # A swap checkpoint stored by an earlier version has names only: they are mods/'s.
    panel = StatefulPanel({"/mods/new.jar": b"new", "/mods.old/j1/old.jar": b"old"})
    update = cast(Any, SimpleNamespace(checkpoint={"swap": {"old": "mods.old/j1", "moved_out": ["old.jar"],
                                                            "moved_in": ["new.jar"]}}))
    asyncio.run(service(panel)._rollback_files("1a2b", update, Ops(dry_run=False)))
    assert "/mods/old.jar" in panel.files and "/mods.old/j1/new/new.jar" in panel.files


def test_the_rescan_after_an_update_seeds_a_datapack_at_its_path() -> None:
    plan = {"install": [install_item(entry("D", "d.zip", "datapack")), install_item(entry("A", "a.jar"))]}
    assert set(rescan_seeds(plan)) == {"/world/datapacks/d.zip", "/mods/a.jar"}


def test_the_scan_lists_jars_in_mods_and_zips_in_world_datapacks() -> None:
    panel = StatefulPanel({"/mods/a.jar": b"a", "/mods/notes.txt": b"n", "/world/datapacks/d.zip": b"d",
                           "/world/datapacks/readme.txt": b"r"})
    servers = PterodactylService(cast(Any, panel), *(cast(Any, None) for _ in range(5)))
    listing = asyncio.run(servers._listing("1a2b", "/mods"))
    assert [f.path for f in listing] == ["/mods/a.jar", "/world/datapacks/d.zip"]


def test_a_server_without_world_datapacks_lists_only_mods() -> None:
    panel = StatefulPanel({"/mods/a.jar": b"a"})
    servers = PterodactylService(cast(Any, panel), *(cast(Any, None) for _ in range(5)))
    assert [f.path for f in asyncio.run(servers._listing("1a2b", "/mods"))] == ["/mods/a.jar"]


# Un servidor nuevo puede no tener `world/` ni `world/datapacks`: la actualización las crea antes de mover
# nada, y crear una que ya existe no es un error (Wings hace un mkdir -p). Si el mover fallara después de sacar
# los mods viejos, el punto de control del swap no quedaría guardado y el rollback A no tendría con qué volver.


def spied(panel: StatefulPanel) -> list[str]:
    """The directories the code lists, in order."""
    listed: list[str] = []
    real = panel.server_files

    async def spy(server_id: str, directory: str, **kw: Any) -> Any:
        listed.append(directory)
        return await real(server_id, directory, **kw)
    panel.server_files = spy  # type: ignore[method-assign]
    return listed


def test_the_swap_makes_the_world_datapacks_folder_before_moving_anything() -> None:
    panel = StatefulPanel({"/mods/old.jar": b"old", "/mods.staging/j1/d.zip": b"zip"})
    plan = {"remove": ["/mods/old.jar"], "install": [install_item(entry("D", "d.zip", "datapack"))]}
    asyncio.run(service(panel)._swap(JOB, "1a2b", plan, Ops(dry_run=False)))
    assert "/world/datapacks/d.zip" in panel.files
    made = [i for i, w in enumerate(panel.writes) if w in ("mkdir /world", "mkdir /world/datapacks")]
    first_move = next(i for i, w in enumerate(panel.writes) if w.startswith("rename"))
    assert len(made) == 2 and max(made) < first_move


def test_the_swap_with_an_existing_world_datapacks_folder_still_works() -> None:
    panel = StatefulPanel({"/world/datapacks/kept.zip": b"k", "/mods.staging/j1/d.zip": b"zip"})
    plan = {"remove": [], "install": [install_item(entry("D", "d.zip", "datapack"))]}
    asyncio.run(service(panel)._swap(JOB, "1a2b", plan, Ops(dry_run=False)))
    assert {"/world/datapacks/kept.zip", "/world/datapacks/d.zip"} <= set(panel.files)


def test_a_swap_of_mods_only_makes_no_world_folder_nor_lists_it() -> None:
    panel = StatefulPanel({"/mods.staging/j1/a.jar": b"jar"})
    listed = spied(panel)
    plan = {"remove": [], "install": [install_item(entry("A", "a.jar"))]}
    asyncio.run(service(panel)._swap(JOB, "1a2b", plan, Ops(dry_run=False)))
    assert not any("world" in w for w in panel.writes) and "/mods/a.jar" in panel.files
    assert "/world/datapacks" not in listed


def test_a_swap_of_datapacks_only_does_not_list_mods() -> None:
    # Nit of the review: /mods is listed only when a file goes there or leaves it.
    panel = StatefulPanel({"/mods.staging/j1/d.zip": b"zip"})
    listed = spied(panel)
    plan = {"remove": [], "install": [install_item(entry("D", "d.zip", "datapack"))]}
    asyncio.run(service(panel)._swap(JOB, "1a2b", plan, Ops(dry_run=False)))
    assert "/mods" not in listed and "/world/datapacks/d.zip" in panel.files


def test_a_dry_run_logs_the_world_folders_it_would_make() -> None:
    panel = StatefulPanel({})
    plan = {"remove": [], "install": [install_item(entry("D", "d.zip", "datapack"))]}
    ops = Ops(dry_run=True)
    asyncio.run(service(panel)._swap(JOB, "1a2b", plan, ops))
    assert "mkdir /world" in ops.log and "mkdir /world/datapacks" in ops.log and panel.writes == []


def test_the_scan_lists_a_jar_datapack_in_world_datapacks_and_a_zip_in_mods() -> None:
    # A datapack whose file is a .jar goes to world/datapacks too, so the scan lists it there; and a .zip
    # in mods/ (0.4.1 put datapacks there) is listed, so the comparison reports it.  # privacy-allow: versión propia del proyecto (d-7985ee-05e5f5)
    panel = StatefulPanel({"/mods/a.jar": b"a", "/mods/d.zip": b"d", "/world/datapacks/j.jar": b"j"})
    servers = PterodactylService(cast(Any, panel), *(cast(Any, None) for _ in range(5)))
    listing = asyncio.run(servers._listing("1a2b", "/mods"))
    assert [f.path for f in listing] == ["/mods/a.jar", "/mods/d.zip", "/world/datapacks/j.jar"]


# Solo los archivos de los proyectos del bundle frenan una actualización o se mueven (0.4.2): lo demás que el  # privacy-allow: versión propia del proyecto (d-7985ee-05e5f5)
# escaneo ve en `world/datapacks`, y todo `.zip` de mods/ que no es del bundle, antes de 0.4.2 ni se listaba, y  # privacy-allow: versión propia del proyecto (d-7985ee-05e5f5)
# una actualización pasaba. Sigue pasando, y no se toca.


def found(path: str, project: Optional[str], status: ScanStatus = "identified") -> ScanFile:
    name = path.rsplit("/", 1)[-1]
    return ScanFile(path=path, size=3, modified_at=datetime(2026, 12, 1, tzinfo=timezone.utc), status=status,
                    sha1=name, sha512=name * 2, project_id=project, version_id=f"old-{project}" if project else None)


def preflight(files: list[ScanFile], entries: list[LockEntry], projects: list[str]) -> dict[str, Any]:
    bundle = SimpleNamespace(id="b1", name="pack", projects=[SimpleNamespace(project_id=p) for p in projects],
                             local_files=[], claimed_files=[])
    build = SimpleNamespace(number=2, lock=SimpleNamespace(entries=entries), local_files=[])

    async def bundle_get(bundle_id: str) -> Any:
        return bundle

    async def build_get(bundle_id: str, number: int) -> Any:
        return build

    async def scan(server_id: str, **kw: Any) -> Any:
        return SimpleNamespace(files=files)
    updates = service(StatefulPanel({}))
    updates.modpackDB = cast(Any, SimpleNamespace(bundle_get=bundle_get, build_get=build_get))
    updates.servers = cast(Any, SimpleNamespace(scan=scan))
    job = cast(Any, SimpleNamespace(id="j1", payload={"build": 2}))
    server = cast(Any, SimpleNamespace(id="s1", name="Survival", bundle_id="b1", identifier="1a2b"))
    return asyncio.run(updates._preflight(job, server, dry_run=False))


def test_an_update_is_not_blocked_by_a_zip_in_mods_modrinth_does_not_know_nor_by_a_foreign_one() -> None:
    files = [found("/mods/a.jar", "A"), found("/mods/stray.zip", None, "unknown"),
             found("/mods/big.zip", None, "too_large"), found("/mods/other.zip", "F")]
    plan = preflight(files, [entry("A", "a.jar")], ["A"])
    assert plan["remove"] == ["/mods/a.jar"]


def test_an_update_is_not_blocked_by_a_foreign_datapack_in_the_world_and_does_not_move_it() -> None:
    files = [found("/mods/a.jar", "A"), found("/world/datapacks/terralith.zip", "T"),
             found("/world/datapacks/recipes.zip", None, "unknown")]
    plan = preflight(files, [entry("A", "a.jar")], ["A"])
    assert plan["remove"] == ["/mods/a.jar"]


def test_an_update_moves_a_datapack_of_the_bundle_left_in_mods_to_mods_old() -> None:
    plan = preflight([found("/mods/d.zip", "D")], [entry("D", "d.zip", "datapack")], ["D"])
    assert plan["remove"] == ["/mods/d.zip"] and [i["folder"] for i in plan["install"]] == ["world/datapacks"]
    panel = StatefulPanel({"/mods/d.zip": b"old", "/mods.staging/j1/d.zip": b"new"})
    asyncio.run(service(panel)._swap(JOB, "1a2b", plan, Ops(dry_run=False)))
    assert "/mods.old/j1/d.zip" in panel.files and "/world/datapacks/d.zip" in panel.files
    assert "/mods/d.zip" not in panel.files


def test_an_unknown_jar_in_mods_still_blocks_an_update() -> None:
    with pytest.raises(JobFailed):
        preflight([found("/mods/a.jar", "A"), found("/mods/hand.jar", None, "unknown")], [entry("A", "a.jar")], ["A"])
