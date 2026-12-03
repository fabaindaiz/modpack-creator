# Inventario de las acciones que alcanza una API key

Fecha: 2026-12-02. Lo pidió el dueño en d-7985ee-058658: «Cambiarlas es peligrosa pero crear uno no, igual hagamos un
inventario y clasifiquemos bien». Es una lectura del código de la rama `design/f3-visual-y-api` (sin cambios de código)
para que el dueño revise la clasificación antes de construir las tareas 5, 6 y 11 del plan
`docs/superpowers/plans/2026-12-02-api-keys.md`.

**Fuentes leídas:** `AGENTS.md`; en `docs/decisions.md`, d-7985ee-4c05dc, 84f6d6, 949803, a6964a, 167102, 8b8143,
058658, 176d33, 747e35, 8a1be1, 56a529 y la tabla «Acciones y roles»; el plan y la investigación
`docs/research/2026-12-02-api-keys.md`; todo `src/routers/v1/` y los métodos de servicio que llama cada ruta
(`src/services/modpack.py`, `modpack_import.py`, `notes.py`, `knowledge.py`, `pterodactyl.py`, `update.py`,
`jobs.py`, `modrinth.py`, `users.py`); el modelo `ModpackBundlePatch` (`src/model/modpack/project.py`).

## Cómo leer las tablas

- **Hoy:** el rol que pide hoy, con sesión. *Editor* es cualquier usuario autorizado (d-7985ee-edef1e); *operador*
  exige `operator_only` o un chequeo del servicio.
- **Área:** una de las siete de d-7985ee-949803 y d-7985ee-8b8143: Modpacks, Publicar builds, Notas, Conocimiento,
  Reemplazos globales, Importar, Servidores (solo lectura). El catálogo de Modrinth va en Modpacks (A1 del plan,
  recomendada). Las asignaciones de build siguen A2 del plan (recomendada, sin respuesta del dueño todavía).
- **L/E:** lectura o escritura. Una escritura que el servicio rechaza sin escribir (una 409 que pide confirmar) se
  marca «E (409)».
- **Peligrosa:** *sí* si cambia lo que un servidor instalaría de una forma que puede romper mundos: bajar una versión,
  cambiar el loader o la versión de Minecraft de un pack existente (d-7985ee-058658), poner o quitar un puente, cambiar
  la vía de un mod (d-7985ee-56a529, d-7985ee-a6964a). *No* en otro caso. *A decidir* lleva la recomendada y una línea.
  En las filas de operador va «—»: la clave ya no llega por ser operador.
- **Con API key:** *permitida* (área y nivel), *403 por peligrosa*, *403 por operador* (una clave nunca es operador,
  d-7985ee-4c05dc), *a decidir*. Hacen falta dos etiquetas más, que el encargo no traía:
  - *403 cerrada*: ni peligrosa ni de operador, pero una decisión ya la cierra a las claves (las escrituras de
    servidores, d-7985ee-8b8143; gestionar claves con una clave, tarea 3 del plan);
  - *no aplica*: rutas del login con navegador, fuera del esquema.
- **Alcance por modpack** (d-7985ee-167102): «404 fuera» quiere decir que una clave limitada a ciertos packs recibe 404
  en un pack que no es suyo, y que las listas no lo traen. «A6» es la recomendada del plan sin respuesta del dueño: una
  clave limitada recibe 403 al crear un pack o al escribir algo global.

## 1. Modpacks y builds (`src/routers/v1/modpack.py`)

`PATCH /v1/modpack/{id}` está partido por campo (`ModpackBundlePatch`): el servicio es siempre
`ModpackService.bundle_update`.

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 1 | Listar los modpacks | `GET /v1/modpack` | `ModpackService.bundle_find` | editor | Modpacks | L | no | permitida (Modpacks · leer) | la lista trae solo los packs de la clave |
| 2 | Crear un modpack, con su loader, versión de Minecraft, canales, pins, reemplazos y decisiones | `POST /v1/modpack` | `ModpackService.bundle_create` | editor | Modpacks | E | no (crear no lo es, d-7985ee-058658; un pack nuevo no tiene piso ni puentes: `ModpackBundleCreate` no trae `secondary_loaders`) | permitida (Modpacks · editar) | una clave limitada: 403 (A6) |
| 3 | Ver un modpack | `GET /v1/modpack/{id}` | `ModpackService.bundle_get` | editor | Modpacks | L | no | permitida (Modpacks · leer) | 404 fuera |
| 4 | Renombrar un pack | `PATCH /v1/modpack/{id}` `name` | `bundle_update` | editor | Modpacks | E | no | permitida (Modpacks · editar) | 404 fuera |
| 5 | Cambiar la descripción | `PATCH … description` | `bundle_update` | editor | Modpacks | E | no | permitida (Modpacks · editar) | 404 fuera |
| 6 | Cambiar la versión de Minecraft de un pack existente | `PATCH … version` | `bundle_update` | editor | Modpacks | E | **sí** (d-7985ee-058658) | 403 por peligrosa | 404 fuera |
| 7 | Cambiar el loader de un pack existente | `PATCH … loader` | `bundle_update` | editor | Modpacks | E | **sí** (d-7985ee-058658) | 403 por peligrosa | 404 fuera |
| 8 | Cambiar la versión del loader | `PATCH … loader_version` | `bundle_update` | editor | Modpacks | E | a decidir — recomendada **sí** si cambia un valor que ya estaba: una versión más vieja del loader rompe mods que piden una nueva (punto 1) | a decidir | 404 fuera |
| 9 | Cambiar los canales del pack (release, beta, alpha) | `PATCH … channels` | `bundle_update` | editor | Modpacks | E | no: el piso impide que un mod baje al quitar un canal; lo que no quepa sale como problema | permitida (Modpacks · editar) | 404 fuera |
| 10 | Fijar un mod, o subir su versión fijada | `PATCH … pins` (valor no nulo) | `bundle_update` | editor | Modpacks | E | a decidir — recomendada **no**, con un chequeo nuevo: hoy este camino **no** corre `_pin_checked`, así que un pin puede cambiar la vía de un mod sin preguntar (punto 2). Una bajada sin `confirm_downgrade` da la 409 de hoy | a decidir | 404 fuera |
| 11 | Desfijar un mod | `PATCH … pins` (`null`) | `bundle_update` | editor | Modpacks | E | no: el resolvedor nunca baja de su piso | permitida (Modpacks · editar) | 404 fuera |
| 12 | Fijar una versión más vieja que el piso | `PATCH … pins` + `confirm_downgrade=true` | `bundle_update` | editor | Modpacks | E | **sí** (bajar) | 403 por peligrosa | 404 fuera |
| 13 | Poner o cambiar una regla de reemplazo del pack (`null` = quitar la dependencia) | `PATCH … replacements` | `bundle_update` | editor | Modpacks | E | no: es la herramienta de reemplazos, y no baja versiones ni cambia vías | permitida (Modpacks · editar) | 404 fuera |
| 14 | Decidir si un mod va al servidor o solo al cliente | `PATCH … server_decisions` | `bundle_update` | editor | Modpacks | E | a decidir — recomendada **sí** solo al sacar del servidor un mod que ya corre ahí; decidir uno sin decidir, no (punto 3) | a decidir | 404 fuera |
| 15 | Poner o quitar un puente | `PATCH … secondary_loaders` | `bundle_update` | editor | Modpacks | E | **sí** (d-7985ee-a6964a) | 403 por peligrosa, cuando la lista difiere de la guardada | 404 fuera |
| 16 | Pedir el cambio de vía de un mod, sin confirmar | `POST /v1/modpack/{id}/via` | `ModpackService.via_set` | editor | Modpacks | E (409) | no: no escribe; responde la 409 que describe el cambio | permitida (Modpacks · editar): recibe la misma 409 | 404 fuera |
| 17 | Cambiar la vía de un mod (nativa ↔ puente) | `POST …/via` + `confirm_via=true` | `ModpackService.via_set` | editor | Modpacks | E | **sí** | 403 por peligrosa | 404 fuera |
| 18 | Quitar la regla de reemplazo propia del pack | `DELETE /v1/modpack/{id}/replacement/{project_id}` | `ModpackService.bundle_replacement_delete` | editor | Modpacks | E | no | permitida (Modpacks · editar) | 404 fuera |
| 19 | Ver los mods del pack (ids) | `GET /v1/modpack/{id}/project` | `ModpackService.project_find` | editor | Modpacks | L | no | permitida (Modpacks · leer) | 404 fuera |
| 20 | Agregar mods a mano | `POST /v1/modpack/{id}/project` `origin=admin` | `ModpackService.project_add` | editor | Modpacks | E | no: agregar no baja nada; un mod que solo corre por un puente ya activo entra (A3) | permitida (Modpacks · editar) | 404 fuera |
| 21 | Agregar mods como parte del pack | `POST …/project` `origin=pack` | `ModpackService.project_add` | editor | Modpacks | E | no | permitida (Modpacks · editar) | 404 fuera |
| 22 | Reemplazar la lista de lo que trae el pack (lo del admin queda) | `PUT /v1/modpack/{id}/project` | `ModpackService.pack_replace` | editor | Modpacks | E | a decidir — recomendada **sí** solo si saca un mod que ya corre en un servidor o el build vigente, o un mod de un puente activo (punto 4) | a decidir | 404 fuera |
| 23 | Quitar un mod | `DELETE /v1/modpack/{id}/project/{project_id}` | `ModpackService.project_remove` | editor | Modpacks | E | a decidir — la misma regla que #22 (punto 4) | a decidir | 404 fuera |
| 24 | Resolver el pack (guarda la última resolución y el catálogo) | `POST /v1/modpack/{id}/resolve` | `ModpackService.resolve` | editor | Modpacks | E | no: no toca ningún servidor ni build | permitida (Modpacks · editar; la lectura sin resolver es la ruta nueva N3) | 404 fuera |
| 25 | «Actualizar desde Modrinth» (trabajo de catálogo) | `POST /v1/modpack/{id}/catalog` | `ModpackService.catalog_refresh` | editor | Modpacks | E | no | permitida (Modpacks · editar) | 404 fuera |
| 26 | Crear un build de prueba | `POST /v1/modpack/{id}/build` `test=true` | `ModpackService.build_request` | editor | Publicar builds (corregida, d-7985ee-9d3845; decía Modpacks) | E | no: una prueba nunca es «último» ni recomendado | permitida (Publicar builds · editar; con solo Modpacks, 403) | 404 fuera |
| 27 | Crear un build normal (pasa a «último») | `POST …/build` `test=false` | `ModpackService.build_request` | editor | Publicar builds | E | no: ningún servidor se actualiza solo (d-7985ee-c2adc8) | permitida (Publicar builds · editar); con solo Modpacks, 403 que lo dice (A2) | 404 fuera |
| 28 | Listar los builds | `GET /v1/modpack/{id}/build` | `ModpackService.build_find` | editor | Modpacks | L | no | permitida (Modpacks · leer) | 404 fuera |
| 29 | Ver un build | `GET …/build/{number}` | `ModpackService.build_get` | editor | Modpacks | L | no | permitida (Modpacks · leer) | 404 fuera |
| 30 | Bajar el `.mrpack` de un build | `GET …/build/{number}/mrpack` | `ModpackService.build_mrpack` | editor | Modpacks | L | no | permitida (Modpacks · leer) | 404 fuera |
| 31 | Aprobar un build de prueba | `POST …/build/{number}/approve` | `ModpackService.build_approve` | editor | Publicar builds | E | no | permitida (Publicar builds · editar) | 404 fuera |
| 32 | Aprobar y recomendar | `POST …/approve` `recommend=true` | `ModpackService.build_approve` | editor | Publicar builds | E | a decidir — la regla de #37: **sí** si queda recomendado un build más viejo que el recomendado de hoy (punto 6) | a decidir | 404 fuera |
| 33 | Nombrar un build | `PATCH …/build/{number}` `name` | `ModpackService.build_name` | editor | Modpacks (A2) | E | no | permitida (Modpacks · editar) | 404 fuera |
| 34 | Destacar un build | `PATCH …/build/{number}` `starred` | `ModpackService.build_star` | editor | Modpacks (A2) | E | no | permitida (Modpacks · editar) | 404 fuera |
| 35 | Marcar o desmarcar «estable» | `PATCH …/build/{number}` `stable` | `ModpackService.build_stable` | editor | Publicar builds | E | no | permitida (Publicar builds · editar) | 404 fuera |
| 36 | Recomendar un build más nuevo que el recomendado | `PUT /v1/modpack/{id}/recommended/{number}` | `ModpackService.build_recommend` | editor | Publicar builds | E | no | permitida (Publicar builds · editar) | 404 fuera |
| 37 | Recomendar un build más viejo («volver atrás») | `PUT …/recommended/{number}` | `ModpackService.build_recommend` | editor | Publicar builds | E | a decidir — recomendada **sí**: una actualización de operador toma por defecto el recomendado, así que es una bajada en espera (punto 6) | a decidir | 404 fuera |

## 2. Importar (`src/routers/v1/modpack.py`, `ModpackImportService`)

Lo que hace la importación sobre un pack existente (`_import` en `src/services/modpack_import.py`): exige el mismo
loader y versión de Minecraft (`_same_target`, 409 si no), y después corre `pack_replace` (lo que el pack traía se
reemplaza), las decisiones y excepciones de canal que faltan, y `pins_from_pack`, que nunca pone en uso una versión que
baja. **No** toca `secondary_loaders`.

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 38 | Importar un modpack de Modrinth como pack nuevo | `POST /v1/modpack/import/modrinth` sin `into` | `ModpackImportService.import_modrinth` | editor | Importar | E | no (crea) | permitida (Importar · editar) | una clave limitada: 403 (A6) |
| 39 | Importar de Modrinth sobre un pack existente | `POST …/import/modrinth` `into=<id>` | `ModpackImportService.import_modrinth` | editor | Importar | E | a decidir — puede sacar mods que corren en un servidor, como #22 (punto 5) | a decidir | 404 si `into` está fuera |
| 40 | Importar un `.mrpack` o zip de Prism o CurseForge como pack nuevo | `POST /v1/modpack/import/mrpack` sin `into` | `ModpackImportService.import_upload` | editor | Importar | E | no | permitida (Importar · editar) | una clave limitada: 403 (A6) |
| 41 | Lo mismo sobre un pack existente | `POST …/import/mrpack` `into=<id>` | `ModpackImportService.import_upload` | editor | Importar | E | a decidir (punto 5) | a decidir | 404 si `into` está fuera |
| 42 | Importar un código de perfil de CurseForge como pack nuevo | `POST /v1/modpack/import/curseforge` sin `into` | `ModpackImportService.import_curseforge_code` | editor | Importar | E | no | permitida (Importar · editar) | una clave limitada: 403 (A6) |
| 43 | Lo mismo sobre un pack existente | `POST …/import/curseforge` `into=<id>` | `ModpackImportService.import_curseforge_code` | editor | Importar | E | a decidir (punto 5) | a decidir | 404 si `into` está fuera |

## 3. Reemplazos globales y catálogo de Modrinth

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 44 | Ver las reglas globales | `GET /v1/replacement` | `ModpackService.replacement_find` | editor | Reemplazos globales | L | no | permitida (Reemplazos globales · leer) | no aplica (global) |
| 45 | Poner una regla global | `PUT /v1/replacement/{project_id}` | `ModpackService.replacement_set` | editor | Reemplazos globales | E | no: no baja versiones ni cambia vías; alcanza a todos los packs, por eso tiene su área | permitida (Reemplazos globales · editar) | una clave limitada: 403 (A6) |
| 46 | Quitar una regla global | `DELETE /v1/replacement/{project_id}` | `ModpackService.replacement_delete` | editor | Reemplazos globales | E | no | permitida (Reemplazos globales · editar) | una clave limitada: 403 (A6) |
| 47 | Listar el catálogo local | `GET /v1/modrinth/project` | `ModrinthService.project_find` | editor | Modpacks (A1) | L | no | permitida (Modpacks · leer) | no aplica (catálogo compartido, no nombra packs) |
| 48 | Ver un proyecto del catálogo | `GET /v1/modrinth/project/{id}` | `ModrinthService.project_get` | editor | Modpacks (A1) | L | no | permitida (Modpacks · leer) | no aplica |
| 49 | Traer mods de Modrinth al catálogo | `POST /v1/modrinth/project` | `ModrinthService.project_create_many` | editor | Modpacks (A1) | E | no: no toca ningún pack | permitida (Modpacks · editar) | no aplica; gasta la cuota de Modrinth de la clave (d-7985ee-eab7de) |
| 50 | Refrescar mods del catálogo | `PATCH /v1/modrinth/project` | `ModrinthService.project_update_many` | editor | Modpacks (A1) | E | no | permitida (Modpacks · editar) | no aplica; ídem |

## 4. Notas (`src/routers/v1/notes.py`)

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 51 | Escribir una nota sobre un build o una versión | `POST /v1/modpack/{id}/notes` | `NoteService.create` | editor | Notas | E | no | permitida (Notas · editar) | 404 fuera |
| 52 | Listar las notas de un pack | `GET /v1/modpack/{id}/notes` | `NoteService.find` | editor | Notas | L | no | permitida (Notas · leer) | 404 fuera |
| 53 | Ver una nota, con su error | `GET /v1/note/{note_id}` | `NoteService.get` | editor | Notas | L | no | permitida (Notas · leer) | 404 si la nota es de un pack fuera |
| 54 | Editar una nota propia (la de otro: 403 hoy para todos) | `PATCH /v1/note/{note_id}` | `NoteService.edit` | editor (autor) | Notas | E | no | permitida (Notas · editar), si el dueño de la clave es el autor | 404 si la nota es de un pack fuera |
| 55 | Archivar una nota propia | `DELETE /v1/note/{note_id}` | `NoteService.archive` | editor (autor) | Notas | E | no | permitida (Notas · editar) | 404 si la nota es de un pack fuera |
| 56 | Archivar la nota de otra persona | `DELETE /v1/note/{note_id}` | `NoteService.archive` | operador (chequeo del servicio) | Notas | E | — | 403 por operador | — |

## 5. Base de conocimiento (`src/routers/v1/knowledge.py`)

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 57 | Marcar una sospecha (dos mods o una versión) vista en un pack | `POST /v1/knowledge` | `KnowledgeService.issue_mark` | editor | Conocimiento | E | no | permitida (Conocimiento · editar) | a decidir: A6 dice 403 a una clave limitada; recomiendo permitirla si `bundle_id` es suyo (punto 10) |
| 58 | Listar la base | `GET /v1/knowledge` | `KnowledgeService.find` | editor | Conocimiento | L | no | permitida (Conocimiento · leer) | sin filtro (A6); qué pasa con los packs ajenos que nombra una entrada: punto 10 |
| 59 | Ver una entrada | `GET /v1/knowledge/{issue_id}` | `KnowledgeService.get` | editor | Conocimiento | L | no | permitida (Conocimiento · leer) | ídem |
| 60 | Sumar un pack y sus notas a una entrada | `POST /v1/knowledge/{issue_id}/join` | `KnowledgeService.issue_join` | editor | Conocimiento | E | no | permitida (Conocimiento · editar) | 404 si `bundle_id` está fuera (A6) |
| 61 | Ampliar a otra versión de Minecraft una sospecha propia | `POST …/join` `also_game_version` | `KnowledgeService.issue_join` | editor (autor) | Conocimiento | E | no | permitida (Conocimiento · editar) | ídem |
| 62 | Ampliar una entrada confirmada o la sospecha de otra persona | `POST …/join` `also_game_version` | `KnowledgeService.issue_join` | operador (chequeo del servicio) | Conocimiento | E | — | 403 por operador | — |
| 63 | Editar una sospecha propia | `PATCH /v1/knowledge/{issue_id}` | `KnowledgeService.issue_edit` | editor (autor) | Conocimiento | E | no | permitida (Conocimiento · editar) | sin filtro (la entrada es global) |
| 64 | Editar una entrada confirmada o descartada, o la sospecha de otra persona | `PATCH /v1/knowledge/{issue_id}` | `KnowledgeService.issue_edit` | operador (chequeo del servicio) | Conocimiento | E | — | 403 por operador | — |
| 65 | Confirmar, descartar o devolver a sospecha | `POST /v1/knowledge/{issue_id}/status` | `KnowledgeService.issue_status` | operador (`operator_only`) | Conocimiento | E | — | 403 por operador | — |
| 66 | Retirar una sospecha propia | `POST /v1/knowledge/{issue_id}/withdraw` | `KnowledgeService.issue_withdraw` | editor (autor) | Conocimiento | E | no | permitida (Conocimiento · editar) | sin filtro |

## 6. Trabajos y usuario

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 67 | Seguir un trabajo (build, catálogo, importación, escaneo, actualización…) | `GET /v1/job/{id}` | `JobService.get` | editor | ninguna fija: la del tipo de trabajo | L | no | a decidir (punto 9) | a decidir (punto 9) |
| 68 | Ver el propio usuario | `GET /v1/users/me` | `UsersService.user_get` | editor | ninguna | L | no | permitida (cualquier clave) | no aplica |

## 7. Servidores (`src/routers/v1/pterodactyl.py`)

### Lecturas: el área Servidores (d-7985ee-8b8143)

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 69 | Listar los servidores registrados | `GET /v1/server` | `PterodactylService.server_find` | editor | Servidores | L | no | permitida (Servidores · leer) | a decidir (punto 8) |
| 70 | Ver un servidor registrado | `GET /v1/server/{id}` | `PterodactylService.server_get` | editor | Servidores | L | no | permitida (Servidores · leer) | a decidir (punto 8) |
| 71 | Ver el último escaneo | `GET /v1/server/{id}/scan` | `PterodactylService.scan_latest` | editor | Servidores | L | no | permitida (Servidores · leer) | a decidir (punto 8) |
| 72 | Comparar el último escaneo con un build | `GET /v1/server/{id}/compare` | `PterodactylService.compare` | editor | Servidores | L | no | permitida (Servidores · leer) | además, 404 si `bundle_id` está fuera |
| 73 | Listar los servidores del panel, preguntando a Pterodactyl en el momento | `GET /v1/server/external` | `PterodactylService.server_external` | editor | Servidores | L | no | a decidir (punto 7) | — |
| 74 | Listar los archivos de cualquier directorio de un servidor, preguntando a Pterodactyl en el momento | `GET /v1/server/{id}/files` | `PterodactylService.server_files` | editor | Servidores | L | no | a decidir (punto 7) | — |

### Escrituras de editor: cerradas por d-7985ee-8b8143

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 75 | Registrar un servidor del panel en la base | `POST /v1/server` | `PterodactylService.server_create` | editor | Servidores | E | no | 403 cerrada (8b8143) | — |
| 76 | Refrescar un servidor desde el panel | `PATCH /v1/server` | `PterodactylService.server_update` | editor | Servidores | E | no | 403 cerrada (8b8143) | — |
| 77 | Encolar un escaneo | `POST /v1/server/{id}/scan` | `JobService.enqueue_scan` | editor | Servidores | E | no | 403 cerrada (8b8143) | — |
| 78 | Encolar un escaneo (ruta gemela) | `POST /v1/server/{id}/scan/job` | `JobService.enqueue_scan` | editor | Servidores | E | no | 403 cerrada (8b8143) | — |

### Acciones de operador por `/v1`

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 79 | Asociar un servidor a un pack, o desasociarlo | `PUT /v1/server/{id}/bundle` | `PterodactylService.server_link_bundle` | operador | Servidores | E | — | 403 por operador | — |
| 80 | Importar un servidor (trabajo) | `POST /v1/server/{id}/import` | `PterodactylService.import_request` | operador | Servidores | E | — | 403 por operador | — |
| 81 | Confirmar un jar importado como un proyecto | `POST /v1/server/{id}/import/confirm` | `PterodactylService.import_confirm` | operador | Servidores | E | — | 403 por operador | — |
| 82 | Guardar un jar como archivo local del pack | `POST /v1/server/{id}/import/local` | `PterodactylService.import_local` | operador | Servidores | E | — | 403 por operador | — |
| 83 | Simular una actualización | `POST /v1/server/{id}/update` `dry_run=true` | `UpdateService.enqueue_update` | operador | Servidores | E | — | 403 por operador | — |
| 84 | Actualizar un servidor de verdad | `POST /v1/server/{id}/update` `dry_run=false` | `UpdateService.enqueue_update` | operador | Servidores | E | — | 403 por operador | — |
| 85 | «Volver al build anterior» (rollback A) | `POST /v1/server/{id}/rollback` `mode=A` | `UpdateService.enqueue_rollback` | operador | Servidores | E | — | 403 por operador | — |
| 86 | «Restaurar el respaldo» (rollback B) | `POST /v1/server/{id}/rollback` `mode=B` | `UpdateService.enqueue_rollback` | operador | Servidores | E | — | 403 por operador | — |

## 8. Solo en el panel: lo que una clave no alcanza por ninguna ruta

Ninguna ruta de `/v1` llega a estos métodos. Las filas de operador quedan a la vista para que el dueño vea qué no hace
una clave.

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 87 | «Crear modpack desde este servidor» (crea, vincula y puede importar) | panel | `PterodactylService.bundle_for_server` | operador | Servidores | E | — | 403 por operador | — |
| 88 | Ver qué pierde un servidor al cambiar de pack | panel | `PterodactylService.link_change` | operador | Servidores | L | — | 403 por operador | — |
| 89 | Ver los servidores que se pueden vincular | panel | `PterodactylService.linkable_servers` | operador | Servidores | L | — | 403 por operador | — |
| 90 | «Descargar diagnóstico (.jsonl)» | panel | `DiagnosticsService.export` | operador | ninguna | L | — | 403 por operador | — |
| 91 | Revocar la clave de otra persona (futura) | panel | `ApiKeyService.key_revoke` | operador (d-7985ee-195bf5) | ninguna | E | — | 403 por operador | — |
| 92 | Crear o revocar claves con una clave (futura) | panel | `ApiKeyService.key_create`, `ApiKeyService.key_revoke` | editor (login de menos de 10 min) | ninguna | E | no | 403 cerrada (tarea 3 del plan; d-7985ee-42a7b3) | — |

**Acciones de editor que hoy solo están en el panel** y que ninguna clave alcanza mientras no tengan ruta en `/v1`:
`decision_set` y `decisions_set`, `pin_origin_select` (puede bajar con confirmación: si alguna vez tiene ruta, la
confirmación es 403 por peligrosa), `channel_exception_set` y `channel_exception_unset`, `bridge_companions_now`,
`mod_page`, `mod_versions_all`, `UpdateCheckService.enqueue` («buscar actualizaciones») y
`PterodactylService.panel_refresh` (una escritura de servidores: cerrada por 8b8143 si algún día tiene ruta). Toda ruta
nueva pasa primero por este inventario.

## 9. Las rutas nuevas de d-7985ee-8a1be1 (tarea 11; los caminos son una propuesta)

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| N1 | Ver los mods con su estado (versión, problemas, sugerencias, avisos) | `GET /v1/modpack/{id}/mods` | `ModpackService.mod_list` | editor (en el panel) | Modpacks | L (guarda íconos en el catálogo) | no | permitida (Modpacks · leer) | 404 fuera |
| N2 | Ver las versiones que un mod puede fijar | `GET /v1/modpack/{id}/mods/{project_id}/versions` | `ModpackService.project_versions` | editor (en el panel) | Modpacks | L (guarda versiones en el catálogo) | no | permitida (Modpacks · leer) | 404 fuera |
| N3 | Ver la última resolución sin resolver de nuevo | `GET /v1/modpack/{id}/resolution` | `ModpackService.resolution` | editor (en el panel) | Modpacks | L | no | permitida (Modpacks · leer) | 404 fuera |
| N4 | Ver los resultados de «buscar actualizaciones» | `GET /v1/modpack/{id}/updates` | `UpdateCheckService.latest` | editor (en el panel) | Modpacks | L | no | permitida (Modpacks · leer) | 404 fuera |
| N5 | Ver la auditoría de un pack | `GET /v1/modpack/{id}/audit` | `AuditService.page` (filtrado por el pack) | editor (en el panel) | Modpacks | L | no | permitida (Modpacks · leer) | 404 fuera; solo los eventos del pack |
| N6 | Fijar o subir la versión de un mod, con los chequeos de `pin_set` | `PUT /v1/modpack/{id}/pins/{project_id}` | `ModpackService.pin_set` | editor | Modpacks | E | no: una bajada sin confirmar es la 409 de hoy; un cambio de vía, la 422 de hoy | permitida (Modpacks · editar) | 404 fuera |
| N7 | Fijar una versión más vieja que el piso | `PUT …/pins/{project_id}` `confirm=true` | `ModpackService.pin_set` | editor | Modpacks | E | **sí** (bajar) | 403 por peligrosa | 404 fuera |
| N8 | Desfijar | `DELETE /v1/modpack/{id}/pins/{project_id}` | `ModpackService.pin_unset` | editor | Modpacks | E | no | permitida (Modpacks · editar) | 404 fuera |

## 10. Login con navegador (`src/routers/v1/auth.py`, fuera del esquema)

| # | Acción | Ruta | Método del servicio | Hoy | Área | L/E | Peligrosa | Con API key | Alcance por modpack |
|---|---|---|---|---|---|---|---|---|---|
| 93 | Empezar el login OIDC | `GET /v1/login` | — (authlib) | público | ninguna | — | no | no aplica: es de la sesión de un navegador | — |
| 94 | Volver del IdP | `GET /v1/login/callback` | `UsersService.login` | público | ninguna | E | no | no aplica | — |
| 95 | Cerrar la sesión | `GET /v1/logout` | — | público | ninguna | E | no | no aplica | — |

## Lo que queda a decidir

Cada punto con sus opciones, la recomendada primero.

1. **Cambiar la versión del loader de un pack** (#8, `PATCH loader_version`).
   - (a) **Recomendada:** peligrosa cuando cambia un valor que ya estaba; fijarla la primera vez (de vacío a un valor)
     es permitida. Ejemplo: una clave pone `0.16.9` en un pack Fabric que no tenía, sí; pasa `0.16.9` a `0.15.0`, 403.
     Costo: unos 10 min en la tarea 6. Por qué: es lo mismo que el loader para un mod que pide un loader nuevo.
   - (b) Peligrosa solo si baja. Costo: comparar versiones de cuatro loaders (Fabric, Quilt, NeoForge, Forge), unos
     45 min, y un formato nuevo es una fuente de errores.
   - (c) No peligrosa. Costo: nada; una clave puede bajar el loader.
2. **`PATCH pins` no revisa la vía** (#10). Hoy `bundle_update` solo busca bajadas (`pin_downgrades`); no corre
   `_pin_checked`, así que un pin puede pasar un mod de nativo a puente (o al revés) sin preguntar, y fijar un proyecto
   que no es del pack. d-7985ee-7e602f dice que un pin nunca cambia la vía. Es un hueco de hoy, también con sesión.
   - (a) **Recomendada:** `bundle_update` corre `_pin_checked` en cada pin nuevo, para todos: la 422 de `pin_set`.
     Ejemplo: un pin a la versión Forge de un mod que corre nativo en NeoForge da 422 y no se escribe. Costo: unos 30 min
     con su test, en la tarea 6.
   - (b) Solo para las claves: `PATCH pins` con valor da 403 y manda a la ruta nueva N6. Costo: 10 min, pero las claves no
     pueden fijar hasta la tarea 11 (M4), y la sesión sigue con el hueco.
   - (c) Dejarlo. Costo: nada; una clave cambia una vía sin pasar por el 403 de #17.
3. **Sacar un mod del servidor por una decisión** (#14, `server_decisions`).
   - (a) **Recomendada:** peligrosa solo al pasar a «solo cliente» un mod que el build vigente o un servidor vinculado ya
     tiene instalado (las mismas fuentes que el piso, `_floor_sources`); decidir un mod sin decidir, o pasarlo a
     servidor, es permitido. Ejemplo: una clave decide «solo cliente» para un mod nuevo, sí; para Create, que corre en
     Survival, 403. Costo: unos 40 min, compartidos con el punto 4. Por qué: un mod de contenido que deja de cargar borra
     sus bloques del mundo, igual que una bajada.
   - (b) Permitida siempre. Costo: nada; el operador lo ve en la vista previa de cambios antes de actualizar.
   - (c) Peligrosa siempre. Costo: 10 min; una clave no puede decidir los mods sin decidir, y sin eso no hay build.
4. **Quitar mods** (#22 `PUT …/project`, #23 `DELETE …/project/{id}`). Incluye A3 del plan: quitar el mod de un puente.
   - (a) **Recomendada:** peligrosa si saca un mod que el build vigente o un servidor vinculado tiene instalado, o un mod
     de un puente activo (el puente o un compañero, que es «quitar un puente», d-7985ee-a6964a); si no, permitida.
     Ejemplo: quitar un mod agregado ayer y nunca construido, sí; quitar Sinytra Connector con el puente encendido, 403.
     Costo: unos 40 min con el punto 3.
   - (b) Permitida salvo los mods de un puente (lo que recomendaba A3). Costo: 15 min; quitar un mod de contenido
     instalado queda a una clave.
   - (c) Peligrosa siempre. Costo: 10 min; una clave no puede ordenar un pack.
5. **Importar sobre un pack existente** (#39, #41, #43, `into`). El trabajo reemplaza lo que el pack traía
   (`pack_replace`); no cambia loader, versión ni puentes, y sus pins nunca bajan.
   - (a) **Recomendada:** permitida con Importar · editar, y el trabajo aplica la regla del punto 4 a lo que saldría: si
     saca algo instalado, falla sin escribir y lo nombra. Costo: unos 30 min sobre el punto 4.
   - (b) 403 para una clave: sobre un pack existente solo desde el panel; un pack nuevo sí. Costo: 10 min.
   - (c) Permitida sin chequeo. Costo: nada; una importación puede sacar mods instalados.
6. **Mover el recomendado a un build más viejo** (#37, y #32 al aprobar y recomendar una prueba vieja).
   - (a) **Recomendada:** peligrosa si el build queda más viejo que el recomendado de hoy; hacia adelante, permitida.
     Ejemplo: recomendado 12 → 14, sí; 14 → 12, 403. Costo: unos 20 min. Por qué: «Actualizar…» toma el recomendado por
     defecto, así que es una bajada que espera al operador.
   - (b) Permitida siempre (Publicar builds · editar). Costo: nada; el operador ve el número antes de confirmar.
7. **Lecturas que preguntan a Pterodactyl en el momento** (#73 `server/external`, #74 `server/{id}/files`).
   - (a) **Recomendada:** 403 cerrada para las dos; una clave lee solo lo guardado (estado, último escaneo, build, que es
     lo que nombra 8b8143). Costo: nada. Por qué: `files` lista cualquier directorio del servidor con la credencial del
     panel, y las dos gastan llamadas a Pterodactyl en nombre de una clave.
   - (b) Permitidas con Servidores · leer. Costo: nada; una clave filtrada recorre el árbol de archivos.
   - (c) `external` permitida, `files` cerrada. Costo: nada.
8. **Servidores para una clave limitada a ciertos packs** (#69 a #72).
   - (a) **Recomendada:** ve solo los servidores vinculados a sus packs; los demás, también los sin pack, 404. Costo:
     unos 20 min. Por qué: es la lectura literal de d-7985ee-167102.
   - (b) Ve todos los servidores; el límite por pack no aplica a Servidores. Costo: nada; ve qué build corre en el
     servidor de un pack que no le toca.
9. **Seguir un trabajo** (#67, `GET /v1/job/{id}`). A1 del plan proponía «los de servidores, 404», antes de que existiera
   el área Servidores.
   - (a) **Recomendada:** el trabajo se ve si la clave lee el área de su tipo (build y catálogo: Modpacks; importar un
     modpack: Importar; escaneo, importación de servidor, actualización y rollback: Servidores) y su pack o servidor
     está en su alcance; si no, 404. Costo: unos 30 min en la tarea 5.
   - (b) Solo los trabajos que la misma clave encoló. Costo: 20 min; una clave no sigue un build que pidió la persona.
   - (c) Cualquier trabajo, como hoy. Costo: nada; rompe el límite por pack.
10. **La base de conocimiento y una clave limitada** (#57 a #60).
    - (a) **Recomendada:** una clave limitada marca y suma solo con un `bundle_id` suyo (si no, 404) y edita o retira
      sus propias sospechas; al leer, las entradas se ven, pero sin los packs ni las notas fuera de su alcance. Costo:
      unos 30 min. Por qué: una entrada nace de un pack, y A6 tal como está (403 a toda escritura) deja sin uso el área
      Conocimiento a una clave limitada.
    - (b) A6 tal como está: escrituras solo con una clave para todos los packs; lecturas sin filtro. Costo: 10 min; la
      lectura muestra nombres de packs ajenos.

## Dónde esta clasificación difiere de lo que suponía el plan

1. **`PATCH loader` y `PATCH version` son peligrosas** (#6, #7). El plan (A4) los dejaba en Modpacks · editar; los
   cierra d-7985ee-058658. Cambia la **tarea 6** (`bundle_update` gana el chequeo y `tests/test_api_key_dangerous.py`
   un test por campo) y el riesgo 2 del plan.
2. **Hay un séptimo área, Servidores, y las claves leen servidores** (#69 a #72). El plan (A1, riesgo 1) decía «toda
   ruta de `/v1/server…` responde 403» y `test_no_key_reaches_pterodactyl`. Cambia la **tarea 5** (siete áreas en
   `src/library/auth/scopes.py`, el test pasa a «ninguna clave llega a una escritura de Pterodactyl», más el punto 7),
   la **tarea 7** (el selector muestra siete áreas) y la **tarea 9** (la descripción del esquema).
3. **`PATCH pins` puede cambiar la vía de un mod** (punto 2). El plan cerraba solo `confirm_downgrade` y
   `secondary_loaders` en `bundle_update`. Cambia la **tarea 6**.
4. **Mover el recomendado hacia atrás** (punto 6) no estaba en el plan como algo peligroso. Cambia la **tarea 6** y el
   área Publicar builds de la **tarea 5**.
5. **La importación no toca `secondary_loaders`** (A3 suponía «importar sobre un pack que lo cambia»). Lo que sí hace
   es sacar mods con `pack_replace` (punto 5). Cambia la **tarea 6**: `modpack_import.py` no necesita el chequeo de
   puentes, sí el de mods instalados si el dueño elige 5(a).
6. **Quitar mods y decidir «solo cliente»** (puntos 3 y 4) no estaban en el plan. Cambian la **tarea 6** y se agregan
   a sus tests.
7. **Los trabajos de servidores** ya no son 404 para toda clave (punto 9). Cambia la **tarea 5**.
8. **La base de conocimiento con una clave limitada** (punto 10) matiza A6. Cambia la **tarea 5**.
9. **`pin_origin_select`** está en la lista de archivos de la tarea 6, pero ninguna ruta de `/v1` llega a él ni la
   tarea 11 la agrega (8a1be1 nombra fijar y desfijar). La **tarea 6** puede dejarlo como defensa en profundidad o
   sacarlo de su lista; no cambia lo que una clave alcanza.
10. **`loader_version` y `server_decisions`** son campos de `PATCH` que el plan no clasificaba (puntos 1 y 3). Cambian
    la **tarea 6**.

## Correcciones y cumplimiento (2026-12-03, tarea 6 del plan)

- **#91 y #92** nombraban `ApiKeyService.create` y `.revoke`; los métodos son `key_create` y `key_revoke` (la revisión
  del plan los renombró: `create` chocaba con `NoteService.create` en la tabla de roles).
- **#26** (build de prueba) pide **Publicar builds**, no Modpacks: lo decidió el dueño en d-7985ee-9d3845 (A2),
  después de este inventario.
- Las filas «a decidir» de arriba quedaron decididas en d-7985ee-658aa9 (todas con la recomendada, salvo #73 y #74);
  las tablas conservan la lectura original. Lo peligroso para una clave se niega con un 403 `dangerous_action`
  (`key_dangerous` en `src/library/auth/scopes.py`), en el servicio y antes de escribir: #6, #7, #8 (con valor
  previo), #12, #14 (pasar a «solo cliente» un mod instalado), #15, #17, #22 y #23 (quitar un mod instalado o de un
  puente activo), #32 y #37 (un build más viejo que el vigente: el recomendado, si no el último). Lo fijan
  `tests/test_api_key_dangerous.py` y `tests/test_routes_key_scopes.py::test_no_key_does_a_dangerous_action_by_any_route_or_field`.
  `PATCH pins` pasa por `_pin_checked` para todos (punto 2). Importar sobre un pack existente (punto 5) espera la
  tarea 8, que lleva la clave al trabajo.
- **N1 a N8 (tarea 11, 2026-12-03)** quedaron en los caminos de §9, con tres diferencias: N7 confirma con
  `confirm_downgrade=true`, como `PATCH` (#12), no con `confirm=true`; N6 manda la versión en el cuerpo
  (`{"version_id": …}`); y N5 es `AuditService.bundle_page`, un método nuevo que fija el objetivo al pack y deja vacías
  las opciones de objetivos (la página del panel las cuenta sobre todos los objetivos y nombrarían packs ajenos). N4 y
  N5 leen antes el pack (`bundle_get`), para que un pack que no existe sea 404 y no una respuesta vacía. Lo fijan
  `tests/test_v1_reads.py` y `tests/test_v1_pins.py`.

## Cuentas

Por la columna «Con API key», sobre 103 filas (95 numeradas y N1 a N8):

| Clase | Filas |
|---|---|
| permitida | 59 |
| 403 por peligrosa | 6 (#6, #7, #12, #15, #17, N7) |
| 403 por operador | 17 (#56, #62, #64, #65, #79 a #86, #87 a #91) |
| 403 cerrada (otra decisión) | 5 (#75 a #78, #92) |
| a decidir | 13 (#8, #10, #14, #22, #23, #32, #37, #39, #41, #43, #67, #73, #74) |
| no aplica | 3 (#93 a #95) |

Por la columna «Peligrosa», sobre las 86 filas que no son de operador: **sí** 6, **a decidir** 10 (#8, #10, #14, #22,
#23, #32, #37, #39, #41, #43), **no** 70.

Por lectura o escritura: 29 lecturas, 73 escrituras (una, #16, es la 409 que no escribe) y una sin clase (#93, una
redirección al IdP).

**Lo que no cubre este inventario:** es una lectura del código, sin correr nada; los caminos de las rutas nuevas (N1 a
N8) son una propuesta de la tarea 11; y las reglas de los puntos 3, 4 y 5 dependen de `_floor_sources`, que lee el
build vigente y el último escaneo de cada servidor vinculado: un servidor sin escanear no cuenta.
