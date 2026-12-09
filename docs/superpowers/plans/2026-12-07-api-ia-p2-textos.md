# Textos «sin ver» de la prioridad 2 (T6, T10) y del CLI (tareas 1 a 10)

Los errores que `/v1` responde ahora en inglés (d-7985ee-de70c6), cada uno con el castellano que el panel mostraba
antes. **El panel no cambia:** el catálogo `src/web/messages.py` devuelve las mismas palabras, y
`tests/test_v1_english.py` (`PANEL_SAME`) lo fija mensaje por mensaje. Lo que el dueño aprueba aquí es solo el inglés,
que lee un cliente de `/v1` (`docs/guia-de-textos.md` §6). `{}` es un dato.

**Un efecto que ve una persona:** el motivo de un «no se actualizó» que llega a Discord ahora va en inglés (los dos
motivos de jars sin explicar de `src/services/update.py`). Ya pasaba con los demás motivos de la revisión previa.

## Importar (carril A)

**Aprobados sin cambios por el dueño el 2026-12-09 (d-7985ee-0c2dea).**

| Antes | Ahora |
|---|---|
| El archivo pesa más de {} | The file is larger than {} |
| El archivo tiene más de {} entradas | The file has more than {} entries |
| «{}» es un enlace simbólico | '{}' is a symbolic link |
| «{}» queda fuera del pack | '{}' lies outside the pack |
| «{}» queda fuera de la instancia | '{}' lies outside the instance |
| El archivo descomprimido es demasiado grande | The unpacked file is too large |
| {} es demasiado grande | {} is too large |
| {} no es JSON válido | {} is not valid JSON |
| {} no es un objeto JSON | {} is not a JSON object |
| El archivo no es un zip de CurseForge / un .mrpack / un zip de Prism: no es un zip · el zip está dañado · le falta {} | The file is not a CurseForge zip / a .mrpack / a Prism zip: it is not a zip · the zip is damaged · it is missing {} |
| manifestType debe ser minecraftModpack | manifestType must be minecraftModpack |
| manifestVersion debe ser 1 · formatVersion debe ser 1 · game debe ser minecraft | manifestVersion must be 1 · formatVersion must be 1 · game must be minecraft |
| {} debe decir la versión de Minecraft y un loader primario | {} must give the Minecraft version and a primary loader |
| files debe ser una lista de projectID y fileID enteros | files must be a list of integer projectID and fileID |
| El loader «{}» no es fabric, quilt, forge ni neoforge | The loader '{}' is not fabric, quilt, forge or neoforge |
| Las dependencias no dicen la versión de minecraft | The dependencies do not give the minecraft version |
| El modpack debe pedir exactamente un loader: fabric, quilt, forge o neoforge | The modpack must ask for exactly one loader: fabric, quilt, forge or neoforge |
| files debe ser una lista · Cada entrada de files debe ser un objeto | files must be a list · Each entry of files must be an object |
| {}: faltan sha1 y sha512 | {}: sha1 and sha512 are missing |
| mmc-pack.json no tiene componentes | mmc-pack.json has no components |
| mmc-pack.json debe decir la versión de Minecraft y un solo loader | mmc-pack.json must give the Minecraft version and a single loader |
| Esta instalación no tiene clave de CurseForge: exporta el modpack como .mrpack desde Prism. | This installation has no CurseForge key: export the modpack as a .mrpack from Prism. |
| CurseForge no respondió al código; expórtalo como .zip | CurseForge did not answer for the code; export it as a .zip |
| El archivo subido ya no está en el servidor (se reinició antes de leerlo): súbelo de nuevo | The uploaded file is no longer on the server (it restarted before reading it): upload it again |
| Escribe el código de perfil de CurseForge | Enter the CurseForge profile code |
| Una importación sin quién la pidió no se hace: no quedaría en la auditoría | An import no one asked for is not run: it would be missing from the audit log |
| {} no tiene la versión «{}» | {} has no version {} |
| {} no tiene ninguna versión publicada | {} has no published version |
| Modrinth no conoce «{}» | Modrinth does not know {} |
| {} no es un modpack | {} is not a modpack |
| Esa versión no tiene un .mrpack | That version has no .mrpack |
| El archivo no está en {}: no se descarga | The file is not on {}: it is not downloaded |
| El archivo descargado no coincide con el que publica Modrinth | The downloaded file does not match the one Modrinth publishes |
| El archivo es para {} con {}; este modpack es {} con {}. No se cambió nada. | The file is for {} with {}; this modpack is {} with {}. Nothing was changed. |
| Esa dirección no es de Modrinth: usa la de un modpack de modrinth.com | That address is not from Modrinth: use the address of a modpack on modrinth.com |
| Escribe la URL, el slug o el id de un modpack de Modrinth | Enter the URL, slug or id of a Modrinth modpack |
| Falta el archivo (campo «archivo») | The file is missing (field 'archivo') |

## Conocimiento, notas, servidores, actualizaciones y claves (carril B)

**Aprobados sin cambios por el dueño el 2026-12-09 (d-7985ee-0c2dea).**

| Antes | Ahora |
|---|---|
| La entrada cambió mientras tanto; vuelve a abrirla | The entry changed meanwhile; open it again |
| Ya hay una entrada para estos mods: {} | There is already an entry for these mods: {} |
| Una de las notas no es de este modpack | One of the notes is not from this modpack |
| Una incompatibilidad es entre dos mods distintos | An incompatibility is between two different mods |
| La versión {} no es de este mod | Version {} is not from this mod |
| «Arreglado en» tiene que ser posterior a «Rota desde» | fixed_in must come after broken_from |
| Escribe en una línea qué pasa | Write in one line what happens |
| Solo quien la marcó o un operador amplía una sospecha; una confirmada, un operador | Only the person who marked a suspicion, or an operator, widens it; a confirmed entry, only an operator |
| Solo un operador edita una entrada confirmada o ajena | Only an operator edits a confirmed entry or another person's |
| Solo quien la marcó retira una sospecha | Only the person who marked a suspicion withdraws it |
| Ya no es una sospecha: la decide un operador | It is no longer a suspicion: an operator decides it |
| La nota cambió mientras tanto; vuelve a abrirla | The note changed meanwhile; open it again |
| Esa clave ya es de otra nota: vuelve a abrir el formulario | That key already belongs to another note: open the form again |
| Una nota es de un build o de la versión de un mod | A note is on a build or on a mod's version |
| El build {} no es de este modpack | Build {} is not from this modpack |
| Ese servidor no está vinculado a este modpack | That server is not linked to this modpack |
| Solo quien escribió la nota la edita | Only the note's author edits it |
| Solo un operador archiva la nota de otra persona | Only an operator archives another person's note |
| …pero la importación de sus mods falló. Vuelve a intentarlo con «Importar». | The modpack was created and linked to this server, but importing its mods failed. Try the import again. |
| No se pudo vincular: otro operador vinculó un modpack a este servidor mientras se creaba este. | Could not link: another operator linked a modpack to this server while this one was being created. |
| El modpack «{}» que se acababa de crear se borró. Vuelve a cargar la página. | The modpack '{}' that was just created was deleted. Reload the page. |
| …no se pudo borrar: bórralo a mano. Vuelve a cargar la página. | The modpack '{}' that was just created could not be deleted: delete it by hand. Reload the page. |
| El servidor se borró mientras se creaba su modpack: no quedó nada creado | The server was deleted while its modpack was being created: nothing created was left |
| Se puede volver a actualizar en {} s | You can refresh again in {} s |
| Ese servidor ya tiene un modpack: se cambia desde su página | That server already has a modpack: change it from its page |
| Este servidor ya tiene modpack: vuelve a cargar la página | This server already has a modpack: reload the page |
| La instalación ya se deshizo restaurando el respaldo. | The update was already undone by restoring the backup. |
| Ya se deshizo volviendo al build anterior: solo queda restaurar el respaldo. | It was already undone by going back to the previous build: only restoring the backup is left. |
| importa el servidor: el modpack no explica {} | import the server: the modpack does not explain {} |
| crea un build nuevo: el modpack ya lo incluye y el build no: {} | create a new build: the modpack already includes them and the build does not: {} |
| Los días del diagnóstico son {} | The diagnostics days are {} |
| Este modpack todavía no tiene build: crea uno para poder buscar actualizaciones. | This modpack has no build yet: create one to search for updates. |
| Este modpack solo tiene builds sin aprobar ({}): aprueba uno… | This modpack only has unapproved builds ({}): approve one to search for updates. |
| Ya hay una revisión en curso para este modpack | There is already a check running for this modpack |
| La clave de API que pidió este trabajo ya no vale: … No se hizo nada. | The API key that asked for this job is no longer valid: it was revoked, expired or deleted, or API keys are turned off. Nothing was done. |
| Demasiadas consultas a {}: intenta en {} s | Too many requests to {}: try again in {} s |

## Modpacks, builds, pins y vías (carril C)

**Aprobados sin cambios por el dueño el 2026-12-09 (d-7985ee-0c2dea).**

| Antes | Ahora |
|---|---|
| No se puede congelar este lock: {} | This lock cannot be frozen: {} |
| {}: falta decidir si va en el servidor | {}: whether it goes on the server is not decided yet |
| la resolución no terminó | the resolution did not finish |
| Ya hay un build normal en curso: espera a que termine para construir uno sin aprobar. | A normal build is already in progress: wait for it to finish to build an unapproved one. |
| (y su inverso) | An unapproved build is already in progress: wait for it to finish to build a normal one. |
| La versión fijada de ese mod cambió mientras tanto; vuelve a intentarlo | The pinned version of that mod changed in the meantime; try again |
| Baja de versión: {} {} → {}. El build {} usa {}, publicada después. Bajar un mod puede romper mundos y configs. | Downgrade: {} {} → {}. Build {} uses {}, published later. Downgrading a mod can break worlds and configs. |
| Para fijarla igual / Para fijarlas igual / Para hacerlo igual, repite con {}=true. | To pin it anyway / To pin them anyway / To do it anyway, repeat with {}=true. |
| Una clave de API no confirma una baja de versión / un cambio de vía: …, que lo haga una persona desde el panel. | An API key cannot confirm a downgrade / a change of way: …, a person does it in the panel. |
| '{}' no puede quedar vacío | '{}' cannot be empty |
| '{}' no es un id de proyecto de Modrinth | '{}' is not a Modrinth project id |
| '{}' no es un puente para {} | '{}' is not a bridge for {} |
| No hay ninguna decisión que guardar | There is no decision to save |
| Demasiadas decisiones de una vez (máximo {}) | Too many decisions at once (at most {}) |
| '{}' no es un id de Modrinth · «{}» no es un id de Modrinth | '{}' is not a Modrinth id · {} is not a Modrinth id |
| Ese mod no tiene una versión fijada con orígenes | That mod has no pinned version with origins |
| Ese mod no tiene la versión de origen «{}» | That mod has no {} origin version |
| Ese proyecto no está en el modpack ni es una de sus dependencias | That project is neither in the modpack nor one of its dependencies |
| La versión no es de ese proyecto | The version does not belong to that project |
| Esa versión cambia la vía del mod (nativa o por el puente): eso se hace con «Pasar a nativa» o «Volver al puente», que piden confirmación | That version changes the mod's way (native or through the bridge): that is done by moving the mod to native or back to the bridge, which asks to confirm |
| Ese mod ya está instalado en su versión nativa: no vuelve al puente (sería otro cambio de vía) | That mod is already installed in its native version: it does not go back to the bridge (that would be another change of way) |
| Solo se puede aceptar beta o alpha para un mod | Only beta or alpha can be accepted for a mod |
| Con {}, {} se reemplaza por {}: agrega ese en su lugar | With {}, {} is replaced by {}: add that one instead |
| Modrinth no conoce el mod «{}» | Modrinth does not know the mod {} |
| Un build sin quién lo pidió no se crea: no quedaría en la auditoría | A build with no one who asked for it is not made: it would not appear in the audit |
| El build {} está sin aprobar: apruébalo primero. | Build {} is not approved: approve it first. |
| Aprueba el build antes de marcarlo estable. | Approve the build before marking it stable. |
| Escanea el servidor antes de comparar | Scan the server before comparing |
| {}: vía {} → nativa ({}). Cambiar de vía no siempre funciona… | {}: through {} → native ({}). Changing a mod's way does not always work: its config or the world's data may not carry over. Simulate on a server before installing. |
| Preparando el catálogo de Modrinth para este modpack: se resuelve solo al terminar. | Preparing the Modrinth catalog for this modpack: it resolves by itself when it finishes. |
| Buscando en Modrinth cómo corre este mod con el puente: agrégalo de nuevo cuando termine. | Looking up in Modrinth how this mod runs through the bridge: add it again when that finishes. |

## Descripciones de parámetros (T10)

Una frase por parámetro, en inglés, que solo lee un cliente de `/v1` (las repetidas, juntas).

| Parámetro | Descripción |
|---|---|
| `{id}` de un modpack (35 operaciones) | The modpack's id, its `_id`; a malformed one is a 422. |
| `note_id` | The note's id, its `_id`; a malformed one is a 422. |
| `issue_id` | The knowledge entry's id, its `_id`; a malformed one is a 422. |
| `id` de `job_get` | The job's id, as the `Location` of the 202 that queued it names it; a malformed one is a 422. |
| `{id}` de un servidor (12 operaciones) | The registered server's id here, its `_id` as `server_find` lists it, not its Pterodactyl uuid. |
| `number` de un build | The build's number within the modpack. |
| `project_id` de `project_remove`, `project_versions`, `pin_set`, `pin_unset` | The mod's Modrinth project id, as `mod_list` names it; not its slug. |
| `project_id` de `bundle_replacement_delete` | The Modrinth project id whose rule is removed, as the modpack's `replacements` keys it; a slug is not looked up. |
| `project_id` de `replacement_set` | The Modrinth project id a dependency asks for, not its slug: a rule keyed by a slug is saved but never applies. |
| `project_id` de `replacement_delete` | The Modrinth project id whose global rule is removed, as `replacement_find` lists it; a slug is not looked up. |
| `id` de `project_get` | The catalog's own id for the project, its `_id`, not the Modrinth project id. |
| `archived` de `note_find` | true lists the archived notes instead of the current ones |
| `status` de `knowledge_find` | only the entries in this status, or in any |
| `status` de `knowledge_status` | the entry's new status; `suspected` sends it back |
| `uuid` de `server_create` | The server's uuid in the Pterodactyl panel, as `server_external` lists it. |
| `server_id` de `server_update` | The registered server's id here, its `_id` as `server_find` lists it. |
| `directory` de `server_files_get_id` | The server directory to list, from its root. |
| `path` de `server_import_confirm` y `server_import_local` | The jar's path on the server, as the latest scan lists it. |
| `project_id` de `server_import_confirm` | The Modrinth project id the jar is, not its slug: the claim keeps it as sent. |
| `directory` de `server_scan` | The server directory to scan, from its root. |
| `directory` de `server_scan_latest` | The directory whose latest scan is read. |
| `directory` de `server_compare` | The directory whose latest scan is compared. |

## El CLI `modpack`, tareas 1 a 3

**La ayuda:** «The modpack-creator API from a terminal, for AI agents and people. Set MODPACK_URL, and
MODPACK_API_KEY_FILE (or MODPACK_API_KEY) with an API key. Output is JSON when stdout is not a terminal.»

**Los códigos de salida** (epílogo de `--help`): 0 success · 1 an error none of the codes below names · 2 usage: a
malformed command, parameter or body; destructive without --yes · 3 401: no API key, or the key does not authenticate ·
4 403: the key does not reach it, or it is done in the panel only · 5 404: not found · 6 409: a conflict with the
current state · 7 422: the API refused a value · 8 429: rate limited, after the retries of a read, or on a write ·
9 5xx, an external service down, or the server unreachable · 10 a job ended in failed · 11 --timeout ran out waiting
for a job.

**Los mensajes:**
- No server: set MODPACK_URL, or url in the config file (~/.config/modpack/config.toml)
- No API key: set MODPACK_API_KEY_FILE to a file that holds it (or MODPACK_API_KEY), or api_key_file in the config file
- Cannot read the config file {path}: {reason}
- The config file {path} is not valid TOML: {error}
- The config file {path} has {names}, which it does not take: it takes url and api_key_file (the key goes in its own file)
- In the config file {path}, {name} must be a string
- MODPACK_URL must be https://host (plain http only to localhost: the API key would cross the network in clear)
- The API key in {source} has characters no key has (spaces, control or non-ASCII characters)
- Cannot read the API key file {path}: {reason}
- The API key file {path} is empty
- warning: the API key file {path} can be opened by other users (mode {mode}); run chmod 600 {path}
- {url} did not answer in time
- Cannot reach {url}: {ErrorType}
- {code}: {detail}
- HTTP {status} {reason}

## El CLI `modpack`, tareas 4 a 10

**La ayuda de cada comando** (la primera línea de `modpack <comando> --help`):
- ops: List the API's operations with their marks: who may call them (x-access) and what they do (x-safety).
- describe: Print one operation's page from the server: parameters, body, answers, errors and marks.
- guide: Print the server's guide for agents (/llms.txt): the flow to follow, and each operation's page.
- schema: Print the OpenAPI schema (always JSON), whole or cut to a tag or an operation with the types they use.
- refresh: Download the schema and the guide again (they are kept for an hour).
- help: Show this help; with --json, every command and its arguments, for a program.
- call: Call any operation of the API by its operationId.
- job: Show a job: its status, progress, steps and error. With --wait, follow it to its end.
- modpacks: List the modpacks the key reaches.
- modpack: Show a modpack, with every server it is on.
- mods: List a modpack's mods, with their versions and the problems found.
- resolve: Resolve a modpack from the catalog. With --wait, when the catalog lacks something, follow the job that
  brings it and resolve again.
- add: Add Modrinth projects to a modpack; all or nothing. Resolve again to see the result.
- build: Build a modpack (a job). With --wait, follow it to its end.
- servers: List the servers, or every server a modpack is on.

**La ayuda de los argumentos y opciones:**
- Only the operations of this tag. · Only this tag's operations. · Only this operationId.
- An operationId, as `modpack ops` lists it. · The job's id, as a 202 or its Location gives it. · The modpack's
  _id, as `modpack modpacks` lists it. · Modrinth projects, by slug or id.
- name=value for each path or query parameter; repeat a name for a list.
- The JSON body: JSON, @file, or - to read it from stdin.
- field=@path: a file to upload (multipart). Repeatable.
- Write the answer to this file (needed for a file to a terminal).
- Run an operation marked destructive. · Print the request, without the API key, and send nothing.
- If the server queues a job (202), follow it to its end. · Wait until the job is done or failed.
- Seconds to wait before giving up (exit code 11).
- Write JSON, also in a terminal. · Only these fields, comma-separated; dots for nesting (projects.project_id).
- The commands and their arguments as JSON. · Only the servers this modpack is on (all of them).

**Los mensajes:**
- No operation on {url} has the tag '{tag}': `modpack ops` lists the operations and their tags
- No operation '{id}' on {url}: `modpack ops` lists them
- '{pair}' is not name=value
- {id} has no parameter '{name}' (it takes: {names})
- {id} needs {name}=…
- {name} is part of the path: give it once
- {id} needs a body: --body JSON, --body @file or --body - (stdin)
- {id} takes no JSON body
- Cannot read the body file {path}: {reason}
- The body is not JSON: {error}
- {id} takes no file
- '{item}' is not field=@path
- {id} has no file field '{name}' (it takes: {names})
- No file at {path}
- {id} needs --file {field}=@path
- {id} is done in the panel only: no API key reaches it
- {id} is destructive: add --yes to run it (--dry-run shows what it would send)
- {id} answers a file: save it with -o PATH
- The answer is a file: save it with -o PATH
- Cannot write {path}: {reason}
- The server queued a job but named none to follow
- job_get answered no job for {id}
- Job {id} failed: {error, or «no reason given»}
- Job {id} is still {status} after {seconds} s: follow it with `modpack job {id} --wait`
- bundle_get answered no modpack for {id}
- En una terminal: «(none)» para una lista u objeto vacío, y «…» al final de una celda cortada.

**La documentación:** `clients/modpack/README.md` entero (en inglés) y la sección «From a terminal» de `/llms.txt`
(`src/web/llms.md`).

## El CLI `modpack`, los arreglos de la revisión (tarea 11)

- Refused to send the API key to {scheme}://{host}: it goes only to {url}
- {name}={value} is not a value: it would reach another route
- --body - reads the body from stdin, which is a terminal: pipe the JSON in, or use --body @file
- {url} answered something that is not JSON
- {url} answered a schema that is not JSON (a proxy page?) · {url} answered a schema that is not a JSON object
- {id} is destructive or answers a file: a shortcut does not fetch it
- {modpack} still waits on the catalog after {seconds} s: its job {job} is done, resolve again later
- warning: the API key does not read Servers; the modpack's servers are left out (servers: null)
- Los códigos 2 y 9, ampliados en `--help` y en el README: «…; a 400 of the API» y «5xx, an external service down,
  the server unreachable, or a connection cut while answering» (d-7985ee-75379c).
- El README: el párrafo de a dónde va la clave (proxy, `.netrc`, certificados), y «from a checkout of the repository»
  en `/llms.txt`.
