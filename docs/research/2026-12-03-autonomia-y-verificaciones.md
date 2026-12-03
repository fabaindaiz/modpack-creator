# Desarrollo más autónomo: cada verificación en su herramienta (2026-12-03)

El dueño pidió, el 2026-12-03, replantear el flujo de trabajo. Quiere que los agentes avancen más solos, y que cada regla
que hoy depende de su atención o de la palabra de un agente la haga cumplir la herramienta que corresponda. El punto de
partida fue el push: lo bloquea el sandbox (no lee la clave SSH) y lo frena la regla «push solo cuando lo pido». Su
consigna para este documento: «revisemoslo investigando, numerando y explorando».

**Cómo se hizo:**
- **Inventario.** Un agente leyó las reglas del repositorio, las globales del dueño, la configuración, las skills y el
  registro. Contó los incidentes con `bundle.py count`, no de memoria. Resultado: 78 reglas numeradas (anexo A).
- **Herramientas.** Otro agente leyó solo fuentes primarias (code.claude.com, git-scm.com y docs.github.com), con cada
  URL citada (anexo B). Ninguno de los dos probó nada en la máquina.
- **Exploración.** La escribí yo, sobre los dos anexos.

**Peldaños** del inventario:

| Peldaño | Significa |
|---|---|
| 1 | solo escrita |
| 2 | un chequeo que avisa, o que corre solo si alguien lo llama |
| 3 | un chequeo que bloquea en el gate o en CI |
| 4 | imposible por configuración |

## Resumen

- **De las 78 reglas, 46 están en el peldaño 1:** solo las sostiene la palabra de un agente o la atención del dueño. Las
  decisiones del dueño están casi todas ahí (11 de 12), y las de push y ramas, 4 de 6.
- **Lo que mejor funcionó fue mover una regla a una herramienta.** El hook contra stdin (R60) llevaba más de 25
  incidentes en 8 o más sesiones, y desde que existe no hubo ninguno.
- **Tres hechos de la investigación** deciden casi todo:
  1. **El tope de agentes ya es una opción.** `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` existe (v2.1.217 o más) y hace
     cumplir R57, que falló dos veces, sin escribir un hook.
  2. **El control fiable del push es el hook `pre-push` de git,** versionado con `core.hooksPath`. Ve cualquier forma del
     comando y recibe las refs y los SHA. Una regla de permisos por texto (`Bash(git push *)`) no atrapa `git -C . push`.
     Límite: `--no-verify` salta el hook.
  3. **GitHub no protege `main` en un repositorio privado de cuenta Free:** no hay rulesets ni ramas protegidas.
     Rechazar commits por el texto del mensaje es solo de Enterprise. Por eso la barrera tiene que ser local (hooks de
     git y el gate), y CI queda como aviso después del push.
- **Una regla vive solo en la memoria local de esta máquina:** R64, «el barrido corre solo». Hay que pasarla al
  repositorio igual.

## Exploración: qué puede pasar a cada herramienta

Cada propuesta lleva su número (E), las reglas que cubre, la herramienta, el peldaño al que sube, el costo a ojo en
minutos de un agente con el gate, y lo que no resuelve. Ninguna está decidida: las que cambian una regla del dueño están
marcadas **(dueño)**.

| # | Propuesta | Cubre | Herramienta | Peldaño | Costo | Lo que no resuelve |
|---|---|---|---|---|---|---|
| E1 | Push a `main` automático tras el gate. Un hook `pre-push` versionado (`.githooks/`, `core.hooksPath`) rechaza: un push que no sea avance rápido; un force push; un commit con `Co-Authored-By`; un push a otra rama remota que no sea la de trabajo. Además corre `scripts/check.sh`. El push sale del sandbox por `excludedCommands: ["git push origin main"]`, o pasando el remoto a HTTPS **(dueño: cambia «push solo cuando lo pido»)** | R01, R02, R04, R05, R07 | hook de git + sandbox | 1 → 3 | 60 | `--no-verify` lo salta; cada clon tiene que fijar `core.hooksPath` (el gate puede comprobar que está fijado) |
| E2 | Un hook `pre-commit` rechaza un commit directo en `main` y corre el gate rápido (sin MongoDB). Un `commit-msg` exige Conventional Commits | R03, R09, R12 | hooks de git | 1 → 3 | 45 | Un commit con `--no-verify`; el gate con MongoDB sigue siendo de CI y de `test-mongo.sh` |
| E3 | `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS=3` en el bloque `env` del `.claude/settings.json` del proyecto | R57 | configuración de Claude Code | 2 → 4 | 10 | Verificar la versión instalada; la configuración la instala el dueño (R31) |
| E4 | Un hook `PreToolUse` sobre Bash rechaza `compose down -v`, `--no-verify`, `core.hooksPath=` y `push --force`, en cualquier forma del texto | R38, y los huecos de E1 y E2 | hook de Claude Code | 1 → 4 | 30 | Una forma rebuscada del comando; es una red, no una garantía |
| E5 | Un hook `Stop` avisa si al terminar quedan contenedores de podman o procesos que la sesión arrancó, y si hay cambios sin commitear en una rama de trabajo | R61, R63 | hook de Claude Code | 1 → 2 | 45 | El sandbox no ve los procesos de otro comando: la cuenta de contenedores se hace por podman, fuera del sandbox |
| E6 | Un catálogo de textos aprobados (`docs/textos-aprobados.*`) y un test del gate que extrae los textos visibles (ya lo hace `tests/test_redesign_copy.py`) y falla con uno nuevo que no esté en el catálogo. La aprobación del dueño es una página que agrega los textos al catálogo **(dueño: cómo aprueba)** | R41, R42 | gate | 1 → 3 | 180 | El tono; las capturas siguen siendo humanas |
| E7 | Una lista de dependencias aprobadas: un test del gate falla si `requirements.txt` o `package.json` suma algo que no está en la lista. Agregar a la lista es del dueño | R51 | gate | 1 → 3 | 45 | Código copiado a mano de una fuente sin licencia |
| E8 | El gate falla si la versión del proyecto sube de minor o major sin una fila del dueño que lo autorice | R50 | gate | 1 → 3 | 30 | — |
| E9 | El `pre-push` de E1 exige una entrada en el changelog más nueva que la base cuando el push trae cambios en `src/` | R65 | hook de git | 2 → 3 | 20 | La calidad de la entrada |
| E10 | Producción por permiso: `deny` de `./scripts/{build,run,update}.sh` y de `docker`/`podman` contra el compose de producción. El dueño sigue corriéndolos con `!` | R36, R37 | permisos de Claude Code | 1 → 4 | 15 | — |
| E11 | Un job de CI corre el barrido visual: build, MongoDB y Chromium. Las capturas quedan como artefacto y el job falla si una cifra empeora | R43 | CI | 2 → 3 | 120, y unos 15 min de CI por push | Aprobar el aspecto sigue siendo del dueño |
| E12 | R64 («el barrido corre solo») pasa a AGENTS.md | R64 | documento | 0 → 1 | 5 | — |
| E13 | Un hook `PreToolUse` niega leer, por cualquier camino, las rutas que ya están en `deny`: el texto del comando nombra `.env.yaml` o `~/.ssh` | R27, R32 (en parte) | hook de Claude Code | 1 → 3 | 30 | Un script que lee el archivo sin nombrarlo |

**Las que siguen siendo del dueño**, porque son juicio y no regla:
- las decisiones de producto, el stack y su contenido (R45 a R56);
- aprobar textos y capturas: E6 y E11 hacen que no se olviden, pero no deciden por él;
- producción y dispositivos: E10 los vuelve imposibles para el agente, no automáticos.

**Las que siguen en el peldaño 1, por ahora:**
- **test primero (R18):** el `red-check` del bundle no lee pytest, y sin eso no hay chequeo barato;
- **las reglas de registro y cierre** que dependen de que alguien corra `bundle.py close` (R65 a R78);
- **la forma de las preguntas al dueño** (R45 a R49).

**Un orden posible**, de mayor beneficio por costo:
1. E3, E12 y E10: unos 30 min en total.
2. E1, E2 y E4: unas 2 h 15 min. Con esto el push automático queda seguro.
3. E5 y E9.
4. E7 y E8.
5. E6 y E11: lo más caro, y lo que más le quita al dueño en cada tanda.

## Anexo A. Inventario numerado (R01 a R78)

Cada regla o punto de control que hoy depende de la atención del dueño o de la palabra de un agente, con el peldaño
en que está y qué lo hace cumplir. Leído en la rama `design/f3-visual-y-api` (HEAD f18ff1e), sin editar el repositorio.

**Peldaños** (de la consigna, no los de `.agents/method/prompt-context.md` §«The enforcement ladder», que van de 0 a 4
con otro sentido): 1 = solo escrita; 2 = un chequeo que avisa (o que corre solo si alguien lo llama); 3 = un chequeo
que bloquea en el gate o en CI; 4 = imposible por configuración (sandbox, permiso, hook, interruptor).

**Incidentes.** «N entradas «x»» es la salida de `python3 .agents/tools/bundle.py count "x"
.claude/logs/agent-changelog.md` (47 entradas en total): cuenta entradas que **mencionan** el término, no incidentes;
muchas menciones son la regla cumplida. Donde leí las coincidencias, o donde `docs/roadmap.md` («Proceso y
herramientas», L1558-1680) ya contó incidentes, se dice «incidentes: …». «sin término útil» = no hay un síntoma que la
búsqueda pueda separar de la mención normal.

Abreviaturas de ubicación: `G` = `/Users/fadiaz/.claude/CLAUDE.md` (reglas globales); `A` = `AGENTS.md`;
`D` = `docs/decisions.md`; `PC` = `.agents/method/prompt-context.md`; `S/<skill>` = `.claude/skills/<skill>/SKILL.md`;
`R` = `docs/roadmap.md`; `ST` = `.claude/settings.json` del proyecto; `SU` = `~/.claude/settings.json`.

| # | Regla | Dónde está escrita | Quién decide o actúa hoy | Peldaño | Quién la hace cumplir | Incidentes vistos | Categoría |
|---|---|---|---|---|---|---|---|
| R01 | Push solo cuando el dueño lo pide | G:39-40; S/close:210 | dueño | 4 (de hecho) | sandbox: niega leer `~/.ssh/id_*`, así que el agente no puede pushear ni cuando se le pide; no es una regla diseñada para esto | 14 entradas «push»; R: «El push va a mano» (4 pushes del período los corrió el dueño, y otra vez el 2026-10-30) | push y ramas |
| R02 | Merge a `main` solo cuando el dueño lo pide | G:39-40; S/close:210 | dueño | 1 | nada (un `git fetch . rama:main` sale dentro del sandbox) | 14 entradas «merge»; 2 «avance rápido»; ningún merge no pedido encontrado | push y ramas |
| R03 | Se trabaja en una rama, nunca directo en `main` | G:39; `.github/workflows/check.yml`:4 | agente | 1 | nada: CI corre en toda rama pero no impide un commit en `main`; no hay `.githooks` ni hooks activos en `.git/hooks` (solo `.sample`) | 25 entradas «rama» (menciones); 1 «en main» | push y ramas |
| R04 | El merge es un avance rápido, sin pull request salvo pedido | G:39-40; S/close:210 | agente | 1 | nada | 4 entradas «fast-forward», 2 «avance rápido» | push y ramas |
| R05 | El push es un paso propio, nunca encadenado a un chequeo, commit o edit | S/close:211-213 | agente | 1 | nada | sin término útil | push y ramas |
| R06 | Worktrees y ramas se borran solo los que el dueño dice | S/close:193-195 | dueño | 4 (de hecho) | sandbox: no deja escribir `.git/worktrees` ni `.git/config`; el dueño corre `git worktree remove` con `!` | 10 entradas «worktree»; R: «Git dentro del sandbox», 2 incidentes contados (copia de trabajo a medias 2026-10-30; worktrees a medio borrar 2026-11-30) | push y ramas |
| R07 | Único autor: sin `Co-Authored-By` ni otra atribución en commits o PR | G:34-38; A:153; D:328 | herramienta | 3 (+4 para el arnés) | `attribution` vacío en ST:46-50 y SU:5-9 (el arnés no agrega trailer); `bundle.py trailers` en el gate (pyproject.toml:39) y en CI; paso `trailers` de `bundle.py close` | 0 entradas «Co-Authored-By», «trailer», «atribución» | commits |
| R08 | Autor y committer de cada commit sin publicar son el dueño | D:329 | herramienta | 3 | `scripts/audit.py` `commit_identities` + `unpublished_log` (AUTHORS, L295); CI con `fetch-depth: 0` y upstream en la base (check.yml:28-54); `tests/test_audit.py` | 0 (ningún hit) | commits |
| R09 | Se commitea solo encadenado al gate (`gate && git commit`) | G:41; S/close:202-204 | agente | 2 | nada bloquea el commit local (sin hook `pre-commit`); CI corre el gate **después** del push y avisa en rojo | 1 entrada «encadenado»; 2 «en rojo» | commits |
| R10 | La cadena del commit no pasa el gate por un filtro (`\| tail`) sin `pipefail` | S/close:203-204; R:1677-1678 | agente | 1 | nada | 1 entrada «\| tail»; incidentes: 1 (un delegado, 2026-10-21, `pytest \| tail` en la cadena del commit) | commits |
| R11 | Commits solo cuando se piden | A:154-155; D:328 | dueño | 1 | nada | sin término útil | commits |
| R12 | Mensajes en Conventional Commits | A:153-154; D:328 | agente | 1 | nada (ni `bundle.py trailers` ni el audit leen el tipo) | 0 entradas «Conventional» | commits |
| R13 | Nunca un edit en el mismo comando que algo que un permiso puede rechazar | G:41-43 | agente | 1 | nada | sin término útil | commits |
| R14 | El trabajo sin commitear ajeno no se commitea salvo orden; entonces en su propio commit, tal cual | G:44-45; S/close:208-209 | dueño | 1 | nada | 2 entradas «sin commitear» | commits |
| R15 | Los delegados no commitean; el controlador revisa cada entrega y commitea | D:334 | agente (controlador) | 1 | nada (columna «—») | sin término útil | commits |
| R16 | Los commits de un delegado entran uno a uno, cada uno sobre el gate | `scripts/pick-through-gate.sh`:1-4; R:1667-1672 | agente | 2 | `scripts/pick-through-gate.sh` (se detiene en el primero rojo; `tests/test_pick_through_gate.py`); usarlo es voluntario | 3 entradas «cherry-pick», 1 «pick-through-gate»; R: armado a mano dos veces antes del script | commits |
| R17 | Un cambio no está listo si el gate no pasa; el gate es CI | A:133-134; D:19 | herramienta | 3 | job `gate` de `.github/workflows/check.yml` (`hatch run gate` = bundle, audit, typecheck, tests); `scripts/check.sh` local; job `image` | 2 entradas «en rojo»; R i-7985ee-a900ec: gate rojo durante días por el deny sobre `.env.default` (resuelto) | gate y tests |
| R18 | El test se escribe antes que el código y se ve fallar | A:134; G:69-71; `.agents/carrier.toml`:17 | agente | 1 | nada: el `red-check` del bundle está declinado porque no lee funciones de pytest | 9 entradas «visto fallar», 3 «test primero», 2 «stub»; R:1611-1619: 4 incidentes al 2026-10-13 y «varias veces» más en las tandas A, B y C | gate y tests |
| R19 | Ningún test abre red sin `@pytest.mark.network`; ninguno resuelve fuera de localhost | A:136-137; D:21 | herramienta | 3 | fixture `no_network` de `tests/conftest.py`, `tests/test_no_network.py`, `strict_markers` | R:1617: un test de base sin marcador, atrapado por el conftest | gate y tests |
| R20 | Los tests de base corren contra un MongoDB real | A:135-136; D:20 | herramienta | 3 (en CI; en local, 1: sin `test-mongo.sh` se saltan) | servicio `mongo:8.0` de CI; el fixture `mongo` falla en CI si falta la URI | R: 8 tests de MongoDB rotos también en `main` (2026-12-02, entrada s-7985ee-2aaa89) | gate y tests |
| R21 | Reglas estructurales: mypy en cero, capas, sin defaults mutables, `Document` registrado, Python único, dependencias fijadas | A:27-45; D:16-22 | herramienta | 3 | `scripts/audit.py` (`mutable_defaults`, `layering`, `registration`, `env_template*`, `python_versions`, `pinned_requirements`, `stale_idempotent_posts`); `mypy`; `tests/test_startup.py` | 5 entradas «baseline» | gate y tests |
| R22 | Cada llamada externa se contrasta con su especificación antes de escribirla | A:75-77; S/verify:26-28 | agente | 3 (parcial) | `tests/test_api_contracts.py` compara contra `docs/references.md`; que `references.md` diga lo que dice la especificación real es la palabra del agente | 6 entradas «references.md» | gate y tests |
| R23 | Un cambio de un delegado a un chequeo (filtro, baseline, exención, expectativa) lo revisa el controlador con las corridas sin filtrar | S/close:205-207 | agente (controlador) | 1 | nada (solo `LAYERING_BASELINE` está fijada vacía por el audit) | 6 entradas «filtro», 5 «baseline»; R:1676-1678 | gate y tests |
| R24 | El reporte dice lo que el gate no cubre; nunca se llama verificado lo que no corrió | A:138-146; S/verify:40-45 | agente | 1 | nada | sin término útil | gate y tests |
| R25 | Una acción peligrosa se sugiere, nunca es automática | A:55-58; D:270 | herramienta | 3 (por acción existente) | tests de cada acción (`tests/test_via.py`, `tests/test_web_bridges.py`, `tests/test_attention.py`); una acción nueva no está cubierta hasta que alguien escribe su test | sin término útil | gate y tests |
| R26 | Permisos de operador en el servicio, y todo método nuevo que escribe tiene su fila en «Acciones y roles» | A:84-89 | herramienta | 3 | `tests/test_routes_roles.py` (barrido de rutas), `tests/test_roles.py`, `tests/test_operator_actions.py` | 2 entradas «operator_only» | gate y tests |
| R27 | `.env.yaml` ni se lee ni se edita | A:106-110; D:48, D:215 | herramienta | 4 | deny `Read`/`Edit` en ST:13-14 y SU:18-21; `sandbox.filesystem.denyRead` en ST:27-29 (probado con canario). Hueco: lo que corre fuera del sandbox (`excludedCommands`) | 6 entradas «.env.yaml»; R i-7985ee-5bf19e: 2 incidentes (2026-10-04 dentro del contenedor del deploy local; 2026-12-02 `test-mongo.sh` hizo cargar el `.env.yaml` real en los tests) | secretos y configuración |
| R28 | Fuera del sandbox solo corren `docker`, `podman`, `test-mongo.sh`, `visual-sweep.sh`, `visual-probe.sh`, escritos tal cual | A:107-110; ST:37-44; D:215 | herramienta | 4 | `allowUnsandboxedCommands: false` y `excludedCommands`; `visual-probe.sh` valida sus argumentos. `docker *`/`podman *` aceptan cualquier argumento | 15 entradas «sandbox»; la entrada de L1149 registra que un script envoltorio no queda exento | secretos y configuración |
| R29 | La configuración obligatoria falla cerrada y está en `.env.default`; la línea la agrega el dueño | A:43-45; S/verify:44-45 | herramienta (+ dueño agrega la línea) | 3 | audit `env_template`, `env_template_required_marked`, `env_template_optional` | 7 entradas «.env.default»; R i-7985ee-a900ec: CI rojo del 2026-10-02 al 04 con `OIDC_OPERATOR_GROUPS` | secretos y configuración |
| R30 | `.agents/` generado no se edita a mano; una mejora es una propuesta | A:112-113 | herramienta | 4 | deny `Edit(./.agents/…)` en ST:15-21; el sandbox no deja escribir `.agents/`; `bundle.py verify` (SHA256SUMS) en el gate | 4 entradas «plantilla»; entrada L864: `export --replace` falló en el sandbox y lo corrió el dueño | secretos y configuración |
| R31 | La configuración del agente (settings, skills, hooks) la instala el dueño, no el agente | `.agents/carrier.toml`:15; D:290 | dueño | 4 | sandbox `denyWithinAllow` sobre `.claude/settings*.json`, `.claude/skills`, `.claude/hooks`, `~/.claude/*` | sin término útil | secretos y configuración |
| R32 | Un permiso denegado no se esquiva: se avisa y se sigue | A:95-96; D:330 | agente | 1 | nada (un hook `PreToolUse` quedó como decisión pendiente, D:330) | 3 entradas «denegado»; incidentes: 1 rodeo (conteo de claves de `.env.default` con `git show`, entrada L1495) y 4 casos respetados (L65, L365, L519, L1149) | secretos y configuración |
| R33 | Nada que identifique un repositorio privado, su gente o sus usuarios sale del repositorio | G:82-84; A:178-179 | herramienta para `.agents/`; agente para lo demás | 3 (en `.agents/`); 1 (PR, prompts, artifacts, servicios externos) | `bundle.py verify` corre `privacy` sobre `.agents/` en el gate; nada mira lo que sale por otras vías | 2 entradas «privacidad», 4 «privacy»; entrada s-7985ee-2ca234: borradores con FAIL `code-identifier`, rehechos antes del commit | secretos y configuración |
| R34 | Pterodactyl es de solo lectura salvo `PTERODACTYL_WRITES: "enabled"` | A:51-54; D:50 | herramienta | 4 | `PterodactylAPI._write` rechaza sin el interruptor, que vive en `.env.yaml` (el agente no lo toca); audit `ungated_writes`; `tests/test_write_gate.py` | 2 entradas «PTERODACTYL_WRITES» | producción y dispositivos |
| R35 | No se reintentan escrituras externas | A:46-50 | herramienta | 3 | audit `retried_writes` e `IDEMPOTENT_POSTS` | sin término útil | producción y dispositivos |
| R36 | Dispositivos reales y producción solo cuando el dueño lo pide | G:57-58; S/plan:36-38; S/close:160-163 | dueño | 1 | nada general (R34 cubre Pterodactyl; `docker` corre fuera del sandbox) | 14 entradas «producción», 0 «dispositivo»; ningún uso no pedido encontrado | producción y dispositivos |
| R37 | Un deploy «rápido» es build y deploy; solo sale trabajo terminado | G:57-58 | dueño | 1 | nada (`build.sh`, `run.sh`, `update.sh` los corre el dueño con `!`, A:108-109) | sin término útil | producción y dispositivos |
| R38 | Nunca `docker compose down -v` | A:100-101 | agente | 1 | nada: `docker *` está fuera del sandbox y ninguna regla lo niega | 0 entradas «down -v» | producción y dispositivos |
| R39 | `MONGO_VERSION` nunca menor que la que escribió los datos | A:101-102; D:46 | dueño | 1 (3 solo para que exista) | el compose exige la variable (`${MONGO_VERSION:?}`) y CI lo prueba (check.yml:95-103); que no baje, nada | 2 entradas «MONGO_VERSION» | producción y dispositivos |
| R40 | Un cambio de despliegue que toca datos sigue un runbook de `docs/runbooks/` | A:102-103 | agente / dueño | 1 | nada | 13 entradas «runbook» (menciones) | producción y dispositivos |
| R41 | Un texto nuevo queda «sin ver» hasta que el dueño lo aprueba, en una página por grupos, antes de mezclar a `main` | S/close:74-75; `docs/guia-de-textos.md`:161-166; D:319 | dueño | 1 | nada: la marca la pone el agente a mano y nada cuenta los «sin ver» pendientes | 2 entradas «sin ver» | texto y visual (revisión humana) |
| R42 | Los textos se escriben según `docs/guia-de-textos.md` | D:320 | herramienta (parcial) | 3 (parcial) | los tests que nombra la guía en §2 (p. ej. `tests/test_visual_round_wrapping.py`); el tono y el glosario, nada | sin término útil | texto y visual (revisión humana) |
| R43 | Revisión visual a 360, 768 y 1280 px, claro y oscuro; las capturas las aprueba el dueño | A:139-143; S/verify:34-36; D:308-310 | dueño | 2 | `scripts/visual-sweep.sh` mide y reporta, fuera del gate y de CI; aprobar es humano | 15 entradas «capturas»; R i-7985ee-466380: 3 fallos intermitentes del barrido (Ctrl+clic) | texto y visual (revisión humana) |
| R44 | Estructura y layout del panel con clases de Tailwind, sin CSS propio | D:261 | dueño (revisión del diff) | 1 | nada | 4 entradas «Tailwind» | texto y visual (revisión humana) |
| R45 | Las decisiones del dueño se preguntan según §15: un mensaje, cada opción con ejemplo y precio, la recomendada primero, sin filtrar opciones | A:184-188; PC:618-746 | dueño | 1 | nada | 4 entradas «recomendada» | decisiones del dueño |
| R46 | Modo decision-review: el inventario entero primero, luego una decisión por turno, cada respuesta registrada al llegar | G:14-17; S/decision-review:34-77; PC:641 | agente | 1 | nada (`bundle.py decisions` en el gate solo revisa la columna Status) | 6 entradas «una por turno», 5 «decision-review» | decisiones del dueño |
| R47 | El agente decide solo lo reversible en 10 min, salvo lo que ve el usuario, el stack y el contenido del dueño; lo dice en una línea y con `reverse:` | G:20-21; D:8-9; PC:627-632 | agente | 1 | nada | 0 entradas «reverse» (la búsqueda por palabra no casa `reverse:`) | decisiones del dueño |
| R48 | Las preguntas van juntas antes de trabajar solo o de un paso caro; si no, aparcadas en el roadmap | G:17-19; S/plan:52-53 | agente | 1 | nada | sin término útil | decisiones del dueño |
| R49 | Los gates del dueño se declaran en el plan antes de empezar | S/plan:34-40; D:331 | agente | 1 | nada (`plan page` lee las secciones, no exige los gates) | sin término útil | decisiones del dueño |
| R50 | Subir el minor o el major lo autoriza el dueño | A:157-158; D:326 | dueño | 1 | nada («disciplina» en D:326) | 1 entrada «minor» | decisiones del dueño |
| R51 | Nada de terceros entra sin preguntar; una fuente sin licencia solo da ideas | G:50-51 | dueño | 1 | nada (`pinned_requirements` exige versión exacta, no aprobación; el job `image` solo comprueba las licencias de htmx y lucide) | 1 entrada «terceros», 1 «licencia» | decisiones del dueño |
| R52 | Antes de algo importante se lee la documentación primaria y se dice qué dice; lo de memoria se marca ASSUMPTION | A:189-191; G:24, G:53 | agente | 1 | nada | 12 entradas «investigación», 4 «documentación primaria» | decisiones del dueño |
| R53 | Un cambio de estado, contratos, datos, seguridad o verificación corre `bundle.py lookup` antes de decidir | A:171-175 | agente | 1 | nada | 2 entradas «lookup» | decisiones del dueño |
| R54 | Una decisión no se reabre sin un hecho nuevo; un `declined` vuelve al dueño si una release trae la misma propuesta | D:11; A:193-195 | agente | 1 | nada | sin término útil | decisiones del dueño |
| R55 | Lo decidido durante la ejecución pasa a filas `unconfirmed:` para que el dueño las confirme | S/close:71-73; S/plan:54-55 | herramienta | 2 | `bundle.py decisions` (gate) y paso `decisions` de `bundle.py close` listan las filas `proposed`/`unconfirmed`; no bloquean | sin término útil | decisiones del dueño |
| R56 | El contenido que el dueño escribió no se completa: un hueco se deja y se dice | PC:735-741; G:20-21 | dueño | 1 | nada | sin término útil | decisiones del dueño |
| R57 | Hasta tres delegados a la vez, contando también los de lectura | `.agents/carrier.toml`:37-39; A:203; D:333 | herramienta (a posteriori) | 2 | paso `delegates` de `bundle.py close`: avisa al cerrar, nunca al lanzar | 2 entradas «delegados a la vez», 8 «tope»; R i-7985ee-d1ffe0: 2 incidentes (4 a la vez con 83 lanzados el 2026-12-02; 4 a la vez con 116 el 2026-12-03) | agentes y paralelismo |
| R58 | El trabajo en paralelo se reparte por archivos disjuntos, con la declaración `# lanes` | S/lanes:19-47; D:333 | herramienta (a posteriori) | 2 | `lanes check` dentro de `bundle.py close` | sin término útil; D:333 cita un reparto por tema que pisó archivos | agentes y paralelismo |
| R59 | Un delegado que descarga o escribe tiene un scratch fuera del repositorio | G:52; S/lanes:53-54 | agente | 1 | nada | 0 entradas «scratch» | agentes y paralelismo |
| R60 | Un comando nunca espera stdin (sin heredoc ni `python -`) | A:97-98; D:290 | herramienta | 4 | hook `PreToolUse` `scripts/hooks/no_stdin.py` (ST:51-63) rechaza antes de ejecutar | 8 entradas «heredoc», 8 «colgó»; R:1620-1640: en 8+ sesiones, más de 25 incidentes contados (del agente principal y de delegados), 2+ cuelgues de subagente; desde el hook, ninguno registrado | agentes y paralelismo |
| R61 | Una sesión detiene todo proceso y contenedor que arrancó | A:98-99 | agente | 1 | nada | 1 entrada «sobrantes»; R:1643-1644: 2 incidentes (procesos y contenedores de subagentes) | agentes y paralelismo |
| R62 | Nunca bloquear la sesión en una espera larga: segundo plano y seguir | G:28 | agente | 1 | nada | 3 entradas «segundo plano» | agentes y paralelismo |
| R63 | Pausa es pausa: parar agentes, merges y commits, y guardar lo que un reinicio perdería | G:25-27; S/close:22-35 | agente | 1 | nada | 6 entradas «pausa» | agentes y paralelismo |
| R64 | El barrido visual corre solo, sin otro trabajo a la vez | solo en la memoria local (`~/.claude/projects/…/memory/MEMORY.md`:3, `local-env-no-docker.md`) | agente | 1 (de hecho 0: no está en el repositorio) | nada | sin término útil; la entrada s-7985ee-2c38ba registra un barrido cortado por disco lleno | agentes y paralelismo |
| R65 | Cada sesión que cambia algo deja su entrada en el changelog, arriba, con id y qué salió mal | A:162-164; G:75-76 | agente | 2 | `bundle.py ids` en el gate valida los ids que hay; `bundle.py close` revisa ids; nada exige que la entrada exista | 4 entradas «traspaso» (menciones) | registro y cierre |
| R66 | Los ids se acuñan con `bundle.py id`, nunca se inventan | D:5-6 | herramienta | 3 | `bundle.py ids` en el gate | 4 entradas «inventado»; incidentes: 4 (L70 ids de decisión en la guía; L162 id de roadmap; L2656 y L2691 marcadores), todos reemplazados antes del commit | registro y cierre |
| R67 | El cierre nunca salta una revisión ni mergea trabajo sin revisar | G:78; S/close:34-35 | agente | 1 | nada | 27 entradas «revisión», 17 «contexto limpio» (menciones); 2 «sin revisar» (ninguna es esto) | registro y cierre |
| R68 | Las fricciones se cuentan buscando en el registro, nunca de memoria | G:75-77; S/close:113-118 | agente | 1 | nada (`bundle.py count` existe; usarlo es voluntario) | 1 entrada «de memoria» | registro y cierre |
| R69 | Lo que vive solo en memoria local pasa al repositorio | G:77; S/close:144-158 | herramienta | 2 | paso `memory` de `bundle.py close` (`memory-diff`) | 3 entradas «memory-diff»; hoy queda una regla solo en memoria local (R64) | registro y cierre |
| R70 | Los documentos vuelven a ser verdaderos al cerrar | G:75; S/close:48-79 | herramienta | 2 | paso `docs-drift` de `bundle.py close` con `docs-map.toml` | 1 entrada «docs-drift» | registro y cierre |
| R71 | Un plan de más de una sesión usa la plantilla del bundle | A:196-199; D:331 | agente | 1 | nada («disciplina» en D:331) | 4 entradas «plantilla» | registro y cierre |
| R72 | Antes de un push que termina un plan sin cierre, se ofrece el cierre | S/close:37-40 | agente | 1 | nada | sin término útil | registro y cierre |
| R73 | `AGENTS.md` es la única fuente; `CLAUDE.md` solo lo importa | A:5-6; D:327 | agente | 1 | nada (columna «—») | sin término útil | registro y cierre |
| R74 | El traspaso funciona desde otra máquina | G:78; S/close:165-173 | herramienta (parcial) | 2 | paso `machines` de `bundle.py close` | 4 entradas «traspaso» | registro y cierre |
| R75 | Cada parte del pedido se reporta como hecha o no hecha | G:11-12; S/close:42-46; PC:743-746 | agente | 1 | nada | sin término útil | registro y cierre |
| R76 | Una cifra de uso entra a un registro solo por `bundle.py usage measure` | A:166-167; D:332 | agente | 1 | el sandbox abre solo la carpeta de este portador (ST:30-32), lo que habilita el camino bueno; nada impide escribir una cifra a mano | sin término útil | registro y cierre |
| R77 | Toda investigación se escribe en el repositorio, fechada | G:49 | agente | 1 | nada | 12 entradas «investigación» (menciones) | registro y cierre |
| R78 | Revisión en contexto limpio solo si se pide; ofrecerla si se borran datos o se toca autenticación | A:175-177 | agente | 1 | nada | 17 entradas «contexto limpio» (menciones) | registro y cierre |

### Conteo

Por categoría (filas): push y ramas 6 · commits 10 · gate y tests 10 · secretos y configuración 7 · producción y
dispositivos 7 · texto y visual 4 · decisiones del dueño 12 · agentes y paralelismo 8 · registro y cierre 14. Total 78.

Por peldaño (el principal de cada fila): 1 = 46 · 2 = 10 · 3 = 14 · 4 = 8.

| Categoría | 1 | 2 | 3 | 4 |
|---|---|---|---|---|
| push y ramas | 4 | 0 | 0 | 2 |
| commits | 6 | 2 | 2 | 0 |
| gate y tests | 3 | 0 | 7 | 0 |
| secretos y configuración | 1 | 0 | 2 | 4 |
| producción y dispositivos | 5 | 0 | 1 | 1 |
| texto y visual | 2 | 1 | 1 | 0 |
| decisiones del dueño | 11 | 1 | 0 | 0 |
| agentes y paralelismo | 5 | 2 | 0 | 1 |
| registro y cierre | 9 | 4 | 1 | 0 |

### Las que más incidentes tienen (contados, no recordados)

1. R60 stdin: más de 25 incidentes en 8+ sesiones según el roadmap; desde el hook, ninguno.
2. R18 test primero: 4 contados al 2026-10-13 y «varias veces» más después (el roadmap no da la cifra).
3. R66 ids inventados: 4, todos atrapados antes del commit.
4. Empatadas con 2: R57 tope de delegados, R27 `.env.yaml` por comandos fuera del sandbox, R61 procesos sobrantes,
   R06 git dentro del sandbox.

### Dudas de clasificación

- R01 y R06 quedan en 4 por un efecto del sandbox (sin clave SSH; `.git/worktrees` de solo lectura), no por una
  regla hecha para eso: también impiden el push o el borrado **pedidos**, y por eso los corre el dueño.
- R60: el hook es configuración que bloquea antes de ejecutar; lo puse en 4, aunque es un chequeo (3) del lado del
  agente.
- R09, R57, R58, R65, R69, R70, R74: `bundle.py close` falla, pero solo si alguien corre el cierre; lo puse en 2.
- R33 (privacidad) y R22 (contratos) están en 3 solo en parte: el chequeo cubre `.agents/` y lo que el agente copió a
  `references.md`, no lo que sale por otras vías ni la especificación real.
- R64 vive solo en la memoria local de esta máquina: es peldaño 0 en la escala del método.
- R44 (Tailwind) podría ir en «gate y tests»; lo dejé en revisión humana porque hoy solo la revisión del diff lo ve.
- Los conteos de entradas incluyen la regla cumplida: «capturas», «revisión», «push» son menciones, no fallos.

## Anexo B. Lo que ofrece cada herramienta, según su documentación

Investigación del 2026-12-03, solo con fuentes primarias (docs de Claude Code en code.claude.com,
git-scm.com, docs.github.com). Las páginas se leyeron ese día; Claude Code cambia rápido y varias
capacidades citadas piden una versión mínima (se anota cuando la página la da). Lo que no sale de una
fuente primaria va marcado **SUPOSICIÓN** o **INFERENCIA** (deducido de dos citas, no dicho tal cual).

---

### 1. Hooks de Claude Code

Fuente principal: https://code.claude.com/docs/en/hooks

#### 1.1 Eventos

| Evento | Cuándo | ¿Bloquea? |
|---|---|---|
| `SessionStart` | empieza o se reanuda la sesión (`source`: `startup`, `resume`, `clear`, `compact`, `fork`) | No; puede inyectar `additionalContext` |
| `UserPromptSubmit` | el usuario envía un prompt | Sí (`decision: "block"`) |
| `PreToolUse` | antes de cada llamada a herramienta | Sí (`permissionDecision`, o exit 2) |
| `PermissionRequest` | la llamada necesita decisión de permiso | Sí, solo por objeto `decision` (exit 2 no cuenta) |
| `PermissionDenied` | el modo auto niega una llamada | No (`retry: true` deja reintentar) |
| `PostToolUse` / `PostToolUseFailure` | tras la llamada (éxito / fallo) | No (pero inyecta contexto) |
| `PostToolBatch` | tras un lote paralelo de herramientas | Sí, detiene el bucle |
| `SubagentStart` | se lanza (o reanuda) un subagente | **No**; solo inyecta contexto al subagente |
| `SubagentStop` | el subagente termina | Sí (`decision: "block"` lo hace seguir) |
| `Stop` | Claude termina su respuesta | Sí (`decision: "block"` + `reason`, o exit 2) |
| `PreCompact` / `PostCompact` | antes / después de compactar (`trigger` `manual`/`auto`) | PreCompact sí; su stdout son instrucciones para el resumen |
| `ConfigChange` | cambia un archivo de configuración en sesión | Sí (salvo `policy_settings`) |
| Otros | `Setup`, `UserPromptExpansion`, `PreSkillShellCommand`, `Notification`, `MessageDisplay`, `TaskCreated`, `TaskCompleted`, `StopFailure`, `TeammateIdle`, `InstructionsLoaded`, `CwdChanged`, `DirectoryAdded`, `FileChanged`, `WorktreeCreate`, `WorktreeRemove`, `PreModelSwitch`, `PostModelSwitch`, `Elicitation`, `ElicitationResult`, `SessionEnd` | según evento |

#### 1.2 Contrato

- **Entrada** (stdin, JSON): `session_id`, `transcript_path`, `cwd`, `permission_mode`
  (`default|plan|acceptEdits|auto|dontAsk|bypassPermissions`), `hook_event_name`, y
  `agent_id` + `agent_type` **cuando el hook se dispara dentro de un subagente**. `PreToolUse` añade
  `tool_name`, `tool_input` (para Bash: `command`, `description`, `timeout`, `run_in_background`) y
  `tool_use_id`.
- **Códigos de salida**: `0` éxito (stdout se parsea como JSON si es un único objeto); `2` bloqueo
  (stderr es el motivo); otro código = error **no bloqueante**, la acción sigue salvo que el hook
  tenga `onFailure: "block"`. Cita: "To enforce a policy, use `exit 2`."
- **Salida JSON universal**: `continue` (false detiene a Claude), `stopReason`, `systemMessage`,
  `suppressOutput`.
- **PreToolUse**:
  ```json
  {"hookSpecificOutput": {"hookEventName": "PreToolUse",
    "permissionDecision": "deny", "permissionDecisionReason": "...",
    "updatedInput": {...}, "additionalContext": "..."}}
  ```
  `permissionDecision`: `allow` (salta el prompt), `deny`, `ask`, `defer` (solo `-p`). Varios hooks:
  `deny > defer > ask > allow`. **Límite**: "Deny and ask rules are still evaluated regardless of
  what the hook returns": un `allow` de hook no anula una regla `deny`/`ask`. Al revés sí: un hook
  que sale con 2 bloquea aunque una regla `allow` lo permitiera
  (https://code.claude.com/docs/en/permissions#precedence-among-rules-hooks-and-mods).
- **PermissionRequest**: `hookSpecificOutput.decision.behavior` = `allow|deny`; con `allow`,
  `updatedInput` y `updatedPermissions`; con `deny`, `message` e `interrupt`.
- **Stop / SubagentStop**: entrada con `stop_hook_active`, `last_assistant_message`,
  `background_tasks`, `session_crons`; salida `{"decision": "block", "reason": "..."}`. Tope: tras 8
  continuaciones seguidas sin llamada a herramienta, Claude Code deja terminar el turno
  (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP` lo sube).
- **SessionStart / UserPromptSubmit / SubagentStart**: `hookSpecificOutput.additionalContext` (o
  stdout plano en los dos primeros) entra al contexto. Más de 10 000 caracteres se guarda a archivo.
- **Timeouts por defecto**: 600 s para `command`; 60 s `agent`; 30 s `prompt` y
  `UserPromptSubmit`. En `PreToolUse` un hook que vence el tiempo **no** bloquea salvo
  `onFailure: "block"`.
- **Tipos de handler**: `command` (forma shell o exec: `command` + `args`), `http`, `mcp_tool`,
  `prompt`, `agent`. Los dos últimos los decide otro modelo: no son deterministas
  (https://code.claude.com/docs/en/best-practices#enforce-steps-with-hooks).
- **Dónde se configuran**: `~/.claude/settings.json`, `.claude/settings.json` (versionable),
  `.claude/settings.local.json`, managed, plugin, frontmatter de skill/subagente. Los hooks del
  proyecto siguen la confianza del workspace. Un handler idéntico en varios archivos corre una vez.

#### 1.3 Subagentes

- "Hooks from settings, managed policy, and plugins run inside subagents. Tool events fire with
  `agent_id` and `agent_type` in the input." Es decir: un `PreToolUse` sobre `git push` también
  vigila a los subagentes.
- `SubagentStart`/`SubagentStop` filtran por tipo de agente (`general-purpose`, `Explore`, nombre de
  frontmatter, `^plugin:nombre$`).
- Excepción: para el subagente interno `web-fetch`, `SubagentStart`/`Stop` solo corren desde
  managed; para otros orígenes hay que mirar `WebFetch` en `PreToolUse`.

#### 1.4 Casar un comando Bash como `git push`

- `matcher` filtra por nombre de herramienta (`"Bash"`; letras/`|`/`,` = exacto; otro carácter =
  regex JS sin anclar).
- Campo `if` por handler, con sintaxis de regla de permiso:
  ```json
  {"hooks": {"PreToolUse": [{"matcher": "Bash", "hooks": [{"type": "command",
    "if": "Bash(git push *)",
    "command": "${CLAUDE_PROJECT_DIR}/.claude/hooks/check-push.sh"}]}]}}
  ```
  `if` revisa cada subcomando de `&&`, quita asignaciones iniciales y mira `$()`/backticks. **Límite**:
  "Because `if` is best-effort, use the permission system, not hooks, for hard allow or deny rules."
  Y la regla `Bash(git push *)` no casa `git -C . push` ni `git -c x=y push`
  (https://code.claude.com/docs/en/permissions#what-a-bash-rule-doesnt-match). Para algo robusto, el
  script debe leer `tool_input.command` y analizarlo él mismo, o mejor delegar en el hook `pre-push`
  de git (§3), que ve todas las formas.

#### 1.5 ¿Puede un hook contar subagentes para limitar a 3?

- **No hace falta: hay un límite nativo.** "By default, at least 20 subagents can run at once in a
  session. At the limit, spawning another with the Agent tool fails with `Concurrent subagent limit
  reached`, and the error tells Claude not to retry." Se cambia con la variable
  `CLAUDE_CODE_MAX_CONCURRENT_SUBAGENTS` (v2.1.217+), que puede ir en el bloque `env` de settings.
  Una sesión con ultracode está exenta. Un fork por `/subtask` ocupa plaza pero nunca se bloquea.
  También `CLAUDE_CODE_MAX_SUBAGENT_SPAWN_DEPTH` (por defecto 3 capas; `1` apaga el anidamiento).
  Fuente: https://code.claude.com/docs/en/sub-agents#concurrent-subagent-limit
- Con hooks: ningún evento entrega "cuántos subagentes corren". `SubagentStart` **no puede
  bloquear**. `Stop`/`SubagentStop` reciben `background_tasks` (con `type: "subagent"`), pero solo al
  terminar un turno. **INFERENCIA**: se podría llevar un contador propio (archivo) que sube en
  `SubagentStart`, baja en `SubagentStop`, y un `PreToolUse` con `matcher: "Agent"` que niega al
  llegar a 3; los docs no describen ese patrón y es frágil (un subagente que muere sin `Stop` deja el
  contador alto). El límite nativo es la vía.
- Reglas de permiso sobre `Agent`: `Agent(Explore)` en `deny` prohíbe ese tipo;
  `Agent(isolation:worktree)`, `Agent(model:opus)` casan parámetros (solo en deny/ask).

---

### 2. Permisos y sandbox de Claude Code

Fuentes: https://code.claude.com/docs/en/permissions, https://code.claude.com/docs/en/sandboxing,
https://code.claude.com/docs/en/settings, https://code.claude.com/docs/en/settings-reference,
https://code.claude.com/docs/en/permission-modes. Esquema JSON:
https://json.schemastore.org/claude-code-settings.json

#### 2.1 `allow` / `ask` / `deny`

- Formato `Tool` o `Tool(especificador)`. Orden de evaluación: **deny, luego ask, luego allow**; la
  primera que casa decide y la especificidad no cambia el orden. Un `allow` no abre excepción en un
  `deny`; un `ask` pregunta aunque un `allow` más fino case.
- Se **fusionan** las listas de todos los ámbitos; "if a tool is denied at any level, no other level
  can allow it". Los `allow` de `.claude/settings.json` esperan la confianza del workspace; `deny` y
  `ask` aplican de inmediato.
- `deny` aplica en todos los modos, incluso `bypassPermissions`.
- Las reglas las aplica Claude Code, no el modelo: "Instructions in your prompt or `CLAUDE.md` shape
  what Claude tries to do, but they don't change these rules."

#### 2.2 Comodines en Bash

- `*` casa cualquier texto, espacios incluidos; sin `*` es comando exacto.
- `Bash(git log *)` casa `git log` a secas también (espacio + `*` final). `Bash(ls*)` casa `lsof`.
  `:*` final equivale a ` *`. Poner el `*` después del subcomando.
- Compuestos: separadores `&&`, `||`, `;`, `|`, `|&`, `&`, salto de línea. Para correr sin prompt,
  **cada** subcomando debe estar permitido; `deny`/`ask` aplican si **cualquier** subcomando casa,
  incluso dentro de `$()`, subshell o `for`.
- Envoltorios que se quitan antes de casar: `timeout`, `time`, `nice`, `nohup`, `stdbuf`, `command`,
  `builtin`, `noglob`, `xargs` sin flags. Un `deny` casa pasando cualquier asignación de variable
  inicial.
- **Límite** (literal): `Bash(git push *)` no detiene `git -C . push origin main` ni `git -c
  push.default=current push origin main`; "isn't a security boundary around the program".
- Parámetros: `Bash(run_in_background:true)`, `Bash(dangerouslyDisableSandbox:true)` (en `ask`, para
  que cada reintento fuera del sandbox pregunte). No se puede casar `command` así.

#### 2.3 `Read`/`Edit` y su relación con Bash y el sandbox

- Sintaxis gitignore. `//ruta` absoluta; `~/ruta` desde home; `/ruta` relativa **al origen del
  settings** (en user settings, `/x` es `~/.claude/x`); `ruta` o `./ruta` relativa al cwd.
- Un `Read` deny bloquea Read, Grep, Glob, Edit y Write sobre esa ruta, y en Bash los comandos que
  Claude Code reconoce (`cat`, `head`, `tail`, `sed`, `tee`, redirecciones). No cubre un script que
  abre el archivo por su cuenta ni `grep -r` desde arriba.
- **Fusión con el sandbox**: "`sandbox.filesystem.denyWrite` / `denyRead` / `Read(...)` deny — Blocks
  subprocess access". Un `Read(~/.ssh/id_*)` deny se convierte en `denyRead` a nivel de sistema
  operativo para todo comando sandboxeado: por eso `ssh` (y `git push` por SSH) no puede leer la
  clave dentro del sandbox.
- Además, en macOS: "`git fetch`, `git pull`, and `git push` over SSH can fail even when the host is
  allowed. Switching the remote to HTTPS is the recommended fix." El sandbox también puede bloquear
  el socket de `ssh-agent`. Alternativa documentada:
  `{"sandbox": {"excludedCommands": ["git fetch *", "git pull *", "git push *"]}}`, con la advertencia
  "Excluded git commands can reach any host, not only the allowed ones."
- **INFERENCIA** (de "Excluded commands run with full access" + que el `denyRead` lo aplica el
  sandbox): un comando excluido corre fuera del sandbox, así que el `denyRead` derivado de
  `Read(~/.ssh/id_*)` no le aplica y `ssh` sí podrá leer la clave. La regla de permiso `Read` sigue
  cubriendo solo los comandos de lectura reconocidos (`cat ~/.ssh/id_ed25519` seguiría negado). Los
  excluidos pasan por el flujo normal de permisos (piden aprobación salvo `allow`).

#### 2.4 Ajustes de `sandbox`

- `enabled`; `autoAllowBashIfSandboxed` (sandboxeado sin prompt; las `ask` por contenido como
  `Bash(git push *)` siguen preguntando y las `deny` siguen negando); `failIfUnavailable`.
- `excludedCommands`: "Each entry uses the same syntax as the content of a `Bash(...)` permission
  rule: an exact command, a prefix such as `docker *`, or a wildcard pattern. A pattern with no
  wildcard is an exact match." Casa contra el texto de la línea entera; **todos** los comandos de una
  cadena deben casar. Siguen sandboxeados aunque casen: llamadas con `sudo`/`eval`/`xargs`, `cd`,
  `$()`, subshell, `if`/`for`, redirección a archivo (salvo `2>&1`), nombre de comando desde
  variable, y `git clone/init/worktree add` con ruta absoluta, `~` o `..`. La ruta completa
  (`/usr/local/bin/docker`) no casa con `docker *`. Las listas de todos los ámbitos se suman (salvo
  sandbox exigido por admin, que ignora las del repositorio).
- `allowUnsandboxedCommands` (por defecto `true`): con `false` se ignora `dangerouslyDisableSandbox`
  ("strict sandbox mode"); un `false` en user/managed/`--settings` vale aunque el proyecto diga
  `true`. Los comandos de `!` siguen fuera del sandbox.
- `filesystem`: `allowWrite`, `denyWrite`, `denyRead`, `allowRead` (gana la ruta más estrecha). Rutas
  del sandbox: `/abs` y `~/x` (distinto de las reglas Read/Edit). Escrituras a
  `.claude/settings*.json`, `.git/hooks`, archivos de arranque de shell, etc. están protegidas aunque
  el directorio sea escribible.
- `network`: `allowedDomains` (host, `*.dominio`, `IP:puerto`), `deniedDomains`, `strictAllowlist`,
  `allowLocalBinding` (macOS), `allowUnixSockets`/`allowAllUnixSockets`, `allowMachLookup` (macOS).
  `WebFetch(domain:x)` allow/deny se suma a la lista del sandbox.
- **Límites**: el proxy decide por nombre de host sin mirar TLS; `excludedCommands` "is a
  convenience, not a security boundary"; subagentes usan la misma configuración de sandbox que el
  padre.

#### 2.5 `attribution`

https://code.claude.com/docs/en/settings-reference#attribution

- Objeto con `commit` (string), `pr` (string), `sessionUrl` (bool), **o `false`** para apagar los
  tres (v2.1.281+; versiones previas rechazan el archivo entero). Alcance: **cualquier archivo**,
  así que puede ir en el `.claude/settings.json` versionado y viajar con el repositorio.
- Por defecto `commit` añade `Co-Authored-By: <modelo> <noreply@anthropic.com>`; `pr` añade
  "Generated with Claude Code". `includeCoAuthoredBy` está deprecado desde v2.0.62.
- Límite: solo cambia lo que Claude Code **le dice al modelo** que agregue; no valida el commit. Que
  no aparezca un trailer lo garantiza un hook (§3), no este ajuste.

#### 2.6 `defaultMode` y modo `auto`

- `permissions.defaultMode`: `default` (alias `manual`), `acceptEdits`, `plan`, `auto`, `dontAsk`,
  `bypassPermissions`. **`auto` y `bypassPermissions` no tienen efecto desde `.claude/settings.json`
  ni `.claude/settings.local.json`**: van en `~/.claude/settings.json` o con `--permission-mode`.
- `auto`: un clasificador revisa cada acción y bloquea por defecto, entre otras, force push,
  `git reset --hard`, `git clean -fd`, `git commit --amend` sobre un commit no creado en la sesión o
  ya publicado, fusionar un PR que nadie aprobó, desactivar checks de CI, secretos hacia fuera. Es
  "the built-in starting permission mode" desde v2.1.283. Los límites que se dicen en la conversación
  ("no hagas push") los relee del transcript y se pueden perder al compactar: "To keep the boundary
  from being lost, add a deny rule instead." `autoMode` (allow/deny propios del clasificador) solo en
  user o managed.
- `dontAsk`: niega todo lo que preguntaría; útil sin supervisión. `permissions.denyInsteadOfPrompting:
  true` (user/managed) niega en vez de preguntar en cualquier modo.

#### 2.7 Precedencia de ámbitos

Managed > línea de comandos (`--settings`) > `.claude/settings.local.json` > `.claude/settings.json` >
`~/.claude/settings.json`. Los escalares: gana el más alto. Las listas (`permissions.allow`, etc.)
**se suman**. Excepciones: algunas claves restrictivas valen desde cualquier ámbito (p. ej.
`permissions.blockReadsOutsideWorkingDirectories: true`), y `defaultMode` `auto`/`bypassPermissions`
solo desde user/managed. Fuente: https://code.claude.com/docs/en/settings#settings-precedence

---

### 3. Hooks de git

Fuentes: https://git-scm.com/docs/githooks, https://git-scm.com/docs/git-config,
https://git-scm.com/docs/git-commit, https://git-scm.com/docs/git-push,
https://git-scm.com/docs/git-interpret-trailers

- **Ubicación y versionado**: por defecto `$GIT_DIR/hooks`; `core.hooksPath` lo cambia, "The path can
  be either absolute or relative. A relative path is taken as relative to the directory where the
  hooks are run" (la raíz del árbol de trabajo en un repo no bare). Así, `git config core.hooksPath
  .githooks` usa hooks versionados en `.githooks/`. Deben ser ejecutables ("Hooks that don't have the
  executable bit set are ignored"). Git reciente también admite hooks por configuración
  (`hook.<nombre>.command` + `hook.<nombre>.event`).
- **`pre-commit`**: sin parámetros; salida distinta de cero aborta el commit. Se salta con
  `--no-verify`.
- **`commit-msg`**: recibe un parámetro, la ruta del archivo con el mensaje; puede editarlo o
  rechazar. Se salta con `--no-verify` (`git commit -n`). Lo invocan `git commit` y `git merge`.
- **`pre-push`**: dos parámetros (nombre y URL del remoto) y por stdin una línea por ref:
  `<local-ref> SP <local-object-name> SP <remote-ref> SP <remote-object-name> LF`. Si la ref remota no
  existe, `<remote-object-name>` es todo ceros; si se borra, `<local-ref>` es `(delete)` y
  `<local-object-name>` todo ceros. Salida distinta de cero aborta el push entero. `git push
  --no-verify` lo salta "completely".
- **Solo fast-forward**: en `pre-push`, para cada línea con `<remote-object-name>` distinto de cero,
  exigir que sea ancestro del local (`git merge-base --is-ancestor <remoto> <local>`; **SUPOSICIÓN**
  sobre la redacción exacta del doc de `git merge-base`, no se leyó). Del lado local, `merge.ff=only`
  / `pull.ff=only` equivalen a `--ff-only` ("only such fast-forward merges are allowed").
- **Rechazar `Co-Authored-By`**: en `commit-msg`, buscar el trailer en el archivo (p. ej. con `git
  interpret-trailers --parse <archivo>`, que imprime solo los trailers); en `pre-push`, recorrer `git
  log --format=%B <remoto>..<local>` y abortar si aparece. El segundo atrapa commits hechos con
  `--no-verify` o en otra máquina.
- **Límites**: los hooks son locales (no viajan con `clone`; cada clon debe fijar `core.hooksPath`);
  `--no-verify` los salta; **INFERENCIA**: `git -c core.hooksPath=/dev/null ...` también, porque es
  configuración. Por eso conviene combinar: `deny` en Claude Code para `Bash(git * --no-verify*)`,
  `Bash(git commit -n *)` y `Bash(git -c *)` (sabiendo que una regla de texto no es frontera, §2.2), y
  un respaldo del lado del servidor (§4).

---

### 4. GitHub

Fuentes: https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets,
https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets,
https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches,
https://docs.github.com/en/enterprise-cloud@latest/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets,
https://docs.github.com/en/get-started/learning-about-github/githubs-plans

#### 4.1 Disponibilidad por plan

- Rulesets (cuadro "who can use this feature"): "Rulesets are available in public repositories with
  GitHub Free and GitHub Free for organizations, and in public and private repositories with GitHub
  Pro, GitHub Team, and GitHub Enterprise Cloud."
- Ramas protegidas: "available in public repositories with GitHub Free and GitHub Free for
  organizations ... also available in public and private repositories with GitHub Pro, GitHub Team,
  GitHub Enterprise Cloud, and GitHub Enterprise Server."
- Conclusión: **repositorio privado en cuenta personal Free = ni rulesets ni ramas protegidas**; hace
  falta Pro (cuenta personal) o hacerlo público.
- Nota: el cuerpo de "About rulesets" dice "for customers on GitHub Team and GitHub Enterprise
  plans", en contradicción con el cuadro de disponibilidad; se toma el cuadro, que es más específico.

#### 4.2 Reglas (ruleset de rama)

- **Require status checks to pass before merging**: estricto (rama al día) o laxo; se puede exigir
  que el estado venga de una GitHub App concreta.
- **Require linear history**: prohíbe empujar commits de merge.
- **Block force pushes**: activado por defecto en un ruleset nuevo.
- **Restrict updates / creations / deletions**: solo quien está en la lista de bypass actualiza la
  rama.
- **Bypass**: por rol (admin), equipo o App. En ramas protegidas clásicas, por defecto los admins las
  saltan salvo "Do not allow bypassing the above settings".
- **Restringir quién empuja** (ramas protegidas clásicas): "You can enable branch restrictions in
  public repositories owned by a GitHub Free organization and in all repositories owned by an
  organization using GitHub Team or GitHub Enterprise Cloud" — **solo organizaciones**; en un repo
  personal sirve "Restrict updates" del ruleset con bypass vacío.
- Las reglas de rulesets y de ramas protegidas se aplican juntas; gana la más estricta.

#### 4.3 Rechazar commits por patrón de mensaje

- **Metadata restrictions** ("commit message pattern", email de autor, nombre de rama): "Organizations
  on a GitHub Enterprise plan can access additional rules to control how commit metadata must be
  formatted." **Es de Enterprise**: no aparece en la página Free/Pro/Team. Expresiones RE2; sin
  `(?m)` solo mira la primera línea (dato del resultado de búsqueda, **SUPOSICIÓN** hasta leer la
  página de creación de rulesets).
- **Push rulesets** (rutas, extensiones, tamaño de archivo): solo "private or internal repository";
  no filtran mensajes.

#### 4.4 Actions `on: push` como respaldo

- https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#push
  "Runs your workflow when you push a commit or tag". El payload trae `before`, `after`, `forced`
  (bool) y `commits` (máx. 2048)
  (https://docs.github.com/en/webhooks/webhook-events-and-payloads#push).
- Un job puede fallar si `forced` es true, o si `git log --format=%B before..after` contiene
  `Co-Authored-By`. **Límite**: corre **después** de aceptado el push; no lo impide, solo avisa (y,
  con "required status checks", impide fusionar, lo que no aplica a un push directo a `main`). En un
  privado Free, Actions tiene minutos incluidos limitados; en público, gratis en runners estándar.

---

### 5. Guía oficial de Anthropic: configuración contra instrucciones

Fuentes: https://code.claude.com/docs/en/best-practices, https://code.claude.com/docs/en/security,
https://code.claude.com/docs/en/permission-modes

- Distingue instrucciones **no deterministas** (prompt, `CLAUDE.md`, skills: "there's no guarantee")
  de **deterministas** (hooks, deny rules, managed settings: "Claude Code applies this every time").
- "If something has to happen every time, make it a hook, a deny rule, or a managed setting.
  `CLAUDE.md` is for guidelines." Y: "If you keep adding emphasis to a `CLAUDE.md` line and Claude
  still misses it, that's a sign the line belongs in a hook."
- Para enforcement real, hooks `command`/`http`/`mcp_tool` con `onFailure: "block"`; los `prompt` y
  `agent` no son deterministas.
- Ejemplo oficial de gate al terminar: hook `Stop` con `"command": "pnpm tsc --noEmit 1>&2 || exit 2"`.
- Ejemplo oficial de permisos: `"ask": ["Bash(git push *)"]`, `"deny": ["Read(./.env)", ...]`; "`deny`
  rules hold in every permission mode, including auto and `bypassPermissions`".
- Auto mode "is a classifier model judging each action rather than a hard rule ... your 'never' rules
  belong in deny rules or hooks."
- Para correr sin supervisión, cinco preguntas: qué es "terminado", cómo se comprueba, qué puede
  tocar (permisos, `dontAsk`, sandbox, worktree, "the one branch it may push to"), qué lo detiene
  (`--max-turns`, `--max-budget-usd`), quién aprueba al final (merge, deploy).
- Sandbox con strict mode (`allowUnsandboxedCommands: false`) para límites del sistema operativo;
  "keep the enforced set small" (si hay cuarenta reglas, la mayoría son preferencias).
- Seguridad: auditar con `/permissions`; vigilar cambios de settings en sesión con hooks
  `ConfigChange`; aislar todo el proceso en un dev container o el sandbox runtime para más
  aislamiento.

---

### Qué no se pudo verificar

- El texto exacto de `git merge-base --is-ancestor` (no se abrió su página).
- La nota RE2/`(?m)` de las metadata restrictions viene de un resumen de búsqueda.
- Que un `excludedCommands` de `git push *` realmente lea `~/.ssh/id_*` pese al `Read` deny: deducido,
  no probado ni dicho en una frase.
- Si `gh auth` / credential helper por HTTPS funciona dentro del sandbox de macOS (llavero, Mach
  lookup): **SUPOSICIÓN**, sin fuente.
- Ningún comportamiento se probó en esta máquina; todo es lectura de documentación.
