"""The panel's catalog of service errors (F2 task 2; spec P9, P10, P19; d-7985ee-9352c3).

A service raises in English: /v1 answers with that text and scripts read it. The panel translates it
at its edge, here: each entry is an English pattern and the Spanish text a person reads, with what
happened and what to do. `{0}`, `{1}` are the pattern's captured data. The English original is never
lost: it goes to the notice's «Ver detalle», next to the request id.

A pattern matches the whole message (`fullmatch`), so a message that only begins like an entry is not
half translated. A message the catalog does not know reads as `GENERIC` when it looks English, and
passes as it is when it looks Spanish.
"""
import re
from typing import Optional

GENERIC = "No se pudo completar la acción."

# What a failed start check (`CheckFailed` in src/services/update.py) says, as a clause of a sentence
# about the server. The check never reaches the panel alone: an update or an undo wraps it.
CHECKS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"it did not reach running"), "no llegó a quedar en marcha"),
    (re.compile(r"it went \w+"), "dejó de estar en marcha"),
    (re.compile(r"it restarted"), "se reinició solo"),
]

_WAIT_AND_RETRY = "Espera a que termine y vuelve a intentarlo."
_TELL_MAINTAINER = "Avísale a quien mantiene el panel."
_NOTHING_INSTALLED = "así que no se instaló nada."

MESSAGES: list[tuple[re.Pattern[str], str]] = [
    # Roles and access.
    (re.compile(r"This action requires the operator role"),
     "Esto lo hace un operador. Pídele a uno que lo haga, o que te dé el rol."),
    (re.compile(r"User '(.+)' is not allowed to use this API"),
     "La cuenta {0} no tiene acceso al panel. Pídele al dueño que la agregue a un grupo permitido."),
    (re.compile(r"Pterodactyl is read-only here: set PTERODACTYL_WRITES to 'enabled' to write"),
     "El panel solo lee Pterodactyl y no cambia los servidores. Para permitirlo, pídele al dueño que ponga "
     "PTERODACTYL_WRITES en «enabled»."),

    # What is no longer there (src/database).
    (re.compile(r"Bundle '(.+)' not found"),
     "No se encontró el modpack. Puede que lo hayan borrado: vuelve a la lista de modpacks."),
    (re.compile(r"Job '(.+)' not found"),
     "No se encontró el trabajo. Puede que ya no exista: revisa la lista de actividad."),
    (re.compile(r"Issue '(.+)' not found"),
     "No se encontró esa entrada de conocimiento. Vuelve a la lista de conocimiento."),
    (re.compile(r"Note '(.+)' not found"),
     "No se encontró la nota. Puede que la hayan borrado: recarga la página."),
    (re.compile(r"Server '(.+)' not found"),
     "No se encontró el servidor. Recarga la lista de servidores."),
    (re.compile(r"Audit event '(.+)' not found"),
     "No se encontró ese registro de actividad. Vuelve a la lista de actividad."),
    (re.compile(r"Project with ID '(.+)' not found"),
     "El catálogo no tiene el proyecto {0}. Búscalo de nuevo por su nombre."),
    (re.compile(r"Version with ID '(.+)' not found"),
     "El catálogo no tiene la versión {0}. Busca el mod de nuevo para ver sus versiones."),
    (re.compile(r"User with id '(.+)' not found"),
     "No se encontró tu cuenta. Cierra la sesión y vuelve a entrar."),
    (re.compile(r"'(.+)' is not a page cursor"),
     "El enlace a la página siguiente no es válido. Vuelve a la primera página de la lista."),

    # Modpacks and builds.
    (re.compile(r"Bundle '(.+)' has no build"),
     "El modpack aún no tiene builds. Crea uno y vuelve a intentarlo."),
    (re.compile(r"Bundle '(.+)' has no build to compare with"),
     "El modpack aún no tiene un build con el que comparar. Crea uno y vuelve a intentarlo."),
    (re.compile(r"Bundle '(.+)' has no build (\d+)"),
     "El modpack no tiene el build {1}. Recarga la página para ver sus builds."),
    (re.compile(r"Bundle '(.+)' has no rule for '(.+)'"),
     "El modpack no tiene una regla para {1}. Recarga la página para ver sus reglas."),
    (re.compile(r"Bundle '(.+)' has no project '(.+)'"),
     "El modpack no incluye el proyecto {1}. Recarga la página para ver sus mods."),
    (re.compile(r"Only a build's name and star are written after it is made, not (.+)"),
     "De un build ya creado solo se cambian el nombre y la estrella. Para cambiar lo demás, crea un build nuevo."),
    (re.compile(r"Modrinth has no project (.+)"),
     "Modrinth no tiene el proyecto {0}. Revisa el nombre o el enlace y vuelve a intentarlo."),
    (re.compile(r"Build (.+) has no (.+) version: set the bundle's loader_version and create a new build"),
     "El build {0} no tiene versión de {1}. Elige la versión del loader en el modpack y crea un build nuevo."),
    (re.compile(r"Build (.+) does not make a valid \.mrpack: (.+)"),
     "No se pudo armar el .mrpack del build {0}. Crea un build nuevo; si vuelve a pasar, mira el detalle."),
    (re.compile(r"Game versions Modrinth does not list: (.+)"),
     "Modrinth no conoce estas versiones de Minecraft: {0}. Elige una versión de la lista."),

    # Servers.
    (re.compile(r"Server '(.+)' is not linked to a bundle"),
     "El servidor no está asociado a un modpack. Asócialo desde su página y vuelve a intentarlo."),
    (re.compile(r"Server '(.+)' is not linked to a bundle: link it before importing"),
     "El servidor no está asociado a un modpack. Asócialo antes de importarlo."),
    (re.compile(r"Server '(.+)' is not linked to a bundle: name one, or link it"),
     "El servidor no está asociado a un modpack. Elige uno, o asocia el servidor primero."),
    (re.compile(r"Server '(.+)' has no scan of (.+)"),
     "El servidor aún no tiene un escaneo de {1}. Escanéalo y vuelve a intentarlo."),
    (re.compile(r"The latest scan has no hashed file (.+)"),
     "El último escaneo no tiene el archivo {0}. Escanea el servidor de nuevo."),

    # Imports and simulations.
    (re.compile(r"Job '(.+)' is not an import"),
     "Ese trabajo no es una importación. Vuelve a importar el modpack."),
    (re.compile(r"Job '(.+)' is not a finished dry run"),
     "Esa simulación no ha terminado, o no es una simulación. Espera a que termine, o simula de nuevo."),

    # Installing a build on a server, and undoing it.
    (re.compile(r"There is already an active job for (.+)"),
     "Ya hay un trabajo en curso para esto. " + _WAIT_AND_RETRY),
    (re.compile(r"mode must be A or B"),
     "Elige una de las dos opciones: «Volver al build anterior» o «Restaurar el respaldo»."),
    (re.compile(r"Job '(.+)' is not a failed update of server '(.+)'"),
     "Esa instalación no falló en este servidor: no hay nada que deshacer. Recarga la página para ver su estado."),
    (re.compile(r"Job '(.+)' was a dry run: it changed nothing to roll back"),
     "Eso fue una simulación: no cambió nada, así que no hay nada que deshacer."),
    (re.compile(r"Job '(.+)' is not the latest update of server '(.+)': a later real update superseded it"),
     "Después hubo otra instalación en este servidor, y solo se puede deshacer la última. Recarga la página."),
    (re.compile(r"The update never reached its (.+) step: nothing to roll back with (.+)"),
     "La instalación no llegó al paso que la opción {1} deshace: con ella no hay nada que deshacer. "
     "Prueba con la otra opción."),
    (re.compile(r"the server is not linked to a bundle"),
     "El servidor no está asociado a un modpack. Asócialo y vuelve a instalar."),
    (re.compile(r"the server is busy \(status (.+)\)"),
     "El servidor está ocupado con otra tarea en Pterodactyl. " + _WAIT_AND_RETRY),
    (re.compile(r"no backup slot left \((\d+) of (\d+)\)"),
     "El servidor ya usa {0} de {1} respaldos. Borra uno en Pterodactyl y vuelve a intentarlo."),
    (re.compile(r"(.+) has no file from an allowed domain"),
     "{0} no tiene un archivo de un sitio permitido. Fija otra versión, o quítalo del modpack."),
    (re.compile(r"new jars would overwrite files that stay: (.+)"),
     "Los archivos nuevos pisarían otros que se quedan en el servidor: {0}. Quita esos archivos del servidor "
     "o del modpack, y vuelve a instalar."),
    (re.compile(r"(.+) downloaded from Modrinth does not match the build: no se actualizó"),
     "{0} llegó de Modrinth distinto de lo que el build espera, " + _NOTHING_INSTALLED
     + " Crea un build nuevo y vuelve a instalar."),
    (re.compile(r"(.+) has no sha512 or size in the build: no se actualizó"),
     "El build no tiene con qué verificar {0}, " + _NOTHING_INSTALLED + " Crea un build nuevo y vuelve a instalar."),
    (re.compile(r"staging does not hold what was uploaded: (.+)"),
     "Estos archivos no quedaron bien subidos: {0}. El servidor sigue como estaba; vuelve a instalar."),
    (re.compile(r"the staging folder no longer holds (.+): no se actualizó"),
     "La carpeta temporal ya no tiene {0}, " + _NOTHING_INSTALLED + " Vuelve a instalar."),
    (re.compile(r"the backup did not finish in time"),
     "El respaldo no terminó a tiempo, y el servidor volvió a arrancar sin cambios. Vuelve a intentarlo más tarde."),
    (re.compile(r"the backup failed"),
     "El respaldo falló, y el servidor volvió a arrancar sin cambios. Vuelve a intentarlo más tarde."),
    (re.compile(r"the server did not stop, not even killed: a person has to look at it"),
     "El servidor no se detuvo, ni siquiera forzándolo. Revísalo en Pterodactyl antes de volver a intentarlo."),
    (re.compile(r"the restore did not finish in time: a person has to look at it"),
     "Restaurar el respaldo no terminó a tiempo. Revisa el servidor en Pterodactyl antes de seguir."),
    *[(re.compile(check.pattern), f"El servidor {clause}. Revisa su consola en Pterodactyl.")
      for check, clause in CHECKS],
    *[(re.compile(rf"{check.pattern}: server stopped, waiting for rollback A or B"),
       f"Después de instalar, el servidor {clause} y quedó detenido. Elige «Volver al build anterior» "
       f"o «Restaurar el respaldo».")
      for check, clause in CHECKS],
    *[(re.compile(rf"rollback (A|B): {check.pattern}"),
       f"Después de deshacer con la opción {{0}}, el servidor {clause} y quedó detenido. "
       f"Revisa su consola en Pterodactyl.")
      for check, clause in CHECKS],

    # The daily search for updates.
    (re.compile(r"UPDATE_CHECK_AT must be HH:MM, 00:00 to 23:59 \(got (.+)\)"),
     "La hora para buscar actualizaciones no es válida ({0}). Pídele al dueño que ponga en UPDATE_CHECK_AT "
     "una hora entre 00:00 y 23:59."),
    (re.compile(r"UPDATE_CHECK_TZ is not a known time zone \(got (.+)\)"),
     "La zona horaria {0} no existe. Pídele al dueño que ponga en UPDATE_CHECK_TZ una como America/Santiago."),

    # The job runner and the activity record: they should not happen.
    (re.compile(r"job (.+) is no longer (.+)'s"),
     "Otro proceso tomó este trabajo. Sigue su avance en la lista de actividad."),
    (re.compile(r"no handler for (.+)"),
     "El panel no sabe hacer este tipo de trabajo. " + _TELL_MAINTAINER),
    (re.compile(r"the lease expired on the last attempt"),
     "El trabajo se cortó en su último intento. Vuelve a lanzarlo."),
    (re.compile(r"audit details must not hold '(.+)'"),
     "No se pudo guardar el registro de esta acción. " + _TELL_MAINTAINER),

    # The HTTP client (src/library/api/utils.py): an external service failed.
    (re.compile(r"Rate limited: (.*)"),
     "Un servicio externo pidió esperar. Vuelve a intentarlo en un minuto."),
    (re.compile(r"Request has failed with connection error: (.*)"),
     "Un servicio externo no respondió. Vuelve a intentarlo en un momento."),
    (re.compile(r"Request has failed with timeout error: (.*)"),
     "Un servicio externo tardó demasiado en responder. Vuelve a intentarlo en un momento."),
    (re.compile(r"Request has failed with status error (\d+): (.*)"),
     "Un servicio externo respondió con un error ({0}). Vuelve a intentarlo; si sigue, mira el detalle."),
    (re.compile(r"Request has failed with unhandled: (.*)"),
     "Falló una consulta a un servicio externo. Vuelve a intentarlo; si sigue, mira el detalle."),
]

# The words that tell English from Spanish; «no» and «a» are both, so they count for neither.
_ENGLISH_WORDS = frozenset({"the", "is", "has", "not", "requires", "must", "cannot", "to", "of", "an", "does",
                            "did", "found", "was", "were", "be", "been", "with", "for", "and", "or", "in", "on",
                            "this", "that", "failed", "limit", "limited"})
_SPANISH_WORDS = frozenset({"el", "la", "los", "las", "de", "del", "que", "se", "en", "un", "una", "por", "con",
                            "para", "es", "y", "o", "sin", "al", "lo", "su", "sus", "ya", "hay", "falta", "elige"})
_SPANISH_LETTERS = re.compile(r"[áéíóúüñ¿¡«»]")
_WORD = re.compile(r"[a-záéíóúüñ]+")
# A job's stored error starts with the exception's type, and an HTTPException's text with its status
# (src/services/jobs.py: `f"{type(error).__name__}: {error}"`).
_TYPE_PREFIX = re.compile(r"(?:[A-Z][\w.]*: )?(?:\d{3}: )?")


def _scores(text: str) -> tuple[int, int]:
    words = _WORD.findall(text.lower())
    english = sum(word in _ENGLISH_WORDS for word in words)
    spanish = sum(word in _SPANISH_WORDS for word in words) + len(_SPANISH_LETTERS.findall(text))
    return english, spanish


def looks_english(text: str) -> bool:
    """More English words than Spanish ones; or, with nothing Spanish at all, two ASCII words or more
    («Rate limited»)."""
    english, spanish = _scores(text)
    return english > spanish or (spanish == 0 and text.isascii() and len(_WORD.findall(text.lower())) >= 2)


def looks_spanish(text: str) -> bool:
    english, spanish = _scores(text)
    return spanish > english


def _lookup(text: str) -> Optional[str]:
    candidate = text[:-1] if text.endswith(".") else text
    for pattern, spanish in MESSAGES:
        if (match := pattern.fullmatch(candidate)) is not None:
            return spanish.format(*match.groups())
    return None


def in_catalog(message: str) -> bool:
    """Whether a message as a raise writes it, its holes as `{}`, has an entry (tests/test_redesign_copy.py)."""
    return _lookup(message.replace("{}", "1")) is not None


def translate(detail: str) -> tuple[str, Optional[str]]:
    """(The text the panel shows, the English original for «Ver detalle» or None). An unknown English
    message is `GENERIC` with its original; a Spanish one passes as it is, without a detail."""
    text = (detail or "").strip()
    if not text:
        return GENERIC, None
    if (spanish := _lookup(text)) is not None:
        return spanish, text
    if looks_english(text):
        return GENERIC, text
    return text, None


def job_error_text(error: str) -> tuple[str, str]:
    """A job's stored error as the panel shows it: (text, detail). The exception's type and status go;
    the stored error stays whole as the detail, empty when it is the text itself. What is left of an
    unexpected exception passes only when it reads as Spanish."""
    stored = (error or "").strip()
    prefix = _TYPE_PREFIX.match(stored)
    bare = stored[prefix.end():] if prefix else stored
    if not bare:
        return GENERIC, stored
    if (spanish := _lookup(bare)) is not None:
        text = spanish
    elif bare != stored:
        text = bare if looks_spanish(bare) else GENERIC
    else:
        text = translate(bare)[0]
    return text, "" if text == stored else stored


# The setting that holds each service's credential (.env.default).
CREDENTIALS = {"Pterodactyl": "PTERODACTYL_TOKEN", "Modrinth": "MODRINTH_TOKEN", "CurseForge": "CURSEFORGE_API_KEY"}


def upstream_text(service: str, status: int) -> str:
    """What the person reads when `service` failed with `status`, saying what to do: a rejected
    credential names the key to check (i-7985ee-b3f343)."""
    if status == 404:
        text = f"{service} no encontró lo pedido. Recarga la página: puede que ya no exista."
    elif status in (401, 403):
        key = CREDENTIALS.get(service)
        where = f"la clave {key}" if key else "su clave"
        text = (f"{service} rechazó la credencial del panel. Revisa {where} en la configuración del panel, "
                f"o pídele al dueño que lo haga.")
    elif status in (502, 504):
        text = f"{service} no respondió; intenta de nuevo."
    else:
        text = f"{service} respondió con un error ({status}). Vuelve a intentarlo; si sigue, mira el detalle."
    return text[:1].upper() + text[1:]
