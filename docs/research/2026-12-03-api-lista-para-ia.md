# Una API lista para que la use una IA (2026-12-03)

**Pregunta** (dueño, 2026-12-03, d-7985ee-2730aa): no habrá servidor MCP, así que la API `/v1` tiene que quedar lista
para que un agente de IA la use directamente. Importan dos clientes:
- **un agente de código** (Claude Code, por ejemplo) que usa curl, httpx o código propio guiándose por `/openapi.json`
  y `/llms.txt`;
- **un agente con herramientas** que convierte cada operación de la OpenAPI en una herramienta (*tool calling*).

¿Qué exige eso de una API HTTP según las fuentes primarias, y en qué se queda corta esta?

**Cómo se hizo:**
- se leyeron `AGENTS.md`; las filas d-7985ee-e4db22, 658aa9, 9352c3, f37029 y 2730aa de `docs/decisions.md`;
  `docs/references.md`; `docs/research/2026-12-03-sdk-mcp.md`; `src/routers/v1/` (con `openapi.py` y `docs.py`);
  `src/web/llms.md`; `src/exceptions.py`; `src/library/auth/rate.py`; `src/web/messages.py`; y `tests/test_openapi.py`;
- **el esquema real se generó sin red** (2026-12-03): la app se armó en proceso como lo hace `tests/test_openapi.py`
  (`build_app()`), y se volcó `openapi()` a un JSON. Las cifras de §2 salen de ese volcado, medidas con un script, salvo
  donde se dice otra cosa. `build_app()` no pasa `openapi_tags`; `main.app` sí (`main.py:102`), así que los tags
  descritos no aparecen en el volcado, pero sí en producción;
- **los textos en castellano se listaron con un recorrido del AST** de `src/` (fuera de `src/web/` y
  `src/routers/web/`), que saca cada literal con letras o palabras castellanas, sin docstrings ni logs. Luego se
  clasificó a mano según por dónde llega cada uno a un cliente de `/v1` (§2.13);
- **un hecho se midió en vivo**: `ModpackBundlePatch.model_validate({"pinz": {...}})` da un parche vacío, sin error
  (§2.4);
- se leyeron las fuentes primarias de la lista final, consultadas el 2026-12-03. Las RFC se bajaron en texto y se
  citan tal cual; las páginas web se leyeron con WebFetch, que entrega un resumen de un modelo pequeño: lo marcado
  «(resumen)» hay que confirmarlo en la fuente antes de citarlo en una decisión. Lo que viene de memoria va marcado
  ASUNCIÓN.

Solo lectura sobre el código: nada de esto está decidido ni escrito. §3 deja las opciones para el dueño, que decide qué
es «lo que ve el usuario».

## 1. La lista de criterios

Cada criterio dice qué pide, de dónde sale y por qué le importa a un agente.

| # | Criterio | Fuente | Por qué le importa a un agente |
|---|---|---|---|
| C1 | **`operationId` estable, único y corto**, que sirva de nombre de herramienta | OpenAPI 3.1 §4.8.10.1: «Unique string used to identify the operation… Tools and libraries MAY use the operationId to uniquely identify an operation». Anthropic, *Define tools*: el nombre cumple `^[a-zA-Z0-9_-]{1,128}$` | El generador de herramientas usa el `operationId` como nombre; si cambia, se rompen los prompts y el código que lo nombran |
| C2 | **Una descripción por operación** que diga qué hace, cuándo usarla y cuándo no, qué devuelve y sus límites; **3–4 frases o más** | Anthropic, *Define tools*, «Best practices for tool definitions»: «Provide extremely detailed descriptions. This is by far the most important factor in tool performance… Aim for at least 3–4 sentences for each tool description». OpenAI, *Function calling* (resumen): «Explicitly describe the purpose of the function and each parameter (and its format)» | Es lo que el modelo lee para elegir la herramienta; un agente de código la lee para escribir la llamada |
| C3 | **Una descripción por parámetro y por campo**, con su formato; nombres sin ambigüedad (`user_id`, no `user`) | OpenAPI 3.1 §4.8.12.2 (`description`, `example`); Anthropic, *Writing tools for agents* (resumen): «instead of a parameter named `user`, try a parameter named `user_id`» | Sin descripción, el modelo adivina: un `id` de MongoDB, un slug o un id de Modrinth se confunden |
| C4 | **Enums en vez de texto libre**; el esquema hace imposibles los estados inválidos; **los campos desconocidos se rechazan** | OpenAI (resumen): «Use enums and object structure to prevent invalid states»; el modo estricto pide `additionalProperties: false`. Anthropic, *Handle tool calls*: `strict: true` «guarantees that tool inputs always match your schema exactly» | Un enum se valida antes de enviar; un campo mal escrito que se ignora en silencio hace creer al agente que el cambio se hizo |
| C5 | **Ejemplos** de entrada (y de respuesta), válidos contra el esquema | Anthropic, *Define tools*, «Providing tool use examples»: `input_examples`, «Each example must be valid according to the tool's `input_schema`». OpenAPI 3.1 §4.8.12.2 (`example`, `examples`) | Un ejemplo enseña el formato mejor que la prosa, sobre todo en cuerpos anidados |
| C6 | **Una sola forma de error, con un código estable** para ramificar y un texto que diga **cómo corregir**; datos estructurados en miembros aparte | RFC 9457 §3.1.4: `detail` debe «focus on helping the client correct the problem», y «Consumers SHOULD NOT parse the "detail" member for information»; §3.2: los miembros de extensión llevan los datos. Anthropic, *Handle tool calls*: «Write instructive error messages… include what went wrong and what Claude should try next». *Writing tools for agents* (resumen): mensajes con «specific and actionable improvements», no códigos opacos | El agente se recupera solo si sabe qué pasó y qué hacer; parsear un texto en prosa es frágil |
| C7 | **Límite de tasa visible**: 429 con `Retry-After`, documentado en cada operación; idealmente la cuota restante antes de agotarla | RFC 6585 §4: un 429 «MAY include a Retry-After header indicating how long to wait». RFC 9110 §10.2.3: `Retry-After = HTTP-date / delay-seconds`. Borrador IETF `draft-ietf-httpapi-ratelimit-headers-12` (2026-11-20, no es RFC): `RateLimit-Policy` y `RateLimit`. GitHub (resumen): `x-ratelimit-*` y «not retry… until after that many seconds» | Un agente en bucle choca con el límite; con `Retry-After` espera lo justo en vez de fallar o martillar |
| C8 | **Paginación uniforme y explicada**: el mismo par de parámetros en toda lista que crece, un tope por defecto y un cursor siguiente | Anthropic, *Writing tools for agents* (resumen): «pagination, range selection, filtering, and/or truncation with sensible default parameter values». GitHub (resumen): cabecera `link` con `rel="next"`, `per_page` hasta 100 | Una lista sin tope llena el contexto; una paginación distinta en cada ruta obliga a leer cada descripción |
| C9 | **Seguridad e idempotencia marcadas por operación**: solo lectura, idempotente, destructiva, peligrosa | RFC 9110 §9.2.2: «A client SHOULD NOT automatically retry a request with a non-idempotent method unless it has some means to know that the request semantics are actually idempotent». MCP 2025-11-25, `ToolAnnotations`: `readOnlyHint` (por defecto false), `destructiveHint` (true), `idempotentHint` (false), y «all properties in ToolAnnotations are **hints**… Clients should never make tool use decisions based on ToolAnnotations received from untrusted servers». Stripe, *Idempotent requests*: `Idempotency-Key` en todo POST | El agente decide qué reintentar y qué pedirle a una persona antes de hacerlo; las marcas informan, nunca reemplazan la regla del servidor |
| C10 | **La autenticación explicada**: el esquema de seguridad declarado, cómo conseguir la credencial, y 401/403 con su código | OpenAPI 3.1 (Security Scheme Object, `description`); RFC 6750 §3.1: `invalid_token` (401) e `insufficient_scope` (403), que «MAY include the "scope" attribute with the scope necessary» | El agente distingue «credencial mala» de «falta permiso» y le dice a la persona qué hacer |
| C11 | **Versionado y obsolescencia**: versión del documento, `deprecated` por operación, una política escrita | OpenAPI 3.1 §4.8.2.1 (`info.version`) y §4.8.10.1 («deprecated: Declares this operation to be deprecated»); RFC 9745 (cabecera `Deprecation`); RFC 8594 (`Sunset`) | Un agente que escribió código contra la API se entera antes de romperse |
| C12 | **Respuestas acotadas**: devolver lo que sirve para el siguiente paso, con ids con sentido; el esquema mismo cabe en un contexto | Anthropic, *Define tools*: «Design tool responses to return only high-signal information… Bloated responses waste context». *Writing tools for agents* (resumen): «For Claude Code, we restrict tool responses to 25,000 tokens by default» | Una respuesta o un esquema que no cabe se trunca y el agente trabaja con medio dato |
| C13 | **El idioma de los mensajes**: uno solo, el de la documentación, en todo lo que el cliente lee | Inferido de C2 y C6 (no hay fuente que lo exija explícitamente); en este repo, d-7985ee-9352c3: «`/v1` sigue en inglés (lo leen scripts)» | Un agente que lee la guía en inglés y recibe errores en castellano sigue funcionando, pero un script que compara textos no, y la mezcla desorienta |
| C14 | **Una guía del flujo** en `/llms.txt`: H1, resumen en cita, secciones H2 con listas de enlaces a contenido **legible para un LLM** (markdown) | llmstxt.org (resumen): la H1 es lo único obligatorio; luego un *blockquote*, bloques sin H1/H2, y secciones H2 con «a required markdown hyperlink `[name](url)`»; los enlaces «should therefore point to LLM-friendly content, such as the markdown versions of pages». Stripe: `.md` en cada página de su documentación | La guía es por donde empieza un agente de código; un enlace a una página que necesita JavaScript no le sirve |
| C15 | **Trabajo asíncrono que se sigue solo**: un 202 apunta al monitor de estado, los estados finales son un enum, y se dice cada cuánto preguntar | RFC 9110 §15.3.3: la representación de un 202 «ought to describe the request's current status and point to (or embed) a status monitor». MCP 2025-11-25 (`ToolExecution.taskSupport`, sondeo de tareas) como idea del mismo patrón | Sin estados finales nombrados, el agente no sabe cuándo parar de preguntar |
| C16 | **El contenido de terceros marcado como no confiable** | Anthropic, *Handle tool calls*: «Tool results often carry content from sources outside your control… Treat that content as untrusted» | Las notas, los resúmenes de conocimiento y las descripciones de Modrinth los escribe otra gente: pueden llevar instrucciones inyectadas |
| C17 | **Pocas herramientas a la vez**, agrupadas con prefijos | OpenAI (resumen): «Aim for fewer than 20 functions available at the start of a turn… a soft suggestion». Anthropic, *Define tools*: «Use meaningful namespacing in tool names» y consolidar operaciones relacionadas | 66 operaciones convertidas en 66 herramientas confunden la elección; los tags permiten cargar solo un grupo |

**Ideas sin fuente primaria** (solo ideas): un `llms-full.txt` con toda la documentación en un archivo es una
convención de algunos proveedores, no está en la propuesta de llmstxt.org que se leyó (ASUNCIÓN sobre su uso). Un
`response_format` («concise»/«detailed») por operación lo sugiere *Writing tools for agents* (resumen) para
herramientas, no para una API REST.

## 2. Esta API contra cada criterio

Evidencia: archivo y línea, o la ruta en el esquema volcado. «Medido» es del volcado del 2026-12-03 (66 operaciones,
48 rutas, OpenAPI 3.1.0, 70 esquemas, 228 728 bytes).

### 2.1 C1 `operationId`: **pasa**
- Los 66 son cortos, únicos y siguen `^[a-z][a-z0-9_]{2,39}$` (`tests/test_openapi.py::test_operation_ids_are_short_unique_and_readable`);
  la regla es el nombre de la función (`src/routers/v1/docs.py:28-36`), con un solo renombre.
- Cumplen la regex de nombre de herramienta de Anthropic.
- Matiz: son estables solo mientras nadie renombre una función; el test fija tres (`bundle_find`, `project_find`,
  `modrinth_project_find`), no todos. Un renombre rompe en silencio los prompts que nombran el viejo.

### 2.2 C2 descripción por operación: **pasa**
- Las 66 tienen descripción de dos frases o más, con la frase «Needs …» que dice el área y el nivel de la clave
  (`tests/test_openapi.py::test_every_operation_has_a_description_of_several_sentences`,
  `::test_each_description_names_the_area_and_level_a_key_needs`). Largo medido: de 187 (`project_get`) a 714
  caracteres (`modpack_import_mrpack`).
- Matiz: el test pide 2 frases y Anthropic recomienda 3–4. Varias quedan en 2: `project_get` (187 caracteres),
  `note_get` (205), `users_me` (213), `project_create_many` (210), `build_mrpack` (216).

### 2.3 C3 descripción por parámetro y por campo: **falla**
- **72 de 104 parámetros sin descripción** (medido). Entre ellos todos los `id` de ruta (`bundle_get:path:id`,
  `job_get:path:id`…), `project_id`, `number`, `note_id`, `issue_id`, y `knowledge_find:query:status`,
  `note_find:query:archived`. El `id` de ruta es un string sin `pattern`, aunque `PydanticObjectId` sí tiene
  `^[0-9a-f]{24}$` en `components/schemas/PydanticObjectId`.
- **430 de 445 propiedades de esquema sin descripción** (medido). `Job.status`, `LockEntry.reason`, `ModRow.native`
  no dicen qué valores toman.
- `project_id` no dice si es el id de Modrinth (8 caracteres) o el slug.

### 2.4 C4 enums y campos desconocidos: **parcial / falla**
- **Pasa en parte:** 7 enums en componentes (`MinecraftLoaders`, `ProjectOrigin`, `PinSource`…); `Problem.kind` es un
  `Literal` (`src/library/resolution.py:309-310`); `knowledge_find` filtra `status` con un `Literal`
  (`src/routers/v1/knowledge.py:101`).
- **Falla:** 107 propiedades string sin `enum`, `format` ni `pattern` (medido). Entre las que tienen valores fijos:
  - `Job.status`: texto libre, con los valores solo en un comentario (`src/model/jobs.py:24`, «queued, running, done or failed»);
  - `Job.kind`;
  - `ErrorResponse.code` (`src/routers/v1/openapi.py:21`);
  - `AuditEvent.action`, `AvailableUpdate.kind`;
  - `ModRow.native`, cuyos valores además son castellanos: `"alcanza"`, `"detrás"`, `"otro canal"` (`src/services/modpack.py:1359-1363`).
- **Falla, medido: un campo desconocido se ignora en silencio.** Ningún cuerpo JSON declara `additionalProperties: false`
  (los 10 modelos de cuerpo, medido), y `ModpackBundlePatch.model_validate({"pinz": {...}})` da un parche vacío
  (`model_config.extra` es `None`, el `ignore` de Pydantic). Un agente que escribe `pinz` o `pin` en vez de `pins`
  recibe 200 con el modpack sin cambios, y cree que fijó la versión.

### 2.5 C5 ejemplos: **parcial**
- **Pasa:** todo cuerpo JSON tiene un ejemplo que la ruta acepta
  (`tests/test_openapi.py::test_every_json_body_has_an_example_the_route_accepts`, al menos 13 cuerpos).
- **Falla:** **ninguna respuesta 2xx tiene ejemplo** (0 de 66, medido), y ningún parámetro de query o de ruta tiene
  `example`. Los errores sí tienen un ejemplo por estado (`src/routers/v1/openapi.py:28-50`).

### 2.6 C6 una forma de error: **parcial**
- **Pasa:** todo error es `{"detail", "code"}` (`src/exceptions.py:62-81`), también el 422 de validación
  (`invalid_request`), y el esquema lo documenta en cada operación
  (`tests/test_openapi.py::test_every_documented_error_answers_detail_and_code`). `/llms.txt` dice que se ramifica por
  `code`, no por `detail` (`src/web/llms.md:8-9`), lo mismo que RFC 9457 §3.1.4.
- **Falla 1, los datos estructurados se pierden:** `http_error_handler` escribe solo `detail` y `code`
  (`src/exceptions.py:73`). `BuildBlocked.lock`/`only_undecided`, `DowngradeRefused.downgrade`,
  `ViaChangeRefused.project_id/to_native/change` y `CatalogPending.job` existen en la excepción y no llegan al
  cliente: para saber qué mod bloquea un build, el agente tiene que parsear la prosa, que es lo que RFC 9457 desaconseja.
- **Falla 2, el código no es un enum:** `ErrorResponse.code` es texto libre (`src/routers/v1/openapi.py:21-24`), y no
  hay en ninguna parte una lista de los códigos posibles. Hay unos 25: los de `STATUS_CODES`
  (`src/exceptions.py:22-38`), más `invalid_request`, `build_blocked`, `downgrade_refused`, `via_change_refused`,
  `catalog_pending`, `quota_exceeded`, `rate_limited`, `upstream_error`, `invalid_token`, `insufficient_scope`,
  `dangerous_action` y `cross_origin`.
- **Falla 3, la pista contradice el permiso:** el 409 `downgrade_refused` termina con «Para fijarlas igual, repite con
  confirm_downgrade=true.» (`src/services/modpack.py:621`), y el `via_change_refused` con «repite con confirm_via=true»
  (`:929`). A una **clave**, repetir así le da 403 `dangerous_action`. La pista manda al agente a un callejón; para
  una clave debería decir que lo hace una persona en el panel.
- **No es `application/problem+json`** (sin `type`, `title`, `status`). No hace falta para un agente, pero es la forma
  estándar (RFC 9457 §3).

### 2.7 C7 límite de tasa: **parcial**
- **Pasa:** la clave tiene un límite de 120 por minuto (`src/library/auth/rate.py:25`), y su 429 lleva
  `code: rate_limited` y `Retry-After` (`:36-38`). Todo 429 que sabe cuánto esperar lo dice (`src/exceptions.py:67-69`).
- **Falla:**
  - el 429 está documentado en **12 de 66** operaciones (medido), y el límite de la clave vale para todas;
  - la descripción de 429 no nombra `rate_limited` (`src/routers/v1/openapi.py:45-47`);
  - **ninguna respuesta documenta una cabecera** (`Retry-After` incluido: 0 en el volcado, medido);
  - `/llms.txt` no dice nada de 429, `rate_limited`, `Retry-After` ni de las 120 por minuto (`src/web/llms.md`);
  - no hay cabeceras de cuota restante (`RateLimit`, borrador, ni `X-RateLimit-*` como GitHub).

### 2.8 C8 paginación: **falla**
- Tres formas distintas:
  - `bundle_audit` usa `before` (id) y `limit` 1–200 (`src/routers/v1/modpack.py:289-292`);
  - `knowledge_find` usa `before` (fecha) y `before_id`, sin `limit` (`src/routers/v1/knowledge.py:103-104`);
  - el resto de las listas no tiene ni tope ni cursor: `bundle_find`, `project_find`, `mod_list`, `build_find`,
    `note_find`, `replacement_find`, `modrinth_project_find`, `server_find`.
- Ninguna devuelve un «siguiente» (ni cabecera `Link` ni campo): el cliente arma el cursor con el último elemento.
- `/llms.txt` no explica la paginación.

### 2.9 C9 seguridad e idempotencia por operación: **parcial**
- **Pasa (en prosa):** la descripción de cada operación dice si solo lee, si encola un trabajo, y si es peligrosa para
  una clave (`DANGEROUS_403`, `src/routers/v1/openapi.py`); `/llms.txt` lista lo peligroso y lo que solo hace el panel
  (`src/web/llms.md:12-17`, `## Only in the panel`). Lo peligroso se niega en el servidor (d-7985ee-658aa9,
  d-7985ee-f37029): las marcas serían solo información.
- **Falla (en máquina):**
  - ninguna operación lleva una marca legible por un programa: 0 extensiones `x-` (medido);
  - un generador de herramientas no puede saber, sin leer prosa, que `build_create` encola trabajo, que `project_remove`
    destruye, o que `server_update_build` nunca la hace una clave;
  - las operaciones solo del panel (`server_create`, `server_update_build`, `server_rollback`…) están en el mismo
    esquema que ve una clave, y una herramienta generada de ellas siempre dará 403.
- **Idempotencia:** PUT y DELETE lo son por método (RFC 9110 §9.2.2). Varios POST tienen clave natural (`NoteCreate.key`,
  `IssueMark.key`; un solo trabajo activo por clave en `Job.key`, `src/model/jobs.py:19-21`), pero no se dice en
  ninguna parte qué POST se puede repetir sin efecto doble. No hay `Idempotency-Key`.

### 2.10 C10 autenticación: **pasa, con un matiz**
- `HTTPBearer` declarado en las 66 operaciones (`tests/test_openapi.py::test_the_schema_declares_http_bearer_on_every_operation`);
  401 con `WWW-Authenticate` y `invalid_token`/`not_authenticated`, 403 con `insufficient_scope` y `dangerous_action`
  (`src/exceptions.py`, `InvalidToken`, `InsufficientScope`, `DangerousForKey`); `/llms.txt` explica la clave `mpc_…`,
  dónde se crea y qué alcance tiene (`src/web/llms.md:3-17`).
- **Matiz:**
  - el `WWW-Authenticate: Bearer error="insufficient_scope"` no lleva el atributo `scope` con el área que falta
    (RFC 6750 §3.1, «MAY»); el `detail` sí la nombra, en prosa;
  - el `securityScheme` no tiene `description` (medido: `{"type": "http", "scheme": "bearer"}`).

### 2.11 C11 versionado y obsolescencia: **parcial**
- **Pasa:** el prefijo `/v1`; `info.version` sale de `VERSION` (`main.py:97`), que `scripts/build.sh:11` fija como
  `<versión>+<commit>`.
- **Falla:** ninguna operación usa `deprecated`, no hay `Deprecation`/`Sunset`, y no hay una política escrita de qué
  cambia dentro de `/v1` sin aviso (¿un campo nuevo?, ¿un renombre de `operationId`?).

### 2.12 C12 tamaño de las respuestas: **parcial / no medido**
- **El esquema completo pesa 228 728 bytes** (medido). A unos 4 caracteres por token (ASUNCIÓN) son unos 57 000
  tokens: más que los 25 000 a los que Claude Code corta la respuesta de una herramienta (Anthropic, resumen). Un agente
  que hace `curl /openapi.json` lo recibe truncado, salvo que lo guarde y lo filtre con `jq`. No hay forma de pedir un
  tag solo.
- Las listas sin tope (§2.8) devuelven el objeto entero: `bundle_find` trae cada `ModpackBundle` con sus `projects`,
  `local_files`, `pins` y decisiones. **No se midió** el tamaño de una respuesta real (no hay datos aquí).
- **Los ids:** cada documento sale con `_id`, opcional y anulable en el esquema
  (`components/schemas/ModpackBundle/properties/_id`). `/llms.txt` dice «pick one by its `id`»
  (`src/web/llms.md:25`): un agente que busca `id` no lo encuentra.

### 2.13 C13 idioma de los mensajes: **falla** (d-7985ee-9352c3)
La regla es «`/v1` sigue en inglés (lo leen scripts)» (d-7985ee-9352c3, `src/web/messages.py:3`). Hoy un cliente de
`/v1` recibe castellano por cuatro vías. La lista sale del recorrido del AST (226 literales fuera del panel). Aquí
quedan los que llegan a `/v1`; los que solo ven el panel, Discord o los logs van al final.

**a) El `detail` de un error, con una clave** (un agente lo recibe):

| Dónde | Texto (abreviado) | Ruta de `/v1` |
|---|---|---|
| `src/routers/v1/modpack.py:535` | «Falta el archivo (campo «archivo»)» | `modpack_import_mrpack` (422) |
| `src/routers/v1/openapi.py:41` | «El archivo pesa más de 1 GiB» (el ejemplo del 413 en el esquema) | documentación |
| `src/library/import_uploads.py:108` | «El archivo pesa más de {}» | `modpack_import_mrpack` (413) |
| `src/exceptions.py:163` | «Preparando el catálogo de Modrinth para este modpack…» (`CatalogPending`) | `modpack_resolve` lo convierte en 202; en otras rutas, 409 |
| `src/exceptions.py:168` | «Buscando en Modrinth cómo corre este mod con el puente…» (`BRIDGE_PENDING`) | `project_add` (409 `catalog_pending`, `src/services/modpack.py:1099`) |
| `src/services/modpack.py:75-78` | «No se puede congelar este lock: …», «{}: falta decidir si va en el servidor», «la resolución no terminó» | `build_create` (409 `build_blocked`) |
| `src/services/modpack.py:124-125` | «Ya hay un build normal/sin aprobar en curso…» | `build_create` (409) |
| `src/services/modpack.py:210` | «La versión fijada de ese mod cambió mientras tanto…» | `pin_set` (409) |
| `src/services/modpack.py:228`, `:488-494`, `:621` | «Baja de versión: … Bajar un mod puede romper mundos y configs.», «el build {}», «el servidor «{}»», « Para fijarlas igual, repite con confirm_downgrade=true.» | `bundle_update`, `pin_set` (409 `downgrade_refused`) |
| `src/services/modpack.py:589`, `:607` | «'{}' no puede quedar vacío», «'{}' no es un puente para {}» | `bundle_update` (422) |
| `src/services/modpack.py:694`, `:696` | «No hay ninguna decisión que guardar», «Demasiadas decisiones de una vez (máximo {})» | `bundle_update` (422) |
| `src/services/modpack.py:781`, `:793` | «Ese mod no tiene una versión fijada con orígenes», «…la versión de origen «{}»» | rutas de pins |
| `src/services/modpack.py:882`, `:885`, `:896`, `:949` | «Ese proyecto no está en el modpack…», «La versión no es de ese proyecto», «Esa versión cambia la vía del mod…» | `pin_set`, `project_versions` |
| `src/services/modpack.py:921`, `:926-929` | «Ese mod ya está instalado en su versión nativa…», «{}: vía {} → nativa ({}). {VIA_RISK} Para hacerlo igual, repite con confirm_via=true.» y `VIA_RISK` (`src/library/bridges.py:45`) | `bundle_via` (409/422) |
| `src/services/modpack.py:946` | «Solo se puede aceptar beta o alpha para un mod» | `bundle_update` (422) |
| `src/services/modpack.py:1475` | «Modrinth no conoce el mod «{}»» | `project_add`, `pack_replace` |
| `src/services/modpack.py:1664` | «Se puede volver a actualizar en {} s» | `modpack_catalog` (429) |
| `src/services/modpack.py:2481`, `:2529` | «El build {} está sin aprobar: apruébalo primero.», «Aprueba el build antes de marcarlo estable.» | `build_recommend`, `build_patch` |
| `src/services/modpack.py:2693` | «Escanea el servidor antes de comparar» | `server_compare` |
| `src/services/modpack.py:2359`, `src/services/modpack_import.py:247` | «Un build/Una importación sin quién lo pidió no se hace…» | defensa interna; no debería verse |
| `src/services/modpack_import.py:47-48`, `:190`, `:564`, `:567` | «Esta instalación no tiene clave de CurseForge…», «CurseForge no respondió al código…», «Escribe el código de perfil de CurseForge», «Esa dirección no es de Modrinth…», «Escribe la URL, el slug o el id…» | rutas de importación (422/404) |
| `src/services/knowledge.py:33-34`, `:184`, `:207`, `:216`, `:225`, `:253`, `:299`, `:318`, `:361`, `:363` | «La entrada cambió mientras tanto…», «Ya hay una entrada para estos mods», «Solo quien la marcó…», «Escribe en una línea qué pasa»… | rutas de `knowledge` (409/422/403) |
| `src/services/notes.py:19`, `:21`, `:53`, `:60`, `:65`, `:94` | «La nota cambió mientras tanto…», «Esa clave ya es de otra nota…», «Solo quien escribió la nota la edita»… | rutas de `notes` |
| `src/services/update_check.py:42-44` | «Este modpack todavía no tiene build…», «…solo tiene builds sin aprobar ({numbers})…», «Ya hay una revisión en curso…» | `update_check_latest` (si lo lanza ahí; no se siguió) |
| `src/services/diagnostics.py:44` | «Los días del diagnóstico son {}» | panel (la descarga de diagnóstico no está en `/v1`); se lista por si acaso |

**b) El `detail` de un error, solo con sesión** (rutas de `/v1` que ninguna clave alcanza, d-7985ee-658aa9):
`src/services/pterodactyl.py:63-70`, `:145`, `:229`, `:590`, `:781`; `src/services/update.py:154`, `:156`. Un
agente con clave no los ve; un script con la cookie de sesión, sí.

**c) Dentro del trabajo que devuelve `job_get`** (`Job.error` y `Job.progress.label`, `src/model/jobs.py:8-12`, `:34`):
- los errores de leer un archivo subido: `src/library/mrpack_import.py:74-197` (12 textos: «El archivo no es un .mrpack: …»), `src/library/prism_import.py:56-107` (8), `src/library/cf_import.py:60-129` (11);
- los de importar desde Modrinth: `src/services/modpack_import.py:52`, `:378`, `:382`, `:415`, `:417`, `:421`, `:423`, `:520`;
- la clave revocada a mitad de trabajo: `src/services/api_keys.py:58`;
- las etiquetas de progreso: `src/services/modpack.py:1717`, `:1728`, `:2404`; `src/services/modpack_import.py:262-309`; `src/services/pterodactyl.py:46`.

**d) Como dato en un cuerpo de respuesta** (no son errores: son campos):

| Campo | Dónde se escribe | Rutas |
|---|---|---|
| `Problem.detail` del lock | `src/library/resolution.py:433-705` (11 textos: «{}, fijada por {}, ya no está en Modrinth», «sin versión para {} con {}…», «Fabric API no convive con Forgified Fabric API…») | `modpack_resolve`, `resolution_get`, `mod_list`, 409 `build_blocked` |
| `LockEntry.reason` | `src/library/resolution.py:207-209`, `:409` («en el modpack», «agregado por el admin», «pedido por el admin», «versión del modpack, fuera de las etiquetas de Modrinth») | `modpack_resolve`, `resolution_get`, `build_get` |
| `ModRow.native` | `src/services/modpack.py:1359-1363` («alcanza», «detrás», «otro canal»): valores de enum en castellano | `mod_list` |
| `PinOrigin.problem` | `src/library/pins.py:68-77` («no está publicada en Modrinth», «es {}, fuera de los canales del modpack») | `bundle_get`, `bundle_find`, `pin_set`, `project_versions` |
| las etiquetas de origen | `src/library/pins.py:27-28` (`ORIGIN_LABEL`: «versión del modpack», «resolución») | por seguir: dónde termina `ORIGIN_LABEL` no se verificó |
| `widen_hint` | `src/services/knowledge.py:415-425` («Probablemente sea compatible…») | `knowledge_*` (si la ruta la devuelve; no se siguió) |

**e) No llegan a `/v1`** (panel, Discord o logs), según el recorrido de quién importa cada módulo:
- solo los importan rutas del panel: `src/library/attention.py`, `src/library/onboarding.py` y `src/library/mod_filters.py`;
- los mensajes de Discord: `src/services/modpack.py:2418`, `src/services/update.py:196-478`, `src/services/update_check.py:348-354`;
- las razones del escaneo en texto: `src/library/scan.py:32-42` (el escaneo guarda un código; el texto lo arma el panel con `full_reason_text`);
- `src/library/changes.py`, `src/library/history.py`, `src/library/knowledge.py:78`: los usa `ModpackService` para vistas del panel (`mod_history`, la vista previa). **No se verificó** ruta por ruta que ninguna de `/v1` los devuelva;
- `src/services/update_check.py:74-75`: errores de configuración al arrancar.

**Cuánto es:** unos 70 `detail` de error (a y b), unos 40 textos de trabajo (c) y unos 25 de datos (d).

### 2.14 C14 `/llms.txt`: **parcial**
- **Pasa el formato:** H1, cita, H2 con listas de enlaces (`tests/test_openapi.py::test_llms_txt_follows_the_llmstxt_format`),
  con el flujo, las siete áreas y lo que queda en el panel; cada `operationId` que nombra existe
  (`::test_every_operation_llms_txt_names_exists_with_its_tag`).
- **Falla:**
  - **los enlaces van a `/docs#/<tag>/<operationId>`**, la página de Swagger UI, que es HTML que arma JavaScript
    (`src/routers/v1/docs.py:57-62`). Un agente que la baja con curl no ve la operación. llmstxt.org pide enlazar
    contenido legible para un LLM;
  - le faltan:
    - qué hacer ante cada código (`build_blocked`, `catalog_pending`, `downgrade_refused`, `rate_limited`);
    - cada cuánto sondear un trabajo y cuáles son sus estados finales (`src/web/llms.md:19` dice solo «until its
      `status` is final»);
    - la paginación;
    - el tope de 120 por minuto;
    - el aviso de contenido no confiable;
  - **tiene un error:** dice `id` cuando el campo es `_id` (§2.12).

### 2.15 C15 trabajo asíncrono: **parcial**
- **Pasa:** 11 operaciones responden 202 con el `Job` en el cuerpo (medido), así que el estado está embebido, como pide
  RFC 9110 §15.3.3; `job_get` lo sigue.
- **Falla:**
  - sin `Location: /v1/job/{id}` en el 202 (no hay ninguna cabecera `Location` en `src/`);
  - sin `Retry-After` para el sondeo;
  - `Job.status` no es enum (§2.4);
  - `/llms.txt` no nombra los estados finales.

### 2.16 C16 contenido no confiable: **falla**
- Nada lo marca. `VersionNote.text`/`error`, `KnownIssue.summary` y las descripciones de proyectos de Modrinth
  (`ModRow.description`) los escribe otra persona o un tercero.
- No lo dicen ni el esquema ni `/llms.txt`.

### 2.17 C17 cantidad de herramientas: **parcial**
- 66 operaciones, agrupadas en 7 tags descritos (`src/routers/v1/__init__.py:41-89`), con prefijos razonables
  (`bundle_`, `build_`, `note_`, `knowledge_`, `server_`).
- Falla:
  - no se puede pedir el esquema de un solo tag (§2.12);
  - las 12 operaciones que una clave nunca puede usar (contadas a mano de las descripciones: 11 de las 16 de
    servidores, todas menos las cinco lecturas, más `knowledge_status`) no se distinguen
    de las demás para un generador de herramientas (§2.9).

### Otros hallazgos
- `bundle_create` responde 200 y `note_create`/`knowledge_mark` responden 201 (medido): no es uniforme crear.
- El 403 de `bundle_find` y `server_find` está documentado aunque esas listas no lo dan por área
  (`errors(403)`). Probablemente es el 403 `cross_origin`; no se verificó.

## 3. Trabajo propuesto

Ordenado por prioridad: valor para un agente dividido por costo. Los tamaños son a ojo, en minutos de un agente con
el gate, sin contar la revisión del dueño. **Qué es «lo que ve el usuario» lo decide el dueño**: donde un cambio altera
lo que un cliente recibe, se dejan las opciones, con la recomendada primero y sin decidir.

### Prioridad 1: barato, y quita trampas

| # | Cambio | Min | Archivos | Test que lo fija |
|---|---|---|---|---|
| T1 | `/llms.txt`: cambiar `id` por `_id`; agregar una sección de errores con qué hacer ante cada `code`; los estados finales de un trabajo y cada cuánto sondear; el tope de 120 por minuto, `rate_limited` y `Retry-After`; la paginación; el aviso de contenido no confiable; la política de versiones (T17) | 45 | `src/web/llms.md` | `tests/test_openapi.py`: la guía nombra `_id`, `rate_limited`, `Retry-After`, cada código de T8 y los estados de `Job.status` |
| T2 | La pista de `downgrade_refused` y `via_change_refused` a una **clave**: en vez de «repite con confirm_…=true», decir que lo hace una persona en el panel | 30 | `src/services/modpack.py:621`, `:929`; `src/web/messages.py` si cambia el texto del panel | `tests/test_api_key_dangerous.py`: el 409 a una clave no nombra `confirm_downgrade`/`confirm_via` |
| T3 | El 429 en todas las operaciones, con `Retry-After` declarado en `headers` y `rate_limited` en la descripción | 40 | `src/routers/v1/openapi.py` (`errors()` siempre suma 429; `DEFAULTS[429]`) | `tests/test_openapi.py`: toda operación documenta 429 con la cabecera `Retry-After` |
| T4 | El 202 lleva `Location: /v1/job/{id}` (y opcionalmente `Retry-After: 2` como pista de sondeo); `Job.status` como `Literal` | 45 | `src/routers/v1/*.py` (las 11 rutas 202, un helper común), `src/model/jobs.py:24` | un test por las 11 rutas: el 202 trae `Location`; el esquema de `Job.status` es un enum de 4 valores |
| T5 | Rechazar los campos desconocidos en los cuerpos (`extra="forbid"` en los 10 modelos de cuerpo → `additionalProperties: false`, 422 `invalid_request`) | 75 | `src/model/modpack/project.py` y los demás modelos de cuerpo, `ViaChange` en `src/routers/v1/modpack.py`; revisar que el panel no mande campos de más | `tests/test_openapi.py`: todo cuerpo JSON declara `additionalProperties: false`; un test de ruta: `PATCH` con `pinz` da 422 |

**Opciones de T5** (cambia lo que recibe un cliente que hoy manda campos de más):
- **A, rechazar** (recomendada): 422 con el campo nombrado. Ejemplo: `{"pinz": …}` → 422
  `extra_forbidden`. Precio: 75 min, y un cliente que hoy manda basura deja de funcionar (no hay clientes externos
  conocidos).
- B, rechazar solo en `/v1` y no en el panel: el mismo modelo con dos configuraciones. Precio: unos 120 min y dos
  modelos que mantener.
- C, dejarlo y documentarlo. Precio: 5 min; el agente sigue creyendo que un cambio mal escrito se hizo.

### Prioridad 2: lo que más ayuda a elegir y a recuperarse

| # | Cambio | Min | Archivos | Test que lo fija |
|---|---|---|---|---|
| T6 | **`/v1` en inglés, los errores** (9352c3): pasar a inglés los ~70 `detail` de §2.13 a y b, y los ~31 de leer archivos y ~8 de importar (c), con su entrada en el catálogo del panel para que el panel siga en castellano | 240 | §2.13 a–c; `src/web/messages.py` | un test con el AST, como `tests/test_redesign_copy.py`: todo `raise` alcanzable desde `/v1` tiene `detail` sin rasgos castellanos y entrada en `MESSAGES`; lista de excepciones que solo se vacía |
| T7 | Marcas por operación en máquina: `x-access` (`read`/`edit`, el área, o `panel-only`), `x-safety` (`read-only`, `idempotent`, `creates`, `destructive`, `queues-job`) y `x-dangerous-for-key` (los campos o confirmaciones que dan 403 `dangerous_action`), derivadas de `KEY_METHODS`, `OPERATOR_METHODS` y del método HTTP. Siguen el vocabulario de `ToolAnnotations` de MCP (pistas) | 90 | `src/routers/v1/openapi.py`, `src/routers/v1/docs.py` (un `openapi()` propio que las agrega) | `tests/test_openapi.py`: toda operación tiene las tres; `x-access` coincide con la frase «Needs …»; lo de `DANGEROUS_REQUESTS` de `tests/test_routes_key_scopes.py` aparece en `x-dangerous-for-key` |
| T8 | Errores con datos (RFC 9457 §3.2) y códigos como enum. `ErrorResponse.code` pasa a enum, con una tabla de códigos en `/llms.txt`. Extensiones: `build_blocked` → `problems` y `undecided`; `downgrade_refused` → `downgrades` (mod, de, a); `via_change_refused` → `project_id`, `to_native`; `catalog_pending` → `job_id`; `rate_limited`/`quota_exceeded` → `retry_after` | 120 | `src/exceptions.py` (`http_error_handler`, un `extra()` por clase), `src/routers/v1/openapi.py` | `tests/test_exceptions*.py`: cada clase con datos los entrega; `tests/test_openapi.py`: el enum de `code` coincide con las clases de `src/exceptions.py` |
| T9 | Enums de respuesta: `Job.kind`, `AuditEvent.action`, `AvailableUpdate.kind`, `ModRow.native` | 60 | `src/model/jobs.py`, `src/services/modpack.py:277`, los modelos de auditoría | `tests/test_openapi.py`: esas propiedades tienen `enum` |
| T10 | Una descripción por parámetro (los 72) y `pattern` de ObjectId en los `id` de ruta; `project_id` dice «Modrinth project id or slug» (o lo que sea, a verificar) | 120 | `src/routers/v1/*.py` | `tests/test_openapi.py`: todo parámetro tiene `description`; todo `{id}` de modpack, nota, entrada o trabajo tiene `pattern` |
| T11 | Un esquema por tag y enlaces de `/llms.txt` legibles por un LLM: `/openapi.json?tag=modpack` (o `/openapi/<tag>.json`), y en la guía, enlaces a ese esquema o a una página markdown por operación, en vez de `/docs#…` | 105 | `src/routers/v1/docs.py`, `src/web/llms.md` | `tests/test_openapi.py`: cada tag da un esquema válido con solo sus operaciones y por debajo de, por ejemplo, 80 KB; cada enlace de la guía devuelve `text/markdown` o JSON |

**Opciones de T6 y del idioma** (lo que lee un cliente de `/v1` y lo que ve una persona en el panel; decide el dueño):
- **A, los errores en inglés y los datos como están** (recomendada para empezar): T6 sola. Ejemplo: un 409
  `build_blocked` dice «Cannot freeze this lock: Sodium: server side undecided»; `Problem.detail` sigue «sin versión
  para…», y la guía dice que el texto de los datos está en castellano y que se ramifica por `kind`. Precio: 240 min.
  Cumple 9352c3 en los errores.
- B, todo en inglés: T6 más los datos de §2.13 d (`Problem.detail`, `LockEntry.reason`, `PinOrigin.problem`,
  `ModRow.native`), con traducción en el borde del panel, como los errores. Ejemplo: `LockEntry.reason` = «added by the
  admin» y el panel muestra «agregado por el admin». Precio: 240 + unos 300 min. Los datos ya guardados en MongoDB
  (`PinOrigin.problem`, los locks de builds viejos) quedarían en castellano: haría falta una migración o una traducción
  al leer.
- C, datos con código y texto: cada dato gana un `code` estable (como `Problem.kind`) y el texto sigue en castellano.
  Ejemplo: `{"reason_code": "admin_added", "reason": "agregado por el admin"}`. Precio: unos 180 min sobre A.
- D, no traducir y escribir en `/llms.txt` y en d-7985ee-9352c3 que los textos están en castellano. Precio: 10 min.
  Contradice 9352c3, que habría que reemplazar.

**Opciones de T7** (qué ve una clave en su esquema):
- **A, marcar las operaciones solo del panel con `x-access: panel-only` y dejarlas** (recomendada): el agente las ve y
  sabe que no son para él. Precio: incluido en T7.
- B, sacarlas del esquema que ve una clave (un `openapi()` por credencial). Ejemplo: una clave ve 54 operaciones, una
  sesión 66. Precio: unos 60 min más; el esquema pasa a depender de quién lo pide, y se cachea peor.
- C, sacarlas a un tag `panel`. Precio: 15 min; cambia el enlace profundo de esas operaciones (`/docs#/<tag>/…`).

### Prioridad 3: completitud

| # | Cambio | Min | Archivos | Test que lo fija |
|---|---|---|---|---|
| T12 | Paginación uniforme en toda lista que crece (`limit` 1–200 con un valor por defecto, cursor `before`, y un `next` en la respuesta o una cabecera `Link: rel="next"`) | 210 | `src/routers/v1/{modpack,knowledge,notes,modrinth}.py`, las bases de datos de cada lista | un test por lista: con `limit=1` devuelve uno y un cursor que lleva al segundo; `tests/test_openapi.py`: toda lista tiene `limit` |
| T13 | Una descripción por propiedad de los esquemas de respuesta (430 que faltan), empezando por `Job`, `Lock`, `LockEntry`, `Problem`, `ModRow`, `ModpackBundle` | 390 | `src/model/**`, `src/library/resolution.py`, `src/services/modpack.py` | `tests/test_openapi.py`: toda propiedad tiene `description`, con una lista de excepciones que solo se vacía |
| T14 | Ejemplos de respuesta en las operaciones del flujo (`bundle_find`, `bundle_get`, `modpack_resolve`, `build_create`, `job_get`, `mod_list`) | 90 | `src/routers/v1/*.py` | `tests/test_openapi.py`: esas seis tienen un ejemplo 2xx que valida contra su `response_model` |
| T15 | Idempotencia escrita por operación: qué POST se puede repetir sin efecto doble (`note_create` con `key`, `knowledge_mark` con `key`, `build_create` con su trabajo activo único) y cuáles no | 45 | descripciones en `src/routers/v1/*.py`, `src/web/llms.md` | lo cubre T7 (`x-safety: idempotent`) |
| T16 | `scope` en `WWW-Authenticate` del 403 `insufficient_scope` (por ejemplo `scope="modpacks:edit"`) y `description` en el `securityScheme` | 20 | `src/exceptions.py` (`InsufficientScope`), `main.py` o `docs.py` | `tests/test_routes_key_scopes.py`: el 403 lleva `scope` |
| T17 | Política de versiones en `/llms.txt`: qué es compatible dentro de `/v1` (campos nuevos, códigos nuevos) y qué no (renombrar un `operationId` o un campo); `deprecated: true` y la cabecera `Deprecation` cuando toque | 15 | `src/web/llms.md` | el de T1 |
| T18 | Descripciones de 3 frases o más en las operaciones que tienen 2 | 30 | `src/routers/v1/*.py` | subir el mínimo de `test_every_operation_has_a_description_of_several_sentences` a 3 |

**Opciones sueltas** (cambian lo que recibe un cliente):
- **El nombre del id**:
  - **A, documentar `_id` y marcarlo obligatorio en las respuestas** (recomendada). Precio: 30 min;
  - B, servir `id` en `/v1` (un `serialization_alias`). Precio: unos 90 min, y el panel y los tests que leen `_id`
    cambian.
- **`bundle_create` con 201**:
  - A, sí, como `note_create`. Precio: 15 min; rompe a quien compare con 200;
  - **B, dejarlo** (recomendada): no le cuesta nada a un agente.
- **Cabeceras de cuota restante** (`RateLimit`/`RateLimit-Policy` del borrador 12, o `X-RateLimit-*` como GitHub):
  - A, agregarlas. Precio: 60 min; el borrador puede cambiar;
  - **B, esperar a la RFC** (recomendada): `Retry-After` alcanza para 120 por minuto.
- **`Idempotency-Key`** (borrador `draft-ietf-httpapi-idempotency-key-header-09`, al estilo de Stripe):
  - A, implementarla en los POST. Precio: unos 180 min y una colección nueva;
  - **B, no** (recomendada): los POST que importan ya tienen clave natural (T15), y AGENTS.md ya prohíbe reintentar
    escrituras hacia afuera.
- **Errores como `application/problem+json`** (`type`, `title`, `status`):
  - A, adoptarlo. Precio: unos 60 min sobre T8; cambia el `Content-Type` de los errores;
  - **B, quedarse con `{detail, code}` más extensiones** (recomendada): un agente no lo necesita, y `code` cumple el
    papel de `type`.

### El total
- **Prioridades 1 a 3, con las opciones recomendadas:** T1–T18 suman **1 770 min, unas 30 horas**. Por prioridad:
  - P1: 235 min;
  - P2: 735 min;
  - P3: 800 min.
- **Con todas las opciones caras** (T6 en B, ids como `id`, cabeceras de cuota, `Idempotency-Key`, problem+json):
  unos **2 430 min** (+300 de B, +60 de servir `id`, +60 de cuota, +180 de `Idempotency-Key`, +60 de problem+json).

## 4. Lo que no se pudo verificar
- **Ninguna llamada real a la API:** ni con un agente que lea `/llms.txt` y la use, ni tamaños de respuesta con datos.
  Lo de §2.12 sobre listas es inferencia del esquema.
- **El corte de 25 000 tokens de Claude Code** viene de un resumen de *Writing tools for agents*, y la cuenta de tokens
  del esquema es una estimación (4 caracteres por token, ASUNCIÓN).
- **La clasificación de §2.13** sale del AST más una revisión a mano. No se siguió ruta por ruta:
  - si `update_check_latest`, `knowledge_*` (`widen_hint`), `ORIGIN_LABEL`, `changes.py` y `history.py` llegan a una
    respuesta de `/v1`;
  - un texto armado con concatenaciones que no tenga rasgos castellanos en sus partes literales se le pudo escapar al
    filtro.
- **Las fuentes de OpenAI, GitHub, Stripe y la página de llmstxt.org** se leyeron como resumen («(resumen)»), igual que
  el borrador de RateLimit. Las RFC (6585, 6750, 8594, 9110, 9457, 9745) y la página de MCP `ToolAnnotations` se
  leyeron en el texto.
- **No se leyeron** las tarjetas de `.agents/knowledge/` ni se corrió `bundle.py lookup`. Quien implemente T5, T6 o T8
  (contratos y datos) tiene que correrlo antes.

## Fuentes

Consultadas el 2026-12-03.
- OpenAPI Specification 3.1.0 — https://spec.openapis.org/oas/v3.1.0.html (§4.8.2.1, §4.8.10.1, §4.8.12.2, §4.8.17.1,
  extensiones `x-`, Link Object)
- llms.txt, la propuesta — https://llmstxt.org/ (resumen)
- RFC 9457, Problem Details for HTTP APIs — https://www.rfc-editor.org/rfc/rfc9457 (§3, §3.1, §3.2)
- RFC 6750, OAuth 2.0 Bearer Token Usage — https://www.rfc-editor.org/rfc/rfc6750 (§3.1)
- RFC 6585, Additional HTTP Status Codes — https://www.rfc-editor.org/rfc/rfc6585 (§4, 429)
- RFC 9110, HTTP Semantics — https://www.rfc-editor.org/rfc/rfc9110 (§9.2.2, §10.2.3, §15.3.3)
- RFC 9745, The Deprecation HTTP Response Header Field — https://www.rfc-editor.org/rfc/rfc9745
- RFC 8594, The Sunset HTTP Header Field — https://www.rfc-editor.org/rfc/rfc8594
- IETF, RateLimit header fields for HTTP, draft-12 (2026-11-20, borrador) —
  https://datatracker.ietf.org/doc/html/draft-ietf-httpapi-ratelimit-headers (resumen)
- IETF, The Idempotency-Key HTTP Header Field, draft-09 (borrador) —
  https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/ (resultado de búsqueda, no leído)
- Anthropic, Define tools — https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools (leída por la
  redirección de `implement-tool-use`)
- Anthropic, Handle tool calls — https://platform.claude.com/docs/en/agents-and-tools/tool-use/handle-tool-calls
- Anthropic, Writing effective tools for agents — https://www.anthropic.com/engineering/writing-tools-for-agents (resumen)
- OpenAI, Function calling — https://developers.openai.com/api/docs/guides/function-calling (resumen)
- Model Context Protocol 2025-11-25, schema (`ToolAnnotations`, `CallToolResult.isError`) —
  https://modelcontextprotocol.io/specification/2025-11-25/schema
- Stripe, Agents and AI on Stripe — https://docs.stripe.com/building-with-llms.md (redirige a la página de agentes;
  `.md` en cada página)
- Stripe, Idempotent requests — https://docs.stripe.com/api/idempotent_requests
- GitHub, Rate limits for the REST API — https://docs.github.com/en/rest/using-the-rest-api/rate-limits-for-the-rest-api (resumen)
- GitHub, Using pagination in the REST API — https://docs.github.com/en/rest/using-the-rest-api/using-pagination-in-the-rest-api (resumen)
