"""`/v1` answers its errors in English, and the panel still reads them in Spanish (T6 of
`docs/superpowers/plans/2026-12-07-api-ia-p2.md`; d-7985ee-9352c3, d-7985ee-de70c6).

Every message a service, a library or a `/v1` route raises reaches a `/v1` client as `detail`, or as `Job.error` of
the job it follows. Here no such message reads as Spanish; `src/web/messages.py` gives the panel the Spanish of each
one. The data in a body (`Problem.detail`, `LockEntry.reason`, the progress labels) stays in Spanish: it is not an
error (d-7985ee-de70c6)."""
import re
from pathlib import Path

import pytest

from src.web.messages import in_catalog, job_error_text, looks_spanish, translate
from tests.test_redesign_copy import error_messages

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [*sorted((ROOT / "src/services").glob("*.py")), *sorted((ROOT / "src/library").rglob("*.py")),
           *sorted((ROOT / "src/routers/v1").glob("*.py")), ROOT / "src/exceptions.py"]
SPANISH_LETTERS = re.compile(r"[áéíóúñ¿¡«»]", re.I)

# Messages that may stay in Spanish, by file: this list only shrinks.
STILL_SPANISH: dict[str, set[str]] = {}


def reads_spanish(message: str) -> bool:
    return looks_spanish(message) or SPANISH_LETTERS.search(message) is not None


def spanish_messages() -> dict[str, list[str]]:
    found: dict[str, list[str]] = {}
    for path in SOURCES:
        name = str(path.relative_to(ROOT))
        messages = [message for message in error_messages(path.read_text(encoding="utf-8"))
                    if reads_spanish(message) and message not in STILL_SPANISH.get(name, set())]
        if messages:
            found[name] = messages
    return found


def test_no_error_reaching_v1_reads_as_spanish():
    assert spanish_messages() == {}


def test_the_error_texts_kept_as_constants_are_english():
    from src.exceptions import BRIDGE_PENDING, CatalogPending

    pending = CatalogPending(job=None)
    assert not reads_spanish(BRIDGE_PENDING) and in_catalog(BRIDGE_PENDING)
    assert not reads_spanish(str(pending.detail)) and in_catalog(str(pending.detail))


# Each message T6 turned into English, as it reaches the panel, and the Spanish the panel showed before: the same
# words. One pair per converted message, so each one has its catalog entry.
PANEL_SAME: list[tuple[str, str]] = [
    # c: src/exceptions.py
    ("Preparing the Modrinth catalog for this modpack: it resolves by itself when it finishes.",
     "Preparando el catálogo de Modrinth para este modpack: se resuelve solo al terminar."),
    ("Looking up in Modrinth how this mod runs through the bridge: add it again when that finishes.",
     "Buscando en Modrinth cómo corre este mod con el puente: agrégalo de nuevo cuando termine."),
    # c: src/services/modpack.py
    ("This lock cannot be frozen: the resolution did not finish",
     "No se puede congelar este lock: la resolución no terminó"),
    ("This lock cannot be frozen: P3: whether it goes on the server is not decided yet",
     "No se puede congelar este lock: P3: falta decidir si va en el servidor"),
    # d-7985ee-dc3f20: the mod by its title, which may hold spaces and an apostrophe.
    ("This lock cannot be frozen: Xaero's Minimap: whether it goes on the server is not decided yet",
     "No se puede congelar este lock: Xaero's Minimap: falta decidir si va en el servidor"),
    ("This lock cannot be frozen: sin versión para 1.21.1",
     "No se puede congelar este lock: sin versión para 1.21.1"),
    ("A normal build is already in progress: wait for it to finish to build an unapproved one.",
     "Ya hay un build normal en curso: espera a que termine para construir uno sin aprobar."),
    ("An unapproved build is already in progress: wait for it to finish to build a normal one.",
     "Ya hay un build sin aprobar en curso: espera a que termine para construir uno normal."),
    ("The pinned version of that mod changed in the meantime; try again",
     "La versión fijada de ese mod cambió mientras tanto; vuelve a intentarlo"),
    ("Downgrade: JEI 19.57 → 19.51. Build 7 uses 19.57, published later. Downgrading a mod can break worlds and configs.",
     "Baja de versión: JEI 19.57 → 19.51. El build 7 usa 19.57, publicada después. "
     "Bajar un mod puede romper mundos y configs."),
    ("Downgrade: JEI 19.57 → 19.51. Server Survival uses 19.57, published later. "
     "Downgrading a mod can break worlds and configs.",
     "Baja de versión: JEI 19.57 → 19.51. El servidor «Survival» usa 19.57, publicada después. "
     "Bajar un mod puede romper mundos y configs."),
    ("Downgrade: JEI 19.57 → 19.51. Build 7 and server Survival use 19.57, published later. "
     "Downgrading a mod can break worlds and configs.",
     "Baja de versión: JEI 19.57 → 19.51. El build 7 y el servidor «Survival» usan 19.57, publicada después. "
     "Bajar un mod puede romper mundos y configs."),
    ("'name' cannot be empty", "'name' no puede quedar vacío"),
    ("'AANobbMI' is not a Modrinth project id", "'AANobbMI' no es un id de proyecto de Modrinth"),
    ("'kilt' is not a bridge for neoforge", "'kilt' no es un puente para neoforge"),
    ("There is no decision to save", "No hay ninguna decisión que guardar"),
    ("Too many decisions at once (at most 500)", "Demasiadas decisiones de una vez (máximo 500)"),
    ("'a.b' is not a Modrinth id", "'a.b' no es un id de Modrinth"),
    ("a.b is not a Modrinth id", "«a.b» no es un id de Modrinth"),
    ("That mod has no pinned version with origins", "Ese mod no tiene una versión fijada con orígenes"),
    ("That mod has no pack origin version", "Ese mod no tiene la versión de origen «versión del modpack»"),
    ("That mod has no admin origin version", "Ese mod no tiene la versión de origen «elegida a mano»"),
    ("That mod has no server origin version", "Ese mod no tiene la versión de origen «servidor»"),
    ("That mod has no resolution origin version", "Ese mod no tiene la versión de origen «resolución»"),
    ("That project is neither in the modpack nor one of its dependencies",
     "Ese proyecto no está en el modpack ni es una de sus dependencias"),
    ("The version does not belong to that project", "La versión no es de ese proyecto"),
    ("That version changes the mod's way (native or through the bridge): that is done by moving the mod to native or "
     "back to the bridge, which asks to confirm",
     "Esa versión cambia la vía del mod (nativa o por el puente): eso se hace con «Pasar a nativa» "
     "o «Volver al puente», que piden confirmación"),
    ("That mod is already installed in its native version: it does not go back to the bridge "
     "(that would be another change of way)",
     "Ese mod ya está instalado en su versión nativa: no vuelve al puente (sería otro cambio de vía)"),
    ("Only beta or alpha can be accepted for a mod", "Solo se puede aceptar beta o alpha para un mod"),
    ("With Connector, Fabric API is replaced by Forgified Fabric API: add that one instead",
     "Con Connector, Fabric API se reemplaza por Forgified Fabric API: agrega ese en su lugar"),
    ("Modrinth does not know the mod NOPE", "Modrinth no conoce el mod «NOPE»"),
    ("You can refresh again in 30 s", "Se puede volver a actualizar en 30 s"),
    ("A build with no one who asked for it is not made: it would not appear in the audit",
     "Un build sin quién lo pidió no se crea: no quedaría en la auditoría"),
    ("Build 2 is not approved: approve it first.", "El build 2 está sin aprobar: apruébalo primero."),
    ("Approve the build before marking it stable.", "Aprueba el build antes de marcarlo estable."),
    ("Scan the server before comparing", "Escanea el servidor antes de comparar"),
    ("FabricMod: through the bridge → native (neoforge). Changing a mod's way does not always work: its config or the "
     "world's data may not carry over. Simulate on a server before installing. "
     "To do it anyway, repeat with confirm_via=true.",
     "FabricMod: vía el puente → nativa (neoforge). Cambiar de vía no siempre funciona: la configuración o los datos "
     "del mundo pueden no pasar. Simula en un servidor antes de instalar. Para hacerlo igual, repite con confirm_via=true."),
    ("FabricMod: native → through the bridge. Changing a mod's way does not always work: its config or the "
     "world's data may not carry over. Simulate on a server before installing. "
     "To do it anyway, repeat with confirm_via=true.",
     "FabricMod: nativa → vía el puente. Cambiar de vía no siempre funciona: la configuración o los datos "
     "del mundo pueden no pasar. Simula en un servidor antes de instalar. Para hacerlo igual, repite con confirm_via=true."),
    ("FabricMod: through Connector → native (neoforge). Changing a mod's way does not always work: its config or the "
     "world's data may not carry over. Simulate on a server before installing. "
     "To do it anyway, repeat with confirm_via=true.",
     "FabricMod: vía Connector → nativa (neoforge). Cambiar de vía no siempre funciona: la configuración o los datos "
     "del mundo pueden no pasar. Simula en un servidor antes de instalar. Para hacerlo igual, repite con confirm_via=true."),
    ("FabricMod: native → through Connector. Changing a mod's way does not always work: its config or the "
     "world's data may not carry over. Simulate on a server before installing. "
     "To do it anyway, repeat with confirm_via=true.",
     "FabricMod: nativa → vía Connector. Cambiar de vía no siempre funciona: la configuración o los datos "
     "del mundo pueden no pasar. Simula en un servidor antes de instalar. Para hacerlo igual, repite con confirm_via=true."),
    # b: src/services/knowledge.py
    ("The entry changed meanwhile; open it again", "La entrada cambió mientras tanto; vuelve a abrirla"),
    ("There is already an entry for these mods: i7", "Ya hay una entrada para estos mods: i7"),
    ("One of the notes is not from this modpack", "Una de las notas no es de este modpack"),
    ("An incompatibility is between two different mods", "Una incompatibilidad es entre dos mods distintos"),
    ("Version v-P1 is not from this mod", "La versión v-P1 no es de este mod"),
    ("fixed_in must come after broken_from", "«Arreglado en» tiene que ser posterior a «Rota desde»"),
    ("Write in one line what happens", "Escribe en una línea qué pasa"),
    ("Only the person who marked a suspicion, or an operator, widens it; a confirmed entry, only an operator",
     "Solo quien la marcó o un operador amplía una sospecha; una confirmada, un operador"),
    ("Only an operator edits a confirmed entry or another person's", "Solo un operador edita una entrada confirmada o ajena"),
    ("Only the person who marked a suspicion withdraws it", "Solo quien la marcó retira una sospecha"),
    ("It is no longer a suspicion: an operator decides it", "Ya no es una sospecha: la decide un operador"),
    # b: src/services/notes.py
    ("The note changed meanwhile; open it again", "La nota cambió mientras tanto; vuelve a abrirla"),
    ("That key already belongs to another note: open the form again",
     "Esa clave ya es de otra nota: vuelve a abrir el formulario"),
    ("A note is on a build or on a mod's version", "Una nota es de un build o de la versión de un mod"),
    ("Build 7 is not from this modpack", "El build 7 no es de este modpack"),
    ("That server is not linked to this modpack", "Ese servidor no está vinculado a este modpack"),
    ("Only the note's author edits it", "Solo quien escribió la nota la edita"),
    ("Only an operator archives another person's note", "Solo un operador archiva la nota de otra persona"),
    # b: src/services/pterodactyl.py
    ("The modpack was created and linked to this server, but importing its mods failed. Try the import again.",
     "El modpack quedó creado y vinculado a este servidor, pero la importación de sus mods falló. "
     "Vuelve a intentarlo con «Importar»."),
    ("Could not link: another operator linked a modpack to this server while this one was being created. "
     "The modpack 'Survival' that was just created was deleted. Reload the page.",
     "No se pudo vincular: otro operador vinculó un modpack a este servidor mientras se creaba este. "
     "El modpack «Survival» que se acababa de crear se borró. Vuelve a cargar la página."),
    ("Could not link: another operator linked a modpack to this server while this one was being created. "
     "The modpack 'Survival' that was just created could not be deleted: delete it by hand. Reload the page.",
     "No se pudo vincular: otro operador vinculó un modpack a este servidor mientras se creaba este. "
     "El modpack «Survival» que se acababa de crear no se pudo borrar: bórralo a mano. Vuelve a cargar la página."),
    ("The server was deleted while its modpack was being created: nothing created was left",
     "El servidor se borró mientras se creaba su modpack: no quedó nada creado"),
    ("You can refresh again in 40 s", "Se puede volver a actualizar en 40 s"),
    ("That server already has a modpack: change it from its page", "Ese servidor ya tiene un modpack: se cambia desde su página"),
    ("An import that no one asked for does not run: it would not be in the audit",
     "Una importación sin quién la pidió no se hace: no quedaría en la auditoría"),
    ("This server already has a modpack: reload the page", "Este servidor ya tiene modpack: vuelve a cargar la página"),
    # b: src/services/update.py
    ("The update was already undone by restoring the backup.", "La instalación ya se deshizo restaurando el respaldo."),
    ("It was already undone by going back to the previous build: only restoring the backup is left.",
     "Ya se deshizo volviendo al build anterior: solo queda restaurar el respaldo."),
    ("import the server: the modpack does not explain /mods/ajeno.jar; create a new build: the modpack already "
     "includes them and the build does not: /mods/hecho-a-mano.jar",
     "importa el servidor: el modpack no explica /mods/ajeno.jar; crea un build nuevo: el modpack ya lo incluye y el "
     "build no: /mods/hecho-a-mano.jar"),
    ("import the server: the modpack does not explain /mods/ajeno.jar", "importa el servidor: el modpack no explica /mods/ajeno.jar"),
    ("create a new build: the modpack already includes them and the build does not: /mods/hecho-a-mano.jar",
     "crea un build nuevo: el modpack ya lo incluye y el build no: /mods/hecho-a-mano.jar"),
    # b: src/services/diagnostics.py
    ("The diagnostics days are 1, 7, 30", "Los días del diagnóstico son 1, 7, 30"),
    # b: src/services/update_check.py
    ("This modpack has no build yet: create one to search for updates.",
     "Este modpack todavía no tiene build: crea uno para poder buscar actualizaciones."),
    ("This modpack only has unapproved builds (1, 2): approve one to search for updates.",
     "Este modpack solo tiene builds sin aprobar (1, 2): aprueba uno para poder buscar actualizaciones."),
    ("There is already a check running for this modpack", "Ya hay una revisión en curso para este modpack"),
    # b: src/services/api_keys.py
    ("The API key that asked for this job is no longer valid: it was revoked, expired or deleted, or API keys are "
     "turned off. Nothing was done.",
     "La clave de API que pidió este trabajo ya no vale: fue revocada, caducó o se borró, o las claves de API "
     "están apagadas. No se hizo nada."),
    # b: src/library/api/utils.py
    ("Too many requests to Modrinth: try again in 30 s", "Demasiadas consultas a Modrinth: intenta en 30 s"),
    # a: the archives an import reads
    ("The file is larger than 50 MiB", "El archivo pesa más de 50 MiB"),
    ("The file has more than 10000 entries", "El archivo tiene más de 10000 entradas"),
    ("'mods/link.jar' is a symbolic link", "«mods/link.jar» es un enlace simbólico"),
    ("'../evil.jar' lies outside the pack", "«../evil.jar» queda fuera del pack"),
    ("'../evil.jar' lies outside the instance", "«../evil.jar» queda fuera de la instancia"),
    ("The unpacked file is too large", "El archivo descomprimido es demasiado grande"),
    ("modrinth.index.json is too large", "modrinth.index.json es demasiado grande"),
    ("manifest.json is not valid JSON", "manifest.json no es JSON válido"),
    ("modrinth.index.json is not a JSON object", "modrinth.index.json no es un objeto JSON"),
    ("The file is not a CurseForge zip: it is not a zip", "El archivo no es un zip de CurseForge: no es un zip"),
    ("The file is not a CurseForge zip: the zip is damaged", "El archivo no es un zip de CurseForge: el zip está dañado"),
    ("The file is not a CurseForge zip: it is missing manifest.json",
     "El archivo no es un zip de CurseForge: le falta manifest.json"),
    ("The file is not a .mrpack: it is not a zip", "El archivo no es un .mrpack: no es un zip"),
    ("The file is not a .mrpack: the zip is damaged", "El archivo no es un .mrpack: el zip está dañado"),
    ("The file is not a .mrpack: it is missing modrinth.index.json",
     "El archivo no es un .mrpack: le falta modrinth.index.json"),
    ("The file is not a Prism zip: it is not a zip", "El archivo no es un zip de Prism: no es un zip"),
    ("The file is not a Prism zip: the zip is damaged", "El archivo no es un zip de Prism: el zip está dañado"),
    ("The file is not a Prism zip: it is missing instance.cfg", "El archivo no es un zip de Prism: le falta instance.cfg"),
    ("manifestType must be minecraftModpack", "manifestType debe ser minecraftModpack"),
    ("manifestVersion must be 1", "manifestVersion debe ser 1"),
    ("manifest.json must give the Minecraft version and a primary loader",
     "manifest.json debe decir la versión de Minecraft y un loader primario"),
    ("files must be a list of integer projectID and fileID", "files debe ser una lista de projectID y fileID enteros"),
    ("The loader 'liteloader' is not fabric, quilt, forge or neoforge",
     "El loader «liteloader» no es fabric, quilt, forge ni neoforge"),
    ("formatVersion must be 1", "formatVersion debe ser 1"),
    ("game must be minecraft", "game debe ser minecraft"),
    ("The dependencies do not give the minecraft version", "Las dependencias no dicen la versión de minecraft"),
    ("The modpack must ask for exactly one loader: fabric, quilt, forge or neoforge",
     "El modpack debe pedir exactamente un loader: fabric, quilt, forge o neoforge"),
    ("files must be a list", "files debe ser una lista"),
    ("Each entry of files must be an object", "Cada entrada de files debe ser un objeto"),
    ("mods/sodium.jar: sha1 and sha512 are missing", "mods/sodium.jar: faltan sha1 y sha512"),
    ("mmc-pack.json has no components", "mmc-pack.json no tiene componentes"),
    ("mmc-pack.json must give the Minecraft version and a single loader",
     "mmc-pack.json debe decir la versión de Minecraft y un solo loader"),
    # a: src/services/modpack_import.py
    ("This installation has no CurseForge key: export the modpack as a .mrpack from Prism.",
     "Esta instalación no tiene clave de CurseForge: exporta el modpack como .mrpack desde Prism."),
    ("CurseForge did not answer for the code; export it as a .zip",
     "CurseForge no respondió al código; expórtalo como .zip"),
    ("The uploaded file is no longer on the server (it restarted before reading it): upload it again",
     "El archivo subido ya no está en el servidor (se reinició antes de leerlo): súbelo de nuevo"),
    ("Enter the CurseForge profile code", "Escribe el código de perfil de CurseForge"),
    ("An import no one asked for is not run: it would be missing from the audit log",
     "Una importación sin quién la pidió no se hace: no quedaría en la auditoría"),
    ("Fabulously Optimized has no version 9.9.9", "Fabulously Optimized no tiene la versión «9.9.9»"),
    ("Fabulously Optimized has no published version", "Fabulously Optimized no tiene ninguna versión publicada"),
    ("Modrinth does not know nope", "Modrinth no conoce «nope»"),
    ("Sodium is not a modpack", "Sodium no es un modpack"),
    ("That version has no .mrpack", "Esa versión no tiene un .mrpack"),
    ("The file is not on cdn.modrinth.com: it is not downloaded", "El archivo no está en cdn.modrinth.com: no se descarga"),
    ("The downloaded file does not match the one Modrinth publishes",
     "El archivo descargado no coincide con el que publica Modrinth"),
    ("The file is for 1.21.1 with fabric; this modpack is 1.20.1 with fabric. Nothing was changed.",
     "El archivo es para 1.21.1 con fabric; este modpack es 1.20.1 con fabric. No se cambió nada."),
    ("That address is not from Modrinth: use the address of a modpack on modrinth.com",
     "Esa dirección no es de Modrinth: usa la de un modpack de modrinth.com"),
    ("Enter the URL, slug or id of a Modrinth modpack", "Escribe la URL, el slug o el id de un modpack de Modrinth"),
    # a: src/routers/v1/modpack.py
    ("The file is missing (field 'archivo')", "Falta el archivo (campo «archivo»)"),
]


@pytest.mark.parametrize("english, spanish", PANEL_SAME)
def test_the_panel_shows_the_spanish_it_showed_before(english, spanish):
    assert translate(english)[0] == spanish
    assert job_error_text(english)[0] == spanish


def test_a_job_error_stored_in_spanish_before_t6_still_shows():
    stored = "ValueError: El archivo no es un .mrpack: no es un zip"
    assert job_error_text(stored)[0] == "El archivo no es un .mrpack: no es un zip"


@pytest.mark.parametrize("stored, spanish", [
    ("ValueError: manifest.json is not valid JSON", "manifest.json no es JSON válido"),
    ("MrpackError: The file is not a .mrpack: it is not a zip", "El archivo no es un .mrpack: no es un zip"),
    ("KeyError: foo has no version 1.2", "foo no tiene la versión «1.2»"),
])
def test_a_stored_error_with_its_type_is_translated_without_the_type(stored, spanish):
    """Review of 2026-12-07: a catalog entry that begins with `(.+)` must not swallow the exception's type."""
    assert job_error_text(stored)[0] == spanish
