"""Qué tiene un servidor, sin escribir en él (i-7985ee-43df2f, opción 1; i-7985ee-4364a3).

Funciones puras: qué jars hay que bajar y hashear, y cómo se compara lo instalado con un build.
Pterodactyl no da hashes (pterodactyl/panel#4894): un jar se identifica por su sha1, y solo se
vuelve a bajar si cambió su ruta, tamaño o fecha, como hace la Modrinth App.
"""
from datetime import datetime, timedelta, timezone
from typing import Any

from src.library.scan import (DATAPACK_DIRECTORY, SCANNED_SUFFIXES, ListedFile, ScanFile, Unexplained, compare,
                              drift_message, plan_scan, unexplained)

T0 = datetime(2026, 9, 1, tzinfo=timezone.utc)
LIMIT = 1000


def listed(name: str, size: int = 10, days: int = 0) -> ListedFile:
    return ListedFile(path=f"/mods/{name}", size=size, modified_at=T0 + timedelta(days=days))


def scanned(name: str, size: int = 10, days: int = 0, **fields: Any) -> ScanFile:
    base: dict[str, Any] = {"path": f"/mods/{name}", "size": size, "modified_at": T0 + timedelta(days=days),
                            "sha1": name, "sha512": name * 2, "status": "identified",
                            "project_id": f"p-{name}", "version_id": f"v-{name}"}
    base.update(fields)
    return ScanFile(**base)


# Qué bajar.


def test_a_first_scan_hashes_every_jar() -> None:
    kept, to_hash, too_large = plan_scan([listed("a.jar"), listed("b.jar")], [], full=False, max_bytes=LIMIT)
    assert (kept, [f.path for f in to_hash], too_large) == ([], ["/mods/a.jar", "/mods/b.jar"], [])


def test_an_unchanged_jar_keeps_its_hash_and_a_changed_one_is_hashed_again() -> None:
    previous = [scanned("same.jar"), scanned("resized.jar"), scanned("touched.jar")]
    now = [listed("same.jar"), listed("resized.jar", size=11), listed("touched.jar", days=1), listed("new.jar")]
    kept, to_hash, _ = plan_scan(now, previous, full=False, max_bytes=LIMIT)
    assert [f.path for f in kept] == ["/mods/same.jar"]
    assert [f.path for f in to_hash] == ["/mods/resized.jar", "/mods/touched.jar", "/mods/new.jar"]


def test_a_full_scan_hashes_everything_again() -> None:
    """Restaurar un backup conserva la fecha vieja: la caché por fecha no lo ve
    (tarjeta derived-copy-goes-stale-silently), así que un escaneo completo no confía en ella."""
    kept, to_hash, _ = plan_scan([listed("same.jar")], [scanned("same.jar")], full=True, max_bytes=LIMIT)
    assert (kept, [f.path for f in to_hash]) == ([], ["/mods/same.jar"])


def test_a_jar_past_the_size_limit_is_not_downloaded() -> None:
    """Un jar del servidor no es confiable: se hashea, nunca se carga, y no se baja sin límite
    (tarjeta untrusted-package-is-parsed-never-loaded)."""
    kept, to_hash, too_large = plan_scan([listed("huge.jar", size=LIMIT + 1)], [], full=False, max_bytes=LIMIT)
    assert (kept, to_hash) == ([], [])
    assert [(f.path, f.status) for f in too_large] == [("/mods/huge.jar", "too_large")]


def test_a_jar_that_was_unknown_keeps_its_hash_and_is_asked_about_again() -> None:
    """Modrinth puede conocer mañana un jar que hoy no: se le vuelve a preguntar, con el hash que
    ya se tiene, sin bajarlo de nuevo."""
    unknown = scanned("mystery.jar", status="unknown", project_id=None, version_id=None)
    kept, to_hash, _ = plan_scan([listed("mystery.jar")], [unknown], full=False, max_bytes=LIMIT)
    assert to_hash == []
    assert [(f.path, f.status, f.sha1) for f in kept] == [("/mods/mystery.jar", "unknown", "mystery.jar")]


# Comparar con un build.


def lock_entry(project: str, version: str, server: str = "include") -> dict[str, Any]:
    return {"project_id": project, "version_id": version, "server": server}


def test_comparing_says_what_matches_differs_is_missing_extra_or_unknown() -> None:
    files = [scanned("a.jar", project_id="A", version_id="a1"),
             scanned("b.jar", project_id="B", version_id="b-old"),
             scanned("x.jar", project_id="X", version_id="x1"),
             scanned("hand.jar", status="unknown", project_id=None, version_id=None)]
    lock = [lock_entry("A", "a1"), lock_entry("B", "b-new"), lock_entry("C", "c1"),
            lock_entry("client-only", "z1", server="exclude")]
    result = compare(files, lock)
    assert [f.path for f in result.matching] == ["/mods/a.jar"]
    assert [(f.path, e.version_id) for f, e in result.different_version] == [("/mods/b.jar", "b-new")]
    assert [e.project_id for e in result.missing] == ["C"]
    assert [f.path for f in result.extra] == ["/mods/x.jar"]
    assert [f.path for f in result.unknown] == ["/mods/hand.jar"]
    assert not result.in_sync


def test_an_extra_the_build_keeps_off_the_server_is_client_only_and_expected_carries_its_number() -> None:
    files = [scanned("menu.jar", project_id="M", version_id="m1"), scanned("x.jar", project_id="X", version_id="x1"),
             scanned("b.jar", project_id="B", version_id="b-old")]
    lock = [lock_entry("M", "m1", server="exclude"), {**lock_entry("B", "b-new"), "version_number": "2.0.1"}]
    result = compare(files, lock)
    assert [f.path for f in result.extra] == ["/mods/menu.jar", "/mods/x.jar"]
    assert result.client_only == ["M"]
    assert [e.version_number for _, e in result.different_version] == ["2.0.1"]


def test_unexplained_jars_split_into_what_the_pack_has_and_what_it_does_not() -> None:
    """F26: a jar the build does not explain is either in the pack already (a new build fixes it)
    or not (importing does). An extra of a mod of the pack is explained: a second copy, to remove."""
    from src.library.scan import unexplained

    files = [scanned("kept.jar", status="unknown", project_id=None, version_id=None, sha512="k" * 128),
             scanned("claimed.jar", status="unknown", project_id=None, version_id=None, sha512="c" * 128),
             scanned("stranger.jar", status="unknown", project_id=None, version_id=None, sha512="s" * 128),
             scanned("huge.jar", status="too_large", project_id=None, version_id=None, sha512=None),
             scanned("a.jar", project_id="A", version_id="a1"), scanned("a-copy.jar", project_id="A", version_id="a1"),
             scanned("x.jar", project_id="X", version_id="x1")]
    result = unexplained(compare(files, [lock_entry("A", "a1")]), bundle_projects={"A"},
                         kept_sha512s={"k" * 128, "c" * 128})
    assert result.in_pack == ["/mods/kept.jar", "/mods/claimed.jar"]
    assert result.foreign == ["/mods/stranger.jar", "/mods/huge.jar", "/mods/x.jar"]
    assert result.too_large == ["/mods/huge.jar"]  # unexplained, but importing only lists it
    nothing = unexplained(compare(files[4:6], [lock_entry("A", "a1")]), bundle_projects={"A"}, kept_sha512s=set())
    assert nothing.in_pack == [] and nothing.foreign == []


def test_a_second_copy_of_a_mod_is_extra() -> None:
    files = [scanned("a.jar", project_id="A", version_id="a1"), scanned("a-copy.jar", project_id="A", version_id="a1")]
    result = compare(files, [lock_entry("A", "a1")])
    assert [f.path for f in result.matching] == ["/mods/a.jar"]
    assert [f.path for f in result.extra] == ["/mods/a-copy.jar"]


def test_a_server_exactly_on_the_build_is_in_sync() -> None:
    assert compare([scanned("a.jar", project_id="A", version_id="a1")], [lock_entry("A", "a1")]).in_sync


def test_a_time_read_back_from_mongodb_is_the_same_key() -> None:
    """MongoDB devuelve las fechas sin zona y truncadas a milisegundos; el panel las manda con zona.
    Si la clave no las normaliza, ningún jar coincide y cada escaneo baja todo."""
    from_panel = ListedFile(path="/mods/a.jar", size=1, modified_at=datetime(2026, 9, 1, 12, 0, 0, 123456, tzinfo=timezone.utc))
    from_mongo = ListedFile(path="/mods/a.jar", size=1, modified_at=datetime(2026, 9, 1, 12, 0, 0, 123000))
    assert from_panel.key() == from_mongo.key()


# Archivos locales del bundle (d-7985ee-c8a15d): un jar que no está en Modrinth, registrado por su
# sha512, explica ese archivo en el servidor.


def test_a_local_file_of_the_build_explains_an_unknown_jar() -> None:
    from src.library.scan import LocalFile

    private = scanned("private.jar", status="unknown", project_id=None, version_id=None, sha512="p" * 128)
    stranger = scanned("stranger.jar", status="unknown", project_id=None, version_id=None, sha512="s" * 128)
    local = LocalFile(filename="private.jar", sha512="p" * 128, sha1="p" * 40, size=10)
    result = compare([private, stranger], [], local_files=[local])
    assert [f.path for f in result.local] == ["/mods/private.jar"]
    assert [f.path for f in result.unknown] == ["/mods/stranger.jar"]
    assert compare([private], [], local_files=[local]).in_sync


# T1 (docs/superpowers/plans/2026-10-09-pendientes.md): S4, S5 y el riesgo de U3.

T_CREATED = datetime(2026, 9, 1, tzinfo=timezone.utc)


def test_a_new_ctime_alone_keeps_the_cached_hash() -> None:
    # Wings chowns every file when the server boots (check_permissions_on_boot, on by default), and
    # chown changes the ctime: a ctime in the cache's key re-downloaded every jar after each restart
    # (code review, 2026-10-12). A restore is seen through the server's activity instead.
    before = ScanFile(path="/mods/a.jar", size=1, modified_at=T_CREATED, created_at=T_CREATED, status="identified", sha1="s")
    now = ListedFile(path="/mods/a.jar", size=1, modified_at=T_CREATED, created_at=T_CREATED + timedelta(days=3))
    kept, to_hash, _ = plan_scan([now], [before], full=False, max_bytes=100)
    assert [k.path for k in kept] == ["/mods/a.jar"] and to_hash == []


def test_a_seeded_jar_not_confirmed_yet_is_hashed_once_by_the_next_scan() -> None:
    # U3's risk (owner, 2026-10-12): what the update seeded by size is downloaded once later.
    before = ScanFile(path="/mods/a.jar", size=1, modified_at=T_CREATED, status="identified", sha1="s", confirmed=False)
    now = ListedFile(path="/mods/a.jar", size=1, modified_at=T_CREATED)
    kept, to_hash, _ = plan_scan([now], [before], full=False, max_bytes=100)
    assert kept == [] and to_hash == [now]


def test_a_kept_jar_keeps_its_metadata() -> None:
    from src.library.jarmeta import ModMetadata

    meta = ModMetadata(loader="fabric", mod_id="create", name="Create")
    before = ScanFile(path="/mods/a.jar", size=1, modified_at=T_CREATED, status="unknown", sha1="s",
                      metadata=meta, metadata_read=True)
    kept, _, _ = plan_scan([ListedFile(path="/mods/a.jar", size=1, modified_at=T_CREATED)], [before], False, 100)
    assert kept[0].metadata == meta and kept[0].metadata_read is True


# Los datapacks viven en el mundo, no en mods/ (i-7985ee-95f006, d-7985ee-af0efd opción 1): la misma
# carpeta que el .mrpack (d-7985ee-94848e).


def in_world(name: str, **fields: Any) -> ScanFile:
    return scanned(name, **{"path": f"/world/datapacks/{name}", **fields})


def datapack_entry(project: str, version: str) -> dict[str, Any]:
    return {**lock_entry(project, version), "project_type": "datapack"}


def test_a_datapack_in_world_datapacks_is_present_and_one_in_mods_is_not() -> None:
    lock = [datapack_entry("D", "d1"), lock_entry("A", "a1")]
    there = compare([in_world("d.zip", project_id="D", version_id="d1"),
                     scanned("a.jar", project_id="A", version_id="a1")], lock)
    # The jars of /mods are compared first.
    assert [f.path for f in there.matching] == ["/mods/a.jar", "/world/datapacks/d.zip"] and there.in_sync
    misplaced = compare([scanned("d.zip", project_id="D", version_id="d1"),
                         scanned("a.jar", project_id="A", version_id="a1")], lock)
    assert [e.project_id for e in misplaced.missing] == ["D"]
    assert [f.path for f in misplaced.extra] == ["/mods/d.zip"]  # the update moves it out of mods/


def test_a_mod_is_not_found_in_world_datapacks() -> None:
    result = compare([in_world("a.jar", project_id="A", version_id="a1")], [lock_entry("A", "a1")])
    assert [e.project_id for e in result.missing] == ["A"] and [f.path for f in result.extra] == ["/world/datapacks/a.jar"]


def test_a_datapack_of_the_bundle_the_build_dropped_is_extra_in_world_datapacks() -> None:
    # As a mod the build dropped: the update removes it (to mods.old), as it does with mods/.
    result = compare([in_world("old.zip", project_id="O", version_id="o1")], [], bundle_projects=["O"])
    assert [f.path for f in result.extra] == ["/world/datapacks/old.zip"] and result.untouched == []


def test_a_world_datapack_modrinth_does_not_know_is_left_untouched() -> None:
    # A hand-made datapack of the world is not the build's business: reported apart, never in the way of an
    # update, never removed (unknown files are reported, never guessed or deleted).
    own = in_world("recipes.zip", status="unknown", project_id=None, version_id=None, sha512="r" * 128)
    big = in_world("huge.zip", status="too_large", project_id=None, version_id=None, sha1=None, sha512=None)
    result = compare([own, big], [])
    assert result.unknown == [] and result.extra == [] and result.in_sync
    assert [f.path for f in result.untouched] == ["/world/datapacks/recipes.zip", "/world/datapacks/huge.zip"]
    assert unexplained(result, [], []) == Unexplained(in_pack=[], foreign=[], too_large=[])


def test_a_world_datapack_modrinth_knows_of_a_project_outside_the_bundle_is_left_untouched() -> None:
    # A world's datapack downloaded from Modrinth by hand: before 0.4.2 the scan never saw it, and an update  # privacy-allow: versión propia del proyecto (d-7985ee-05e5f5)
    # went through. It neither blocks nor moves.
    theirs = in_world("terralith.zip", project_id="T", version_id="t1")
    result = compare([theirs], [lock_entry("A", "a1")], bundle_projects=["A"])
    assert result.extra == [] and result.unknown == []
    assert [f.path for f in result.untouched] == ["/world/datapacks/terralith.zip"]
    assert unexplained(result, ["A"], []).foreign == []


def test_a_datapack_the_resolution_added_as_a_dependency_counts_as_the_builds() -> None:
    # A dependency is in the lock, not in the bundle's projects: its datapack is the build's own, not untouched.
    dep = in_world("dep.zip", project_id="DEP", version_id="d1")
    result = compare([dep], [lock_entry("TOP", "t1"), {**lock_entry("DEP", "d1"), "project_type": "datapack"}],
                     bundle_projects=["TOP"])
    assert result.untouched == [] and [e.project_id for e in result.missing] == ["TOP"]
    assert [f.path for f in result.matching] == ["/world/datapacks/dep.zip"]


def test_a_second_copy_of_a_dependency_datapack_is_extra_and_explained() -> None:
    # Two versions of a dependency the resolution added: the old one is the build's to move out, never foreign.
    dep, old = in_world("dep.zip", project_id="DEP", version_id="d1"), in_world("dep-old.zip", project_id="DEP", version_id="d0")
    result = compare([dep, old], [lock_entry("TOP", "t1"), {**lock_entry("DEP", "d1"), "project_type": "datapack"}],
                     bundle_projects=["TOP"])
    assert [f.path for f in result.extra] == ["/world/datapacks/dep-old.zip"]
    assert unexplained(result, ["TOP"], []).foreign == []


def test_a_client_only_dependency_datapack_on_the_server_is_left_untouched() -> None:
    # A dependency the build keeps off the server is not the server's to compare: it neither blocks nor moves.
    dep = in_world("dep.zip", project_id="DEP", version_id="d1")
    result = compare([dep], [lock_entry("TOP", "t1"), {**lock_entry("DEP", "d1", "exclude"), "project_type": "datapack"}],
                     bundle_projects=["TOP"])
    assert result.extra == [] and [f.path for f in result.untouched] == ["/world/datapacks/dep.zip"]
    assert unexplained(result, ["TOP"], []).foreign == []


def test_a_second_jar_of_a_dependency_in_mods_still_blocks_as_before() -> None:
    # The jars of /mods keep the rule they had before 0.4.2: an extra of a project outside the bundle blocks.  # privacy-allow: versión propia del proyecto (d-7985ee-05e5f5)
    dep, old = scanned("dep.jar", project_id="DEP", version_id="d1"), scanned("dep-old.jar", project_id="DEP", version_id="d0")
    result = compare([dep, old], [lock_entry("TOP", "t1"), lock_entry("DEP", "d1")], bundle_projects=["TOP"])
    assert [f.path for f in result.extra] == ["/mods/dep-old.jar"]
    assert unexplained(result, ["TOP"], []).foreign == ["/mods/dep-old.jar"]


def test_a_zip_of_a_mod_never_takes_its_jar_s_place_whatever_the_order() -> None:
    # The jars of /mods are compared first: a zip of the same mod read before its jar is the copy, not the jar.
    stray, jar = scanned("a.zip", project_id="A", version_id="a1"), scanned("a.jar", project_id="A", version_id="a1")
    result = compare([stray, jar], [lock_entry("A", "a1")], bundle_projects=["A"])
    assert [f.path for f in result.matching] == ["/mods/a.jar"] and [f.path for f in result.extra] == ["/mods/a.zip"]
    dep_zip, dep_jar = scanned("d.zip", project_id="D", version_id="d1"), scanned("d.jar", project_id="D", version_id="d1")
    result = compare([dep_zip, dep_jar], [lock_entry("T", "t1"), lock_entry("D", "d1")], bundle_projects=["T"])
    assert [f.path for f in result.matching] == ["/mods/d.jar"]
    assert unexplained(result, ["T"], []).foreign == []


def test_an_unknown_zip_in_mods_is_left_untouched_and_does_not_block() -> None:
    stray = scanned("stray.zip", status="unknown", project_id=None, version_id=None)
    big = scanned("big.zip", status="too_large", project_id=None, version_id=None, sha1=None, sha512=None)
    result = compare([stray, big], [])
    assert result.unknown == [] and result.extra == [] and result.in_sync
    assert [f.path for f in result.untouched] == ["/mods/stray.zip", "/mods/big.zip"]
    assert unexplained(result, [], []) == Unexplained(in_pack=[], foreign=[], too_large=[])


def test_a_zip_in_mods_of_a_project_outside_the_bundle_is_left_untouched_and_does_not_block() -> None:
    other = scanned("other.zip", project_id="F", version_id="f1")
    result = compare([other], [lock_entry("A", "a1")], bundle_projects=["A"])
    assert result.extra == [] and [f.path for f in result.untouched] == ["/mods/other.zip"]
    assert unexplained(result, ["A"], []).foreign == []


def test_a_datapack_of_the_bundle_the_build_dropped_left_in_mods_is_extra() -> None:
    # 0.4.1 put datapacks in mods/: one of the bundle the build no longer has is reported as extra, as a  # privacy-allow: versión propia del proyecto (d-7985ee-05e5f5)
    # dropped mod is, so the update moves it to mods.old.
    result = compare([scanned("gone.zip", project_id="G", version_id="g1")], [lock_entry("A", "a1")],
                     bundle_projects=["A", "G"])
    assert [f.path for f in result.extra] == ["/mods/gone.zip"] and result.untouched == []
    assert unexplained(result, ["A", "G"], []).foreign == []


def test_without_the_bundle_s_projects_what_the_build_puts_on_the_server_is_the_modpack_s() -> None:
    # A project the build keeps off the server (X) is not the server's to compare: untouched, like a foreign one.
    lock = [datapack_entry("D", "d1"), lock_entry("X", "x1", server="exclude")]
    result = compare([scanned("d.zip", project_id="D", version_id="d1"),
                      scanned("x.zip", project_id="X", version_id="x1"),
                      scanned("f.zip", project_id="F", version_id="f1")], lock)
    assert [f.path for f in result.extra] == ["/mods/d.zip"]
    assert [f.path for f in result.untouched] == ["/mods/x.zip", "/mods/f.zip"]


def test_an_unknown_jar_in_mods_still_blocks_and_a_foreign_one_too() -> None:
    hand = scanned("hand.jar", status="unknown", project_id=None, version_id=None)
    other = scanned("other.jar", project_id="F", version_id="f1")
    result = compare([hand, other], [lock_entry("A", "a1")], bundle_projects=["A"])
    assert [f.path for f in result.unknown] == ["/mods/hand.jar"] and [f.path for f in result.extra] == ["/mods/other.jar"]
    assert result.untouched == []
    assert unexplained(result, ["A"], []).foreign == ["/mods/hand.jar", "/mods/other.jar"]


def test_the_drift_message_does_not_change_with_the_untouched_files() -> None:
    # The scan job notifies whenever the message changes: a file the update never touches is no news.
    untouched = [in_world("recipes.zip", status="unknown", project_id=None, version_id=None),
                 in_world("terralith.zip", project_id="T", version_id="t1"),
                 scanned("stray.zip", status="unknown", project_id=None, version_id=None)]
    for lock in ([], [lock_entry("A", "a1")]):
        assert drift_message("Survival", "pack", 3, compare(untouched, lock)) \
            == drift_message("Survival", "pack", 3, compare([], lock))


def test_the_servers_comparison_shows_the_untouched_files_apart() -> None:
    from src.web import templates
    own = in_world("recipes.zip", status="unknown", project_id=None, version_id=None)
    theirs = in_world("terralith.zip", project_id="T", version_id="t1")
    stray = scanned("stray.zip", status="unknown", project_id=None, version_id=None)
    html = templates.env.get_template("servers/_compare.html").render(
        comparison=compare([own, theirs, stray], []), titles={"T": "Terralith"}, versions={}, build_number=3)
    assert html.count('data-category="untouched"') == 3 and "/world/datapacks/recipes.zip" in html
    assert "Del mundo" in html and "Datapack propio del mundo: no es del build y la actualización no lo toca" in html
    assert "Terralith" in html and "/mods/stray.zip" in html
    assert "Sin tocar" in html and "Archivo .zip en mods: no es del build y la actualización no lo toca" in html
    assert 'data-category="unknown"' not in html and "El servidor coincide con el build 3." in html


def test_the_scan_lists_in_the_datapacks_folder_what_the_update_puts_there() -> None:
    # Whatever a datapack's file is called, the update puts it in world/datapacks; the scan lists those types.
    assert {".zip", ".jar"} <= set(SCANNED_SUFFIXES[DATAPACK_DIRECTORY]) and ".zip" in SCANNED_SUFFIXES["/mods"]
