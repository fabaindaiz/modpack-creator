"""Un datapack del build va al mundo, no a mods/ (i-7985ee-95f006, d-7985ee-af0efd opción 1).

Fabric no carga un `.zip` desde mods/: el datapack va a `world/datapacks`, la misma carpeta que le da
el .mrpack (d-7985ee-94848e), y el escaneo lo busca ahí. Sin MongoDB: el panel falso con estado y los
pasos de la actualización que mueven archivos.
"""
import asyncio
from types import SimpleNamespace
from typing import Any, cast

from src.library.resolution import CandidateFile, LockEntry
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
