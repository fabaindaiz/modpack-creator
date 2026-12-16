# AGENTS.md

Guía para asistentes de código en este repositorio: **invariantes, y dónde está todo lo demás**.
Cada regla dice qué se rompe si se ignora y qué la hace cumplir. `CLAUDE.md` solo importa este
archivo: es la única fuente (d-7985ee-b4786f).

## Qué es

**modpack-creator**: una API (FastAPI) para crear y gestionar modpacks de Minecraft. Consulta mods
en Modrinth, guarda el estado en MongoDB (Beanie) y opera servidores a través de Pterodactyl.
Autenticación por OIDC con sesión en cookie.

**Dónde corre:** en un servidor del dueño, conectado a su propio panel de Pterodactyl. Las
acciones contra el panel (subir, borrar, apagar) ocurren sobre **servidores de juego reales**, y
nada de eso se puede observar desde el entorno de desarrollo.

- Entrada: `main.py`. Configuración: `.env.yaml` (plantilla en `.env.default`; nunca se versiona).
- Capas: `src/routers/v1/` y `src/routers/web/` (el panel) → `src/services/` → `src/database/` y
  `src/library/api/client/` (Modrinth, Pterodactyl, CurseForge, Discord, metas de loaders). Modelos en `src/model/`. Inyección de dependencias en `src/dependences.py`.
- Archivos ejemplares: `src/database/modpack.py` (una clase de base de datos),
  `src/services/modrinth.py` (un servicio), `src/library/api/client/modrinth.py` (un cliente).

## Invariantes

Decididas, no preferencias. `docs/decisions.md` indexa cada una con lo que la hace cumplir.

- **Python 3.12, uno solo**: la imagen, `.mypy.ini` y hatch dicen lo mismo. En 3.12 las
  anotaciones se evalúan al definir: un nombre sin importar en una firma rompe el arranque
  completo, y en 3.14 no se nota. *Audit* `python_versions` (d-7985ee-7bc399).
- **Los routers solo inyectan servicios**, los de `/v1` y los del panel (`src/routers/web/`).
  Un router nunca pide un `*Database` ni un `*API`.
  `LAYERING_BASELINE` de `scripts/audit.py` está vacía desde el 2026-10-01 y no vuelve a crecer.
  *Audit* `layering` (d-7985ee-16ed28).
- **Ningún argumento por defecto mutable.** Un `headers: dict = {}` compartido acumuló la
  cabecera `Authorization` de Pterodactyl y la mandó a otros hosts. Las funciones de
  `src/library/api/` devuelven un dict nuevo; nunca modifican el que reciben. *Audit*
  `mutable_defaults`, `tests/test_http_client.py` (d-7985ee-147399).
- **La app importa y el cableado de dependencias coincide con los constructores.** Un servicio
  con la base equivocada no falla hasta que alguien llama al endpoint. `tests/test_startup.py`
  (d-7985ee-313583).
- **Todo `Document` está registrado en `init_beanie`** (`src/model/__init__.py`); si no, lanza al
  primer uso. *Audit* `registration` (d-7985ee-8eb944).
- **La configuración obligatoria falla cerrada**: `getenv` sin default lanza; nunca le pongas un
  default a `SESSION_SECRET`, `MONGODB_URI` ni a un token. Toda variable obligatoria está en
  `.env.default`. *Audit* `env_template` (d-7985ee-2e4d10).
- **No reintentes escrituras externas.** Un POST/PATCH/PUT/DELETE a Pterodactyl, Modrinth o
  CurseForge no lleva `backoff` sobre `Exception`: una respuesta perdida no dice si el servidor ya se
  apagó o el archivo ya se borró. Los POST que solo leen (los de Modrinth por hash, `POST
  /v1/mods/files` de CurseForge) están en `IDEMPOTENT_POSTS`. *Audit*
  `retried_writes` (d-7985ee-05d032).
- **Pterodactyl es de solo lectura salvo que se habilite.** Toda escritura del cliente de
  Pterodactyl pasa por `PterodactylAPI._write`, y sin `PTERODACTYL_WRITES: "enabled"` se rechaza
  antes de enviar nada. Leer y escanear servidores nunca lo necesita. *Audit* `ungated_writes`,
  `tests/test_write_gate.py` (d-7985ee-5739fc).
- **Una acción peligrosa se sugiere, nunca es automática**: cambiar de loader un mod, agregar o quitar
  un puente, bajar una versión. Solo una actualización segura (más nueva, por la misma vía, en los
  canales del pack, sobre el piso) ocurre sola. Lo hacen cumplir los tests de cada acción
  (d-7985ee-56a529).
- **Un mod nunca retrocede de versión** salvo por un pin: bajar un mod rompe mundos y configs. El
  resolvedor toma como piso la versión del build vigente y la del último escaneo de cada servidor
  vinculado (la más nueva que sirve para el target), y el chequeo diario no anuncia nada anterior.
  `tests/test_resolution.py`, `tests/test_resolution_service.py`, `tests/test_update_check.py`
  (d-7985ee-6dc34c).
- **CurseForge solo con la clave propia del dueño** (`CURSEFORGE_API_KEY`): sin ella el cliente está
  apagado. De CurseForge no se guarda nada (un `fileID` pasa a sha1 y se busca en Modrinth); la
  clave nunca va incrustada, no se comparte, y no sigue redirecciones. El código de perfil (endpoint
  no documentado) vive aislado en un método. `tests/test_curseforge_client.py`,
  `tests/test_modpack_import.py`, `tests/test_startup.py` (d-7985ee-9473a9).
- **Toda subida de importación reserva su disco temporal antes de leerse**: Starlette escribe el
  archivo en `/tmp` pasado 1 MiB y un zip de Prism llega a 1 GiB. La ruta reserva su
  `Content-Length` contra `IMPORT_TMP_MAX_MIB` y lo que no cabe se rechaza sin escribir nada.
  La subida aceptada se copia para su trabajo en `/tmp/modpack-imports`, contando contra el mismo
  límite, y la copia que ningún trabajo sostiene la borra un barrido (d-7985ee-4c3f11).
  `tests/test_upload_budget.py`, `tests/test_web_import.py` (d-7985ee-a40d58).
- **Contrasta cada llamada externa con su especificación** antes de escribirla: rutas, métodos y
  forma del cuerpo están en `docs/references.md`. `tests/test_api_contracts.py` comprueba método,
  ruta y cuerpo de los clientes contra esa especificación; el gate no habla con las APIs reales.
- **Autenticarse no es estar autorizado.** Solo entra quien está en un grupo de
  `OIDC_ALLOWED_GROUPS` o tiene un email verificado de `OIDC_ALLOWED_EMAILS`; la identidad es
  `iss` + `sub`, nunca el email. `tests/test_auth.py` (d-7985ee-8befe2, d-7985ee-361ed0).
- **Sin CORS salvo orígenes nombrados**, y la sesión `SameSite=lax`, `https_only`, de horas
  (`main.py`, d-7985ee-4e4aee). Un origen de `CORS_ALLOW_ORIGINS` solo lee: toda escritura de
  otro origen da 403 en el chequeo de mismo origen (d-7985ee-491c83).
- **Los permisos de operador viven en los servicios.** Actualizar, hacer rollback, importar un
  servidor y asociarlo exigen el rol de operador (importar un modpack es de editor) (`OIDC_OPERATOR_GROUPS`), y lo chequea el servicio
  con `operator_only`, no la ruta: si no, una ruta nueva, de `/v1` o del panel, lo salta. Una
  sesión sin `groups` es editor. Un método de servicio nuevo que escribe agrega su fila a
  `## Acciones y roles` de `docs/decisions.md` en el mismo commit: sin ella falla el barrido (con los límites de `tests/test_routes_roles.py`). *Tests* `tests/test_roles.py`, `tests/test_routes_roles.py`
  (barrido de rutas), `tests/test_operator_actions.py` (d-7985ee-edef1e, d-7985ee-b4719f).
- **Una petición insegura solo vale si viene del mismo origen, y toda respuesta lleva la CSP.**
  `Sec-Fetch-Site` distinto de `same-origin` (o un `Origin` ajeno) da 403; sin `<script>` ni
  `style=` inline en el panel. Detrás de un proxy hace falta `FORWARDED_ALLOW_IPS`: sin él el
  esquema llega mal y el chequeo rechaza al propio panel. `tests/test_web_security.py`
  (d-7985ee-491c83).
- **Un permiso denegado no se esquiva**: ni redirección de shell, ni `sed`, ni otra herramienta. Se
  avisa y se sigue con lo demás. Es disciplina (peldaño 1): nada la hace cumplir (d-7985ee-794d11).
- **Un comando nunca espera stdin**: sin heredocs canalizados a `cat` ni lecturas interactivas; un
  comando así colgó a un subagente dos veces. **Una sesión detiene todo proceso y contenedor que
  arrancó**: dos veces quedaron procesos sobrantes que ocupaban puertos y falseaban resultados.
- **Los datos de MongoDB viven en el volumen `mongodb-data`**: nunca `docker compose down -v`, y
  `MONGO_VERSION` nunca menor que la que escribió los datos (d-7985ee-398653). Cualquier cambio
  de despliegue que toque datos sigue un runbook de `docs/runbooks/`.

## Archivos que no se editan a mano

- `.env.yaml`: secretos; ni se lee ni se edita. Lo hacen cumplir los permisos de
  `.claude/settings.json` (lo que nombra el archivo) y su sandbox de Bash, que niega leerlo también a
  un `grep -r` o a un script: probado con un canario (d-7985ee-57db37, d-7985ee-9b97fa). Docker, podman,
  `scripts/test-mongo.sh` y `scripts/visual-sweep.sh` corren fuera del sandbox (`excludedCommands`),
  escritos tal cual, sin argumentos ni redirecciones; `build.sh`, `run.sh`, `stop.sh` y `update.sh`
  también usan docker y se corren con `!`; `demo.sh`, el dueño en una terminal propia (queda corriendo).
- `.agents/` salvo `carrier.toml`, `proposals/`, `incoming/` y `evaluation-*.md`: lo genera el repositorio home.
  Una mejora es una propuesta (`bundle.py propose`).

## Comandos

```bash
./scripts/check.sh     # el gate = hatch run gate: bundle, audit, typecheck, tests (lo mismo que CI)
./scripts/test-mongo.sh # el gate con un MongoDB descartable: sin él, los tests de base se saltan
hatch run tests -k x   # un test
./scripts/build.sh     # docker build de la imagen
./scripts/run.sh       # docker compose up -d
./scripts/stop.sh      # docker compose down
./scripts/update.sh    # git pull + build + run
./scripts/demo.sh      # la demo local: datos de demo, MongoDB descartable, Chromium con sesión de operador
```

El entorno es hatch con Python 3.12 (`pyproject.toml`); las dependencias salen de
`requirements.txt` (d-7985ee-d0f29c).

## Verificación

**El gate es CI** (`.github/workflows/check.yml`, d-7985ee-fd2a8d): un cambio no está listo si
`scripts/check.sh` no pasa. Los tests se escriben antes que el código que describen, y se ven
fallar. Los tests de base corren contra un MongoDB real: en CI siempre, en local solo con
`scripts/test-mongo.sh` (d-7985ee-1a2f53). Ningún test abre una conexión sin
`@pytest.mark.network`, y ninguno resuelve un nombre fuera de localhost (d-7985ee-1a20c1). Lo que el gate **no** cubre, y hay que decirlo en el
reporte: los datos de producción, el login OIDC, cualquier llamada real a
Modrinth, Pterodactyl o CurseForge, el límite de cuerpo del proxy (1 GiB) y el disco temporal del
contenedor, y el aspecto del panel: los tests miran el HTML, no cómo se ve, así que
la revisión visual (anchos de 360, 768 y 1280 px, claro y oscuro) es manual:
`./scripts/visual-sweep.sh [salida]` (no va en el gate; requiere Docker y Chromium, ver el README,
"Revisión visual"). `./scripts/visual-probe.sh <página> [<contexto>]` mide una página en un contexto y corre
fuera del sandbox como el barrido (`excludedCommands`), con argumentos validados contra listas fijas. La imagen Docker no la cubre `check.sh` sino el job `image` de CI (construye, importa `main`,
revisa los assets y el compose); el despliegue real sigue sin verificarse. Skill `verify`.

**El gate va en dos niveles** (d-7985ee-4f24d6): por tarea, `hatch run typecheck` y los tests de lo tocado,
encadenados al commit; el gate completo (`scripts/check.sh`, y `scripts/test-mongo.sh` con la VM encendida) en cada
punto de integración (fin de un hito, merge, push de `main`, cierre), corrido en segundo plano. Un commit se reporta solo después de leer su hash nuevo.
**El CLI tiene su propio gate** (d-7985ee-b2857f): un cambio que solo toca `clients/modpack/` y sus tests pasa por
`./scripts/check-cli.sh` (`hatch run gate-cli`), y no por el completo. Los tests del CLI que usan la app del servidor
están marcados `server` y corren solo en el gate completo, que se corre al sacar un release del CLI.

Un cambio de comportamiento lee `.agents/method/topics/implementation.md` mientras se escribe.
Un texto nuevo o cambiado, del panel o de `/v1`, sigue `docs/guia-de-textos.md` y entra como «sin ver» hasta que el
dueño lo aprueba (d-7985ee-70ee61).

## Commits

El usuario es el único autor: sin `Co-Authored-By` ni otra línea de atribución. Conventional
Commits (`feat:`, `fix:`, `docs:`, `test:`, `build:`, `ci:`, `chore:`). Solo cuando se pide
(d-7985ee-8b8db2).

**Versiones:** una tanda nueva no sube la versión por sí sola. Subir el minor o el major lo autoriza
el dueño; sin su autorización, el trabajo sale en la versión en curso (d-7985ee-a95f45).

## Registro

Cada sesión que cambia algo deja una entrada en `.claude/logs/agent-changelog.md`, arriba, con un
id de `bundle.py id s "<título>"`: qué, por qué, qué salió mal en el camino, qué quedó sin hacer y
qué no se pudo verificar.

Una cifra de uso (tokens, minutos) entra a un registro solo por `bundle.py usage measure`, nunca
escrita a mano ni de memoria (d-7985ee-38376a).

## Método y conocimiento (`.agents/`)

- **Un cambio que toque estado, contratos, datos, seguridad o verificación** corre
  `bundle.py lookup "<qué vas a hacer, en inglés>"` antes de decidir (el router no encuentra en castellano); si no
  encuentra, lee `.agents/knowledge/INDEX.md` entero. Abre solo las tarjetas que enlaza; decide con su
  *Applies if* y *Not when*, corre su chequeo antes de dar algo por hecho. Si una invariante de
  aquí contradice una nota, gana la de aquí y se dice. Una revisión en contexto limpio, solo si se
  pide, va al subagente `knowledge-reviewer`; si un cambio borra o reescribe datos guardados o toca
  autenticación y nadie la pidió, ofrécela en una línea.
- **Privacidad:** nada escrito en `.agents/` ni en lo que sale de este repositorio identifica a
  un repositorio privado, a su gente ni a sus usuarios; `bundle.py privacy .agents` lo comprueba.
- **Los procedimientos propios de este repositorio mandan.** Un procedimiento de `.agents/method/`
  nunca reemplaza uno de aquí; donde nombra un archivo, formato, paso o regla de commit que este
  repositorio define distinto, gana el de aquí y `.agents/carrier.toml` `adapted` lo registra.
- **Las llamadas a herramientas independientes van juntas**, en un mismo mensaje.
- **Las decisiones del dueño se preguntan como dice `.agents/method/prompt-context.md` §15:** en un
  mensaje, cada opción con un ejemplo y su precio, la recomendada primero; si son más de las que caben
  en un mensaje, con la skill `decision-review`. Se muestran todas las opciones razonables, sin filtrar
  hacia la preferida; una combinación o una opción no recomendada se respeta y se registra (dueño,
  2026-10-03).
- **Antes de desarrollar o cambiar algo importante** (modelo de datos, llamadas externas, despliegue,
  arquitectura) se lee la documentación primaria (la oficial, el código de la librería, la
  especificación) y se dice qué dice antes de escribir código; un arreglo mecánico que un test ya
  prueba puede seguir (dueño, 2026-10-01).
- **Un rechazo de `declined` se reconsidera** cuando una release nueva trae otra vez la misma
  propuesta, o un motivo que ya no se sostiene (dueño, 2026-10-12): se vuelve a poner frente al dueño,
  no se descarta en silencio.
- **Un plan de más de una sesión usa la plantilla de plan del bundle** (`.agents/method/templates/plan.md`),
  desde el plan de F3: estimado y real por tarea, los gates declarados antes de empezar, y `bundle.py plan
  calibrate` y `plan page`. Los títulos de sección quedan en inglés, porque `plan page` los lee; el cuerpo va en
  español (dueño, 2026-12-02; d-7985ee-9409ac).
- **«Continúa» sobre un plan en curso lo ejecuta solo, hasta el final** (dueño, 2026-12-08; d-7985ee-681709),
  con la sección *Running unattended* de la skill `plan`, sin preguntar si hacerlo:
  1. **Leer el plan:** cada tarea queda hecha, lista o bloqueada. Bloqueada es la que espera a otra tarea o a una
     puerta de *The owner's*.
  2. **Repartir lo listo en carriles** con la skill `lanes`, por archivos disjuntos. Van hasta tres agentes a la vez
     (`[delegates]`); el hilo principal orquesta. Los agentes no hacen commits: el orquestador corre el nivel por tarea del gate
     (typecheck y los tests de lo tocado) y hace el commit encadenado.
  3. **Cuando cierra una tarea:** el nivel por tarea del gate, commit y fila del plan al día. Lo que esperaba a esa tarea se lanza enseguida,
     sin volver a preguntar.
  4. **Cuando cierra un hito:** revisión en contexto limpio y arreglos con test primero. Otra ronda sobre los arreglos,
     hasta que no quede ningún hallazgo importante; uno menor se arregla o queda en el roadmap con su motivo.
  5. **Una puerta del dueño no detiene la corrida:** solo se detiene lo que depende de ella. Sus preguntas se juntan en
     un mensaje al final, cada una con su opción recomendada.
  6. **El final se verifica:** el gate y `scripts/test-mongo.sh` en verde, ningún hallazgo ni observación sin destino,
     el plan y el registro al día, y la rama subida. Recién entonces se mezcla en `main` y se reporta.
- **Las skills del bundle** (en `.claude/skills/`, instaladas con `bundle.py install-skills`). Se invocan por su nombre: solas casi no se disparan
  (eval de 0.0.40):
  - `plan` para un plan de más de una sesión, con su precio;
  - `lanes` para repartirlo entre agentes en paralelo, hasta tres a la vez (`[delegates]` de `carrier.toml`);
  - `brief` para pasar el trabajo a otro agente o máquina;
  - `close` para cerrar la sesión;
  - `decision-review`, `user-walk` y `next`;
  - `edit-docs` para la documentación.

  Las propias del repositorio son `verify` y `state-review`.

## Mapa

| Dónde | Qué responde |
|---|---|
| `docs/decisions.md` | qué está decidido y qué lo hace cumplir |
| `docs/blocks.md` | cada restricción que encuentra un agente (permisos, sandbox, guardia) y quién la cumple |
| `docs/plan.md` | la visión, el modelo objetivo y el orden en fases |
| `docs/plan-de-trabajo.md` | cómo seguir: decisiones previas, la rutina de cada sesión, la fase 0 en sesiones |
| `docs/roadmap.md` | qué está en curso, qué sigue y dónde choca |
| `docs/guia-instalacion.md` | cómo instalar en un servidor nuevo, de cero a un panel que funciona |
| `docs/runbooks/` | pasos para el servidor que no se pueden probar en CI (migraciones de datos) |
| `docs/research/` | las investigaciones completas, fechadas: de plataformas y arquitectura a importar modpacks, CurseForge/Prism, requests, construcción de modpacks y jugadores |
| `docs/superpowers/` | las specs de diseño y los planes de cada lote |
| `docs/references.md` | qué dicen las especificaciones externas, y qué cambió aquí por eso |
| `docs/guia-de-textos.md` | cómo se escribe un texto del panel y de `/v1`, y cómo entra uno nuevo |
| `docs/requirements.md` | requisitos funcionales |
| `scripts/audit.py` | las reglas estructurales, ejecutables |
| `.claude/logs/agent-changelog.md` | qué cambió cada sesión, y por qué |
| `src/library/api/README.md` | el cliente HTTP común |
| `clients/modpack/README.md` | el CLI `modpack`: la API desde una terminal, para un agente o una persona, con su clave |
| `.agents/README.md` | qué contiene el bundle y qué archivos son de este repositorio |
