# Diseño: un CLI para que una IA use la aplicación, y que sirva a una persona

Fecha: 2026-12-07. Investigación: `docs/research/2026-12-07-cli-para-ia.md`. Estado: decisiones del dueño tomadas
(d-7985ee-490507, 75ef8a, 59220e, d9648d); espera su aprobación del documento.

## Para qué

El dueño pidió (2026-12-07) un CLI «pensado sobre todo para que una IA interactúe con la aplicación de forma más fácil,
pero también utilizable por humanos», siguiendo «una forma estándar de CLI para interactuar con la IA». Descartó un
servidor MCP (d-7985ee-2730aa). Un agente de código (Claude Code, Codex, Gemini CLI) ya sabe usar una terminal: la guía
de Claude Code dice que un CLI es «usually the easiest way in» y que un agente aprende uno nuevo con `--help`.

No hay un estándar formal de CLI para agentes (investigación §4). El CLI sigue las convenciones que se repiten en todas
las fuentes: JSON para un programa, datos en stdout y mensajes en stderr, ningún prompt, códigos de salida con
significado, errores que dicen cómo corregir, y la clave por entorno.

## Metas, no metas y antimetas

**Metas:**
- Un agente opera la aplicación entera desde la terminal, con la clave de API de una persona, sin leer el esquema a
  mano.
- Una persona usa el mismo CLI y lee tablas, no JSON.
- El CLI no se desfasa de la API: lo que la API agrega, el CLI lo tiene sin tocarlo.

**No metas:**
- Hacer lo que la API no hace. El CLI no agrega lógica de negocio: cada decisión sigue en el servidor.
- Reemplazar el panel. Lo que es solo del panel (`x-access: panel-only`) sigue siéndolo: el CLI lo muestra marcado y el
  servidor lo rechaza.
- Un servidor MCP (d-7985ee-2730aa).

**Antimetas** (fracasa aunque funcione):
- Que una acción destructiva corra sin que quien la pide lo haya dicho explícitamente.
- Que una escritura se reintente sola: una respuesta perdida no dice si ya se hizo (la misma regla que AGENTS.md pone a
  las llamadas hacia afuera).
- Que la clave quede escrita en un argumento, en el historial de la shell o en la salida.
- Que un agente quede esperando una respuesta interactiva.

## Enfoques considerados

- **A, genérico:** arma sus comandos desde `/openapi.json`. Nunca se desfasa y cubre las 66 operaciones; los flujos
  de varios pasos (resolver, esperar un trabajo, volver a resolver) quedan incómodos.
- **B, a mano por flujo:** más cómodo, pero se desfasa con cada cambio de la API y cubre solo lo que alguien escribió.
- **C, híbrido: el elegido por el dueño (2026-12-07).** El núcleo de A más unos pocos atajos escritos a mano para los
  flujos que más cuestan. Aprovecha lo que la prioridad 2 dejó en el esquema: `operationId` cortos, `x-safety`,
  `x-access`, una página `.md` por operación y el esquema por operación.

## Lo decidido

- **El enfoque C** (d-7985ee-490507).
- **El nombre:** el comando `modpack`, en `clients/modpack/` (d-7985ee-75ef8a). Ejemplo: `modpack build <id> --wait`.
- **Las librerías:** Typer y httpx, fijados en el `pyproject.toml` del paquete (d-7985ee-59220e). Typer arrastra rich,
  pydantic, shellingham y una copia de Click: sus licencias se leen en la fuente antes de fijarlos, y se escriben en el
  README del paquete.
- **`--yes`:** el servidor marca `destructive` los DELETE y los PUT que reemplazan una colección entera (hoy
  `pack_replace`), y el CLI exige `--yes` para todo lo `destructive` (d-7985ee-d9648d).

## Lo que propone este diseño (decisiones del agente, a confirmar por el dueño)

### Dónde vive y cómo se instala
- Un paquete aparte, `clients/modpack/`, fuera de la imagen Docker y fuera de `src/`, con su propio `pyproject.toml`
  y el punto de entrada `modpack`.
- Python 3.12, como el resto del repositorio (d-7985ee-7bc399).
- Se instala con `uv tool install ./clients/modpack` o `pipx install ./clients/modpack`. Publicarlo en PyPI no es
  parte de esto.

### Configuración y credencial
- `MODPACK_URL`: la dirección del servidor (por ejemplo `https://modpacks.ejemplo`).
- La clave tiene el prefijo `mpc_` (el del servidor); el comando no.
- `MODPACK_API_KEY`, o `MODPACK_API_KEY_FILE` con la ruta a un archivo que la contiene. Nunca un flag. Si el archivo es legible
  por otros (permisos más abiertos que `0600`), el CLI avisa por stderr y sigue.
- Un archivo opcional `~/.config/modpack/config.toml` (XDG) con `url` y `api_key_file`. El entorno gana sobre el archivo.
- La clave nunca aparece en la salida, ni en `--dry-run` ni en un error.

### El núcleo genérico
- `modpack ops [--tag T]`: las operaciones, con `x-access` y `x-safety`. Una persona ve una tabla; un programa, JSON.
- `modpack describe <operationId>`: la página markdown del servidor (`/docs/op/<id>.md`), tal cual.
- `modpack call <operationId> [k=v ...] [--body JSON | --body @archivo | --body -]`: llama a la operación.
  - Los `k=v` van a los parámetros de ruta y de query, según lo que declara el esquema. Un nombre que la operación no
    tiene es un error de uso (código 2) antes de enviar nada.
  - `--body -` lee el cuerpo de stdin, para que un agente pase JSON sin escribir un archivo.
- `modpack guide`: `/llms.txt`, para que un agente lea el flujo antes de empezar.
- `modpack schema [--tag T | --operation ID]`: el esquema, entero o cortado.
- **Lo que no es JSON** (decisión del agente, tras la revisión): `call` acepta `--file campo=@ruta` para una subida
  multipart (`modpack_import_mrpack`, hasta 1 GiB, enviada por partes, nunca reintentada) y `-o ruta` para una
  respuesta binaria (`build_mrpack`). Sin `-o`, una respuesta binaria no se escribe en una terminal: el CLI termina
  con código 2 y dice que use `-o`; a una tubería sí la escribe. `--dry-run` muestra el nombre y el tamaño del archivo,
  no su contenido.
- **Esperar cualquier trabajo** (decisión del agente): `call --wait` sigue el `Location` de cualquier 202, no solo en
  los atajos, cada 2 s y por defecto hasta 600 s (`--timeout`). Los códigos 10 y 11 valen para cualquier espera.
- **Lo solo del panel** (decisión del agente): el CLI usa siempre una clave, y una clave nunca alcanza una operación
  `x-access: panel-only`. `call` la rechaza sin enviarla, con código 4, y dice que se hace en el panel: no gasta una
  de las 120 peticiones por minuto de la clave.
- **El esquema se guarda en caché** en `~/.cache/modpack/` (XDG), por servidor, una hora. `modpack refresh` lo baja de nuevo, y
  una operación que no está en la caché provoca una bajada antes de fallar.

### Los atajos (decisión del agente: el dueño no dijo para qué tarea lo usaría primero)
Siguen el flujo de `/llms.txt`. Cada uno llama a las mismas operaciones que `call`, y un test del gate comprueba que
sus `operationId` existen en el esquema:
- `modpack modpacks`: `bundle_find`.
- `modpack modpack <id>`: `bundle_get`.
- `modpack mods <id>`: `mod_list`.
- `modpack resolve <id> [--wait]`: `modpack_resolve`. Con `--wait`, si responde 202 (falta catálogo) sigue el trabajo y
  resuelve otra vez.
- `modpack add <id> <ref>...`: `project_add`.
- `modpack build <id> [--wait]`: `build_create`, y con `--wait` sigue el trabajo hasta su estado final.
- `modpack job <id> [--wait] [--timeout S]`: `job_get`, con espera opcional.
- `modpack servers [--modpack <id>]`: `server_find`; con `--modpack`, **todos** los servidores vinculados a ese
  modpack. Un modpack puede estar en varios servidores (el dueño, 2026-12-07): ningún atajo ni ninguna vista supone
  uno solo, y `modpack modpack <id>` lista todos los suyos.

### Seguridad de las acciones
- **Lo destructivo exige `--yes`.** Lo decide el esquema, no una lista del CLI: una operación con `destructive` en
  `x-safety` sin `--yes` termina con código 2 y no envía nada.
- `--dry-run` en cualquier operación que no sea de lectura: imprime el método, la URL y el cuerpo que enviaría, sin la
  clave, y no envía nada.
- **Nunca reintenta una escritura.** Una lectura (`x-safety` con `read-only`) que recibe 429 espera lo que dice
  `Retry-After` y reintenta hasta 3 veces; una escritura que recibe 429 termina con su código.
- `x-dangerous-for-key` se muestra en `describe`: un agente sabe antes de intentar qué le va a responder 403.

### Salida
- **JSON cuando stdout no es una terminal**, o con `--json`. El cuerpo de la respuesta, tal cual.
- **Tabla o clave-valor cuando es una terminal**, para una persona. `--json` fuerza JSON también en una terminal.
- `--fields a,b.c`: solo esos campos (con puntos para anidar), en las dos salidas, para ahorrar contexto.
- Respeta `NO_COLOR`. El color es solo para la terminal.
- **Los errores van a stderr**: en JSON, el cuerpo del error de la API tal cual (`{detail, code, …}`); en una
  terminal, `code: detail`. El `code` de la API nunca se traduce.

### Códigos de salida
Documentados en `modpack --help` y en el README del paquete:

| Código | Cuándo |
|---|---|
| 0 | éxito |
| 1 | un error que no es ninguno de los de abajo |
| 2 | uso: un comando, un parámetro o un cuerpo mal formado; lo destructivo sin `--yes` |
| 3 | 401: falta la clave, o no autentica |
| 4 | 403: la clave no alcanza, o la acción es solo del panel |
| 5 | 404 |
| 6 | 409: un conflicto con el estado |
| 7 | 422 de la API |
| 8 | 429 después de los reintentos, o en una escritura |
| 9 | 5xx o un servicio externo caído |
| 10 | un trabajo terminó en `failed` |
| 11 | `--timeout` se cumplió esperando un trabajo |

### Introspección
- `modpack --help` y `modpack <comando> --help` para una persona y un agente.
- `modpack help --json`: los comandos del CLI (atajos y núcleo) con sus argumentos, en JSON. No hay un estándar para esto
  (investigación §4): el formato es propio y se documenta.

### Verificación
- **Tests en el gate** (`tests/test_cli_*.py`; decisión del agente, tras la revisión): el CLI recibe un transporte
  inyectable. Dos capas:
  - **sin MongoDB, en todo gate local:** el transporte se conecta con el `TestClient` a la app real, con los servicios
    reemplazados por dobles en el contenedor de dependencias, como ya hace `tests/test_api_key_auth.py`. El esquema y
    las rutas son los de verdad; los datos, de los dobles (un modpack, un trabajo que llega a `done` o a `failed`);
  - **con MongoDB** (`@pytest.mark.network`, en CI y en `scripts/test-mongo.sh`): un recorrido de punta a punta,
    listar, resolver, construir y esperar el trabajo.

  Lo que se prueba:
  - cada atajo, y `call` con parámetros de ruta, query y cuerpo;
  - lo destructivo sin `--yes`;
  - `--dry-run`, sin que se envíe nada y sin la clave en la salida;
  - cada código de salida;
  - JSON frente a terminal;
  - los reintentos de una lectura con 429, y la ausencia de reintento en una escritura;
  - `--wait` hasta un trabajo terminado y hasta el `timeout`.
- `mypy` cubre `clients/modpack`. El entorno de hatch del gate instala el paquete (`clients/modpack` en modo editable),
  así que Typer y httpx entran al entorno de desarrollo y de CI, nunca a la imagen.
- **En el servidor:** `src/routers/v1/marks.py` marca `destructive` los PUT que reemplazan una colección entera, y
  `tests/test_operation_marks.py` lo fija (d-7985ee-d9648d).
- **No se verifica:** un agente real usándolo contra el servidor real. Eso queda para el dueño, con su clave.

### Documentación
- `clients/modpack/README.md`: instalar, configurar, los comandos, los códigos de salida y un ejemplo para un agente.
- `/llms.txt` gana una sección corta: «Desde una terminal, `modpack`», con cómo instalarlo y un ejemplo.
- AGENTS.md: una línea en el mapa.

## Lo que queda al constructor

- La forma exacta de la tabla para una persona, mientras siga las columnas que el esquema da.
- Cómo se organiza el código dentro de `clients/modpack/`.
- Los nombres internos.
- Los textos de ayuda en inglés, siguiendo `docs/guia-de-textos.md` §5: entran «sin ver» para el dueño.
