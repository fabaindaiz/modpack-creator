"""The panel's catalog of service errors (F2 task 2; spec P9, P10, P19; d-7985ee-9352c3).

A service raises in English: /v1 answers with that text and scripts read it. The panel translates it
at its edge, here: each entry is an English pattern and the Spanish text a person reads, saying what
the English says and nothing more (owner, 2026-12-01). `{0}`, `{1}` are the pattern's captured data.
The English original is never lost: it goes to the notice's «Ver detalle», next to the request id.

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
    (re.compile(r"it restarted"), "se reinició"),
]

_NOTHING_INSTALLED = "no se instaló nada."
_PERSON_LOOKS = "alguien tiene que revisarlo."

MESSAGES: list[tuple[re.Pattern[str], str]] = [
    # Roles and access.
    (re.compile(r"This action requires the operator role"),
     "Esta acción requiere el rol de operador."),
    (re.compile(r"User '(.+)' is not allowed to use this API"),
     "La cuenta {0} no tiene acceso al panel."),
    (re.compile(r"Pterodactyl is read-only here: set PTERODACTYL_WRITES to 'enabled' to write"),
     "Aquí Pterodactyl es de solo lectura: pon PTERODACTYL_WRITES en «enabled» para escribir."),

    # API keys (d-7985ee-36a9c9; API keys task 3, texts not yet seen by the owner).
    (re.compile(r"API keys are turned off here: set API_KEYS to enabled to use them"),
     "Aquí las claves de API están apagadas: pon API_KEYS en «enabled» para usarlas."),
    (re.compile(r"An API key cannot create, revoke or delete API keys: use the panel"),
     "Una clave de API no crea, revoca ni borra claves: hazlo desde el panel."),
    (re.compile(r"Creating an API key needs a login from the last 10 minutes: log in again"),
     "Para crear una clave de API hay que haber iniciado sesión hace menos de 10 minutos: vuelve a iniciar sesión."),
    (re.compile(r"You have 10 API keys, revoked and expired ones included: delete one to create another"),
     "Ya tienes 10 claves de API, contando las revocadas y las caducadas: borra una para crear otra."),
    (re.compile(r"Only a revoked or expired API key can be deleted: revoke it first"),
     "Solo se borra una clave de API revocada o caducada: revócala primero."),
    (re.compile(r"Only an operator manages the API key of another person"),
     "Solo un operador gestiona la clave de API de otra persona."),
    (re.compile(r"Only an operator sees every API key"), "Solo un operador ve todas las claves de API."),
    (re.compile(r"API key (.+) not found"), "No se encontró la clave de API."),
    (re.compile(r"Choose either a number of days or a date for the key to expire"),
     "Elige en cuántos días caduca la clave o una fecha, no las dos cosas."),
    (re.compile(r"An API key expires in 7, 30, 90 or 365 days"),
     "Una clave de API caduca en 7, 30, 90 o 365 días."),
    (re.compile(r"An API key expires after today and within a year"),
     "Una clave de API caduca después de hoy y antes de un año."),
    (re.compile(r"An API key needs a name of 1 to (\d+) characters"),
     "La clave de API necesita un nombre de 1 a {0} caracteres."),
    (re.compile(r"Invalid API key"), "La clave de API no es válida."),
    # API keys task 8 (not yet seen by the owner): an import a key queued fails on what a key may not do; the panel
    # reads the job's error, and «Ver detalle» keeps the English with what it would have removed.
    (re.compile(r"An API key cannot (.+): do it in the panel"),
     "Una clave de API no puede hacer esto: hazlo desde el panel."),
    (re.compile(r"Too many requests with this API key: at most (\d+) a minute; try again in (\d+) s"),
     "Demasiadas peticiones con esta clave de API: como mucho {0} por minuto; intenta en {1} s."),

    # What is no longer there (src/database).
    (re.compile(r"Bundle '(.+)' not found"), "No se encontró el modpack."),
    (re.compile(r"Job '(.+)' not found"), "No se encontró el trabajo."),
    (re.compile(r"Issue '(.+)' not found"), "No se encontró la entrada de conocimiento."),
    (re.compile(r"Note '(.+)' not found"), "No se encontró la nota."),
    (re.compile(r"Server '(.+)' not found"), "No se encontró el servidor."),
    (re.compile(r"Audit event '(.+)' not found"), "No se encontró el registro de actividad."),
    (re.compile(r"Project with ID '(.+)' not found"), "No se encontró el proyecto {0}."),
    (re.compile(r"Version with ID '(.+)' not found"), "No se encontró la versión {0}."),
    (re.compile(r"User with id '(.+)' not found"), "No se encontró la cuenta."),
    (re.compile(r"'(.+)' is not a page cursor"), "El enlace de la página no es válido."),

    # Modpacks and builds.
    (re.compile(r"Bundle '(.+)' has no build"), "El modpack no tiene builds."),
    (re.compile(r"Bundle '(.+)' has no build to compare with"),
     "El modpack no tiene un build con el que comparar."),
    (re.compile(r"Bundle '(.+)' has no build (\d+)"), "El modpack no tiene el build {1}."),
    (re.compile(r"Bundle '(.+)' has no rule for '(.+)'"), "El modpack no tiene una regla para {1}."),
    (re.compile(r"Bundle '(.+)' has no project '(.+)'"), "El modpack no tiene el proyecto {1}."),
    (re.compile(r"Only a build's name and star can change after it is made, not (.+)"),
     "De un build ya creado solo se pueden cambiar el nombre y la estrella."),
    (re.compile(r"Modrinth has no project (.+)"), "Modrinth no tiene el proyecto {0}."),
    (re.compile(r"No replacement rule for project '(.+)'"),
     "No hay una regla de reemplazo para el proyecto {0}."),
    (re.compile(r"Build (.+) has no (.+) version: set the bundle's loader_version and create a new build"),
     "El build {0} no tiene versión de {1}: elige la versión del loader en el modpack y crea un build nuevo."),
    (re.compile(r"Build (.+) does not produce a valid \.mrpack: (.+)"),
     "El build {0} no genera un .mrpack válido."),
    (re.compile(r"Modrinth does not list these game versions: (.+)"),
     "Modrinth no tiene estas versiones de Minecraft: {0}."),
    # Alias: the same error as main worded it before F2 (a stored job error outlives the deploy).
    (re.compile(r"Game versions Modrinth does not list: (.+)"),
     "Modrinth no tiene estas versiones de Minecraft: {0}."),

    # Servers.
    (re.compile(r"Server '(.+)' is not linked to a bundle"), "El servidor no está asociado a un modpack."),
    (re.compile(r"Server '(.+)' is not linked to a bundle: link it before importing"),
     "El servidor no está asociado a un modpack: asócialo antes de importar."),
    (re.compile(r"Server '(.+)' is not linked to a bundle: name one, or link it"),
     "El servidor no está asociado a un modpack: elige uno, o asócialo."),
    (re.compile(r"Server '(.+)' has no scan of (.+)"), "El servidor no tiene un escaneo de {1}."),
    (re.compile(r"The latest scan has no hash for file (.+)"),
     "El último escaneo no tiene la huella del archivo {0}."),

    # Imports and simulations.
    (re.compile(r"Job '(.+)' is not an import"), "Ese trabajo no es una importación."),
    (re.compile(r"Job '(.+)' is not a finished dry run"), "Ese trabajo no es una simulación terminada."),

    # Installing a build on a server, and undoing it.
    (re.compile(r"There is already an active job for (.+)"), "Ya hay un trabajo en curso para esto."),
    (re.compile(r"mode must be A or B"),
     "Elige «Volver al build anterior» o «Restaurar el respaldo»."),
    (re.compile(r"Job '(.+)' is not a failed update of server '(.+)'"),
     "Ese trabajo no es una instalación fallida de este servidor."),
    (re.compile(r"Job '(.+)' was a dry run: it changed nothing to roll back"),
     "Eso fue una simulación: no cambió nada que deshacer."),
    (re.compile(r"Job '(.+)' is not the latest update of server '(.+)': a later real update superseded it"),
     "Esa no es la última instalación del servidor: otra posterior la reemplazó."),
    (re.compile(r"The update never reached its swap step: nothing to roll back with A"),
     "La instalación no llegó a ese paso: no hay nada que deshacer volviendo al build anterior."),
    (re.compile(r"The update never reached its backup step: nothing to roll back with B"),
     "La instalación no llegó a ese paso: no hay nada que deshacer restaurando el respaldo."),
    (re.compile(r"The update never reached its (.+) step: nothing to roll back with (.+)"),
     "La instalación no llegó a ese paso: no hay nada que deshacer."),
    (re.compile(r"the server is not linked to a bundle"), "El servidor no está asociado a un modpack."),
    (re.compile(r"the server is busy \(status (.+)\)"), "El servidor está ocupado (estado {0})."),
    (re.compile(r"no backup slot left \((\d+) of (\d+)\)"), "No quedan respaldos libres ({0} de {1})."),
    (re.compile(r"(.+) has no file from an allowed domain"), "{0} no tiene un archivo de un sitio permitido."),
    (re.compile(r"new jars would overwrite files that stay: (.+)"),
     "Los archivos nuevos pisarían archivos que se quedan: {0}."),
    (re.compile(r"(.+) downloaded from Modrinth does not match the build: nothing was installed"),
     "{0} descargado de Modrinth no coincide con el build: " + _NOTHING_INSTALLED),
    (re.compile(r"(.+) has no sha512 or size in the build: nothing was installed"),
     "{0} no tiene huella ni tamaño en el build: " + _NOTHING_INSTALLED),
    (re.compile(r"staging does not hold what was uploaded: (.+)"),
     "La carpeta temporal no tiene lo que se subió: {0}."),
    (re.compile(r"the staging folder no longer holds (.+): nothing was installed"),
     "La carpeta temporal ya no tiene {0}: " + _NOTHING_INSTALLED),
    (re.compile(r"the backup did not finish in time"), "El respaldo no terminó a tiempo."),
    (re.compile(r"the backup failed"), "El respaldo falló."),
    (re.compile(r"the server did not stop, not even when killed: a person has to look at it"),
     "El servidor no se detuvo, ni siquiera forzándolo: " + _PERSON_LOOKS),
    (re.compile(r"the restore did not finish in time: a person has to look at it"),
     "Restaurar el respaldo no terminó a tiempo: " + _PERSON_LOOKS),
    # Aliases: the same errors as main worded them before F2. A job's error is stored when it fails, so the
    # ones written before the deploy read the same Spanish as their new form.
    (re.compile(r"(.+) downloaded from Modrinth does not match the build: no se actualizó"),
     "{0} descargado de Modrinth no coincide con el build: " + _NOTHING_INSTALLED),
    (re.compile(r"(.+) has no sha512 or size in the build: no se actualizó"),
     "{0} no tiene huella ni tamaño en el build: " + _NOTHING_INSTALLED),
    (re.compile(r"the staging folder no longer holds (.+): no se actualizó"),
     "La carpeta temporal ya no tiene {0}: " + _NOTHING_INSTALLED),
    (re.compile(r"the server did not stop, not even killed: a person has to look at it"),
     "El servidor no se detuvo, ni siquiera forzándolo: " + _PERSON_LOOKS),
    *[(re.compile(check.pattern), f"El servidor {clause}.") for check, clause in CHECKS],
    *[(re.compile(rf"{check.pattern}: server stopped, waiting for rollback A or B"),
       f"El servidor {clause}: quedó detenido, esperando «Volver al build anterior» o «Restaurar el respaldo».")
      for check, clause in CHECKS],
    # A check the list above does not know: the same sentence without its clause.
    (re.compile(r"(.+): server stopped, waiting for rollback A or B"),
     "El servidor quedó detenido, esperando «Volver al build anterior» o «Restaurar el respaldo»."),
    # The undo named by its action, as the panel's buttons name it (owner, 2026-12-02).
    *[(re.compile(rf"rollback {mode}: {check.pattern}"), f"Al {action}, el servidor {clause}.")
      for mode, action in (("A", "volver al build anterior"), ("B", "restaurar el respaldo"))
      for check, clause in CHECKS],

    # The daily search for updates.
    (re.compile(r"UPDATE_CHECK_AT must be HH:MM, 00:00 to 23:59 \(got (.+)\)"),
     "UPDATE_CHECK_AT debe ser HH:MM, de 00:00 a 23:59 (tiene {0})."),
    (re.compile(r"UPDATE_CHECK_TZ is not a known time zone \(got (.+)\)"),
     "UPDATE_CHECK_TZ no es una zona horaria conocida (tiene {0})."),

    # The job runner and the activity record: they should not happen.
    (re.compile(r"job (.+) is no longer held by (.+)"), "Otro proceso tomó este trabajo."),
    # Alias: the same lease error as main worded it before F2 (a stored job error outlives the deploy).
    (re.compile(r"job (.+) is no longer (.+)'s"), "Otro proceso tomó este trabajo."),
    (re.compile(r"no handler for (.+)"), "El panel no sabe hacer este tipo de trabajo."),
    (re.compile(r"the lease expired on the last attempt"), "El trabajo se cortó en su último intento."),
    (re.compile(r"audit details must not hold '(.+)'"),
     "El registro de actividad no puede guardar ese dato."),

    # The HTTP client (src/library/api/utils.py): an external service failed.
    (re.compile(r"Rate limited: (.*)"), "Un servicio externo limitó las consultas."),
    (re.compile(r"Request has failed with connection error: (.*)"),
     "Falló la conexión con un servicio externo."),
    (re.compile(r"Request has failed with timeout error: (.*)"),
     "Un servicio externo tardó demasiado en responder."),
    (re.compile(r"Request has failed with status error (\d+): (.*)"),
     "Un servicio externo respondió con un error ({0})."),
    (re.compile(r"Request has failed with an unhandled error: (.*)"),
     "Falló una consulta a un servicio externo."),
    # Alias: the same error as main worded it before F2 (a stored job error outlives the deploy).
    (re.compile(r"Request has failed with unhandled: (.*)"),
     "Falló una consulta a un servicio externo."),
]

# The words that tell English from Spanish; «no» and «a» are both, so they count for neither.
_ENGLISH_WORDS = frozenset({"the", "is", "has", "not", "requires", "must", "cannot", "to", "of", "an", "does",
                            "did", "found", "was", "were", "be", "been", "with", "for", "and", "or", "in", "on",
                            "this", "that", "failed", "limit", "limited", "never", "while", "refused",
                            "denied", "forbidden", "unauthorized", "invalid", "missing", "unknown", "timeout",
                            "server", "request", "requests", "connection", "rate", "too", "many"})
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
    """More English words than Spanish ones. English needs that evidence: a message with neither
    («Ese modpack no existe») is not English, and passes as it is (review I-2)."""
    english, spanish = _scores(text)
    return english > spanish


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


def upstream_text(service: str, status: int) -> str:
    """What the person reads when `service` failed with `status`: what happened, nothing added
    (owner, 2026-12-01)."""
    if status == 404:
        text = f"{service} no encontró lo pedido."
    elif status in (401, 403):
        text = f"{service} rechazó la credencial del panel."
    elif status in (502, 504):
        text = f"{service} no respondió; intenta de nuevo."
    else:
        text = f"{service} respondió con un error ({status})."
    return text[:1].upper() + text[1:]
