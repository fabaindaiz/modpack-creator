# Textos aprobados del carril C

**Aprobados sin cambios por el dueño el 2026-12-08 (d-7985ee-5ceab4).**

Plan `2026-12-08-api-ia-p3.md`, carril C (T16, T17, T15, T14, T18). Cada texto entra «sin ver» (d-7985ee-47cbd1):
el dueño lo aprueba o lo cambia en la página de textos al final de la corrida. Van en inglés, como todo `/v1`.

## T16 · el 403 nombra el permiso que falta

**Cabecera del 403 `insufficient_scope`** (`src/exceptions.py`, `src/library/auth/scopes.py`), nueva:

- `WWW-Authenticate: Bearer error="insufficient_scope", scope="modpacks:edit"`: el área con el nombre del permiso de
  la clave (`import`, no `import_`) y el nivel. Sin `scope` cuando ningún permiso solo lo destraba (una elección
  entre áreas, una clave limitada a algunos modpacks, lo que ninguna clave hace).

**Descripción del `securityScheme` `HTTPBearer`** (`src/dependences.py`), nueva:

> A personal API key (`mpc_…`), created in the panel and sent as `Authorization: Bearer <key>`. It does only what its
> owner gave it, area by area (`modpacks`, `builds`, `notes`, `knowledge`, `replacements`, `import`, `servers`, each
> none, read or edit; `servers` only none or read), and may be limited to some modpacks. A 403 `insufficient_scope`
> names the permission it lacks in `WWW-Authenticate`, as `Bearer error="insufficient_scope", scope="modpacks:edit"`;
> without a `scope`, the refusal does not come down to one permission (a choice between areas, a key limited to some
> modpacks, or what no key does). (revisada)

## T17 · versiones (`src/web/llms.md`, sección «Versioning»)

Reemplaza la segunda oración del párrafo que había y agrega uno:

> What does not change inside `/v1`: no `operationId`, path or field is renamed, nothing is removed, no field changes
> its type, and no optional parameter becomes required. A change like that waits for a new version beside `/v1`.
>
> Before an operation, parameter or field leaves, it is announced: the schema marks it `deprecated: true`, and the
> operation answers a `Deprecation` header (RFC 9745) with the date it was deprecated, as `Deprecation: @1767225600`.
> When it carries a `Sunset` header too, that is the date it stops answering. Move to what its description names
> before then.

## T15 · idempotencia

**Sección nueva «Idempotency» de `src/web/llms.md`:**

> Every POST says in its description whether you may send it again, for example after an answer that never arrived,
> and `x-safety` marks those `idempotent`. "Safe to repeat" means a second identical request has no second effect:
> [note_create] and [knowledge_mark] take a `key` you choose: the same `key` is the same note or entry. Send a
> unique `key` (a UUID): a `key` another note or entry already uses is a 409, never that one.
>
> "Not safe to repeat" means a second request does the work twice, as [bundle_create] creating a second modpack: read
> the state first (the list, or the job) and ask again only if nothing happened. [build_create] answers the job still
> active for the modpack, but once that job ended, asking again queues another build: follow the job, or read the
> builds, before asking again. (revisada) There is no `Idempotency-Key`
> header. PUT, PATCH and DELETE set a state, so repeating them is safe; GET only reads.

**Una oración nueva al final de la descripción de cada POST** (las que eran parte de la descripción se movieron a esta
oración, señalado):

- `note_create`: «Safe to repeat: the same `key` sent twice is one note, answered again; a `key` another note holds
  is a 409.» (revisada) (reemplaza «The same `key`
  sent twice is one note, and…»; queda «A note changes nothing in the modpack or its builds.»)
- `knowledge_mark`: «Safe to repeat: the same `key` from the same person, pair and modpack is the same entry,
  answered again; a `key` another entry holds is a 409.» Su 409 suma «or the `key` belongs to another entry.» (revisada)
- `knowledge_join`: «Safe to repeat: a modpack or note the entry already has is not added twice.»
- `knowledge_status`: «Safe to repeat: the first request changes the revision, so a second with the same `rev` is a
  409 that writes nothing.»
- `knowledge_withdraw`: «Safe to repeat: once withdrawn, the entry is rejected, and asking again is that 409, which
  writes nothing.»
- `project_create_many`: «Safe to repeat: a project already in the catalog is refreshed, never added twice.»
- `bundle_create`: «Not safe to repeat: each request creates another modpack, so after a lost answer look for it with
  `bundle_find` first.»
- `bundle_via`: «Safe to repeat: it sets the mod's way, and setting the same way again changes nothing.»
- `project_add`: «Safe to repeat: a project the modpack already has is not added twice.»
- `build_create`: «Not safe to repeat: while its job is active, asking again answers that job (the other kind,
  normal or test, is a 409), but once it ended asking again queues another build; after a lost answer, read
  `build_find` or the job first.» (revisada)
  (reemplaza «One build per modpack: asking again answers the running one, the other kind (normal or test) is a 409,
  and a modpack with problems…»; queda «A modpack with problems or undecided mods is a 409 `build_blocked` before
  anything is queued.»)
- `build_approve`: «No API key recommends a build older than the one in force (403 `dangerous_action`). Safe to
  repeat: a second approval changes nothing and answers `approved` false.» (reemplaza «A second approval changes
  nothing (`approved` false), and no API key recommends…»)
- `modpack_catalog`: «Once a minute per modpack; it changes none of the modpack's mods, pins or builds. Safe to
  repeat: while its job is active asking again answers that job, within the minute it is a 429 `quota_exceeded`,
  and later it only checks Modrinth again.» (revisada) (reemplaza «Once a minute per modpack, and while one is queued it answers that one; it changes
  none…»)
- `modpack_import_modrinth`, `modpack_import_curseforge_code`: «Not safe to repeat: each request queues another
  import, and without `into` each makes another modpack.»
- `modpack_import_mrpack`: «Not safe to repeat: each upload queues another import, and without `into` each makes
  another modpack.»
- `modpack_resolve`: «Safe to repeat: it resolves again and saves the result in place of the last one.»
- `server_create`: «Not safe to repeat: each request registers the server again, so after a lost answer look for it
  with `server_find` first.»
- `server_import`: «Nothing is written to the server. Not safe to repeat: while its job is active, asking again
  answers that job, but once it ended asking again queues another import; read the job first.» (revisada) (reemplaza «One per server: asking again answers the running job, and nothing
  is written to the server.»)
- `server_import_confirm`: «Safe to repeat: a project or jar the modpack already has is not added twice.»
- `server_import_local`: «Safe to repeat: a jar the modpack already keeps, by its hash, is not added twice.»
- `server_update_build`: «Not safe to repeat: while the server has an active job asking again is a 409, but once it
  ended each request runs another update, so follow the first with `job_get`.»
- `server_rollback`: «Not safe to repeat: while the server has an active job asking again is a 409, but once it
  ended each request rolls back again, so follow the first with `job_get`.»
- `server_scan`, `server_scan_job`: «Safe to repeat: while the server has an active job asking again is a 409, and a
  later scan reads the server again and is kept as the newest of its scans.» (revisada)

## T14 · ejemplos de respuesta (`src/routers/v1/examples.py`)

Datos, no prosa; los textos dentro de los datos son del resolvedor y del worker, en castellano, como los responde la
API. Ids de Modrinth reales (Sodium `AANobbMI`, Lithium `gvQqBUqZ`, Fabric API `P7dR8mSH`, Mod Menu `mOgUt4GM`);
ids de versión, hashes y fechas inventados.

- `bundle_find` (200, una lista de uno) y `bundle_get` (200): el modpack «Survival», «Our survival server», 1.21.1,
  fabric 0.16.9, con Sodium y Lithium del admin y Mod Menu del pack, Mod Menu fijado y fuera del servidor, build 3
  la última y 2 la recomendada.
- `modpack_resolve` (200): un lock con Sodium, Mod Menu y Fabric API («requerida por mOgUt4GM»), y un problema
  `unresolvable` de Lithium («sin versión para 1.21.1 con fabric en los canales release; pedido por admin») con su
  beta como `alternative`. (202): el trabajo `catalog_refresh`. (revisado: el `kind` era uno que no existe)
- `build_create` (202): un trabajo `build_create` en cola, pedido por la clave «ci-script» de «Ana».
- `job_get` (200): el mismo trabajo terminado (`done`), con `checkpoint` `{"build": {"number": 4}}` y el progreso
  «Versiones de los mods» 40 de 40.
- `mod_list` (200): una fila, Sodium («The fastest and most compatible rendering optimization mod for Minecraft.»),
  con la versión de la última build y una más nueva, y su resolución guardada.

## T18

Sin textos nuevos: las 65 operaciones ya tenían tres oraciones o más.
