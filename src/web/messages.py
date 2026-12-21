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
    (re.compile(r"The API key that asked for this job no longer holds the operator role: it was revoked, expired "
                r"or deleted, its owner is no longer an operator, or API keys are turned off\. Nothing was done\."),
     "La clave de API que pidió este trabajo ya no es de operador: la revocaron, caducó o se borró, su dueño ya no es "
     "operador, o las claves de API están apagadas. No se hizo nada."),
    (re.compile(r"Only an operator can create an operator API key"),
     "Solo un operador puede crear una clave de operador."),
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
    (re.compile(r"That is not a request id: copy it from the error or its X-Request-ID"),
     "Eso no es un identificador de petición: cópialo del aviso de error."),
    (re.compile(r"Nothing is recorded under request id (.+): events are kept (\d+) days, and a request the app did not "
                r"see has none"),
     "No hay nada guardado con ese identificador: los eventos se guardan 30 días, y una petición que no llegó al "
     "panel no tiene ninguno."),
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

    # T6 (docs/superpowers/plans/2026-12-07-api-ia-p2.md; d-7985ee-de70c6, the English approved in d-7985ee-0c2dea): the
    # errors /v1 now answers in English, each with the Spanish the panel showed before. Order matters: a
    # specific entry before the generic one that would also match it.
    # c: src/exceptions.py
    (re.compile(r"Preparing the Modrinth catalog for this modpack: it resolves by itself when it finishes"),
     "Preparando el catálogo de Modrinth para este modpack: se resuelve solo al terminar."),
    (re.compile(r"Looking up in Modrinth how this mod runs through the bridge: add it again when that finishes"),
     "Buscando en Modrinth cómo corre este mod con el puente: agrégalo de nuevo cuando termine."),
    # c: src/services/modpack.py
    # A blocked build: its reasons are the lock's problems (Problem.detail, Spanish data) or these two; the last
    # entry passes the problems as they are. Several undecided mods, or a mix, keep their English pieces.
    (re.compile(r"This lock cannot be frozen: the resolution did not finish"),
     "No se puede congelar este lock: la resolución no terminó"),
    (re.compile(r"This lock cannot be frozen: ([^;]+): whether it goes on the server is not decided yet"),
     "No se puede congelar este lock: {0}: falta decidir si va en el servidor"),
    (re.compile(r"This lock cannot be frozen: (.+)"), "No se puede congelar este lock: {0}"),
    (re.compile(r"A normal build is already in progress: wait for it to finish to build an unapproved one"),
     "Ya hay un build normal en curso: espera a que termine para construir uno sin aprobar."),
    (re.compile(r"An unapproved build is already in progress: wait for it to finish to build a normal one"),
     "Ya hay un build sin aprobar en curso: espera a que termine para construir uno normal."),
    (re.compile(r"The pinned version of that mod changed in the meantime; try again"),
     "La versión fijada de ese mod cambió mientras tanto; vuelve a intentarlo"),
    # A step back (PinDowngrade.text), as a session reads it without the hint; the panel itself asks with its dialog.
    (re.compile(r"Downgrade: (.+) (\S+) → (\S+)\. Build (\S+) uses \2, published later\. "
                r"Downgrading a mod can break worlds and configs"),
     "Baja de versión: {0} {1} → {2}. El build {3} usa {1}, publicada después. "
     "Bajar un mod puede romper mundos y configs."),
    (re.compile(r"Downgrade: (.+) (\S+) → (\S+)\. Server (.+) uses \2, published later\. "
                r"Downgrading a mod can break worlds and configs"),
     "Baja de versión: {0} {1} → {2}. El servidor «{3}» usa {1}, publicada después. "
     "Bajar un mod puede romper mundos y configs."),
    (re.compile(r"Downgrade: (.+) (\S+) → (\S+)\. Build (\S+) and server (.+) use \2, published later\. "
                r"Downgrading a mod can break worlds and configs"),
     "Baja de versión: {0} {1} → {2}. El build {3} y el servidor «{4}» usan {1}, publicada después. "
     "Bajar un mod puede romper mundos y configs."),
    (re.compile(r"'(.+)' cannot be empty"), "'{0}' no puede quedar vacío"),
    (re.compile(r"'(.+)' is not a Modrinth project id"), "'{0}' no es un id de proyecto de Modrinth"),
    (re.compile(r"'(.+)' is not a bridge for (.+)"), "'{0}' no es un puente para {1}"),
    (re.compile(r"There is no decision to save"), "No hay ninguna decisión que guardar"),
    (re.compile(r"Too many decisions at once \(at most (\d+)\)"), "Demasiadas decisiones de una vez (máximo {0})"),
    # The 422s quote the id; the 404s (a mod's page) do not, as the Spanish used «» there.
    (re.compile(r"'(.+)' is not a Modrinth id"), "'{0}' no es un id de Modrinth"),
    (re.compile(r"(.+) is not a Modrinth id"), "«{0}» no es un id de Modrinth"),
    (re.compile(r"That mod has no pinned version with origins"), "Ese mod no tiene una versión fijada con orígenes"),
    (re.compile(r"That mod has no pack origin version"), "Ese mod no tiene la versión de origen «versión del modpack»"),
    (re.compile(r"That mod has no admin origin version"), "Ese mod no tiene la versión de origen «elegida a mano»"),
    (re.compile(r"That mod has no server origin version"), "Ese mod no tiene la versión de origen «servidor»"),
    (re.compile(r"That mod has no resolution origin version"), "Ese mod no tiene la versión de origen «resolución»"),
    # A source the entries above do not name yet: the same sentence, with the source as the API names it.
    (re.compile(r"That mod has no (.+) origin version"), "Ese mod no tiene la versión de origen «{0}»"),
    (re.compile(r"That project is neither in the modpack nor one of its dependencies"),
     "Ese proyecto no está en el modpack ni es una de sus dependencias"),
    (re.compile(r"The version does not belong to that project"), "La versión no es de ese proyecto"),
    (re.compile(r"That version changes the mod's way \(native or through the bridge\): that is done by moving the mod "
                r"to native or back to the bridge, which asks to confirm"),
     "Esa versión cambia la vía del mod (nativa o por el puente): eso se hace con «Pasar a nativa» "
     "o «Volver al puente», que piden confirmación"),
    (re.compile(r"That mod is already installed in its native version: it does not go back to the bridge "
                r"\(that would be another change of way\)"),
     "Ese mod ya está instalado en su versión nativa: no vuelve al puente (sería otro cambio de vía)"),
    (re.compile(r"Only beta or alpha can be accepted for a mod"), "Solo se puede aceptar beta o alpha para un mod"),
    (re.compile(r"With (.+), (.+) is replaced by (.+): add that one instead"),
     "Con {0}, {1} se reemplaza por {2}: agrega ese en su lugar"),
    (re.compile(r"Modrinth does not know the mod (.+)"), "Modrinth no conoce el mod «{0}»"),
    (re.compile(r"You can refresh again in (\d+) s"), "Se puede volver a actualizar en {0} s"),
    (re.compile(r"A build with no one who asked for it is not made: it would not appear in the audit"),
     "Un build sin quién lo pidió no se crea: no quedaría en la auditoría"),
    (re.compile(r"Build (.+) is not approved: approve it first"), "El build {0} está sin aprobar: apruébalo primero."),
    (re.compile(r"Approve the build before marking it stable"), "Aprueba el build antes de marcarlo estable."),
    (re.compile(r"Scan the server before comparing"), "Escanea el servidor antes de comparar"),
    # A change of way (ViaChangeRefused), as a session reads it; the panel itself asks with its dialog.
    (re.compile(r"(.+): through the bridge → native \((.+)\)\. Changing a mod's way does not always work: its config or "
                r"the world's data may not carry over\. Simulate on a server before installing\. "
                r"To do it anyway, repeat with confirm_via=true"),
     "{0}: vía el puente → nativa ({1}). Cambiar de vía no siempre funciona: la configuración o los datos del mundo "
     "pueden no pasar. Simula en un servidor antes de instalar. Para hacerlo igual, repite con confirm_via=true."),
    (re.compile(r"(.+): native → through the bridge\. Changing a mod's way does not always work: its config or "
                r"the world's data may not carry over\. Simulate on a server before installing\. "
                r"To do it anyway, repeat with confirm_via=true"),
     "{0}: nativa → vía el puente. Cambiar de vía no siempre funciona: la configuración o los datos del mundo "
     "pueden no pasar. Simula en un servidor antes de instalar. Para hacerlo igual, repite con confirm_via=true."),
    (re.compile(r"(.+): through (.+) → native \((.+)\)\. Changing a mod's way does not always work: its config or "
                r"the world's data may not carry over\. Simulate on a server before installing\. "
                r"To do it anyway, repeat with confirm_via=true"),
     "{0}: vía {1} → nativa ({2}). Cambiar de vía no siempre funciona: la configuración o los datos del mundo "
     "pueden no pasar. Simula en un servidor antes de instalar. Para hacerlo igual, repite con confirm_via=true."),
    (re.compile(r"(.+): native → through (.+)\. Changing a mod's way does not always work: its config or "
                r"the world's data may not carry over\. Simulate on a server before installing\. "
                r"To do it anyway, repeat with confirm_via=true"),
     "{0}: nativa → vía {1}. Cambiar de vía no siempre funciona: la configuración o los datos del mundo "
     "pueden no pasar. Simula en un servidor antes de instalar. Para hacerlo igual, repite con confirm_via=true."),
    # b: src/services/knowledge.py
    (re.compile(r"The entry changed meanwhile; open it again"), "La entrada cambió mientras tanto; vuelve a abrirla"),
    (re.compile(r"There is already an entry for these mods: (.+)"), "Ya hay una entrada para estos mods: {0}"),
    (re.compile(r"One of the notes is not from this modpack"), "Una de las notas no es de este modpack"),
    (re.compile(r"An incompatibility is between two different mods"), "Una incompatibilidad es entre dos mods distintos"),
    (re.compile(r"Version (.+) is not from this mod"), "La versión {0} no es de este mod"),
    (re.compile(r"fixed_in must come after broken_from"), "«Arreglado en» tiene que ser posterior a «Rota desde»"),
    (re.compile(r"Write in one line what happens"), "Escribe en una línea qué pasa"),
    (re.compile(r"Only the person who marked a suspicion, or an operator, widens it; a confirmed entry, only an operator"),
     "Solo quien la marcó o un operador amplía una sospecha; una confirmada, un operador"),
    (re.compile(r"Only an operator edits a confirmed entry or another person's"),
     "Solo un operador edita una entrada confirmada o ajena"),
    (re.compile(r"Only the person who marked a suspicion withdraws it"), "Solo quien la marcó retira una sospecha"),
    (re.compile(r"It is no longer a suspicion: an operator decides it"), "Ya no es una sospecha: la decide un operador"),
    (re.compile(r"That key already belongs to another entry: open the form again"),
     "Esa clave ya es de otra entrada: vuelve a abrir el formulario"),
    # b: src/services/notes.py
    (re.compile(r"The note changed meanwhile; open it again"), "La nota cambió mientras tanto; vuelve a abrirla"),
    (re.compile(r"That key already belongs to another note: open the form again"),
     "Esa clave ya es de otra nota: vuelve a abrir el formulario"),
    (re.compile(r"A note is on a build or on a mod's version"), "Una nota es de un build o de la versión de un mod"),
    (re.compile(r"Build (.+) is not from this modpack"), "El build {0} no es de este modpack"),
    (re.compile(r"That server is not linked to this modpack"), "Ese servidor no está vinculado a este modpack"),
    (re.compile(r"Only the note's author edits it"), "Solo quien escribió la nota la edita"),
    (re.compile(r"Only an operator archives another person's note"), "Solo un operador archiva la nota de otra persona"),
    # b: src/services/pterodactyl.py
    (re.compile(r"The modpack was created and linked to this server, but importing its mods failed\. Try the import again"),
     "El modpack quedó creado y vinculado a este servidor, pero la importación de sus mods falló. "
     "Vuelve a intentarlo con «Importar»."),
    (re.compile(r"Could not link: another operator linked a modpack to this server while this one was being created\. "
                r"The modpack '(.+)' that was just created was deleted\. Reload the page"),
     "No se pudo vincular: otro operador vinculó un modpack a este servidor mientras se creaba este. "
     "El modpack «{0}» que se acababa de crear se borró. Vuelve a cargar la página."),
    (re.compile(r"Could not link: another operator linked a modpack to this server while this one was being created\. "
                r"The modpack '(.+)' that was just created could not be deleted: delete it by hand\. Reload the page"),
     "No se pudo vincular: otro operador vinculó un modpack a este servidor mientras se creaba este. "
     "El modpack «{0}» que se acababa de crear no se pudo borrar: bórralo a mano. Vuelve a cargar la página."),
    (re.compile(r"The server was deleted while its modpack was being created: nothing created was left"),
     "El servidor se borró mientras se creaba su modpack: no quedó nada creado"),
    (re.compile(r"That server already has a modpack: change it from its page"),
     "Ese servidor ya tiene un modpack: se cambia desde su página"),
    (re.compile(r"An import that no one asked for does not run: it would not be in the audit"),
     "Una importación sin quién la pidió no se hace: no quedaría en la auditoría"),
    (re.compile(r"This server already has a modpack: reload the page"),
     "Este servidor ya tiene modpack: vuelve a cargar la página"),
    # b: src/services/update.py
    (re.compile(r"The update was already undone by restoring the backup"),
     "La instalación ya se deshizo restaurando el respaldo."),
    (re.compile(r"It was already undone by going back to the previous build: only restoring the backup is left"),
     "Ya se deshizo volviendo al build anterior: solo queda restaurar el respaldo."),
    # The two reasons joined come first: the first one alone would match them both.
    (re.compile(r"import the server: the modpack does not explain (.+); create a new build: the modpack already "
                r"includes them and the build does not: (.+)"),
     "importa el servidor: el modpack no explica {0}; crea un build nuevo: el modpack ya lo incluye y el build no: {1}"),
    (re.compile(r"import the server: the modpack does not explain (.+)"),
     "importa el servidor: el modpack no explica {0}"),
    (re.compile(r"create a new build: the modpack already includes them and the build does not: (.+)"),
     "crea un build nuevo: el modpack ya lo incluye y el build no: {0}"),
    # b: src/services/diagnostics.py
    (re.compile(r"The diagnostics days are (.+)"), "Los días del diagnóstico son {0}"),
    # b: src/services/update_check.py
    (re.compile(r"This modpack has no build yet: create one to search for updates"),
     "Este modpack todavía no tiene build: crea uno para poder buscar actualizaciones."),
    (re.compile(r"This modpack only has unapproved builds \((.+)\): approve one to search for updates"),
     "Este modpack solo tiene builds sin aprobar ({0}): aprueba uno para poder buscar actualizaciones."),
    (re.compile(r"There is already a check running for this modpack"), "Ya hay una revisión en curso para este modpack"),
    # b: src/services/api_keys.py
    (re.compile(r"The API key that asked for this job is no longer valid: it was revoked, expired or deleted, or API "
                r"keys are turned off\. Nothing was done"),
     "La clave de API que pidió este trabajo ya no vale: fue revocada, caducó o se borró, o las claves de API "
     "están apagadas. No se hizo nada."),
    # b: src/library/api/utils.py
    (re.compile(r"Too many requests to (.+): try again in (.+) s"), "Demasiadas consultas a {0}: intenta en {1} s"),
    # a: src/library/mrpack_import.py, src/library/cf_import.py, src/library/prism_import.py,
    # src/library/import_uploads.py (the archives an import reads). ORDER MATTERS: "The unpacked file is too large"
    # goes before "(.+) is too large", which would match it too.
    (re.compile(r"The file is larger than (.+)"), "El archivo pesa más de {0}"),
    (re.compile(r"The file has more than (.+) entries"), "El archivo tiene más de {0} entradas"),
    (re.compile(r"'(.+)' is a symbolic link"), "«{0}» es un enlace simbólico"),
    (re.compile(r"'(.+)' lies outside the pack"), "«{0}» queda fuera del pack"),
    (re.compile(r"'(.+)' lies outside the instance"), "«{0}» queda fuera de la instancia"),
    (re.compile(r"The unpacked file is too large"), "El archivo descomprimido es demasiado grande"),
    (re.compile(r"(.+) is too large"), "{0} es demasiado grande"),
    (re.compile(r"(.+) is not valid JSON"), "{0} no es JSON válido"),
    (re.compile(r"(.+) is not a JSON object"), "{0} no es un objeto JSON"),
    (re.compile(r"The file is not a CurseForge zip: it is not a zip"),
     "El archivo no es un zip de CurseForge: no es un zip"),
    (re.compile(r"The file is not a CurseForge zip: the zip is damaged"),
     "El archivo no es un zip de CurseForge: el zip está dañado"),
    (re.compile(r"The file is not a CurseForge zip: it is missing (.+)"),
     "El archivo no es un zip de CurseForge: le falta {0}"),
    (re.compile(r"The file is not a \.mrpack: it is not a zip"), "El archivo no es un .mrpack: no es un zip"),
    (re.compile(r"The file is not a \.mrpack: the zip is damaged"), "El archivo no es un .mrpack: el zip está dañado"),
    (re.compile(r"The file is not a \.mrpack: it is missing (.+)"), "El archivo no es un .mrpack: le falta {0}"),
    (re.compile(r"The file is not a Prism zip: it is not a zip"), "El archivo no es un zip de Prism: no es un zip"),
    (re.compile(r"The file is not a Prism zip: the zip is damaged"),
     "El archivo no es un zip de Prism: el zip está dañado"),
    (re.compile(r"The file is not a Prism zip: it is missing (.+)"), "El archivo no es un zip de Prism: le falta {0}"),
    (re.compile(r"manifestType must be minecraftModpack"), "manifestType debe ser minecraftModpack"),
    (re.compile(r"manifestVersion must be 1"), "manifestVersion debe ser 1"),
    (re.compile(r"(.+) must give the Minecraft version and a primary loader"),
     "{0} debe decir la versión de Minecraft y un loader primario"),
    (re.compile(r"files must be a list of integer projectID and fileID"),
     "files debe ser una lista de projectID y fileID enteros"),
    (re.compile(r"The loader '(.+)' is not fabric, quilt, forge or neoforge"),
     "El loader «{0}» no es fabric, quilt, forge ni neoforge"),
    (re.compile(r"formatVersion must be 1"), "formatVersion debe ser 1"),
    (re.compile(r"game must be minecraft"), "game debe ser minecraft"),
    (re.compile(r"The dependencies do not give the minecraft version"),
     "Las dependencias no dicen la versión de minecraft"),
    (re.compile(r"The modpack must ask for exactly one loader: fabric, quilt, forge or neoforge"),
     "El modpack debe pedir exactamente un loader: fabric, quilt, forge o neoforge"),
    (re.compile(r"files must be a list"), "files debe ser una lista"),
    (re.compile(r"Each entry of files must be an object"), "Cada entrada de files debe ser un objeto"),
    (re.compile(r"(.+): sha1 and sha512 are missing"), "{0}: faltan sha1 y sha512"),
    (re.compile(r"mmc-pack\.json has no components"), "mmc-pack.json no tiene componentes"),
    (re.compile(r"mmc-pack\.json must give the Minecraft version and a single loader"),
     "mmc-pack.json debe decir la versión de Minecraft y un solo loader"),

    # a: src/services/modpack_import.py (importing a modpack, from a file, Modrinth or a CurseForge code).
    (re.compile(r"This installation has no CurseForge key: export the modpack as a \.mrpack from Prism"),
     "Esta instalación no tiene clave de CurseForge: exporta el modpack como .mrpack desde Prism."),
    (re.compile(r"CurseForge did not answer for the code; export it as a \.zip"),
     "CurseForge no respondió al código; expórtalo como .zip"),
    (re.compile(r"The uploaded file is no longer on the server \(it restarted before reading it\): upload it again"),
     "El archivo subido ya no está en el servidor (se reinició antes de leerlo): súbelo de nuevo"),
    (re.compile(r"Enter the CurseForge profile code"), "Escribe el código de perfil de CurseForge"),
    (re.compile(r"An import no one asked for is not run: it would be missing from the audit log"),
     "Una importación sin quién la pidió no se hace: no quedaría en la auditoría"),
    (re.compile(r"(.+) has no version (.+)"), "{0} no tiene la versión «{1}»"),
    (re.compile(r"(.+) has no published version"), "{0} no tiene ninguna versión publicada"),
    (re.compile(r"Modrinth does not know (.+)"), "Modrinth no conoce «{0}»"),
    (re.compile(r"(.+) is not a modpack"), "{0} no es un modpack"),
    (re.compile(r"That version has no \.mrpack"), "Esa versión no tiene un .mrpack"),
    (re.compile(r"The file is not on (.+): it is not downloaded"), "El archivo no está en {0}: no se descarga"),
    (re.compile(r"The downloaded file does not match the one Modrinth publishes"),
     "El archivo descargado no coincide con el que publica Modrinth"),
    (re.compile(r"The file is for (.+) with (.+); this modpack is (.+) with (.+)\. Nothing was changed"),
     "El archivo es para {0} con {1}; este modpack es {2} con {3}. No se cambió nada."),
    (re.compile(r"That address is not from Modrinth: use the address of a modpack on modrinth\.com"),
     "Esa dirección no es de Modrinth: usa la de un modpack de modrinth.com"),
    (re.compile(r"Enter the URL, slug or id of a Modrinth modpack"),
     "Escribe la URL, el slug o el id de un modpack de Modrinth"),

    # a: src/routers/v1/modpack.py (the upload route's form).
    (re.compile(r"The file is missing \(field 'archivo'\)"), "Falta el archivo (campo «archivo»)"),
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
    # The message without its type first, so an entry that begins with `(.+)` never swallows the type; then the
    # whole error, for a message that itself begins like a type ("Downgrade: JEI …", "FabricMod: through …").
    if (spanish := _lookup(bare) or _lookup(stored)) is not None:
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
