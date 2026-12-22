# Roadmap

Ideas aceptadas, todavía no construidas. **No es una promesa ni una orden de trabajo**: es dónde
va a chocar cada una, escrito ahora que está claro. Ninguna entrada se borra; cambia de estado
(Planeada · A medias · Hecha · Cerrada por medición · Bloqueada afuera). Terminar un ítem edita
este archivo en el mismo cambio que lo termina. Los ids se acuñan con
`python .agents/tools/bundle.py id i "<idea>"` y no cambian. Un ítem grande (más de una sesión o del
orden de 1e5 tokens) lleva una línea **Estimación**: en qué entregas se corta y cuánto cuesta en tiempo
y tokens, con en qué se apoya (bundle 0.0.30); `close` la compara después con lo que costó.

## Dónde estamos

**El 2026-12-21, el plan `docs/superpowers/plans/2026-12-21-claves-operador-y-errores.md` corrido solo** (el dueño:
«continua»): claves de operador (i-7985ee-fbe0d3) y errores que dicen qué pasó (i-7985ee-5ccf45), en la rama
`feat/claves-y-errores`. Salen en el próximo parche, sin subir el minor (d-7985ee-8ff9cd); el corte y el despliegue son
del dueño. Sus textos nuevos, aprobados el 2026-12-22 (d-7985ee-89b150). Está en `main`.

**El release del 2026-12-17: etiquetado, sin desplegar.** Lo que encontró el primer pack armado con el CLI
(s-7985ee-617751). El despliegue es del dueño, con su sección en `docs/runbooks/desplegar-panel.md`;
el servidor sigue tres releases atrás, así que antes van los pasos de las secciones anteriores. **Después, un parche en la rama
`fix/0.4.2`** (d-7985ee-af0efd): la instalación lleva los datapacks a `world/datapacks` (i-7985ee-95f006) y el panel
muestra las dependencias omitidas (i-7985ee-fdbb5b); revisado en seis rondas en contexto limpio, sin cortar todavía.
*Sin ver:* la etiqueta «(vacío: la dependencia se quita sin sustituto)» de los reemplazos, y los textos nuevos del parche
(entrada s-7985ee del 2026-12-17 del registro).

**Bundle de agentes (2026-12-09):** 0.0.45 activado (d-7985ee-4f24d6, s-7985ee-11f3c3): los hooks nuevos cableados una
vez, el plugin ag-core en 0.0.45 en esta máquina. La cosecha va hasta el 2026-12-08 (`harvested_through`), el hook contra stdin está instalado (d-7985ee-cd52fa) y los datos de uso funcionan
(d-7985ee-38376a). La spec del rediseño está en el formato del bundle (d-7985ee-4ccdff, d-7985ee-661782).

**2026-11-30, ronda de rediseño del panel (i-7985ee-722527), decidida en la rama `design/ronda-rediseno`.** El
dueño la pidió con los estándares y la guía de textos de su otro proyecto y las HIG de Apple
(`docs/research/2026-11-30-apple-hig-panel.md`). El inventario del panel está en
`docs/research/2026-11-30-inventario-rediseno-panel.md`. La spec, `docs/superpowers/specs/2026-11-30-rediseno-panel-design.md`,
tiene 18 principios, cinco fases y sus validaciones (convertida al formato de spec del bundle el 2026-12-02;
sus respuestas, d-7985ee-4ccdff y d-7985ee-661782):
- F0: validaciones primero, con listas de excepciones que se vacían;
- F1: fundamentos visuales;
- F2: lenguaje;
- F3: interacciones;
- F4: densidad de las cinco pantallas más cargadas;
- F5: navegación angosta.

**Ronda visual (i-7985ee-0402c1): hecha el 2026-12-03** en la rama `design/f3-visual-y-api`, mezclada en `main`. El
dueño aprobó las capturas y los 202 textos; el primer barrido de cierre pasó sin problemas (745 capturas, sin cambios de cifras); el segundo se cortó por
disco lleno en la máquina del dueño y queda por correr. Queda para F4: los dos
estados vacíos de servidores (`servers/_link_bundle.html`, `servers/_new_modpack.html`) y el `primaries_over` de
`server` y `server-new`. Lo que ningún test cubre: Firefox y Safari, un lector de pantalla real, un teléfono real y la
letra grande del navegador del dueño. Decidida el 2026-12-02; iba antes de F4 y en paralelo con las API
keys. La pidió el dueño: más color, tarjetas, listas y elementos, según sus principios de timemanager y la HIG. La
investigación está en `docs/research/2026-12-02-ronda-visual.md` y los bocetos en un artifact del dueño.
- **La barra** en dos filas, con las secciones compactadas por tramos y partidas como red (d-7985ee-dcc0da). El barrido
  mide a 1024 px (d-7985ee-9fb1d0).
- **El color:** los tonos de hoy en más lugares, más temas de acento (d-7985ee-a2b193).
- **Las tarjetas:** las 49 pasan al macro de tarjeta en esta ronda (d-7985ee-00aefe).
- **Las insignias,** con forma por categoría e ícono por estado (d-7985ee-d57c08).
- **El botón tintado,** que cuenta como destacado (d-7985ee-17848a).
- **Las filas alternadas,** solo en las tablas anchas (d-7985ee-3032c1).

Cambian la letra de REQ-2, REQ-14 y REQ-22 de la spec.

**Decidida el 2026-11-30** (d-7985ee-2b9e31, d-7985ee-9352c3): el dueño respondió D1 a D15 una por turno; D11 (la
densidad) queda para F4. P18 es nueva: una acción muy destructiva confirma y además ofrece deshacer.

**F0 hecha** en la rama `design/f0-validaciones` (plan `docs/superpowers/plans/2026-11-30-rediseno-f0-validaciones.md`,
en `main` desde el 2026-12-01). Tests en `tests/test_redesign_visual.py`, `tests/test_redesign_copy.py` y
`tests/test_redesign_actions.py`, sobre `tests/web_rules.py`, y las medidas nuevas del barrido. `SWEEP_KNOWN` quedó
lleno con las corridas de F1.

**F1 hecha y en `main`** (2026-12-01; plan `docs/superpowers/plans/2026-11-30-rediseno-f1-fundamentos.md`).
- Las seis marcas `xfail` de F1 están quitadas.
- El dueño aprobó las capturas en un artifact, con dos notas: el encabezado a 360 px y el espacio de los estados.
  Por ellas, D9 («Menú») pasó de F5 a F1, y hubo arreglos de tablas y etiquetas
  (`docs/research/2026-12-01-hig-barra-y-tablas.md`).
- Hubo tres revisiones en contexto limpio, todas atendidas, y seis corridas del barrido.
- **Para el deploy:** sin cambios de datos, modelo ni Docker; basta `./scripts/update.sh`.
- **Quedó para después:**
  - **F2:** el texto de la etiqueta «versión del pack, fuera de las etiquetas de Modrinth», más corto (es del dueño).
  - **F3/F4:** los enlaces a builds de 19 px y los saltos al cargar de la simulación.
  - **Límite conocido:** los tests del barrido leen su JS como texto.
  - **F5:** con el texto al 200 %, el tablero desborda 88 px (antes 24). Los anchos mínimos en `rem` de las columnas
    de estado se duplican con la letra. El arreglo es que las listas con columnas se apilen cuando no caben, con
    consultas de contenedor de Tailwind (`@container`) en vez de `sm:`, como piden las HIG: menos columnas cuanto
    más grande la letra.

**Decidido el 2026-12-01** (d-7985ee-21c25a), en un artifact con bocetos, cada una la recomendada:
- el índigo se queda como acento predeterminado, y «en uso» va en índigo;
- a 360 px, «vieja → nueva» ocupa dos líneas;
- el indicador de la búsqueda va en la línea de la pista, y el del diálogo de instalar es un solo aviso;
- los selects miden 28 px y el menú lleva un borde inferior.

Por la nota del dueño, se agrega:
- **«Ajustes»:** una página nueva, enlazada desde el nombre en el encabezado, con el **tema verde** como alternativa,
  guardado en una cookie. En ese tema, los estados llevan un ✓.
- **Al roadmap, sin fecha:**
  - más esquemas de color;
  - los otros ajustes candidatos de `docs/research/2026-12-01-ajustes-candidatos.md`. La recomendación es proponer
    «detalles técnicos» y «fechas absolutas» en F2, y «densidad» en F4.

En las capturas falta confirmar lo que el artifact no mostró:
- todos los `h2` a 18 px;
- la estrella vacía, los círculos de «pendiente» y los chevrones en `text-muted`;
- la página de Ajustes y el tema verde.

Fuera de la ronda: Tailwind también lee las clases de ejemplo de `tests/` y las mete en el CSS compilado (ya pasaba
antes de F1). Lo arregla un `@source not` o un `source(...)` explícito.

**Notas para las fases que siguen:**
- **F2:**
  - Las 21 fechas del inventario pasan por `ui.when`, que es lo que F2 cambia.
  - Las llamadas a `ago(...)` en Python (por ejemplo `routers/web/modpacks.py`, «creado hace…») no las cuenta
    `DATE_BASELINE`: el helper único de fechas de F2 las debe absorber.
- **F3:** el «alto fijo» de los controles (P7, spec F1) pasa aquí: que una etiqueta que cambia («Subiendo…») no
  haga saltar el ancho va junto con el progreso. F1 solo reservó el lugar del indicador (revisión de F1, hallazgo 7).
- **F3:** un control `disabled` cuenta como «con motivo» si lleva `aria-describedby` (`DISABLED_RAW_BASELINE`, decisión
  del agente). Si F3 muestra el motivo de otra forma, la regla cambia con él.

**F2 cerrada (2026-12-02):** mergeada en `main` como cdd4189 y empujada por el dueño. Los textos están aprobados y la
limpieza de la tanda B, hecha. El barrido es determinista desde 6793e03 y 0a17c24. El deploy (`./scripts/update.sh` en el
servidor) y el CI verde en `main` quedan por confirmar del dueño.

**2026-12-03, cierre (s-7985ee-2c38ba): la ronda visual y casi todas las API keys, en `main` (`a625913`, empujado
por el dueño).** La ronda visual está hecha. Las API keys tienen hechas las tareas 1 a 12, 15 y 16, con la 12 cambiada
de MCP a «lista para IA», prioridad 1 (d-7985ee-2730aa, d-7985ee-bba5b4). Las 11 decisiones del dueño están en el
registro, los 202 textos aprobados y la guía de textos en `docs/guia-de-textos.md`. Hubo una revisión en contexto
limpio de API y auth: tres bajos (uno arreglado, dos en el roadmap).

Páginas de los planes (privadas del dueño, regeneradas con `bundle.py plan page`):
https://claude.ai/artifact/88ez7U568ewg6uyfRLcSpQ (visual) y https://claude.ai/artifact/AWNnLPoE33XsMMn3Nef3Bt (API keys).

**2026-12-04, limpieza:** solo queda `main`, aquí y en `origin`. Se borraron los 28 worktrees de agentes, 35 ramas
locales y 13 remotas, todas ya contenidas en `main` (comprobado commit por commit). La propuesta p-42cb8476f9, una tabla
de bloqueos y un chequeo de la configuración, está en `.agents/proposals/`, y se le pasó al bundle como paquete.

**2026-12-07, cierre (s-7985ee-5d569c): la prioridad 2 de «lista para IA», hecha, y el CLI `modpack` empezado
(tareas 1 a 3 de 11).** Las ramas `feat/api-ia-p2` y `feat/cli` (que contiene a la primera) se revisaron en contexto
limpio y se mezclan en `main` por decisión del dueño, con los textos nuevos en inglés todavía «sin ver». El sandbox no
deja correr el gate (hatch no puede reinstalar el paquete del CLI en `~/.cache/uv`): el gate, los commits del cierre y
el push los corre el dueño. Planes: `docs/superpowers/plans/2026-12-07-api-ia-p2.md` (hecho) y
`docs/superpowers/plans/2026-12-07-cli.md` (en curso). Página del plan del CLI: https://claude.ai/artifact/EVZE3WPudown65Ga8SVRBT.

**2026-12-08, cierre (s-7985ee-e8142a): «lista para IA» completa (prioridades 1 a 3) y el CLI `modpack` hecho.** La
prioridad 3 corrió sola en tres carriles, con dos rondas de revisión en contexto limpio; sus textos están aprobados y su
redacción es el estándar de `/v1` (d-7985ee-5ceab4, `docs/guia-de-textos.md` §5), propuesto al bundle
(p-b64eeeafad). Todo en `main` y subido; sin ramas ni worktrees abiertos.

**Para seguir, en orden:**
1. **Desplegar la 0.4.0** (d-7985ee-b09624) con la sección «De 0.3.2 a 0.4.0» de `docs/runbooks/desplegar-panel.md`:
   MongoDB 6.0 o más, el tag y no `update.sh`. El tag `v0.4.0` y el release de GitHub están publicados (2026-12-09).
1. **Correr `scripts/test-mongo.sh` en `main`** con la VM de podman encendida (i-7985ee-16ccf6). `feat/shared-errors`
   (las respuestas de error compartidas, el hook de parada, los topes de hooks) se mezcló el 2026-12-09 a pedido del
   dueño, revisada en contexto limpio y con el gate en verde, pero sin test-mongo: ningún test de base toca lo
   cambiado (el esquema OpenAPI, el hook, los ajustes).
2. Del dueño, aprobar en una página por grupos (d-7985ee-08db25) lo que sigue «sin ver»:
   - las descripciones de parámetros (T10) y los textos del CLI: `docs/superpowers/plans/2026-12-07-api-ia-p2-textos.md`
     (los de error, con los 409 de una clave, aprobados el 2026-12-09, d-7985ee-0c2dea);
   - la cabecera de una clave en el panel («Decisiones pendientes del dueño», 9).
3. Del dueño, probar el CLI contra el servidor real con su clave (i-7985ee-55a133).
4. Los índices por `_id` de las listas paginadas (i-7985ee-dd9ba4) y el `null` de un ejemplo de cuerpo
   (i-7985ee-570635).
5. Revisar con el dueño, tema por tema, `docs/research/2026-12-03-autonomia-y-verificaciones.md` (i-7985ee-6ecbad).
6. El segundo barrido de cierre de la ronda visual (`./scripts/visual-sweep.sh`): se cortó por disco lleno.
7. API keys, tarea 13 (documentación) y tarea 14 (revisión de seguridad completa).
8. F4.

**En otra máquina:**
- el plugin ag-core en 0.0.45 (d-7985ee-4f24d6): en los ajustes de usuario, `extraKnownMarketplaces.agent-guides.source.ref`
  a `v0.0.45`, y después `claude plugin marketplace update agent-guides && claude plugin update ag-core@agent-guides`;
  con el plugin en 0.0.44 cada hook corre dos veces y su parada tiene 60 s;
- podman o Docker con su VM encendida, para test-mongo y el barrido;
- hatch con Python 3.12; el entorno instala también `clients/modpack` (Typer y httpx), así que el primer `hatch run`
  después de traer estos cambios lo sincroniza;
- `npm ci` y el Chromium de Playwright;
- no hace falta `.env.yaml`.

**Para mezclar sin checkout dentro del sandbox:** `git fetch . <rama>:main`; un cambio de `.claude/skills/` (una versión del bundle) lo mezcla el dueño, porque el sandbox no deja escribir ahí. El push lo hace el agente (d-7985ee-603731): `git push` corre fuera del sandbox; `git ls-remote` y `git fetch` no, y que fallen no dice nada del push (`docs/blocks.md`).

El deploy de F1 y de la tanda de pendientes (el dueño corre `./scripts/update.sh` en el servidor);
el test de roles que falla según el orden: la causa (un override que se filtraba) se arregló en F2, en
`tests/test_web_text.py`;
verificar contra el código del panel si `client?type=admin-all` devuelve algo a un usuario que no es admin (sospecha
de la revisión del 2026-12-01, de memoria; si en producción la lista funciona, no aplica); cuando cambia la imagen,
`run.sh` reinicia la API dos veces (aceptado); y F2 con su
plan aprobado (`docs/superpowers/plans/2026-12-01-rediseno-f2-lenguaje.md`; D16 y D17 ya
decididas). Cada fase termina con el gate, el barrido y la revisión en contexto limpio; test-mongo, cuando
el dueño lo pida. Los textos nuevos de la spec esperan la aprobación del dueño en la fase que los introduce. Los
cinco pendientes de código se hicieron en la rama `fix/pendientes-codigo` (2026-12-01, d-7985ee-fd8f66):
- los cursores de actividad mal formados dan 422;
- el aviso de 64 KiB cuenta el texto ya enmascarado, como el servidor;
- `run.sh` recrea la API;
- la lista de servidores distingue 401/403 y avisa de una clave que no es de cliente, sin bloquear;
- `env_template` exige las opcionales.

`.env.default` quedó restaurada: estaba cortada desde f03d935.

**Barrido de F1 (2026-12-01):**
- Dos corridas.
  - La primera encontró la «×» de los avisos (4,11:1), el foco de los campos de fecha de la auditoría y el área de
    toque del encabezado.
  - También ruido en las medidas: botones deshabilitados, enlaces dentro de una frase y una carrera del clic
    central.
  - Todo arreglado en 4ee62f7. La segunda corrida terminó con 0 problemas y contraste 0.
- `SWEEP_KNOWN` quedó lleno con la segunda corrida (490 claves). Del salto al cargar se toma el mayor de las dos,
  porque varía entre corridas.
- **Sigue abierto:** los campos de fecha de la auditoría siguen sin foco visible en el barrido, aunque la regla está
  en el CSS compilado. Ahora el barrido anota el contorno y la sombra que calcula el navegador, y la próxima corrida
  dirá la causa. Entretanto, el foco cuenta 14 en `SWEEP_KNOWN`.
- El dueño aún no ve las capturas.

**2026-11-30, cierre del equipo local (s-7985ee-51100a): todo en `main`.** `main` tiene O8 completo, la cosecha,
el bundle 0.0.35, los tests con `httpx2` (un entorno nuevo ya pasa `mypy`) y lo rescatado de la rama local
`chore/harvest-2026-10-05` (cinco ítems abajo y la decisión 8), en `origin/main`. El equipo anterior quedó en
`main`, sin otras ramas ni worktrees. **Para seguir, desde otro equipo:** `git clone` (o `git pull` en `main`); hatch con Python 3.12 (`hatch run
gate` arma el entorno desde `requirements.txt`); podman o Docker con su VM para `./scripts/test-mongo.sh` y el
barrido; `npm ci` y `hatch run visual:playwright install chromium` para el barrido y la demo; `.env.yaml` solo para
desplegar. El primer paso: `./scripts/test-mongo.sh` en verde en el equipo nuevo. Después, lo pendiente del cierre del
2026-10-30 (abajo), desde su punto 2. Las ramas viejas ya fusionadas siguen en `origin` (i-7985ee-559112: borrarlas
es decisión del dueño).

**2026-10-30, cierre (s-7985ee-520ea2): todo `feat/ronda-3` mergeado en `main` en local** (avance rápido, `8ad961f`), **sin push**: el sandbox no lee la clave SSH, así que el dueño corre `git push origin main feat/ronda-3` desde su terminal. O8 completo (tres tandas, los pendientes y los menores), con test-mongo en verde (2010). **Para seguir, en orden:** 1) el push; 2) **para el dueño:** los textos visibles nuevos (entrada del 2026-10-30 del registro) y si el resultado de una importación muestra los pins `busy`; 3) antes de desplegar, la versión de MongoDB de producción (el índice `live_pair` pide 6.0 o más, `docs/runbooks/desplegar-panel.md`) y la versión con la que sale (0.3.2 salvo que el dueño autorice otra); 4) los menores que quedan (abajo); 5) un segundo user-walk de O9 en contexto limpio. **En otra máquina:** podman (o Docker) con su VM encendida para test-mongo y el barrido; hatch con Python 3.12; `npm ci` y el Chromium de Playwright para el barrido y la demo; `.env.yaml` no hace falta para nada de esto. Para un merge dentro del sandbox, sin checkout: `git fetch . feat/ronda-3:main`.

**2026-10-26, lo que quedaba sin decisión, hecho y revisado en `feat/ronda-3`** (sin push ni merge;
detalle en el registro, s-7985ee-2b8b13). Del user-walk de O9: el resto de A1 y A2, A3, A11 y A12, con A3 y
A13 comprobados en el navegador por el barrido (dos chequeos nuevos, vistos fallar sin su arreglo).
`delegate-gate.sh` probado en un worktree real. La **revisión en contexto limpio** de los 8 commits del
2026-10-25 (pedida con «verifica todo lo pendiente»): dos hallazgos arreglados (un pin sin registro se
escribía sin condición; la reserva de subidas podía pasarse por una subida liberada durante la lectura del
disco) y dos menores anotados abajo. **Para seguir, en orden:**
1. Hecho (2026-10-26): las 16 decisiones de O9, todas las recomendadas (d-7985ee-456ab9), y construidas el
   mismo día (`docs/superpowers/plans/2026-10-26-o9-flujos.md`, 033d30c..dd61e2c), con test-mongo en verde. Las de O8 también, el mismo día (d-7985ee-a99db7, 17 con B1–B4: pruebas como builds, nombre, estrella, comparación explicada), en tres tandas: el user-walk de la tanda 1 (builds) hecho (`docs/research/2026-10-26-user-walk-o8-builds.md`, 22 casos, H1–H4 del dueño en d-7985ee-3bb53b): la tanda 1 **construida** (96965ce..a10676f, revisada en contexto limpio: un hallazgo crítico y dos importantes, arreglados), verificada después de que el dueño recreara la VM de podman (`podman machine rm -f` e `init --cpus 4 --memory 4096`): test-mongo 1846 verdes y el barrido visual, que encontró dos cosas, arregladas (b02a8e9, 1a6ad56). El texto de ayuda de «Construir como prueba», aceptado y puesto. El user-walk de la tanda 2 (historia y notas) hecho (`docs/research/2026-10-26-user-walk-o8-notas.md`, 23 casos, P1–P5 del dueño en d-7985ee-a68b5c): la tanda 2 **construida** el mismo día (85d4035..dcc4a67, revisada en contexto limpio: un crítico y siete importantes, arreglados; test-mongo y el barrido en verde). El user-walk de la tanda 3 (conocimiento), hecho el 2026-10-27 (`docs/research/2026-10-27-user-walk-o8-conocimiento.md`, 27 casos; las cinco del dueño en d-7985ee-57d185). La tanda 3 **construida** (2026-10-27 al 30, 645ad24..cff3ba4, plan `docs/superpowers/plans/2026-10-27-o8-tanda3-conocimiento.md`): la base, sus avisos en la comparación, las tarjetas, la página de un build, el tablero, «Actualizaciones», la vista previa de actualizar un servidor y el aviso diario, la página «Conocimiento» con su entrada, el menú y la ayuda; revisada en contexto limpio (cuatro importantes: tres arreglados y uno re-graduado, ver abajo); test-mongo y el barrido. **2026-10-30, los pendientes** (d-7985ee-c0cbfb; a5186e8..e2ac205): el menú en su propia fila bajo 1536 px, K18, K10 (sumarse amplía la versión de Minecraft con la probabilidad de compatibilidad, `docs/research/2026-10-30-compatibilidad-versiones-minecraft.md`), el «?» junto al título, LICENSES.html con su test, el diagnóstico auditado, los textos de ayuda revisados, los menores de las tres tandas de O8 y el Ctrl+clic del barrido (dos agentes en paralelo, integrados y revisados en contexto limpio: un importante, arreglado). **Para el dueño:** los textos visibles nuevos de esos arreglos, listados en la entrada del 2026-10-30 de `.claude/logs/agent-changelog.md`. Los menores de esa revisión, y los dos del 2026-10-26 (abajo), hechos el mismo día (92fdee2..d3c40a2, dos agentes en paralelo): el tablero vuelve a leer cada conjunto de mods con su propio tope cuando la lectura compartida llega llena; borrar un pack vacío lo repone si archivar sus notas falla; la clave de un origen pasado lleva su fuente; un cursor mal formado de «Conocimiento» da 422; reenviar una marca o un «Sumarse» tras archivar una de sus notas es la repetición; el servidor cuenta el error con saltos LF y el corte redondea hacia arriba; la revisión de un registro de pin no se repite al quitar y volver a agregar el mod (`pin_revs`); un pin que la contención no dejó escribir sale como `busy`, no como «kept». Quedan: los cursores mal formados de la actividad (`src/database/audit.py`, `jobs.py`) siguen dando 404; el panel cuenta el error antes de enmascarar secretos y el servidor después (una IP pasa a `***`), así que con secretos el aviso difiere un poco; un mod quitado antes de `pin_revs` puede repetir una revisión una vez. **Para el dueño:** el resultado de una importación no muestra los pins `busy` (tampoco mostraba los «kept»); si quiere verlos, un texto suyo, por ejemplo «N no se pudieron fijar porque su versión cambiaba mientras tanto; vuelve a importar para ofrecerlas». Antes, ya resueltos: un formulario con `rev` o `a` que no es número da 500 en vez de 422; dos entradas vivas del mismo par son posibles (volver a sospecha una descartada, editar los mods por `/v1`, dos claves a la vez: no hay índice único del par); reenviar el formulario de una entrada ya descartada dice «Marcada como sospecha»; dos «Sumarse» a la vez, uno recibe 409 aunque `$addToSet` uniría los dos; «Ver más» de «Conocimiento» salta entradas con el mismo `updated_at` en el borde; el aviso diario con varias advertencias puede empujar actualizaciones fuera del límite de Discord; `note_ids` y `bundle_id` de `/v1` no se cruzan con el pack (se ve solo veredicto y texto); el tablero lee la base en serie, una vez por pack y fuente (unas 300–500 lecturas con ~50 packs); el loader de una entrada se mira solo contra el lado `a` (K18), y sumarse no ensancha la versión de Minecraft (K10): preguntas de la spec. Menores de la revisión de la tanda 2, sin hacer: el aviso de 64 KiB es fijo y no reacciona al pegar; con 40 reemplazos de un servidor, el origen del pack sale de lo guardado; «Ver más» puede perder entradas de la misma hora; `create` no valida que el build o el servidor sean del pack, y una `key` repetida devuelve la nota de otro; una nota nueva aparece junto a «Todavía no hay notas.»; un origen que vuelve a usarse sigue como «Origen pasado»; las notas de un pack borrado no se archivan (N18). El chequeo de Ctrl+clic del panel del mod falló en 2 de 4 barridos, cada vez en otro ancho, sin cambios en ese panel: intermitente, por revisar (los textos de ayuda son suyos); después, el user-walk de la tanda 2 (historia y notas). Menores de la revisión, sin hacer: el chequeo de actualizaciones dice «no tiene build» en un pack con solo pruebas (W9); el aviso de aprobar no dice la edad del build (W12); «Aprobar y recomendar» desde una página vieja sobre un build ya aprobado mueve el recomendado y solo dice «ya estaba aprobado»; `PATCH /v1/…/build/{n}` con `starred: null` responde 200 sin hacer nada; cada redibujo de `#builds` lee los builds instalados (una consulta y una agregación más); el test de escape solo mira la página del pack. Más adelante, de O8 D5: «Traer el último crash» del servidor. **Para el dueño, una a una:** lo que ya esperaba del 2026-10-22
   (los textos de ayuda, `LICENSES.html`, las decisiones de los agentes de la ronda 3, el «?» que baja de
   línea). Después, el merge a `main` si lo pide.
2. Hecho el 2026-10-30 (04402b2, 7e248a2). Menores de la revisión del 2026-10-26: la revisión de un registro vuelve a 1 cuando el mod se
   quita y se agrega otra vez (una escritura de una lectura anterior al quitarlo podría coincidir; improbable),
   y `pins_from_pack` informa como «kept» un pin que no pudo escribir tras `PIN_WRITE_TRIES` (es contención, no
   la elección de otro).
3. Un segundo user-walk de O9 en contexto limpio, ahora sobre lo construido: el panel cambió de forma en
   casi todas sus páginas.
4. O1 y O4 con el log del servidor (producción: cuando el dueño lo pida).

**2026-10-25, los pendientes sin decisión, hechos en `feat/ronda-3`** (sin push ni merge; detalle en el
registro, s-7985ee-2006d0). test-mongo en verde (el test nuevo de los orígenes por servidor estaba mal
armado y se arregló); los dos menores diferidos de la revisión (la revisión del registro de orígenes,
`PinRecord.rev`, y la reserva de subidas que lee el disco en un hilo); el tablero lee los escaneos a la vez;
los scripts para delegados; el **user-walk de O9** (`docs/research/2026-10-25-user-walk-flujos-o9.md`) y
siete de sus defectos (A1, A2 en parte, A4, A5, A9, A10, A13); el **borrador de la spec de O8**
(`docs/superpowers/specs/2026-10-25-o8-versiones-con-historia-design.md`). **Para seguir, en orden:**
1. Hecho: test-mongo con 1745 verdes y el barrido visual con 242 capturas y 0 problemas (2026-10-25).
2. **Para el dueño, una a una:** las 13 decisiones de O9 (D1–D13 del user-walk) y los textos A6–A8; las 14
   de O8 (D1–D14 del borrador), antes de su plan; lo que ya esperaba del 2026-10-22 (abajo: los textos de
   ayuda, `LICENSES.html`, las decisiones de los agentes de la ronda 3, el «?» que baja de línea). Después,
   el merge a `main` si lo pide; antes, se ofrece una revisión en contexto limpio de estos commits (tocan
   datos guardados).
3. Sin decisión, para después: A2 en la página «Importar», A3 con su test de navegador, A11 y A12
   (indicadores de O6), y un segundo user-walk de O9 en contexto limpio antes de su spec.
4. O1 y O4 con el log del servidor (producción: cuando el dueño lo pida).

**2026-10-22, ronda 3 y grupo 2 hechos y revisados en `feat/ronda-3`** (en `origin`, sin merge). Del grupo 2
está todo lo de abajo, más los textos de motivo de los tres escaneos que faltaban, **la barra en segunda
fila** por debajo de 1280 px (`d5428db`; a 768 px no cabía desde la tanda B) y **un origen «servidor» por
servidor vinculado** (`6de1aa0`, d-7985ee-da27e6 enmendada). **Revisión en contexto limpio** de toda la
rama (knowledge-reviewer, 2026-10-22): 1 crítico y 3 importantes, arreglados con su test visto fallar
(`6ef9bf5`): importar podía poner en uso una versión de otra rama de Minecraft (más vieja) porque «rama»
no contaba como baja; un pin puesto o quitado por `/v1` se pisaba al reimportar; un piso que el catálogo
no tiene contaba como «sin piso»; ofrecer un origen perdía cuál servidor estaba en uso. Diferidos (menores):
las escrituras de `pin_origins.<id>` son del registro entero, así que dos escaneos de servidores del mismo
pack a la vez, o una elección contra un escaneo, pueden perder un origen o el `selected_key` (arreglo:
escribir por origen con `$set`/`$pull`, o una versión en el registro); y `stored_bytes` recorre la carpeta
de subidas en el bucle de eventos (a lo sumo un archivo por importación en curso). **Para seguir, en orden:**
1. `./scripts/test-mongo.sh` y `./scripts/visual-sweep.sh` (el barrido pasa los 10 min: en segundo plano).
   Sin MongoDB desde la migración de estilo: 1260 tests verdes; el último con MongoDB, 1703. Los tests de base
   nuevos sin correr: `tests/test_pin_origins_service.py::test_the_card_puts_one_servers_origin_*`.
2. **Para el dueño:** revisar los textos de ayuda, el de `LICENSES.html`, y las decisiones de los agentes del
   párrafo de la ronda 3; al abrir un «?» el ícono baja a la línea siguiente del título (un `<details>` que
   ocupa la fila; arreglarlo sin JavaScript no es directo). Después, el merge a `main` si lo pide.
3. Después: O9 (user-walk de los flujos), la spec de O8, y O1 y O4 con el log del servidor.
Sin verificar: Modrinth y Pterodactyl reales (el nodo, la key sin `activity.read`), el streaming del
diagnóstico tras el proxy, un teléfono real, CI con el rango nuevo (corre en la pull request o en `main`).
Otra máquina necesita lo de siempre (podman con su VM, hatch y Python 3.12, `npm ci`, Chromium de
Playwright, su `.env.yaml`).

**2026-10-21, ronda 3 (O2, O3, O6, O7) hecha en la rama `feat/ronda-3`** (sobre `chore/bundle-0.0.32`; sin
merge ni push), por tres agentes en paralelo e integrada aquí, cada commit sobre el gate: los zips se leen
en su trabajo (d-7985ee-4c3f11), agregar con puente encola el catálogo, `POST /v1/server/{id}/scan` responde
202 con el trabajo, indicadores de carga; el diagnóstico descargable en Auditoría (d-7985ee-ea4185); los
orígenes de un pin y la versión del pack al importar (d-7985ee-fce4ff); el «?» por sección y «Cómo
funciona» (d-7985ee-99695d). Todo en `docs/research/2026-10-21-observaciones-ronda-3.md`. **Primer paso:**
el dueño revisa los textos de ayuda y estas decisiones de los agentes: (1) todo mod importado queda fijado
y ya no recibe actualizaciones seguras hasta poner «resolución» en uso; (2) `/health` y `/static/` no dejan
evento de petición; (3) la descarga del diagnóstico no va a la auditoría; (4) un lote de diagnóstico se
pierde si MongoDB está caído (el archivo lo cuenta); (5) un zip en cola no sobrevive a recrear el contenedor
(`update.sh`): se pide subirlo de nuevo. **Sin hacer:** el origen «servidor» existe pero nada lo llena; O8
(spec) y O9 (user-walk); O1 y O4 esperan el log del servidor. **Sin verificar:** Modrinth real (MixinTrace
Reborn, KotlinLangForge), si el proxy bufferiza la descarga en streaming, y el aspecto de «Cómo funciona», un
«?» abierto y el bloque de orígenes (el barrido no los captura todavía).

**2026-10-21, grupo 2 (pendientes viejos sin decisión abierta), decidido por el dueño una a una:** el
escaneo completo guarda su motivo y la ficha del servidor lo muestra; un pack vacío que quedó porque el
servidor se borró a mitad de «Crear modpack desde este servidor» se borra y el trabajo lo dice (con mods,
no se toca); el tablero nombra la simulación fallida («Falló la simulación de X: el servidor no cambió.»)
y el pack borrado («El modpack de X se borró: vincula otro.», nivel ordenar); las plantillas migran a los
tokens semánticos con las esquinas y los colores de la paleta; el origen «servidor» de un pin aparece al
escanear un servidor vinculado cuando su versión instalada difiere de la fijada, nunca en uso solo.
Decidido sin consulta (técnico): un cambio de nodo fuerza el escaneo completo; `project_remove` devuelve
los dependientes que usó; la fila de una importación cuenta sus pendientes al leerla; `LICENSES.html`
nombra Feather y Tailwind (MIT); el chequeo de autoría ve los commits en CI; `test-mongo.sh` y el barrido
avisan si ya hay otro mongod; el tablero no cuenta resoluciones viejas y lee menos.

**2026-10-13, tanda C (loaders secundarios) hecha en la rama `feat/loaders-secundarios`** (sobre
`main` = `fcf3a86`; sin merge ni push). Spec `docs/superpowers/specs/2026-10-13-loaders-secundarios-design.md`,
plan `docs/superpowers/plans/2026-10-13-loaders-secundarios.md`, decisiones d-7985ee-45c2ba … d-7985ee-b7bddf
y d-7985ee-56a529 (una acción peligrosa se sugiere, nunca es automática). Hecho: la tabla de puentes
(Connector, Kilt experimental), la opción del pack, la resolución nativo primero con la vía instalada
guardada, los problemas del puente con sus acciones, la búsqueda con pestañas, el diálogo de lo que entra
con el primer mod puenteado, la lista con la vía de cada mod, la pestaña «Vía puente» con «Pasar a nativa»
(siempre con confirmación), el filtro «Loader», el aviso al quitar el último mod puenteado, el tablero y la
vista previa del servidor. **Sin verificar:** Modrinth real (las versiones de Connector y sus compañeros
cambian: la tabla es a mano) y si un mod concreto corre de verdad por Connector (solo arrancándolo). **Primer
paso:** el dueño revisa la tanda (la demo local con un pack NeoForge 1.21.1 y Connector) y pide el merge.
Revisión final en contexto limpio: 1 crítico y 5 importantes, arreglados con su test visto fallar.
Sus 5 menores, hechos a pedido del dueño (2026-10-13, «implementa todos los detalles menores»), cada uno con
su test visto fallar: «Volver al puente» solo mientras lo instalado sigue por el puente; «Reactivar el
puente» en la tarjeta del mod cuyo puente se apagó; la revisión diaria no anuncia nada de un puente
apagado; Fabric API a mano con Connector se rechaza nombrando a Forgified Fabric API; guardar los loaders
secundarios resuelve de nuevo.

**2026-10-13, tandas A (con sus menores) y B hechas, en la rama `feat/panel-tanda-b`** (sobre
`fix/tanda-a-menores`; sin merge ni push): sale todo en 0.3.2 (el dueño, d-7985ee-a95f45: minor y
major solo con su autorización), con su sección del runbook; el tag va después de sus observaciones
sobre la demo local (`scripts/demo.sh`). **Para seguir, en otra máquina:** lo de siempre (Docker o podman con
su VM, hatch y Python 3.12, `npm ci` —ahora también arma el sprite de íconos—, Chromium de Playwright,
el `.env.yaml` propio). El dueño probó la demo (2026-10-13): la columna del servidor en Trabajos, más ancha
(hecho), y un user-walk más (hecho: `docs/research/2026-10-13-user-walk-panel-0.3.2.md`, 3 casos
arreglados). **Primer paso:** el merge a `main`, el tag `v0.3.2` y el deploy con el runbook (lo pide el
dueño); luego la tanda C (loaders secundarios).
Pendientes de decisión: el hook contra heredocs (Fricciones: ya van más incidentes), los tags
`v0.2.0` y `v0.3.0` (opcionales), y probar en un teléfono real el selector nativo y el `<datalist>`.

**2026-10-13, 0.3.1 desplegada** (tag `v0.3.1`, imagen `0235cea`) en el servidor del dueño, en solo
lectura, sobre la 0.1.0 (`1ab1b50`, la imagen para volver atrás). **La base se reseteó a pedido del
dueño** (se borraron los volúmenes `docker_mongodb-data` y `docker_mongodb-config`, sin respaldo: el
panel casi no tenía datos y la contraseña con que se creó la base ya no era la de `docker/.env`).
Verificado: `/health/ready` da 200 por el dominio y la versión es `0.3.1+0235cea`. **Comprobaciones
pendientes, dejadas aquí por el dueño (2026-10-13):** los logs sin errores; un POST de otro origen da
403; la API no responde desde la LAN salvo al proxy (regla `DOCKER-USER`); la CSP en el navegador; los
tres logins (fuera del grupo, editor, operador con una simulación; la simulación pide antes un
servidor con modpack y build). Pasos: `docs/runbooks/desplegar-panel.md` §4. También: `docker/.env` y
`.env.yaml` están con permisos 644 (legibles por cualquier usuario del servidor; la guía pide 600).
Tropiezo del deploy: un `MONGODB_PASSWORD` exportado vacío en la shell le gana a `docker/.env` y
compose dice que falta (ya en la guía y en `migrar-mongo-a-volumen.md`, 2026-10-21).

**2026-10-12, releases 0.3.0 y 0.3.1 en `main` (0.3.1 con tag `v0.3.1` desde el 2026-10-13; sin
tag `v0.3.0` ni `v0.2.0`):** T1, T4 con la regla de no retroceder (d-7985ee-6dc34c), T3, T7, T6 (Prism) con el tope
de disco temporal, T5 (CurseForge con clave), la restauración vista por la actividad del servidor
(d-7985ee-894b2c) y el sandbox de Bash (d-7985ee-9b97fa). Después, en ramas sin mergear: el bundle
de agentes 0.0.31 (`chore/agents-0.0.31`) y los arreglos menores del roadmap
(`fix/pendientes-menores`). Falta T8 (espera O1). Ver i-7985ee-805517 y
`.claude/logs/agent-changelog.md` (s-7985ee-6f74e1).

**Al cierre del 2026-10-12:** la ronda 2 del panel, tanda 1 (F27, F28, F29 y las preguntas de la tanda
A), está hecha en `feat/ronda-2-tanda-1`, encima de `fix/pendientes-menores`, encima de
`chore/agents-0.0.31`; todo en `main` (fast-forward a pedido del dueño, 2026-10-12). **Decisión del dueño
(2026-10-12): el deploy es una 0.3.1 con la tanda 1**, después de su revisión en contexto limpio.
**Para seguir, en otra máquina:** Docker o podman con su VM encendida (los tests de base y el barrido
visual), hatch y Python 3.12, `npm install` para el barrido, Chromium de Playwright
(`hatch run visual:playwright install chromium`), y el `.env.yaml` propio, que nunca está en el
repositorio. La tanda 1 pasó la revisión en contexto limpio (0 críticos; los 2 importantes y 1 menor
arreglados, 2 menores en i-7985ee-89ea1c) y la versión ya es 0.3.1, con su sección en el runbook.
Ese primer paso ya se dio (el tag `v0.3.1` y el deploy, 2026-10-13); la tanda 2 quedó absorbida por
las tandas A y B de i-7985ee-44060c.

Al cierre de la sesión de usabilidad del panel (2026-10-04 y 2026-10-05; detalle en
`.claude/logs/agent-changelog.md`, s-7985ee-aaa17f, y las entradas de abajo). **Todo está en
`main` y empujado a `origin`; nada está desplegado.** `.env.default` ya trae
`OIDC_OPERATOR_GROUPS` (entró en esa sesión), así que el audit `env_template` deja de fallar.

- **Panel, usabilidad ronda 1, hecha en código** (i-7985ee-1bb2ea): ficha de mod, crear el modpack
  desde un servidor, decidir los pendientes al crear un build, estado vivo y avisos donde se
  actúa. La ronda 2 está listada en su entrada.
- **Preparación del primer release (2026-10-05, rama `release-1-prep`, sin mergear):**
  - la revisión final y la Tarea 8 de i-7985ee-593c92, con sus arreglos;
  - el PATCH de un bundle, por clave (d-7985ee-65b34c);
  - `load_env` sin valores en el log;
  - la búsqueda sin llenar el catálogo en cada tecla;
  - "Usar la beta" para una dependencia.

  El primer release se propuso de solo lectura: `PTERODACTYL_WRITES` vacío hasta la primera
  actualización real. Lo que falta para desplegarlo es la lista "Lo siguiente, todo del dueño".
- **Release 0.1.0 (2026-10-05), en `main` con el tag `v0.1.0`; sin desplegar:**
  - el compose publica la API solo en `API_BIND_IP` (d-7985ee-c1dea4);
  - mongo-express corre a pedido (d-7985ee-6e298e);
  - los logs rotan;
  - la imagen se etiqueta por commit (d-7985ee-884072).

  Cómo instalar: `docs/guia-instalacion.md`. Además de la lista de abajo, el dueño pone
  `API_BIND_IP` en `docker/.env` (en local, `127.0.0.1`) y la regla de `DOCKER-USER` en el
  servidor.
  **Deploy en curso (2026-10-05):** instalación nueva, guiada, con el proxy Traefik en otra
  máquina. Falta verlo funcionar:
  - `/health/ready` a través del proxy;
  - `/docs` con `0.1.0+…`;
  - los tres logins;
  - el POST de otro origen que da 403;
  - la regla de `DOCKER-USER`;
  - el punto de control en solo lectura.

- **Release 0.2.0 (2026-10-09), en `main` (`8c59781`, empujado); sin tag ni desplegar:** las
  observaciones de un tester, el importador de `.mrpack` y Modrinth, la economía de requests, y de
  los pendientes A1–A6 y U1–U3 (A1 habría bloqueado la primera actualización real). El resto del
  plan sigue en una sesión cloud: `docs/superpowers/plans/2026-10-09-pendientes.md`, «Traspaso».
- **2026-10-09, rama `fix/tester-feedback`, mergeada a `main` con 0.2.0:** las observaciones de un tester
  (i-7985ee-1a6093), el importador de `.mrpack` y Modrinth (i-7985ee-261a79) y la economía de
  requests (i-7985ee-456f19). Pendientes con decisión del dueño: los overrides (i-7985ee-943b5e).

- **Panel web, hecho en código** (i-7985ee-50d411): páginas con Jinja2 y htmx, roles de editor y
  operador por grupos del IdP, auditoría, defensa CSRF por origen con CSP estricta, y el latido
  del worker en `/health/ready`. Se despliega con `docs/runbooks/desplegar-panel.md`.
- **Panel web, lote siguiente, hecho en código** (i-7985ee-e69c9d, sobre i-7985ee-50d411): el
  detalle de un modpack muestra y edita archivos locales, canales y pins; la vista previa de lo
  que cambia, con changelogs, antes de actualizar o comparar builds; y la revisión diaria de
  versiones nuevas con aviso, página e insignia. Sin desplegar.

- **Fase 0, código hecho:**
  - dependencias fijas, volumen de Mongo e imagen que arranca, login con autorización;
  - tests contra MongoDB real en CI y bloqueo de red;
  - los updates escriben;
  - contratos y escrituras sin reintentos;
  - `/health`, capas en 0 y una `ClientSession` por cliente.
- **Fase 1, hecha:**
  - el modelo nuevo de Modrinth (i-7985ee-f4ba63);
  - la resolución (i-7985ee-7f735a, i-7985ee-60822c);
  - el contenido con origen (i-7985ee-063a3a);
  - builds inmutables con punteros (i-7985ee-098611).
- **Fase 2, hecha en solo lectura:**
  - Pterodactyl no recibe escrituras sin `PTERODACTYL_WRITES` (d-7985ee-5739fc);
  - escaneo por hash (i-7985ee-43df2f, opción 1) y comparación con un build (i-7985ee-4364a3);
  - el manifiesto, solo en Mongo (i-7985ee-5c7506 a medias).
- **Lo que bloquea desplegar:** seguir `docs/runbooks/migrar-mongo-a-volumen.md`. Hace falta
  respaldo, `docker/.env` con `MONGO_VERSION`, `FORWARDED_ALLOW_IPS` y `API_BIND_IP`, `OIDC_ALLOWED_GROUPS` y
  `OIDC_OPERATOR_GROUPS` en `.env.yaml`, y restaurar.
  Sin eso el volumen nuevo arranca vacío y la API no arranca.
- **Lo siguiente, todo del dueño, en orden:**
  0. ~~agregar `OIDC_OPERATOR_GROUPS: ""` a `.env.default`~~ (hecho el 2026-10-05); crear el grupo
     de operadores en authentik y revocar la key `ptla_` de la prueba local;
  1. decir qué versión de MongoDB corre en producción y, si es menor que 8.0, migrar primero a esa
     versión y subirla después, con "Subir a MongoDB 8.0" de `migrar-mongo-a-volumen.md`
     (d-7985ee-83eb5b: producción sube a 8.0 y CI se queda en 8.0);
  2. antes de desplegar, el conteo `dry_run` de `desplegar-panel.md` (debe dar 0); luego
     desplegar con los runbooks (`migrar-mongo-a-volumen.md` y `desplegar-panel.md`);
  3. S7 operación: un usuario de servicio no admin, una clave `ptlc_` con `allowed_ips` y revocar
     la vieja (i-7985ee-63226e);
  4. un login real con una cuenta fuera del grupo, otro de editor y otro de operador (con una
     simulación), y las comprobaciones de `desplegar-panel.md`;
  5. los puntos de control de las fases 1 y 2, con `PTERODACTYL_WRITES` vacío: armar el pack de
     un servidor real, escanearlo y comparar. Con eso se decide si se suma packwiz y se abre la
     fase 3, que escribe en servidores;
  6. **la primera actualización real en el servidor de prueba**, con
     `docs/runbooks/primera-actualizacion-real.md`.
- **Fase 3, en código, sin ejecutar en real:**
  - importar un servidor (i-7985ee-17745b);
  - actualizarlo con backup, verificación y rollback a pedido (i-7985ee-495708), con modo
    simulación y probado de punta a punta con el cliente HTTP real contra un panel simulado.
  Antes, después del primer cierre: `.mrpack`, logs JSON, trabajos, avisos por Discord,
  servidor-bundle y `httpx2`.
- **Pendiente de código:**
  - ~~`load_env` registra el valor de una clave ya presente en el entorno y vuelca todo con
    `verbose`~~: hecho el 2026-10-05 en `release-1-prep`, solo claves (`tests/test_load_env.py`);
  - ~~un `UPDATE_CHECK_AT:` vacío o nulo debe significar "apagado"~~: hecho el 2026-10-12 (un
    valor nulo en `.env.yaml` es una clave ausente);
  - ~~los menores diferidos del registro~~ (revisados el 2026-10-25): la espera secuencial del
    tablero, hecha (lee los escaneos de los servidores a la vez); un pin que sobrevive a quitar el
    proyecto, ya hecho (quitar borra su pin, sus orígenes y sus decisiones); los índices de auditoría
    por `target_id` y acción, descartados por la revisión final de la tanda A (los filtros viven en
    `$facet`, que no usa índices); la consulta de títulos por fragmento ya no existe en el código;
  - subir producción a MongoDB 8.0, si no lo está (d-7985ee-83eb5b);
  - ~~**el PATCH de `/v1` de un bundle reemplaza enteros los mapas anidados**~~: hecho el
    2026-10-05 en `release-1-prep`. Cada clave se escribe sola en un solo `update_one`; en `pins`
    y `server_decisions` un `null` borra la clave; en `replacements` `null` sigue siendo "quitar el
    mod" y la regla se borra con `DELETE /v1/modpack/{id}/replacement/{project_id}` (decisión del
    dueño). También da 422 un `null` en un campo que el bundle necesita (antes lo guardaba y el
    bundle dejaba de cargar) y una clave que no es un id de Modrinth. `tests/test_bundle_patch.py`;
  - ~~el docstring de `src/library/scan.py` exagera el punto ciego de la caché~~ (reescrito con
    d-7985ee-894b2c) (un restore con otra
    hora sí se nota; solo se pierde una edición con el mismo tamaño y la misma hora al
    milisegundo): corregir el texto, el código no cambia;
  - packwiz, tras el punto de control de la fase 2.

## Modpacks y versiones

### Allow to keep mods versions — Hecha la opción 1 (2026-10-01) · i-7985ee-43df2f
- **En qué quedó (la app observa):**
  - `POST /v1/server/{id}/scan` lista `mods/`, baja por URL firmada solo los jars nuevos o
    cambiados (ruta, tamaño, fecha) y los hashea sin cargarlos, con un límite de 128 MiB.
  - Identifica por sha1 con `POST /version_files`. Una versión cuenta solo si uno de sus archivos
    tiene ese sha1.
  - Guarda un `ServerScan` en Mongo. `full=true` vuelve a hashear todo (restaurar un backup
    conserva fechas viejas). Un jar desconocido conserva su hash y se vuelve a preguntar sin
    bajarlo.
  - Nada escribe en el servidor: lo garantiza la puerta d-7985ee-5739fc.
- **Chequeo:** nueve tests puros en `tests/test_scan.py` y nueve del servicio en
  `tests/test_server_scan.py`.
- **Con Modrinth real:** tres jars reales bajados del CDN se identificaron con su versión exacta
  (`xS0Q8LSi`, `d5ddUdiB`, `bNnaTiuM`), y uno hecho a mano quedó como desconocido.
- **Encontrado:** MongoDB devuelve las fechas sin zona y truncadas a milisegundos, y la caché no
  coincidía nunca. Ahora se normalizan a UTC y milisegundos.
- **Lo que falta:**
  - el primer escaneo de un servidor grande por `files/compress`, que escribe;
  - ~~pausar ante un 429 del panel~~: hecho. Las lecturas esperan `Retry-After`, como máximo
    60 s, y lo intentan 4 veces; las escrituras nunca (`tests/test_rate_limit.py`);
  - **probar contra el panel real**, que es el punto de control de la fase 2 y le toca al dueño;
  - la opción 2 (packwiz), si se decide en ese punto de control.
Saber qué versión de cada mod tiene instalada cada servidor, para poder actualizarla.

**El problema medido.**
- Ni Pterodactyl (panel 1.15.1, Wings 1.13.3) ni Pelican exponen hashes de archivos. Los
  mantenedores rechazaron ponerlos en el listado (pterodactyl/panel#4894, cerrado en 2026-01).
- `files/list` da nombre, tamaño y `modified_at`.
- Identificar un jar por su metadata (`fabric.mod.json`, `mods.toml`, `plugin.yml`) acertó en 4 de
  9 jars reales, y en un caso devolvió un proyecto equivocado. Por hash sha1 (`POST /version_files`)
  acertó 9 de 9 (`docs/references.md` §Seguimiento de versiones).

**Opciones, y lo que cada una pide del panel.**
1. **Leer el estado del servidor.** Es lo que hace la Modrinth App.
   - Se lista `mods/` y se usa `(ruta, tamaño, modified_at)` como clave de caché.
   - Solo se descargan los jars nuevos o cambiados: una URL firmada de un solo uso por jar, a 256
     requests/min.
   - Se calcula el sha1 y se resuelve con `POST /version_files`.
   - El primer escaneo cabe en `files/compress` → una descarga → `files/delete`, hasheando cada
     miembro del tar.
   - Funciona hoy, sin tocar el servidor.
2. **Empujar un manifiesto** (packwiz). La app es la fuente de verdad.
   - La app sirve `pack.toml`, `index.toml` y los `.pw.toml`.
   - Al arrancar, el servidor corre `packwiz-installer-bootstrap -g -s server <url>`, que solo baja
     lo que cambió y borra lo que salió.
   - Lo instalado se lee de `packwiz.json` con `files/contents`, sin descargar ningún jar.
   - Pide un cambio único de startup (egg o variable), que el nodo alcance la URL de la app, y
     `--bootstrap-no-update` para no depender de GitHub.
3. **Instalar con `files/pull`** desde el CDN de Modrinth y guardar el sha512 al instalar.
   - Es confiar en la descarga: Wings no verifica el hash.
   - Tiene un límite de 5 pulls cada 10 minutos por servidor.

**Con qué choca.**
- La opción 1 cachea un valor derivado con clave de tiempo: restaurar un backup o descomprimir
  conserva el mtime viejo (tarjeta `derived-copy-goes-stale-silently`). Necesita un re-hash completo
  periódico.
- La 2 y la 3 hacen escrituras sobre servidores reales: no se reintentan (d-7985ee-05d032).
- Un jar del servidor es un archivo no confiable: se parsea con límites de tamaño y nunca se carga
  (tarjeta `untrusted-package-is-parsed-never-loaded`).
- Un índice nuevo sobre versiones toca i-7985ee-be55dd.

**Lo que ya está a favor.**
- `ModrinthVersion` guarda `files[].hashes` con sha1 y sha512.
- `PterodactylVersion.hashes` existe y está vacío.
- El cliente ya sabe descargar (`server_files_download`), listar y subir.

**Lo que hacen los demás** (`research/2026-10-plataformas-similares.md`): todas las herramientas
que actualizan con seguridad escriben un manifiesto de lo instalado. Un plugin de Pelican ya hace
la opción 1: hash por archivo y re-hash solo si cambió el tamaño o la fecha. Esa es la base de
i-7985ee-5c7506.

**Qué decidir primero.**
- ¿El modelo es "la app manda" (2), "la app observa" (1), o las dos: la 1 para importar servidores
  existentes y detectar cambios manuales, y la 2 para instalar? `plan.md` recomienda la 1 en la
  fase 2 y deja la 2 para la fase 4.
- ¿El nodo de Pterodactyl puede alcanzar la API?

### Resolver un modpack: lock con dependencias, reemplazos e incompatibilidades — Hecha (2026-10-01) para mods · i-7985ee-7f735a
- **En qué quedó:**
  - `src/library/resolution.py` es una función pura de pedido y catálogo a lock, que dice qué le
    falta (`needs_projects`, `needs_versions`).
  - `ModpackService.resolve` arma el pedido desde el bundle, trae de Modrinth lo que el lock pide
    hasta completarlo y guarda en el catálogo lo traído.
  - `POST /v1/modpack/{id}/resolve`, y las reglas globales en `/v1/replacement`.
  - El bundle suma `channels`, `pins`, `replacements` y `server_decisions`, con defaults: los
    guardados antes cargan igual.
  - Las decisiones d-7985ee-86fffa, d-7985ee-20b06b y d-7985ee-f0c7a6.
- **Chequeo:**
  - 22 tests puros en `tests/test_resolution.py`, cuatro de ellos sobre respuestas grabadas, y
    cuatro del servicio contra Mongo. Se vieron fallar plantando dos errores: un conflicto ignorado
    y un `environment` ausente leído como "ambos".
  - **Contra Modrinth real** (2026-10-01, Mongo descartable): un pack de 6 proyectos para 26.3
    resolvió 8 entradas. Iris trajo la Sodium exacta que fija; Mod Menu, Fabric API y otra
    dependencia; tres mods ambiguos quedaron para el admin.
- **Encontrado en el camino:**
  - `project_versions` siempre mandaba `featured`, que filtra a *solo* destacadas o *solo* no
    destacadas: nunca llegaban todas. Ahora lo omite y pide `include_changelog=false`.
  - `GET /v1/modpack/{id}/project` devolvía siempre `[]`: con `fetch_links`, Beanie filtra
    después del `$lookup`, y `modpack.$id` ya no existe.
- **Lo que falta:**
  - el lock no se guarda; congelarlo es un build (i-7985ee-098611);
  - shaders y resourcepacks (i-7985ee-60822c).
Requisitos 2 y 3 de `docs/requirements.md`. Dada una versión de juego, un loader, proyectos, reglas
de reemplazo, pins y canales, produce un lock con la razón de cada entrada y los conflictos
reportados. El algoritmo está en `research/2026-10-resolucion-y-formatos.md` §5.
- **Lo que choca:** depende de i-7985ee-f4ba63. Las respuestas de Modrinth cambian con el tiempo:
  el resultado se congela en un build (i-7985ee-098611), nunca se recalcula en el despliegue.
- **A favor:** `ModrinthVersion.dependencies` ya modela `dependency_type`.
- **Qué decidir primero:** ¿los reemplazos son por pack o globales? ¿Hace falta backtracking, o
  basta con reportar el conflicto?

### Seguir el modelo nuevo de Modrinth: environment, versiones por año y dependencias por versión — Hecha (2026-10-01) · i-7985ee-f4ba63
- **En qué quedó:**
  - `environment`: en el proyecto, una lista; en la versión, un valor. `client_side` y
    `server_side` pasan a opcionales. Lo guardado antes carga, y un proyecto sin los lados viejos
    también.
  - `CustomEnum` lee como `unknown` un valor nuevo, si el enum tiene `unknown`.
  - Los loaders de Modrinth son `list[str]`, porque son un conjunto abierto: un shader trae `iris`
    y `optifine`, y con el enum el parseo fallaba.
  - `newest_first` ordena versiones de juego por el tag de Modrinth (`game_versions()` en el
    cliente). Una versión desconocida es un error, no una suposición.
  - `version_dependencies(version_id)` reemplaza a `project_dependencies` y guarda la versión, las
    que fija y los proyectos que nombra.
- **Chequeo:** nueve tests en `tests/test_modrinth_catalog.py`, sobre respuestas reales grabadas
  en `tests/fixtures/modrinth/` por `scripts/record_modrinth_fixtures.py`. Los de `environment`
  desconocido y del shader se vieron fallar quitando cada arreglo.
- **Lo que queda para i-7985ee-7f735a:** qué `environment` va en un pack de servidor. Un
  `environment` vacío (el shader) no significa "ambos" (tarjeta en `research/` §5).
- `client_side` y `server_side` están deprecados por `environment`, y `ModrinthProject` los exige.
- Minecraft numera por año (`26.3`): ninguna comparación de versiones puede suponer `1.x.y`.
- `ModrinthService.project_dependencies` usa `/project/{id}/dependencies`, que mezcla todas las
  versiones.
- **Chequeo:** tests con respuestas reales grabadas de la API (tarjeta `test-double-fidelity`); el
  campo nuevo y el viejo conviven (tarjeta `no-simultaneous-deploy`).

### Contenido del pack separado del contenido agregado por el admin — Hecha (2026-10-01) · i-7985ee-063a3a
- **En qué quedó:**
  - `ModpackBundle.projects` es una lista de `PackProject` (`project_id` de Modrinth y `origin`
    pack o admin).
  - Lo del admin pasa por la misma resolución (d-7985ee-b15dd4) y sobrevive a
    `PUT /v1/modpack/{id}/project`, que reemplaza el contenido del pack.
  - Agregar, quitar y reemplazar son actualizaciones atómicas de MongoDB: dos agregados al mismo
    tiempo se conservan.
  - El lock dice el origen de cada entrada.
- **Chequeo:** seis tests en `tests/test_builds.py`. Se vieron fallar plantando un
  leer-modificar-escribir y un reemplazo que no conserva lo del admin.
Requisito 4. Modrinth Hosting y exaroton separan "lo que trae el pack" de "lo que agregó el
dueño", y eso sobrevive a actualizar el pack.
- **Qué decidir primero:** ¿lo agregado por el admin pasa por la misma resolución, o se toma tal
  cual?

### Shaders, resourcepacks y datapacks en la resolución — Hecha (2026-10-01) · i-7985ee-60822c
- **En qué quedó:** cada tipo se resuelve con sus loaders (shader: `iris`, `optifine`, `canvas`,
  `vanilla`; resourcepack: `minecraft`; datapack: `datapack`). Shaders y resourcepacks nunca van
  al servidor y los datapacks siempre (d-7985ee-9170b8). Un tipo desconocido se pide
  (`needs_types`), y un modpack o plugin es un problema. El shader real de las respuestas
  grabadas (`environment: unknown`) resuelve y queda fuera del servidor.
- **También:** un shader para Iris en un pack sin Iris deja una sugerencia de Iris en el lock (no bloquea).
La resolución filtra por el loader de mods del bundle. Un shader trae loaders `iris`/`optifine`,
un resourcepack `minecraft`, un datapack `datapack`: con Modrinth real, un shader del pack salió
`unresolvable`.
- **Qué decidir primero:** ¿un pack de servidor lleva shaders o resourcepacks? Si no, basta con
  separarlos por `project_type` y que no bloqueen el lock. Si sí, cada tipo necesita su loader
  objetivo (el `iris` de un shader depende de que Iris esté en el pack).

### ModpackProject guarda una copia del proyecto de Modrinth, no una referencia — Hecha (2026-10-01) · i-7985ee-a17c2c
- **En qué quedó:** `ModpackProject` desapareció; el bundle guarda el `project_id` de Modrinth.
  Los documentos viejos quedan sin leer en su colección: no hay datos que conservar
  (d-7985ee-30fe05).
`ProjectSourceModrinth.project` es un `Link`, pero dentro de una unión discriminada Beanie no lo
trata como tal: guarda **el documento completo** del proyecto (medido en S5/7f735a), que queda
viejo cuando el catálogo se refresca. La resolución solo lee el `project_id`, que no cambia.
- **Con qué choca:** con i-7985ee-098611, que reemplaza este modelo. Conviene resolverlo ahí:
  guardar el `project_id` de Modrinth, no un `Link`.

### Builds inmutables de un modpack con punteros recomendado y último — Hecha (2026-10-01) · i-7985ee-098611
- **En qué quedó:**
  - `POST /v1/modpack/{id}/build` resuelve y congela un `ModpackBuild` (número, fecha, pedido y
    lock). Nunca se edita. Desde 0.2.0 deja el trabajo de build del panel y responde 202 con él
    (U5, 2026-10-09).
  - Se rechaza con 409 si el lock tiene problemas, mods sin decidir o no terminó.
  - Un índice único `(bundle_id, number)` impide dos builds con el mismo número.
  - `latest_build` avanza con `$max`. `PUT /v1/modpack/{id}/recommended/{n}` mueve
    `recommended_build`: volver atrás es moverlo a uno anterior.
  - `POST /v1/modpack` acepta solo los campos editables (`ModpackBundleCreate`), no el contenido
    ni los punteros.
- **Chequeo:**
  - cinco tests en `tests/test_builds.py`;
  - **prueba de humo HTTP sobre la imagen, contra Modrinth real:** crear, agregar (404 si el
    proyecto no existe), resolver, 409 con mods sin decidir, decidir, builds 1 y 2, recomendar
    (404 si el build no existe) y 404 para un id inválido.
- **También:** `bundle_get` y `server_get` lanzaban `ValueError`, que daba un 500 ante un id
  inexistente o inválido; ahora dan 404.
Requisito 5, al estilo de Technic Solder: cada resolución congela un build numerado, que nunca se
edita. Los punteros `recomendado` y `último` deciden qué se despliega, así que volver atrás es mover
un puntero.
- **Lo que choca:** reemplaza el modelo actual de `ModpackProject` (un proyecto por fila, sin
  versión).
- **Qué decidir primero:** ¿qué pasa con los bundles existentes en Mongo?

### Manifiesto de lo instalado en cada servidor — A medias (2026-10-01) · i-7985ee-5c7506
- **En qué quedó:** la copia en Mongo existe: es el `ServerScan`, con ruta, tamaño, fecha, sha1,
  sha512 y versión de cada jar.
- **Lo que falta:** escribir el archivo en el servidor y anotar el build de origen. Es una
  escritura (`files/write`): va con la fase 3 y la puerta d-7985ee-5739fc abierta, después del
  punto de control en solo lectura.
Un archivo de estado en `mods/` del servidor (escrito con `files/write`) y su copia en Mongo:
proyecto, versión, ruta, sha512 y el build de origen. Al escanear, solo los jars que el manifiesto
no explica se reconcilian por hash (i-7985ee-43df2f). Los desconocidos van a cuarentena; nunca se
borran.
- **Lo que choca:** el archivo en el servidor puede quedar viejo si alguien edita a mano; el log de
  actividad lo detecta solo en parte (`research/2026-10-operacion-pterodactyl.md` §5).

### Cada servidor sabe qué bundle corre — Hecha (2026-10-01) · i-7985ee-b0264e
- **En qué quedó:**
  - `PUT /v1/server/{id}/bundle?bundle_id=…` asocia un servidor a su bundle (vacío lo desasocia).
  - Comparar un servidor ya no exige nombrar el bundle, y los avisos de desvío lo usan.
  - Refrescar el servidor desde el panel conserva la asociación: antes la habría borrado, porque
    `server_update` reemplaza el documento.
- **Chequeo:** tres tests en `tests/test_server_scan.py`.

### Exportar el pack para jugadores — Hecha para .mrpack (2026-10-01) · i-7985ee-7352b3
- **En qué quedó:**
  - `GET /v1/modpack/{id}/build/{n}/mrpack` sirve el build como `.mrpack`, validado contra la
    spec antes de servirse: dominios, HTTPS, rutas, hashes, claves de dependencias y `env`.
  - Cada tipo va a su carpeta. El lado servidor es la decisión del build y el lado cliente sale
    del `environment` (d-7985ee-53a818).
  - El build congela la versión del loader: la del admin (`loader_version`), o la estable de la
    meta de Fabric o la más nueva sin beta de Quilt. Sin versión de loader (NeoForge y Forge sin
    fijar), exportar da 409.
  - Cada entrada del lock guarda su tipo.
- **Chequeo:** 18 tests puros en `tests/test_mrpack.py`, tres del servicio y el contrato de las
  metas.
- **Con datos reales:** un build de Iris, Lithium, Fabric API y un shader para 26.3 se exportó, y
  **cada archivo bajado de su URL coincidió** en sha1, sha512 y tamaño con el índice.
- **Lo que falta:** packwiz, si se decide en el punto de control de la fase 2. Las `overrides/`
  (configuraciones) no se exportan: el pack no las guarda todavía.
`.mrpack` (y packwiz si se elige la opción 2) desde el mismo build que corre en el servidor, para
que los jugadores coincidan. Solo URLs de los cuatro dominios permitidos; nunca embeber jars de
terceros (CurseForge `allowModDistribution`).
- **Chequeo:** validar cada export contra su spec antes de servirlo (tarjeta
  `validate-each-transformation-run`).
- Posiblemente es i-7985ee-1ba498.

### Versiones de servidores de Pterodactyl — Hecha (2026-10-01) · i-7985ee-4364a3
- **En qué quedó:**
  - `GET /v1/server/{id}/compare?bundle_id=…[&build=n]` compara el último escaneo con un build:
    por defecto el recomendado, y si no hay, el último.
  - Dice qué coincide, qué tiene otra versión, qué falta, qué sobra y qué es desconocido. Solo
    cuentan las entradas del build que van en el servidor. Desconocido o sobrante se reporta;
    nunca se borra.
  - `PterodactylVersion` y `PterodactylModpack` desaparecieron (d-7985ee-0277b6), y la baseline de
    documentos sin registrar quedó vacía.
El trabajo de `wip pterodactyl version`.
- **Mecanismo:** `version_create` guarda un `PterodactylVersion` por archivo de un directorio.
- **Contenido que falta:** no hay hash (depende de i-7985ee-43df2f).
- `version_create` está anotado como `PterodactylServer`, pero devuelve una lista.
- `version_update` no existe.
- (Histórico) `PterodactylModpack` no estaba registrado; la clase ya no existe y la baseline está vacía.

### Una versión de Modrinth por fila, muchas por proyecto — Hecha (2026-10-01), desplegada en 0.3.1 (2026-10-13) · i-7985ee-be55dd
- **En qué quedó:**
  - `ModrinthVersion.project_id` es `Indexed()` sin `unique`.
  - En el arranque, `drop_unique_index` (`src/model/__init__.py`) borra el índice viejo si sigue
    siendo `unique`. Es idempotente y no toca datos. Medido: con el índice viejo, `init_beanie`
    no arranca (`OperationFailure`, mismo nombre con otras opciones). Se descartó
    `allow_index_dropping`, que borraría cualquier índice ajeno a los modelos.
  - Los lotes de Modrinth son `project_upsert_many` y `version_upsert_many`: un upsert por clave
    natural (`project_id`, `version_id`), deduplicado. Un proyecto ya guardado se refresca en vez
    de cortar el lote. Reemplazan a los `insert_many` de Modrinth.
  - Los `find_one({"id": …})` desaparecieron. Además, el `upsert` sin actualización lanzaba
    `TypeError`: `project_version_update_*` y `project_dependencies` no funcionaron nunca.
- **Lo que queda:** los `insert_many` de modpack y Pterodactyl siguen con `ordered=True`; hoy
  no les afecta, porque esos modelos no tienen índices `unique`.
`ModrinthVersion.project_id` tiene `Indexed(unique=True)`, así que la segunda versión de un mismo
proyecto falla al insertar.
- **Qué decidir primero:** si producción ya tiene datos, el índice existente se borra a mano; Beanie
  no lo quita.
- En el mismo cambio: los `find_one({"id": version.id})` de `src/services/modrinth.py` buscan un
  campo que no existe (`id` en vez de `version_id`).
- **Los `*_insert_many` pierden filas en silencio.** Los cinco de `src/database/` llaman a
  `insert_many` con `ordered=True`, el default de PyMongo, que ante un error "aborta las
  inserciones restantes". Un lote con un proyecto ya guardado (un `unique` de `project_id`,
  `slug` o `version_id`) inserta los anteriores, pierde los siguientes y lanza
  `BulkWriteError` sin decir qué quedó. Así perdía filas una migración en otro repositorio. Qué
  decidir: upsert por la clave natural, o `ordered=False` y reportar los duplicados. El test:
  un lote con un duplicado en el medio, contra el fixture `mongo`.

### Los updates escriben el dato nuevo — Hecha (2026-10-01), desplegada en 0.3.1 (2026-10-13) · i-7985ee-055362
- **En qué quedó:** `project_update` y `server_update` guardan lo que devuelve la API, con el `_id`
  del documento guardado (los argumentos de `*_save` estaban al revés). `project_update_many`
  empareja por `project_id`, no por el orden en que contesta Modrinth, que no lo promete. Cinco
  tests en `tests/test_database.py`, vistos fallar antes.
`ModrinthService.project_update(_many)` y `PterodactylService.server_update` guardan el documento
viejo con el `id` de un objeto recién parseado (`None`), así que el dato nuevo nunca se escribe.
- **Chequeo:** un test con una base Mongo real o un doble fiel (tarjeta `test-double-fidelity`).
- **Qué decidir primero:** ¿se acepta `mongomock-motor`, o un MongoDB en CI (servicio de GitHub
  Actions)?

### API keys por usuario y una API documentada para código y herramientas de IA — A medias (2026-12-03): tareas 1 a 12 hechas, faltan la 13 (documentación) y la 14 (revisión) · i-7985ee-426068
Pedido del dueño (2026-12-02): cada usuario genera API keys para usar la API por código, por ejemplo con Claude para
consultar y modificar modpacks, con la API documentada para eso. Investigación:
`docs/research/2026-12-02-api-keys.md`. Plan: `docs/superpowers/plans/2026-12-02-api-keys.md`. Lo que el plan sumó:
la página propia (d-7985ee-309db6), el área Servidores de lectura (d-7985ee-8b8143), `llms.txt` con auth
(d-7985ee-176d33), el campo `code` en los errores (d-7985ee-ca8f3c) y el inventario clasificado (d-7985ee-058658,
d-7985ee-658aa9).

Decidido en la revisión del 2026-12-02:
- **Rol:** una clave nunca es de operador (d-7985ee-4c05dc).
- **Autorización:** se guardan los grupos del último login y se revisan en cada uso (d-7985ee-84f6d6).
- **Permisos:** un selector por área (d-7985ee-949803). Una clave nunca confirma una acción peligrosa (d-7985ee-a6964a).
  Puede limitarse a ciertos modpacks (d-7985ee-167102).
- **Caducidad:** la elige el dueño de la clave, con un año como máximo (d-7985ee-4f1e3f).
- **Controles:** el interruptor `API_KEYS` (d-7985ee-016ae3), un login reciente para crear una clave (d-7985ee-42a7b3) y
  un operador que revoca cualquier clave (d-7985ee-195bf5).
- **Documentación:** `/docs` deja de ser público (d-7985ee-747e35). Se documenta con OpenAPI y `llms.txt`
  (d-7985ee-e4db22); sin MCP (d-7985ee-2730aa, 2026-12-03). La tarea 12 pasa a «lista para IA», prioridad 1
  (d-7985ee-bba5b4).
- **Primera tanda de rutas:** d-7985ee-8a1be1.
- **Decididos por el agente:** el formato `mpc_` con SHA-256 (d-7985ee-36a9c9) y un límite de tasa por clave
  (d-7985ee-eab7de).

Sigue el plan con la plantilla (d-7985ee-9409ac). Corre en paralelo con la ronda visual.

### Las lecturas de servidores con una clave, desde la caché del panel — Planeada · i-7985ee-04d72d
Revisión en contexto limpio del 2026-12-03, hallazgo 3: una clave con Servidores · leer puede hacer hasta 120
`GET /v1/server/external` por minuto, y cada una llega al Pterodactyl del dueño (`src/services/pterodactyl.py`). Es una
lectura permitida (d-7985ee-8b8143), pero carga el panel de juego. Servirla desde `panel_servers`, que ya guarda la
lista. Unos 45 min con su test.

### La API lista para IA, prioridades 2 y 3 — Hechas (2026-12-07 y 2026-12-08) · i-7985ee-43473e
De `docs/research/2026-12-03-api-lista-para-ia.md` §3. La prioridad 1 entra con la tarea 12 del plan de API keys
(d-7985ee-bba5b4). Queda:
- **Prioridad 2** (unos 735 min):
  - T6, errores de `/v1` en inglés (d-7985ee-de70c6);
  - T7, marcas por operación, con lo solo del panel visible (d-7985ee-1fb8db);
  - T8, errores con datos y `code` como enum;
  - T9, enums de respuesta;
  - T10, una descripción por parámetro;
  - T11, un esquema por tag.
- **Prioridad 3** (unos 800 min):
  - T12, paginación uniforme;
  - T13, una descripción por propiedad;
  - T14, ejemplos de respuesta;
  - T15, idempotencia escrita;
  - T16, `scope` en el 403;
  - T17, política de versiones;
  - T18, descripciones de tres frases.

**Prioridad 2, hecha (2026-12-07, s-7985ee-5d569c):** T6 a T11, cada una con su test; las decisiones del agente en
d-7985ee-70dd46, d4e7b0, dad04d y 556422. La prioridad 2 empezó el 2026-12-07, a pedido del dueño: plan `docs/superpowers/plans/2026-12-07-api-ia-p2.md`, rama `feat/api-ia-p2`; T11 con esquema por tag y página markdown por operación (d-7985ee-20ac69). La 3 reabre si el dueño lo pide o si un agente real que use la API tropieza con uno de estos huecos.

**Prioridad 3, hecha (2026-12-08):** T12 a T18, dos rondas de revisión, en `main`. Sus textos, aprobados sin cambios el 2026-12-08: su redacción es el estándar de `/v1` (d-7985ee-5ceab4, `docs/guia-de-textos.md` §5). El dueño la pidió; plan `docs/superpowers/plans/2026-12-08-api-ia-p3.md`, rama
`feat/api-ia-p3`, con la paginación por `Link` (d-7985ee-3560bf), las opciones sueltas recomendadas (d-7985ee-dd4415)
y la corrida sola hasta el final (d-7985ee-47cbd1).

### El CLI `modpack` — Hecho en la rama `feat/cli-m1` (2026-12-08) · i-7985ee-55a133
Pedido por el dueño el 2026-12-07: un CLI pensado sobre todo para que una IA use la aplicación, y que sirva a una
persona. Investigación `docs/research/2026-12-07-cli-para-ia.md`, diseño aprobado
`docs/superpowers/specs/2026-12-07-cli-design.md` (d-7985ee-490507, 75ef8a, 59220e, d9648d) y plan
`docs/superpowers/plans/2026-12-07-cli.md`.
- **Hecho:** tareas 1 a 3: el paquete `clients/modpack/` con Typer y httpx fijados y sus licencias, la configuración,
  el transporte, los códigos de salida y el arnés de tests; `pack_replace` marcado `destructive` en el servidor.
- **Hecho el 2026-12-08:** tareas 4 a 11, con dos rondas de revisión en contexto limpio y sus arreglos.
- **Falta, del dueño:**
  - probarlo contra el servidor real con su clave (`MODPACK_URL`, `MODPACK_API_KEY_FILE`, un modpack de prueba);
  - aprobar los textos «sin ver» de `docs/superpowers/plans/2026-12-07-api-ia-p2-textos.md`.
- Un modpack puede estar en varios servidores (el dueño, 2026-12-07): ningún atajo supone uno solo.

### La etiqueta de `note.unarchive` en la auditoría — Abierta (2026-12-07) · i-7985ee-d44366
La auditoría escribe `note.unarchive` desde que existe, pero `src/web/audit_labels.py` no tiene su etiqueta: el panel
muestra la acción cruda. Lo encontró T9. Arreglarlo es un texto nuevo del panel: del dueño. Unos 10 min.

### Los errores del esquema como respuestas compartidas — Hecha (2026-12-09) · i-7985ee-661163
Cada operación repite sus respuestas de error (401, 403, 429…): son más de la mitad del esquema del tag `modpack`
(64 KB de 138), que queda sobre la meta de 80 KB (d-7985ee-dad04d). Pasarlas a `components/responses` lo bajaría a la
mitad, pero cambia la forma de todo el esquema y de muchos tests de `tests/test_openapi.py`. Unos 120 min.
**2026-12-08:** la prioridad 3 llevó el tag a 172,5 KB y `mod_list` a 26 KB (descripciones por propiedad, ejemplos,
paginación); los topes de `tests/test_llm_docs.py` subieron una vez a lo medido. Esto es lo que los vuelve a bajar.
**2026-12-09, hecha** (d-7985ee-f995d1, rama `feat/shared-errors`): 35 respuestas de error distintas, 15 de ellas repetidas, ahora compartidas. El tag `modpack` bajó de 172,5 KB a 122,4 KB (no a la mitad: lo que queda son las descripciones de cada propiedad y los ejemplos) y su tope a 123 000; el esquema entero pesa 212 KB. Una operación sola no cambia (`mod_list`, 26,4 KB): sigue sobre la meta de 20 KB, con su tope de 26 500.
Menores de la revisión, sin hacer: un nombre numerado (`Forbidden2`, `Conflict3`) puede cambiar de respuesta cuando una ruta nueva cambia cuántas la usan; cada corte se resuelve solo, así que nada queda colgando, pero un cliente que guarde el nombre entre despliegues leería otra respuesta (arreglo: nombrarlas todas en `NAMED`, unos 20 min). Y, como ya pasaba con las marcas, si `share_errors` lanzara después de que FastAPI guardó el esquema, el esquema quedaría sin compartir y sin aviso.

### Las listas paginadas ordenan por `_id` sin índice propio — Abierta (2026-12-08) · i-7985ee-dd9ba4
La revisión de T12 lo notó: `build_page`, `note_page`, `knowledge_page` y el catálogo ordenan por `_id` dentro de un
filtro (`bundle_id`, estado) que no tiene índice compuesto con `_id`, así que MongoDB ordena en memoria. Con
`limit + 1 ≤ 201` y los tamaños de hoy no cuesta nada; pesa recién con un catálogo o una base de conocimiento grandes.
Arreglo: índices `bundle_id + _id` en builds y notas, y `status + _id` en conocimiento, medidos con `explain`. Unos
40 min. Aparte: si la app se sirviera bajo un prefijo (`root_path`), el `Link` llevaría el prefijo y el CLI cortaría
en la página 2; hoy no aplica (`docs/guia-instalacion.md` la sirve sin prefijo).

### Un `null` en un ejemplo de cuerpo no se publica — Abierta (2026-12-08) · i-7985ee-570635
FastAPI escribe el esquema con `exclude_none`, así que un `null` dentro de un ejemplo desaparece. En
`BUNDLE_CREATE_EXAMPLES["with_rules"]`, `"replacements": {"P7dR8mSH": null}` («quitar este mod») se publica como `{}`
y pierde lo que enseña. Lo encontró T14. Opciones: otro ejemplo que no dependa del `null`, o publicar los ejemplos sin
`exclude_none`. Unos 20 min.

### `replacement_set` acepta un slug que nunca aplica — Abierta (2026-12-07) · i-7985ee-f6cfa7
Lo encontró T10: `PUT /v1/replacement/{project_id}` guarda cualquier texto, y el resolvedor compara con el id real de
la dependencia (`src/library/resolution.py`), así que una regla guardada con un slug nunca se aplica. La descripción del
parámetro ya lo dice. Opciones: validar que sea un id, o resolver el slug a su id antes de guardar. Unos 45 min.

### Un datapack que Modrinth tipa `mod` se resuelve como mod — Hecha, sale en el release del 2026-12-17 · i-7985ee-479112
Lo encontró el primer pack real armado con el CLI (Fabric). La API v2 de Modrinth da `project_type: mod` a un
proyecto cuyo único loader es `datapack`: es el caso de BlazeandCave's Advancements Pack (`VoVJ47kN`), que tiene una
versión `release` para la versión del pack con loader `datapack`. El resolvedor toma el tipo tal cual (`catalog.types`, desde
`ModrinthProject.project_type` en `src/services/modpack.py`), le busca una versión de Fabric y lo marca `unresolvable`,
así que el datapack bloquea el build. El arreglo propuesto: un proyecto cuyos loaders son solo `datapack` se trata como
`datapack` (d-7985ee-9170b8 ya dice dónde va), con un test con la respuesta grabada. Unos 45 min.
- **Hecho:** `project_kind` en `src/library/resolution.py` decide el tipo en cada lugar donde el servicio lo leía de
  Modrinth. Lo prueban `tests/test_resolution.py` y `tests/test_resolution_service.py`, con la respuesta grabada de
  BlazeandCave. Que el datapack funcione en un servidor depende de i-7985ee-1b2d15.

### Un datapack del `.mrpack` queda donde el servidor no lo carga — Hecha, sale en el release del 2026-12-17 (d-7985ee-d2ef16) · i-7985ee-1b2d15
`mrpack_index` pone un datapack en `datapacks/`, en la raíz de la instancia (`FOLDERS` en `src/library/mrpack.py`).
Minecraft solo carga los datapacks de `<level-name>/datapacks/`, y ni un servidor ni un cliente miran la carpeta de la
raíz. Hoy el datapack llega al servidor, pero no hace nada. Opciones: (1, la recomendada) `world/datapacks/` en el
índice, con `level-name` `world`, que es el valor por defecto y el de los huevos de Pterodactyl; unos 30 min con test,
pero un servidor con otro `level-name` no lo carga. (2) Que la actualización de un servidor lea `level-name` de
`server.properties` y mueva ahí los datapacks; unos 2 h y solo sirve para lo que instala el panel. (3) Dejarlo en la
raíz y que el pack incluya un mod de datapacks globales; no cuesta código, pero agrega una dependencia a cada pack que
use un datapack.

### Una dependencia requerida de otro loader bloquea el lock — Hecha, sale en el release del 2026-12-17 (d-7985ee-d2ef16) · i-7985ee-f6a3f1
Del mismo pack: la versión `fabric`+`neoforge` de Zoomify declara como requerido KotlinLangForge
(`1vrSzlao`), que solo existe para Forge y NeoForge. En un pack Fabric, el resolvedor lo pide y queda `unresolvable`,
y el build se bloquea por una dependencia que el loader del pack nunca carga. Opciones: (1, la recomendada) una
dependencia requerida cuyo proyecto no tiene ningún loader que el pack acepte se omite y queda como aviso en el lock,
no como problema; unos 60 min con test. (2) Dejarlo como problema y que el dueño lo salve con un reemplazo que quita el
mod; no cuesta código, pero cada pack Fabric con un mod multi-loader así lo vuelve a encontrar.

### El detalle de `build_blocked` no nombra el proyecto que no se resuelve — Hecha, sale en el release del 2026-12-17 (d-7985ee-d2ef16) · i-7985ee-74d737
En el servidor desplegado, el 409 de `build_create` repite «sin versión para <versión> con fabric en los canales release;
pedido por admin» una vez por proyecto, sin decir cuál. La versión con `problems` y `undecided` estructurados lo
arregla para un programa; queda el texto, que una persona lee. Que cada línea empiece por el título o el id. Unos 20 min.

### Un reemplazo `null` no quita un mod que pidió el pack — Hecha, sale en el release del 2026-12-17 (d-7985ee-d2ef16) · i-7985ee-762ae8
`bundle_update` dice que en `replacements` un `null` significa «quitar el mod». Pero un `null` sobre un proyecto que
el pack pidió (origen `admin`) no lo quita: la resolución sigue intentando resolverlo y el problema sigue. Solo
funciona con una dependencia. Lo encontró el primer pack armado con el CLI, que tuvo que usar `project_remove`.
Opciones: (1, la recomendada) que la descripción diga que un reemplazo actúa sobre las dependencias y que un mod del
pack se quita con `project_remove`; unos 10 min. (2) Que el resolvedor también aplique el `null` a lo pedido; unos
45 min con test, pero entonces hay dos formas de quitar un mod del pack.

### El error de un `--body @archivo` no dice dónde buscó — Hecha, sale en el release del 2026-12-17 · i-7985ee-9766cf
Con una ruta relativa corrida desde otra carpeta, «Cannot read the body file x.json» no decía contra qué carpeta se
leyó. Ahora el error da también la ruta absoluta, y `~` se expande. Test en `tests/test_cli_call.py`.

### La instalación desde el panel pone un datapack en `/mods` — Hecha en `fix/0.4.2` (2026-12-17) · i-7985ee-95f006
Lo encontró la implementación de d-7985ee-94848e. La actualización de un servidor (`src/services/update.py`) compara
y copia a `/mods` todo lo que el build lleva al servidor, datapacks incluidos (`compare` en `src/library/scan.py`
cuenta cada entrada con `server` `include`). Hasta el arreglo de i-7985ee-479112 ningún datapack se resolvía como
tal, así que nunca pasó. Ahora un datapack terminaría como `.zip` en `/mods`, donde Fabric no lo carga, y el escaneo lo
vería faltar siempre. Opciones: (1, la recomendada) que la actualización lleve los datapacks a `/world/datapacks`, como
el `.mrpack` (d-7985ee-94848e), y que el escaneo mire esa carpeta para ellos; unos 2 h con tests, porque toca la
preparación, el cambio de carpetas y el escaneo. (2) Que la actualización los deje fuera y avise, y que el dueño los
suba a mano; unos 30 min, pero un datapack nunca queda al día solo.

### Lo que dejó la revisión del parche de datapacks — Planeada (2026-12-17) · i-7985ee-e09b36
Menores de las seis rondas en contexto limpio del parche, diferidos con su motivo:
- **La carpeta del mundo se supone `world`.** La app no lee `level-name` de `server.properties`: con otro nombre, la
  instalación deja los datapacks donde el juego no los carga y el escaneo los ve en su lugar. Arreglo: leer
  `level-name` (una descarga de `server.properties`) y usar esa carpeta; unos 60 min.
- **«Volver a omitirla» desaparece si el problema cambia de tipo.** El botón sale solo en el problema `unresolvable` en
  que se convierte una omisión; si Modrinth publica después una versión que no cabe en los canales, la exigencia queda
  y solo `/v1` la quita. Arreglo: un campo en `Problem` que diga que viene de `required_dependencies` (cambia el
  esquema de `/v1`, del dueño); unos 60 min.
- **Un datapack o `.zip` con el sha512 de un archivo local o reclamado del pack, que no es de este build**, antes salía
  como `in_pack` (frenaba y pedía un build nuevo) y ahora queda «sin tocar». Coherente con la regla (no es un proyecto),
  pero sin decisión ni test.
- **`/v1` no tiene un alta o baja de una sola dependencia exigida**: solo reemplaza la lista entera con `bundle_update`,
  así que dos clientes de `/v1` a la vez pueden pisarse (el panel ya no). Unos 45 min con su fila de roles.
- **Falta un test de punta a punta** de la lista de borrado de la actualización con un datapack del pack que el build
  dejó; los tests prueban la comparación y el swap por separado.

### El aviso de una dependencia omitida no se ve en el panel — Hecha en `fix/0.4.2` (2026-12-17) · i-7985ee-fdbb5b
d-7985ee-91fca5 deja la omisión en el lock (`omitted`) y en `modpack resolve --summary`, y el pack la puede exigir con
`required_dependencies` en `bundle_update`. El panel todavía no la muestra, ni tiene un botón «exigirla». Unos 90 min:
un aviso en la lista de mods, junto a los problemas, con el botón.

### Docker y podman más estrechos fuera del sandbox — Planeada, sin decidir (2026-12-08) · i-7985ee-77b400
`bundle.py check-local` avisa que `docker *` y `podman *` corren fuera del sandbox (`excludedCommands`), donde un
comando podría leer un secreto (un volumen montado desde `~/.ssh`, por ejemplo). Opciones: nombrar solo los
subcomandos que usan los scripts (`podman compose *`, `podman ps`, `podman run --rm ...`), o dejarlo así y anotarlo
como aceptado en `docs/blocks.md`. Del dueño: cambia cómo corren sus comandos de contenedores. Unos 20 min.

### Traducciones a medias del panel después de T6 — Abierta (2026-12-07) · i-7985ee-c1bdea
Hallazgos menores de la revisión en contexto limpio del 2026-12-07, diferidos porque el panel casi no los muestra:
- una bajada de versión con más de dos usuarios («Build 7 and server A and server B use…») se traduce mal, y dos
  servidores sin build dan el texto genérico; el panel pregunta con su diálogo, que sigue en castellano
  (`src/web/messages.py`, las entradas de «Downgrade»). Arreglo: traducir cada usuario por separado. Unos 30 min;
- un build bloqueado por varios motivos deja en inglés los motivos después del primero («…; the resolution did not
  finish»); el flujo del panel usa el lock, no este texto. Arreglo: traducir cada motivo separado por `; `. Unos 30 min;
- `x-access` se compara con la frase «Needs …», y las dos salen del mismo `service_calls`: una llamada que se le escape
  (por un helper) las mueve juntas sin que ningún test lo note. El servidor igual decide. Unos 60 min.

### Un endpoint MCP por HTTP dentro de la app — Descartada (2026-12-03) · i-7985ee-44ab41
Descartada: el dueño no quiere un MCP (d-7985ee-2730aa, 2026-12-03); la API queda lista para que una IA la use por OpenAPI y `/llms.txt`. Lo que se iba a averiguar, como registro:
- qué pide la revisión vigente del spec de MCP (2026-07-28) para el transporte HTTP: OAuth 2.1 y la metadata RFC 9728;
- si una cabecera `Authorization` fija con una API key basta para Claude Code y para los conectores de claude.ai;
- qué dependencia agrega y cómo convive con el chequeo de mismo origen y la CSP.

Reabre d-7985ee-e4db22 si resulta más barato que mantener el paquete stdio.

### API handler for generators — Planeada, sin definir · i-7985ee-1ba498
Del roadmap original.
- **Qué decidir primero:** qué es un "generator" aquí. ¿Generar el modpack (`.mrpack` o packwiz) a
  partir de un bundle? Si es eso, es la mitad de la opción 2 de i-7985ee-43df2f.

## Integraciones externas

### Los clientes siguen el contrato de Modrinth y Pterodactyl — Hecha (2026-10-01) · i-7985ee-fb00ca
- **En qué quedó:** nueve tests en `tests/test_api_contracts.py`, contra un servidor aiohttp local
  que valida método, ruta, query y cuerpo según la especificación. Todos se vieron fallar antes.
  - Modrinth: `version_files` y `version_files/update` en plural, con arrays, y la respuesta como
    mapa hash → versión (`HashVersionMap`, leído del `openapi.yaml` v2.7.0).
  - Pterodactyl: `command` y `files/delete` por POST con cuerpo JSON. `files/upload` y
    `files/download` son **dos pasos**: un GET al panel devuelve una URL firmada de Wings, válida
    15 minutos, y el archivo va a esa URL **sin la clave del panel**. Antes, `upload` hacía POST
    al panel (405) y `download` devolvía el JSON de la URL en vez del archivo.
  - Un 204 ya no falla: `JsonResponse` no decodifica un cuerpo vacío. Antes `power`, `command` y
    `delete` daban error en cada éxito real y, con `backoff`, **repetían la acción**.
  - `server_files_upload` cambió de firma: `(server_id, directory, filename, fileraw)`. Nadie la
    llamaba.
Modrinth:
- los lotes por hash usan `version_file` en vez de `version_files`;
- mandan strings donde van arrays.

Pterodactyl:
- `server_command` usa GET con query; tiene que ser POST con cuerpo JSON;
- `server_files_delete` manda query en vez de cuerpo.

Hoy ningún router los llama. i-7985ee-43df2f depende de `POST /version_files`.
- **Chequeo:** un test por llamada, contra un servidor aiohttp local que valide método, ruta y
  cuerpo según `docs/references.md`.

### Las escrituras externas no se reintentan — Hecha (2026-10-01) · i-7985ee-05c4a0
- **En qué quedó:** sin `backoff` en las escrituras de Pterodactyl. `retried_writes` es FALLO,
  con `IDEMPOTENT_POSTS` para los tres POST de Modrinth que solo leen; una entrada que ya no
  reintenta también falla. Se vio fallar plantando un `backoff` en `server_power`.
- **También:** `handle_errors` (`src/library/api/utils.py`) llevaba un `backoff` sobre
  `ClientConnectionError` que nunca actuaba (el wrapper convertía toda excepción antes). No
  reintentaba, pero aparentaba hacerlo, y reordenar los decoradores lo habría hecho reintentar
  escrituras. Se borró; el audit no lo veía porque está fuera de los clientes.
(Histórico: hoy el audit imprime `0 avisos`.) Los 6 AVISOS del audit (`server_power`, `server_files_upload`, `server_files_delete` y los POST de
hashes de Modrinth).
- Los POST de Modrinth son lecturas idempotentes por diseño: se pueden marcar como tales.
- Los de Pterodactyl no.
- **Al terminar:** el aviso pasa a FALLO en `scripts/audit.py`.

### Una ClientSession por cliente, no por request — Hecha (2026-10-01) · i-7985ee-57034c
- **En qué quedó:** `HttpAPI` crea su sesión en el primer request y la reusa; un cliente usado
  desde otro event loop recibe una nueva. `close()` la cierra, y el lifespan cierra las de los
  tres clientes al apagar (`close_clients`). El test ve una sola conexión para tres requests
  seguidos; con una sesión por request vio tres.
aiohttp lo desaconseja explícitamente (`docs/references.md`). Requiere cerrar las sesiones en el
`lifespan`.

### Los handlers de respuesta no se comparten entre requests — Hecha (2026-10-01) · i-7985ee-236b45
- **En qué quedó:** `_request` trata los handlers que recibe como prototipos y trabaja sobre una
  copia por llamada. Se reprodujo con dos requests concurrentes en un mismo cliente: el primero
  leía el cuerpo del segundo (`test_concurrent_requests_on_one_client_each_get_their_own_response`).
`DEFAULT_RESPONSE` y los `streamResponse` de clase son instancias únicas que guardan el cuerpo de la
última respuesta. Entre `handle()` y la lectura del llamador hay `await`, así que un request
concurrente puede pisar el cuerpo de otro (por lectura, sin reproducir).
- **Chequeo:** un test con dos requests concurrentes contra un servidor local.

## Operación

### Claves de operador — Hecha (2026-12-21) · i-7985ee-fbe0d3
- **Qué:** una API key puede ser de operador si su dueño lo es (d-7985ee-8c565a, que reemplaza d-7985ee-4c05dc). Se
  marca al crearla, solo un operador ve la casilla (d-7985ee-1488b6); cada uso revisa los grupos del último login contra
  `OIDC_OPERATOR_GROUPS` y, si ya no pasa, sirve como editor (d-7985ee-8333a3); hace todo lo de operador, también
  escribir en Pterodactyl (d-7985ee-734fba); confirma una acción peligrosa con su confirm explícito (d-7985ee-ac53bb,
  enmienda d-7985ee-a6964a); caduca como toda clave (d-7985ee-42c2d7); lo menor, d-7985ee-207f52. Sale como parche, sin subir el minor
  (d-7985ee-8ff9cd).
- **En qué quedó:** K1 a K4 del plan (a5af43f..4151610), revisado en dos rondas en contexto limpio. Un trabajo que
  una clave de operador encoló (importar, actualizar, rollback, escanear) vuelve a revisar al correr que la clave siga
  siendo de operador (9c2d665, 4151610). En el esquema, `x-access: operator` reemplaza a `panel-only`: una clave marcada
  llega, y el CLI ya no las rechaza sin enviar (955a942); con un servidor viejo que dice `panel-only`, sigue rechazándolas.
- **Pendiente (menor, de la segunda ronda):** una clave sin el área de lectura de su trabajo no lo puede leer con
  `job_get` aunque lo haya encolado ella: `@key_area(AREAS, "read")` corre antes que `_key_sees`. No se arregla ahora
  porque toda clave que encola un trabajo tiene, en la práctica, lectura en el área de ese trabajo; si aparece una
  que no, `job_get` mira primero si el trabajo es suyo.

### El id de petición que manda el cliente — Hecha (2026-12-22) · i-7985ee-7e0de9
- **Hecho:** el servidor acuña siempre el id; un `X-Request-ID` seguro que trae la petición va a la línea de log como
  `upstream_request_id`, para cruzarla con el log del proxy (d-7985ee-cb1382). No se filtró por `FORWARDED_ALLOW_IPS`:
  uvicorn reescribe el cliente antes de llegar a la app, así que la app no sabe si la petición pasó por el proxy.
- **Qué:** `RequestIdMiddleware` (`src/library/logging.py`) conserva el `X-Request-ID` que trae una petición si
  cumple `SAFE_ID`. Desde que un operador busca un error por su id (i-7985ee-5ccf45), cualquiera puede sumar sus
  propios eventos al rastro de otra petición. Es ruido, no una fuga: solo un operador lee el rastro.
- **Sigue:** confiar en ese encabezado solo si viene de `FORWARDED_ALLOW_IPS` (el proxy), y si no, acuñar uno.
- **Origen:** la revisión de M2 en contexto limpio (s-7985ee-0f3db3).

### Una página de error HTML del proxy en el aviso — Hecha (2026-12-22) · i-7985ee-ee5592
- **Hecho:** `_notice_response` marca sus avisos con `X-Panel-Notice: notice`, y `app.js` inserta un 502, 503 o 504
  solo con la marca; sin ella muestra el aviso fijo de error del servidor. Un 4xx sigue como estaba.
- **Qué:** `app.js` mete en los avisos toda respuesta `text/html` con 502, 503 o 504 (`NOTICE_STATUSES`), sin mirar si
  es un aviso del panel. Un proxy (Bad Gateway, Gateway Timeout) responde con su propia página HTML, que entonces se
  inserta como aviso. Ya pasaba antes; la CSP limita el daño. El 500 del panel ya va marcado con `X-Panel-Notice`.
- **Sigue:** marcar también los avisos de `_notice_response` y exigir la marca en esa rama.
- **Origen:** la segunda ronda de revisión de M2 (s-7985ee-0f3db3).

### La página HTML 403 o 429 de un proxy en el aviso — Planeada, menor (2026-12-22) · i-7985ee-9166b6
- **Qué:** desde i-7985ee-ee5592, `app.js` exige la marca `X-Panel-Notice` para insertar un 502, 503 o 504; un 403 o
  un 429 en HTML entra sin ella, así que la página propia de un proxy con esos códigos todavía se inserta como aviso.
  La CSP limita el daño.
- **Sigue:** confirmar que toda respuesta 4xx en HTML del panel pasa por `_notice_response` (o se marca), y exigir la
  marca para todo `NOTICE_STATUSES`.
- **Origen:** la revisión en contexto limpio de s-7985ee-f53645.

### Errores que dicen qué pasó — Hecha (2026-12-21) · i-7985ee-5ccf45
- **Qué:** todo error trae a cualquier usuario una versión reducida (frase, `code`, tipo, `request_id`), y al operador
  el detalle completo (traceback, causas, la respuesta del servicio externo), también en los trabajos fallidos y
  buscable por id (d-7985ee-4a7337). Diseño: `docs/superpowers/specs/2026-12-17-errores-design.md`.
- **En qué quedó:** E1 a E5 del plan. `/v1` responde un error inesperado en JSON con `error_type` y `request_id`, y
  `debug` solo al operador (9c85faf). Un trabajo fallido guarda su error redactado, su tipo, la traza y la petición
  que lo encoló (b8227f2). `GET /v1/diagnostics/errors/{request_id}` lo busca (b355452). El panel muestra el tipo y el
  id con «Copiar id», y la traza al operador; Auditoría busca un error por su id en `/audit/error` (281fdd6). El CLI
  dice `request id:` y la traza, y `modpack error <id>` (955a942). Sale como parche, sin subir el minor
  (d-7985ee-8ff9cd).
- **Choca con:** la forma `{detail, code}` de `/v1` (se agregan campos, no se cambia ninguno) y el barrido de roles
  (una ruta nueva de operador).

### Importar un servidor: sus jars ajenos al bundle — Hecha (2026-10-01) · i-7985ee-17745b
- **En qué quedó** (d-7985ee-c8a15d): `POST /v1/server/{id}/import` recorre el último escaneo.
  - Lo identificado por hash y ajeno al bundle entra como del admin.
  - Lo desconocido se baja y su metadata se lee **como dato** (`src/library/jarmeta.py`: solo
    los cuatro archivos de metadata, con tope de bytes aunque el zip declare otro tamaño).
    Después se buscan candidatos en Modrinth, por id como slug y por nombre.
  - Lo que no tiene candidatos queda como archivo local del bundle.
  - `.../import/confirm` agrega el proyecto y reclama ese jar (la comparación lo trata como una
    versión a reemplazar); `.../import/local` lo deja como local.
  - Los archivos locales se congelan en el build y no entran al `.mrpack`.
- **Chequeo:**
  - `tests/test_import.py` (5) y `tests/test_jarmeta.py` (11), con jars plantados: bomba de
    compresión, tamaño declarado falso, no-zip y rutas fuera de la lista;
  - aceptar un candidato sin confirmar se vio fallar.
- **Con datos reales:** se leyó bien la metadata de 6 jars reales (Fabric, Quilt, NeoForge y
  Forge). La búsqueda real de candidatos encontró `ferrite-core` para el id `ferritecore`, y nada
  para un mod privado. Para Sodium aparecen también Sodium Extra y Reese's: por eso se confirma.

Antes de actualizar un servidor, todo jar de `mods/` tiene que estar explicado por el build
(d-7985ee-c8a15d). La importación agrega al bundle lo identificado por hash, propone candidatos
por metadata para que el admin confirme, y registra lo demás como archivos locales.

### Actualizar los mods de un servidor con backup, verificación y rollback — Hecha en código (2026-10-01), sin ejecutar en real · i-7985ee-495708
- **En qué quedó** (`src/services/update.py`), con las decisiones d-7985ee-c2adc8, d-7985ee-a13b33,
  d-7985ee-5445a0 y d-7985ee-5cc6ee:
  - `POST /v1/server/{id}/update` encola un trabajo sobre el build recomendado del bundle
    asociado, o el indicado. **Es una simulación salvo `dry_run=false`**, y aun así pasa por la
    puerta `PTERODACTYL_WRITES`.
  - Los pasos, con checkpoint:
    1. preflight sin escribir: escaneo, jars explicados, servidor libre y cupo de backups;
    2. staging verificado antes de parar;
    3. `save-all`, `stop` sondeando hasta offline, y `kill` si no para;
    4. backup bloqueado, buscado antes por nombre;
    5. jars viejos a `mods.old/<trabajo>/`;
    6. arranque y 5 minutos estable;
    7. backup desbloqueado y aviso.
  - **Ante un fallo después del cambio**, el servidor queda parado y se avisa.
    `POST /v1/server/{id}/rollback?update=…&mode=A|B` lo resuelve, solo a pedido. `JobFailed`
    termina un trabajo sin reintentar.
- **Cliente de Pterodactyl:** estado, recursos, backups (listar, crear, leer, bloquear,
  restaurar), `files/rename` y `files/create-folder`, contrastados con el código del panel.
  `ungated_writes` ahora mira las llamadas a `_request`, no la mención de un método.
- **Chequeo:**
  - 14 tests en `tests/test_update.py` contra un panel en memoria con estado (simulación sin
    escrituras, camino feliz, cuatro abortos sin escribir, `kill`, caída y rollback A o B, y un
    reintento que no duplica el backup);
  - `tests/test_update_http.py` corre la actualización completa con el **cliente HTTP real**
    contra ese panel servido en localhost, con las rutas de Wings;
  - se vieron fallar dos errores plantados.
- **Encontrado en el camino:** aiohttp codificaba en porcentaje el nombre de archivo del
  multipart, y Wings lo guarda tal cual: todo jar con `+` (casi todos los de Modrinth) se habría
  subido con otro nombre. Corregido (`quote_fields=False`) y fijado en el contrato.
- **Lo que falta:** **la primera ejecución real**, en el servidor de prueba del dueño, siguiendo
  `docs/runbooks/primera-actualizacion-real.md`. Borrar `mods.old/` y `mods.staging/` es a mano.
El procedimiento de 8 pasos de `research/2026-10-operacion-pterodactyl.md`: preflight, parar,
backup, staging, swap a `mods.old/`, arrancar, verificar, rollback A (devolver `mods.old`) o B
(restaurar el backup).
- **Lo que choca:** son escrituras sobre servidores reales. d-7985ee-05d032 ya es un fallo
  del audit (i-7985ee-05c4a0). Un 204 de `power` no prueba nada: hay que volver a leer el
  estado. `restore` trunca sin parar el servidor.
- **A favor:** el cliente ya sabe listar, subir, renombrar y borrar.
- **Depende de:** i-7985ee-0ec295, i-7985ee-63226e, i-7985ee-098611.
- **Qué decidir primero:** el horario y si se avisa a los jugadores antes de parar.

### Trabajos durables en MongoDB con leases — Hecha (2026-10-01) · i-7985ee-0ec295
- **En qué quedó:** `Job` y `JobDatabase`, con:
  - reclamo atómico con `find_one_and_update`;
  - lease, latido, checkpoint y fin condicionados a seguir siendo el dueño;
  - reintentos con tope, y espera que se duplica entre intentos (30 s a 10 min);
  - un trabajo activo por clave, por índice único parcial sobre `active` (sin `$in`, que exige
    MongoDB 6.0).

  `JobWorker` corre en el lifespan (`JOBS_WORKER: "off"` lo apaga), y `JobContext.step` no repite
  un paso que ya tiene checkpoint. El primer tipo es `server_scan`, de solo lectura:
  `POST /v1/server/{id}/scan/job` y `GET /v1/job/{id}` (d-7985ee-536c67).
- **Chequeo:** once tests contra Mongo real en `tests/test_jobs.py`. Se vieron fallar plantando
  tres errores: reclamar en dos pasos, escribir sin ser el dueño y quitar el índice.
- **Prueba de humo en la imagen:** encolar da 202 y otra vez 409; contra un panel caído, el
  trabajo espera unos 30 s entre intentos.
- **Programador:** con `SCAN_EVERY_HOURS`, encola el escaneo de cada servidor cuyo último
  escaneo es más viejo que ese intervalo. Lo pide completo si el último completo tiene más de
  `SCAN_FULL_EVERY_DAYS`, por defecto 7. El índice por servidor evita duplicados entre procesos.
- **Trabajos que escriben:** hechos en la fase 3: `server_update` y `server_rollback`
  (i-7985ee-495708), con la misma clave por servidor, así que un servidor no tiene dos a la vez.
- **Lo que falta:** nada de lo planeado.
Una colección `jobs` reclamada con `find_one_and_update`, con latidos, un checkpoint por paso y un
índice único parcial de un trabajo activo por servidor. El worker y el scheduler corren en el
`lifespan` (`research/2026-10-arquitectura.md` §1).
- **Lo que choca:** la entrega es al menos una vez, así que cada paso tiene que ser idempotente
  (tarjeta `retry-over-irreversible-effect`).
- **Depende de:** i-7985ee-ade111.

### Avisos por webhook de Discord — Hecha (2026-10-01) · i-7985ee-34933b
- **En qué quedó:**
  - `Notifier` encola cada aviso como un trabajo `notify`. Sin `DISCORD_WEBHOOK_URL` no hace
    nada, y si encolar falla deja la línea `notification not queued` sin propagar el error.
  - El envío es un paso con checkpoint. Ante un 429, el trabajo espera el `Retry-After` de
    Discord (`RetryLater`).
  - El texto no menciona a nadie (`allowed_mentions.parse` vacío) y se corta a 2000 caracteres.
  - El token del webhook vive en la configuración: nunca en un trabajo ni en un log.
  - **Eventos:** un build nuevo, y un servidor que se desvía de su build o vuelve a coincidir.
    Solo cuando cambia el estado: `ServerScan.drift` guarda el último anunciado.
- **Chequeo:** siete tests en `tests/test_notify.py`, más uno en `tests/test_builds.py`.
- **Prueba de humo en la imagen**, con un webhook falso en la red de podman: el build nuevo llegó
  como `📦 Smoke pack: build 1 creado, 2 archivos.` y el token no aparece en los logs.
- **Avisos de las actualizaciones:** hechos en la fase 3. `UpdateService` avisa un fallo, un éxito
  y un rollback, y una simulación no avisa (`_notify` recibe `dry_run`).
- **Lo que falta:** nada de lo planeado.
Un protocolo `Notifier` y una outbox entregada con reintentos que respetan `retry_after`. Un aviso
que falla nunca tumba una actualización (tarjeta `best-effort-side-channels`).

### Las colecciones se llaman como la clase, no como dice `Settings.collection` — Hecha (2026-10-01) · i-7985ee-c1de10
- **En qué quedó:** se borró el `collection` muerto de los seis modelos, sin renombrar nada.
  `test_every_collection_is_named_after_its_class` fija los nombres actuales; se vio fallar
  agregando `name = "project"`. `UsersInternal` declara `use_cache = False` explícito.
Los modelos declaran `class Settings: collection = "project"`, pero Beanie 2 lee `name`. Las
colecciones reales son `ModrinthProject`, `ModrinthVersion`, `UsersInternal`, etc. (medido en S5).
- **Con qué choca:** con los datos de producción, que viven con esos nombres. Cambiar a `name`
  sin migrar los deja huérfanos.
- **Qué decidir:** borrar el `collection` muerto (lo más barato), o renombrar las colecciones con
  un paso del runbook.

### Los usuarios no se leen de una caché que no se invalida — Hecha (2026-10-01), desplegada en 0.3.1 (2026-10-13) · i-7985ee-c7b593
- **En qué quedó:** `UsersInternal` sin `use_cache`, el único modelo que lo tenía.
  `test_a_user_read_after_a_change_is_the_changed_user` se vio fallar con la caché (leía el
  nombre viejo) y pasa sin ella.
`UsersInternal` tiene `use_cache = True`. La caché de Beanie es un LRU por clase y por proceso
(32 consultas, 10 minutos por defecto). La clave es el texto de la consulta, y **una escritura
no la invalida** (`beanie/odm/cache.py`). Una consulta vacía no queda guardada, así que hoy no
duplica usuarios.
- **Con qué choca:** el día que el usuario tenga roles o permisos, revocar uno tardaría hasta 10
  minutos, y cada worker de uvicorn vería otra versión.
- **Recomendación:** quitar `use_cache` de `UsersInternal`. El costo es una consulta por request
  autenticado, sobre un índice. Ninguna caché en un modelo del que dependa un permiso.
- **Chequeo:** un test con el fixture `mongo` que cambia un usuario y lo vuelve a leer por id.

### Salud y logs estructurados — Hecha (2026-10-02) · i-7985ee-90f944
- **Logs:**
  - todo sale en JSON (`src/library/logging.py`), también las advertencias de Python y uvicorn;
  - `RequestIdMiddleware` acepta un `X-Request-ID` seguro o genera uno, lo devuelve y escribe una
    línea por request sin la query;
  - el access log de uvicorn está apagado.
- **Chequeo:** cinco tests en `tests/test_logging.py`. En la imagen, cero líneas fuera de JSON.
- **En qué quedó:**
  - `/health/live` y `/health/ready`, sin sesión (`src/routers/health.py` → `HealthService` →
    `HealthDatabase.ping`, con 2 s de límite); `ready` da 503 si Mongo no contesta.
  - El compose tiene un healthcheck de la API que usa `ready`, con `urllib`, porque la imagen no
    trae curl.
  - Cuatro tests en `tests/test_health.py`.
  - Probado con podman sobre la imagen construida: 200, y 503 con Mongo detenido; el healthcheck
    sigue al estado real y `/v1` sin sesión da 401.
- **Latido del worker (2026-10-02):** `WorkerBeat` late en cada vuelta y mientras corre un
  trabajo; `/health/ready` da 503 si el último latido tiene más de 120 s o la tarea terminó. Si el
  proceso no corre worker (`JOBS_WORKER: "off"`) no lo exige. **Chequeo:** `tests/test_health.py` y
  `tests/test_jobs.py`.
- **Logs con `request_id` y `job_id`:** hechos. Cada línea de un request lleva `request_id`, y las
  de un trabajo, `job_id` y `kind`.
- **Lo que falta:** nada de lo planeado.
`/health/live` y `/health/ready` (ping a Mongo y latido del worker), healthchecks en Compose y logs
JSON con `request_id` y `job_id`.

### Panel del dueño con Jinja2 y HTMX — Hecha (2026-10-02), desplegada en 0.3.1 (2026-10-13) · i-7985ee-50d411
- **En qué quedó:**
  - Páginas en español con Jinja2 y htmx, en el mismo origen y con la misma sesión, sin CORS:
    tablero, modpacks (crear, agregar y quitar proyectos, resolver, decidir qué va al servidor,
    armar y recomendar builds, descargar el `.mrpack`, y los reemplazos globales), servidores
    (escanear, importar, vincular, simular, actualizar y hacer rollback), trabajos con
    seguimiento y auditoría paginada (`src/routers/web/`, `src/web/`). No hay página para editar
    los datos de un modpack (nombre, versión, loader): eso sigue en `/v1`.
  - El CSS se compila con Tailwind y htmx sale de npm, en una etapa Node de la imagen
    (d-7985ee-d948fc). Esto reemplaza el "sin build de JS" de la idea original; starlette-admin
    quedó sin hacer.
  - Dos roles por grupos del IdP, que se hacen cumplir en los servicios (d-7985ee-edef1e), y una
    auditoría de cada cambio, escrita antes de encolar lo que toca un servidor real
    (d-7985ee-b4719f).
  - Defensa CSRF por origen y CSP estricta (d-7985ee-491c83).
  - Una actualización real se ofrece por dos caminos (d-7985ee-aca3e8): directo, con un build
    elegido, o desde una simulación terminada, con su build; los dos fijan el build y el modpack
    para el que se planeó (si el servidor cambió de modpack, 409), y avisan cuando la actualización
    descarta un rollback pendiente (R17). Un rollback se rechaza si es de una simulación o de una actualización ya superada por cualquier
    otra real, haya escrito o no. Un rollback fallido no cierra la actualización; tras un A
    exitoso solo queda el B, escribiendo el nombre del servidor, y tras un B exitoso nada
    (d-7985ee-5445a0).
  - Un `/v1/login` o `/v1/logout` con un `redirect` de `//host` da 422 (era un redirect abierto).
  - **Addendum del 2026-10-03** (repaso de decisiones con el dueño, plan
    `docs/superpowers/plans/2026-10-03-panel-web-addendum.md`): se puede actualizar directo a un
    build elegido o desde una simulación (d-7985ee-aca3e8); la tabla de roles de
    `docs/decisions.md` la lee un barrido que clasifica toda ruta que escribe; la búsqueda de
    Modrinth muestra autor, descargas y lado; la auditoría filtra por fechas; "Guardar decisiones"
    en lote y atómico; `/jobs` como tabla con filtros y una página por trabajo; la revisión visual
    como `scripts/visual-sweep.sh`; una sola regla de `redirect`; y MongoDB 8.0 en todos lados con
    su camino de subida (d-7985ee-83eb5b).
- **Chequeo:** `tests/test_web_security.py`, `tests/test_roles.py`, `tests/test_routes_roles.py`,
  `tests/test_operator_actions.py`, `tests/test_audit_log.py`, `tests/test_web_*.py`, contra Mongo
  real. La revisión visual se hizo con un Chromium sin interfaz: 56 capturas (operador en claro y
  oscuro a 360, 768 y 1280 px, y editor en claro a 1280, por 8 páginas); encontró 3 problemas,
  corregidos en 23bfbae, y la segunda pasada dio 0. La imagen arm64 se construyó con podman local
  el 2026-10-03 (`main` importa, los assets están, el compose rechaza sin `MONGO_VERSION` o
  `FORWARDED_ALLOW_IPS`). Lo que **no** se comprobó: la imagen x64 (CI), un login real de editor y de operador, y Pterodactyl y Modrinth reales; el
  despliegue lo comprueba `docs/runbooks/desplegar-panel.md`.
- **Lo que falta:**
  - desplegar;
  - ~~el detalle de un modpack no muestra los archivos locales, los canales ni los pins (diseño
    del panel §3.2)~~: cerrado el 2026-10-03 (i-7985ee-e69c9d).
- **Lo que choca:** una acción de operador que se revoca vale hasta que vence la sesión (12 h
  como máximo; rotar `SESSION_SECRET` la corta).

### Vista previa de una actualización y revisión diaria de versiones nuevas — Hecha (2026-10-03), desplegada en 0.3.1 (2026-10-13) · i-7985ee-e69c9d
- **En qué quedó** (diseño `docs/superpowers/specs/2026-10-03-panel-web-next-design.md`, plan
  `docs/superpowers/plans/2026-10-03-panel-web-next.md`). Cierra dos de las "Ideas para más
  adelante" de `docs/plan.md` (la vista previa y la revisión nocturna, esta última diaria y con
  botón por decisión del dueño):
  - **Detalle del modpack:** muestra los archivos locales, y edita los canales y los pins; un pin
    a una versión que no es del proyecto, o un id con `.` o `$`, da 422 sin escribir.
  - **Vista previa de los cambios:** qué se agrega, quita o cambia, con el número de versión y el
    changelog de la nueva, en la simulación (`/servers/{id}/update/preview`,
    `/jobs/{id}/preview`), en el diálogo "Actualizar…" y en la comparación de dos builds
    (`/modpacks/{id}/builds/compare`). Se carga aparte, al pedirla, con 10 s en total para los
    changelogs; si Modrinth falla, "changelog no disponible" y la página sigue (d-7985ee-d88e90).
  - **Revisión de actualizaciones** del build recomendado (`/modpacks/{id}/actualizaciones`), con
    `POST /version_files/update`, que ignora los pins (d-7985ee-cadd66). Se guarda como
    `UpdateCheck`; avisa por Discord con los nombres de los mods, y el tablero muestra una
    insignia. Ofrece crear un build nuevo; nada se aplica solo.
  - **Programación diaria** con `UPDATE_CHECK_AT` y `UPDATE_CHECK_TZ`, ambas opcionales
    (d-7985ee-2e2f58); sin la primera no corre, y el botón sigue.
  - Un error de Modrinth o Pterodactyl (429, 502, 503, 504) sale como aviso del panel, no como 500.
  - **Un trabajo sin `payload.dry_run` cuenta como simulación en todos lados** (falla cerrado). El
    dueño debe confirmar que ningún trabajo real de producción carece de esa clave.
- **Chequeo:** `tests/test_changes.py`, `tests/test_update_check.py`, `tests/test_update_schedule.py`
  (con el cambio de horario de Chile), `tests/test_web_updates.py`, `tests/test_api_contracts.py`,
  contra Mongo real; la revisión visual del panel; y la imagen arm64 carga `America/Santiago`.
- **Lo que falta:**
  - desplegar (`docs/runbooks/desplegar-panel.md` explica el índice nuevo y las variables);
  - ~~una falla entre calcular la revisión y guardarla no deja ningún `UpdateCheck`~~: hecho en
    la ronda final. No era el aviso (`Notifier.notify` se traga sus errores y deja su línea),
    sino MongoDB al leer el último aviso, al guardar o al releer el modpack; ahora cualquier
    falla del paso guarda una revisión con su `error`, y el programador la cuenta como la del día;
  - una revisión manual hecha antes de `UPDATE_CHECK_AT` cuenta como la de hoy (documentado en el
    runbook y el README);
  - las revisiones guardadas antes de este lote no tienen ids de versión: muestran la insignia,
    pero no changelogs;
  - un pin queda en el modpack aunque se quite el proyecto, y otros menores del registro.
- **Lo que choca:** la revisión depende de que Modrinth responda; un día sin respuesta deja un
  `UpdateCheck` con `error`, sin aviso. Un job viejo sin `dry_run` se ve como simulación.

### Panel: observaciones del dueño al usar la 0.3.1 desplegada — Tandas A, B y C hechas en código (2026-10-13), A y B en 0.3.2, C en 0.4.0; los menores de la B, en el grupo 2 (2026-10-21) · i-7985ee-44060c
- **Origen:** el dueño, usando el panel 0.3.1 recién desplegado (base vacía), 2026-10-13. Sus
  palabras, una por línea; ninguna decidida todavía (van a brainstorming y revisión de decisiones):
  1. las sugerencias deberían ser una pestaña más del modpack;
  2. la excepción de canal se muestra en el mismo mod, con etiquetas extra que son listas para
     cambiar su estado;
  3. idealmente lo mismo para el resto de etiquetas, como «en servidor»;
  4. el registro de auditoría: el detalle resumido u oculto, que se muestre al abrir la tarjeta y se
     lea bien;
  5. auditoría con filtros en listas: personas, acción y objetivos (por nombre; el id en el detalle),
     con un número que indique la cantidad en cada filtro;
  6. las fichas de trabajos iguales, pero la tarjeta expandible hacia abajo con los detalles, como en
     auditoría;
  7. loaders secundarios en un modpack, para permitir mods de otros loaders mediante mods de
     compatibilidad: los sugeridos del loader principal, el resto visible y permitido, marcado como no
     preferible frente a un mod nativo;
  8. el tablero, con mejoras como todo lo conversado (la tanda 2 de i-7985ee-1bb2ea), los anchos de
     los campos calculados por el largo de los textos, y la información mejor presentada;
  9. agregar un servidor y crear su modpack y su build es confuso y poco intuitivo: hay que saber de
     antemano qué hacer;
  10. integrar al flujo lo aprendido al investigar cómo se construye y se prueba un modpack
      (`docs/research/2026-10-12-construccion-de-modpacks.md`).
- **Choca con:** la tanda 2 de i-7985ee-1bb2ea (tablero, móvil, F09), que estas observaciones
  absorben; el 7 toca el resolvedor y el modelo (stack: investigar antes los mods de compatibilidad).
- **Decidido por el dueño (2026-10-13), antes de diseñar:** el 10 se integra al flujo entero (de
  agregar el servidor al build probado); tres tandas, cada una con su revisión de decisiones:
  **A** (1-6: un patrón común de tarjeta expandible y etiqueta-lista; ~1-2 sesiones), **B** (8-10:
  el flujo de alta y el tablero, con móvil y F09; ~2 sesiones), **C** (7: loaders secundarios;
  investigación y ~2 sesiones). La investigación del 7: `docs/research/2026-10-13-loaders-secundarios.md`
  (leída por resúmenes; verificar contra la fuente lo que sostenga una decisión).
- **Tanda A, hecha en código, sin desplegar (2026-10-13):** revisión de decisiones con el dueño
  (A1–A14, d-7985ee-b21228 … d-7985ee-e8c5fb), spec
  `docs/superpowers/specs/2026-10-13-panel-tanda-a-design.md` y plan
  `docs/superpowers/plans/2026-10-13-panel-tanda-a.md`, en la rama `feat/panel-tanda-a`. El dueño sumó
  en la revisión los filtros de la lista de mods (A6) y el aviso con Deshacer al fijar desde la fila
  (A14), y pidió Tailwind para la estructura. Auditoría y trabajos ya no desbordan a 360 px (el
  móvil compacto del resto de las páginas sigue en la tanda B). Chequeo: el gate con MongoDB y el
  barrido visual, y una revisión final en contexto limpio (sus 2 importantes, arreglados). **Sin
  verificar:** el selector nativo y el `<datalist>` en un teléfono real.
- **Menores de la revisión de la tanda A (diferidos y hechos el 2026-10-13, rama `fix/tanda-a-menores`;
  el 7 como decidió el dueño, d-7985ee-4f1caf; el 1, borrando los tres índices; `DELETE
  /channel-exceptions` queda sin llamador en el panel, como lo dejó el plan):**
  1. la consulta de auditoría con `$facet` lee toda la ventana de fechas en cada página, y
     `(actor.sub, at)`, `(action, at)` y `(target.kind, target.id, at)` no le sirven (`$facet` no usa
     índices): borrarlos, paginar los eventos con un `find()` aparte o poner una ventana por defecto;
  2. si la escritura de un select se guarda y luego falla `resolve()`, el select vuelve al valor viejo
     aunque el cambio quedó guardado;
  3. «Deshacer» que abre el diálogo de baja quita el aviso: al cancelar, se pierde el deshacer;
  4. el refresco de `#pack-main` al empezar o terminar un trabajo pierde los filtros de la lista;
  5. id `job-<id>` duplicado (la tarjeta y la fila que carga); una tarjeta abierta de un trabajo
     activo sondea dos veces, y la fila interna sigue sondeando al cerrarla;
  6. una página abierta durante el deploy sondea `/jobs/{id}/tr` (ahora 404) cada 2 s hasta recargar;
  7. el campo Objetivo muestra `kind:id` al elegir una sugerencia, y un nombre con «:» no se puede
     filtrar por nombre;
  8. las versiones de la fila muestran el número sin el canal (spec §1: «número y canal»); la fila
     suma los canales de la excepción y el selector de la ficha no.
- **Tanda B suma el estilo (dueño, 2026-10-13):** un aspecto inspirado en Modrinth, escrito desde
  cero (acento verde propio, sin su nombre, logo ni mascota; nota de «no afiliado»), con Lucide e
  Inter tomados de sus propias fuentes si el dueño acepta esos terceros en su revisión. Investigación:
  `docs/research/2026-10-13-estilo-modrinth.md` (leída por resúmenes, SIN VERIFICAR).
- **Tanda B, hecha en código, sin desplegar (2026-10-13, rama `feat/panel-tanda-b`):** el dueño respondió
  cuatro preguntas (paleta, Lucide e Inter, alta como lista de pasos, tablero con franja de atención) y
  pidió «continúa el plan hasta terminar todo». Spec `docs/superpowers/specs/2026-10-13-panel-tanda-b-design.md`,
  plan `docs/superpowers/plans/2026-10-13-panel-tanda-b.md`, decisiones d-7985ee-61a9b0 …
  d-7985ee-a44a91. Hecho: el estilo propio (B3), el alta guiada en el servidor y el pack con F09 (B1),
  el tablero con «Necesita atención» (B2) y las tablas apiladas en el móvil (B4). **Sin verificar:** el
  parecido con Modrinth y el contraste, a ojo del dueño; el móvil real; la imagen Docker (el gate no la
  construye: correr `! ./scripts/build.sh` o esperar el job `image` de CI). Revisión final en contexto
  limpio: 1 crítico (la imagen no se construía) y 5 importantes, arreglados con test visto fallar.
  Queda la tanda C (loaders secundarios).
- **Menores de la revisión de la tanda B (diferidos, 2026-10-13):**
  1. `LICENSES.html` dice Lucide «ISC», pero 8 de los íconos usados vienen de Feather (MIT, en el
     mismo archivo servido); falta nombrar Tailwind (MIT);
  2. el tablero dice «no tiene un modpack vinculado» para un servidor cuyo pack se borró;
  3. una simulación fallida se lee «Falló la actualización…»;
  4. el tablero cuenta pendientes de resoluciones viejas (el alta no), y lee una resolución por pack;
  5. cada carga del servidor y del pack suma consultas (resolución, simulaciones por servidor);
  6. `ui.notice` y una alerta siguen con `rounded-md`; el texto usa zinc-900/100 y no `#16181c`/`#e6e8eb`;
  7. `@font-face` sin versión en la URL; `[&_td]` también tomaría celdas de una tabla anidada;
  8. los tokens semánticos existen pero ninguna plantilla los usa todavía (la migración es gradual).

### Panel, usabilidad: la ronda 1 hecha en código, la ronda 2 absorbida por las tandas A y B (2026-10-13); la ronda 1, desplegada en 0.3.1 (2026-10-13) · i-7985ee-1bb2ea
- **En qué quedó la ronda 1** (diseño `docs/superpowers/specs/2026-10-04-panel-usabilidad-design.md`, recorrido
  en `docs/research/2026-10-04-usabilidad-panel.md`): la lista única de mods con ficha, el modpack
  nuevo desde la página de un servidor, el diálogo que decide los pendientes al crear un build, los
  avisos junto al formulario y en la esquina, la resolución guardada para mostrar, la página del
  servidor que se refresca al terminar un trabajo y el reescaneo tras una actualización real. Cada
  decisión del dueño tiene su fila en `docs/decisions.md` (d-7985ee-fe2ccb, d-7985ee-a38714,
  d-7985ee-cf8746, d-7985ee-d7e6c4, d-7985ee-d69917, d-7985ee-04ffd3).
- **Chequeo:** el gate contra MongoDB real, y el barrido visual (`scripts/visual-sweep.sh`), que
  ahora corre un Modrinth local con el sodium grabado de `tests/fixtures/modrinth/` y comprueba en
  un navegador lo que el HTML no dice: la ficha abierta con su selector de versiones (con Modrinth
  caído, el aviso con "Reintentar"), el diálogo de decisiones que sigue abierto al enviarlo sin
  decidir, el aviso de error dentro de `[data-form-notice]`, el de éxito que se va solo, y la
  recarga de `#server-main` al terminar un trabajo sin un error de consola (la CSP rechazaba el
  `style` que htmx copiaba al asentar; `attributesToSettle` ya no lo incluye).
- **Revisión de decisiones de la ronda 2 (2026-10-12), en dos tandas.** Tanda 1 decidida (F27, F28,
  F29 y las cuatro preguntas de la tanda A): d-7985ee-c62c61, f43772, 83e764, 7bccf8, 881689, b8e927,
  d4bc8e, 0b9ebb, 322302 y 58228f. **Tanda 1 hecha en código** (2026-10-12, rama
  `feat/ronda-2-tanda-1`, sin mergear; plan `docs/superpowers/plans/2026-10-12-panel-ronda-2-tanda-1.md`):
  gate con MongoDB en verde y barrido visual con 165 capturas sin problemas. Sin revisión en contexto
  limpio todavía (toca datos guardados: quitar un mod borra su pin, su decisión y su excepción).
  Tanda 2 por revisar: el tablero, el móvil y F09 (nueve decisiones del dueño, con maquetas).
- **Lo que falta (ronda 2, fuera de alcance de la ronda 1):**
  - el tablero "necesita atención" (investigado: `docs/research/2026-10-05-tablero-necesita-atencion.md`,
    con 4 preguntas para el dueño al final);
  - móvil: navegación compacta y tablas como tarjetas;
  - selectores de la versión de Minecraft y del loader al crear un pack (F09; investigado:
    `docs/research/2026-10-05-versiones-mc-y-loaders.md`);
  - ~~advertir bajas de versión (F27; investigado: `docs/research/2026-10-05-bajas-de-version.md`)~~:
    hecho en la tanda 1: confirmar al fijar y marcar en lista, vista previa y diálogo (d-7985ee-c62c61,
    d-7985ee-f43772). Queda la baja de un mod con datos en el mundo (i-7985ee-e87afa);
  - ~~el diálogo de actualización directa que advierte lo que la simulación encontraría (F28)~~: hecho en la tanda 1. Decidido (tanda 1): avisar los jars sin explicar, botón activo (d-7985ee-83e764);
  - ~~enlazar URLs en changelogs (F29)~~: hecho en la tanda 1. Decidido (tanda 1): d-7985ee-58228f;
  - ~~repetir el recorrido con Modrinth real y medir de nuevo la tarea de F36~~: hecho el 2026-10-04 (ronda 2 del documento de hallazgos: de ~25 acciones a 11, de 6 cambios de página a 3);
  - llevar al repositorio el arnés de la instancia de exploración (simulador de Pterodactyl con jars reales y los guiones de Playwright): hoy vive solo en el scratchpad de una sesión y se rehízo a mano; es la decisión pendiente del dueño sobre un comando del repositorio que reemplace los guiones sueltos;
  - desplegar: antes, el dueño revoca la key `ptla_` de la prueba local, crea el grupo de operadores en authentik y hace un login real de editor y de operador.
- **Pendientes menores que dejó la revisión de la ronda 1** (cada uno visto, ninguno bloquea):
  - ~~un proyecto sin ícono en Modrinth (o que Modrinth no conoce) se vuelve a pedir en cada vista~~:
    hecho en 3fabfdc (vuelve a pedir tras 24 h). El texto original: se vuelve a pedir en cada vista de
    la lista de mods; con Modrinth colgado cada vista espera los 5 s. Pide una marca "consultado, sin
    ícono" con su vigencia (el diseño `fetched_at` de
    `docs/research/2026-10-05-cache-catalogo-modrinth.md`), y eso es una enmienda a la spec;
  - ~~el diálogo de decisiones del build no es modal~~: hecho en i-7985ee-593c92 (R6, con
    `docs/research/2026-10-05-dialogos-accesibles-htmx.md`);
  - ~~los botones de envío de un formulario no muestran estado ocupado~~: hecho el 2026-10-12
    (`app.js` los deshabilita mientras se envía el formulario);
  - ~~`sanitize_detail` solo quita la consulta de las URLs~~: hecho el 2026-10-12 (también un
    `Bearer …` o un `token=` sueltos quedan «[oculto]»);
  - ~~`_store_drift` solo atrapa `HTTPException`~~: hecho el 2026-10-12;
  - ~~después de una actualización real que falla antes de escribir, el tablero dice "Sin
    comparar"~~: hecho el 2026-10-12 (se registra la comparación del escaneo previo, sin requests);
  - los resultados de la búsqueda siguen abiertos después de agregar un mod (pregunta al dueño,
    2026-10-12: sirve para agregar varios seguidos). Decidido: quedan abiertos (d-7985ee-7bccf8);
  - ~~tras una actualización real, el escaneo programado manda otro "✅ coincide"~~: ya resuelto por
    el reescaneo de U3; test de regresión el 2026-10-12;
  - ~~ruido "Unclosed" de aiohttp en `test_http_client` y `test_rate_limit`~~: hecho el 2026-10-12;
  - ~~`project_versions` pide los loaders de "mod" para un shader~~: ya resuelto (el tipo se lee
    antes); test de regresión el 2026-10-12;
  - carrera en `bundle_for_server`: si vincular falla después de crear, queda un pack sin vincular
    (auditado) y un error genérico, y reintentar crea un segundo pack (pregunta al dueño, 2026-10-12:
    deshacer la creación o reusar el pack). Decidido: deshacer (d-7985ee-b8e927);
  - ~~un servidor con nombre de más de 120 caracteres rellena el campo del pack nuevo por encima de
    su `maxlength`~~: hecho el 2026-10-12 (se corta a 120).
- **Lo que choca:** el barrido no ve Modrinth ni Pterodactyl reales ni el login OIDC; la ficha pide
  las versiones de un mod a Modrinth al abrirse (una llamada por ficha, solo al abrirla).

### Panel: acciones para problemas, ficha local de mod y pestañas — Hecha (2026-10-05), desplegada en 0.3.1 (2026-10-13) · i-7985ee-593c92
- **Pedido del dueño (2026-10-05):**
  - una acción sugerida para cada problema del build (usar la beta o quitar);
  - una ficha local para cada mod de la base, con todo nombre clicable;
  - lo pendiente en pestañas, separado del panel de revisión del pack.
- **Diseño:** spec `docs/superpowers/specs/2026-10-05-panel-mods-ficha-problemas-design.md` y plan
  `docs/superpowers/plans/2026-10-05-panel-mods-ficha-problemas.md`, los dos revisados por temas
  con el dueño.
- **Estado:** las 8 tareas hechas. Las Tareas 1 a 7 llegaron a `main` el 2026-10-05; la Tarea 8 y
  la revisión final de todo el trabajo, en la rama `release-1-prep`:
  - **revisión final:** 0 críticos, 1 importante (F1, arreglado) y 3 menores (F2 a F4,
    arreglados); el triage de los menores diferidos está en el archivo de estado;
  - **barrido visual:** cubre la ficha, el panel lateral, las pestañas, "Todos al servidor" sin
    peticiones, el diálogo de build con sus acciones y cualquier violación de CSP. Dio "138
    capturas; 0 con problemas";
  - fuera del plan, decidido por el dueño al preparar el release: "Usar la beta" también para una
    dependencia (d-7985ee-cec68c).

  El detalle, con las rulings, está en
  `docs/superpowers/plans/2026-10-05-panel-mods-ficha-problemas-estado.md`.
- **Lo que falta:**
  - la ronda 3 de pruebas reales: Modrinth real, los mods de 2 o 3 servidores reales del dueño
    (hay que pedirle cuáles) y móvil a 360 px;
  - deuda que la revisión mandó al roadmap:
    - el `#mods` detrás del diálogo se redibuja siempre en "Todos";
    - partir en lotes de 100 los ids que van a `project_get_many` (hecho el 2026-10-09 en el
      resolvedor y el relleno de fichas, i-7985ee-456f19);
    - ~~`projects_by_id` y `project_version_update_filter` quedaron sin uso~~ (ya no existen);
    - el 404 del panel lateral va a `#notices`;
  - la ficha de una dependencia que solo figura como problema dice "Ningún modpack lo usa"
    (visto en el barrido): la consulta mira las dependencias resueltas, no los problemas.
- **Investigaciones del mismo día** (`docs/research/2026-10-05-*.md`): versiones de MC y loaders
  (F09), bajas de versión (F27), caché del catálogo de Modrinth, diálogos accesibles con htmx y el
  tablero "necesita atención" (F38). Alimentan la ronda 2 de i-7985ee-1bb2ea.
- **Entorno:** `./scripts/test-mongo.sh` moría a mitad de camino en la VM de podman de 2 GiB.
  Arreglado en la Tarea 8 (R4): mongod con `--wiredTigerCacheSizeGB 0.25`, y la limpieza ya no pisa
  el código de salida.

### Observaciones de un tester: estados, beta por mod, ficha y error de actualizaciones — Hecha (2026-10-09), desplegada en 0.3.1 (2026-10-13) · i-7985ee-1a6093
- **Origen:** observaciones de un tester del panel (2026-10-08) sobre un pack importado de un
  servidor. Cada una, con lo decidido por el dueño el 2026-10-09:
  - "Buscar actualizaciones" sin build daba un 409 crudo y "build #0": ahora lo explica y no
    ofrece el botón;
  - los estados se llaman «En el servidor», «Desactivado» y «Por decidir» (d-7985ee-00b87a);
  - la ficha decía «1.20.1 ✓» con solo una beta: ahora «1.20.1 · solo beta», también en la página
    del mod;
  - un mod puede aceptar beta o alpha mientras no haya versión estable, y se anula sola
    (d-7985ee-b1ce87); «Usar la beta» la crea;
  - importar un servidor registra lo que corre: «En el servidor» y la excepción de canal de su
    versión (d-7985ee-58801d). **Para el pack del tester hay que volver a importar el servidor.**
  - las sugerencias dicen de dónde salen (dependencias opcionales, o Iris para shaders).
- **Lo que falta:**
  - la revisión de actualizaciones no avisa betas más nuevas de un mod con excepción, solo la
    estable que la anula;
  - el aviso de la importación del servidor no dice cuántas decisiones y excepciones dejó.

### Importar modpacks: .mrpack, Modrinth, Prism y CurseForge — Hecha (2026-10-12), desplegada en 0.3.1 (2026-10-13); CurseForge sin probar con clave real · i-7985ee-261a79
- **Hecho** (d-7985ee-ec808c; spec `docs/superpowers/specs/2026-10-09-importar-modpacks-design.md`):
  `.mrpack` subido o modpack de Modrinth por URL, slug o id, como pack nuevo o reemplazando el
  contenido; en un trabajo con avance. Lo que no está en Modrinth y los overrides se informan.
- **Después** (investigación `docs/research/2026-10-09-importar-modpacks.md`):
  - CurseForge (D2): necesita `CURSEFORGE_API_KEY` por instalación y sus términos prohíben guardar
    sus datos; los códigos de perfil usan un endpoint no documentado. Recomendación: opcional con
    clave, usando sus datos solo de paso para encontrar el mismo archivo en Modrinth por sha1;
  - el zip de instancia de Prism (D1): hashear sus jars como el escaneo de un servidor;
  - una ruta `/v1` para importar.
- **Hecho después (2026-10-12):** ~~CurseForge~~ con la clave del dueño, zip y código de perfil
  (b5530a0); ~~Prism~~ (43dd259); ~~`/v1`~~ (0e08206, b5530a0).

### Economía de requests: caché, límites y trabajos con avance — Hecha (2026-10-12), desplegada en 0.3.1 (2026-10-13), salvo medirla en real · i-7985ee-456f19
- **Pedido del dueño (2026-10-09):** el número de requests es muy importante; limitarlas por
  usuario sin ser estrictos si hay margen, juntarlas, cachear en la base, no recargar un pack más
  de una vez cada 5 minutos salvo a mano, y todo lo que haga varias requests en trabajos con
  avance que no se duplican. Spec `docs/superpowers/specs/2026-10-09-economia-de-requests-design.md`;
  auditoría `docs/research/2026-10-09-auditoria-requests.md`.
- **Hecho:** el límite global y por usuario (d-7985ee-a6a410); resolver desde el catálogo con la
  ventana de 5 minutos y el build que revisa siempre (d-7985ee-cfc81f); trabajos con avance,
  franja del pack, barra superior, «Actualizar desde Modrinth», build e importación como trabajos
  (d-7985ee-209120); selector de versiones y fichas desde el catálogo; búsqueda guardada 10 min.
- **Lo que falta** (por ahorro, de la auditoría):
  - ~~importar un servidor como trabajo (i-7985ee-27db6c)~~: hecho (7c43010);
  - ~~changelogs en una sola request (R6)~~: hecho en M6 (90ad2f7), cien por request;
  - ~~guardar la versión del loader y la lista de servidores del panel (R9)~~: hecho (0e08206);
  - ~~la simulación descarga cada jar y la actualización real los vuelve a bajar (R7/R9)~~: hecho
    en 0.2.0 (U1, U2, U3);
  - ~~`/v1/modpack/{id}/build` sigue síncrono~~: 202 con el trabajo desde 0.2.0 (A2, U5);
  - medir en real cuántas requests hace una sesión (hoy son cuentas leyendo el código).

### Pendientes del 2026-10-09: investigados, decididos y en curso — A medias (2026-10-12): falta T8 · i-7985ee-805517
- Plan y decisiones del dueño (T1–T8): `docs/superpowers/plans/2026-10-09-pendientes.md`. Cubre
  i-7985ee-27db6c (importar un servidor), la revisión de actualizaciones con excepciones, las cachés
  del loader y de la lista de servidores, `/v1` con trabajos, el limitador con las cabeceras de
  Modrinth, CurseForge y Prism (i-7985ee-261a79), la deuda del panel y los overrides
  (i-7985ee-943b5e, O1 abierta).
- **A1, hecho en 0.2.0:** la preparación listaba una carpeta antes de crearla; con un panel real
  habría fallado (fuentes de Pterodactyl/Wings; los paneles de prueba ahora responden 404 como
  Wings). Sin probar contra un panel real.
- **Para decidir en la sesión cloud (revisión del 2026-10-09):** el reescaneo sembrado (U3) confía en
  el tamaño, y un jar con el tamaño del build pero otros bytes quedaría registrado como del build
  hasta un escaneo completo. Opciones: dejarlo (lo decidido), o que el siguiente escaneo normal
  vuelva a hashear una vez lo sembrado. **Decidido (2026-10-12): rehashear una vez**; hecho.
- **2026-10-12, rama `feat/pendientes-t1`:** T1 hecho (importar un servidor como trabajo, con S5);
  T4 hecho (M1–M3, M6) y la regla nueva del dueño **«un mod nunca retrocede de versión»**
  (d-7985ee-6dc34c), que enmendó M2 y d-7985ee-b1ce87: pisos del build vigente y del último escaneo
  de cada servidor vinculado. Después, en la misma rama: T3 (limitador con cabeceras, loader 24 h,
  lista del panel 5 min con todas sus páginas, `/v1` con trabajos), T7 (B1, B3–B5), T6 (Prism) con
  el tope de disco temporal de las subidas, y T5 (CurseForge con la clave del dueño, sin probar en
  real). Solo T8 espera O1. Investigaciones del día:
  `docs/research/2026-10-12-construccion-de-modpacks.md` y `2026-10-12-minecraft-y-sus-jugadores.md`.

### La VM de podman de 2 GiB mata a mongod cuando corren dos instancias — Planeada · i-7985ee-9b250c
- El registro la menciona 15 veces; el 2026-10-09 murió 4 veces. **Causa encontrada** (el `dmesg`
  de la VM: «Out of memory: Killed process (mongod) … anon-rss:1628640kB», con la caché de
  WiredTiger en 0,25 GiB): un mismo mongod reusado para varias corridas del gate crece corrida tras
  corrida (cada test crea y borra sus bases), hasta que la VM lo mata. `./scripts/test-mongo.sh`
  levanta uno nuevo por corrida y lo borra: usarlo siempre, nunca un mongod de larga vida.
- Después, uno nuevo también murió dentro de una sola corrida (~1,5 GB): la suite creció y WiredTiger
  deja abiertos los archivos de las colecciones borradas 10 min. `test-mongo.sh` ahora los cierra a
  los 10 s: el pico medido bajó a ~1,2 GB y el gate pasa en ~55 s. El margen sigue siendo poco.
- Recomendación: que `test-mongo.sh` y `visual-sweep.sh` avisen si ya hay otro mongod en la VM; subir
  la VM a 4 GiB (es la máquina del dueño: lo decide él) daría margen de verdad.

### Importar un servidor como trabajo con avance — Hecha (2026-10-12) · i-7985ee-27db6c
- **En qué quedó:** un trabajo `server_import` por servidor que escanea primero, lee la metadata de
  los jars del escaneo (S5), junta las búsquedas por slug en un lote y muestra su avance; lo que
  queda por decidir vive en el trabajo y se ve al recargar (S3). `/v1` responde 202 con el trabajo.
- **Antes:** eran ~4 requests por jar desconocido y la página esperaba. Recomendación: un trabajo por
  servidor con avance por jar, y leer la metadata de los jars durante el escaneo para juntar las
  búsquedas (R7).

### Asistente para configurar el servidor de un pack — Planeada, espera la revisión de la guía (2026-12-17) · i-7985ee-364ff1
- **Orden que fijó el dueño (2026-12-17):** primero una investigación de los ajustes y de qué hacer al crear un
  servidor, escrita como guía (`docs/research/2026-12-17-ajustes-y-preparacion-de-servidor.md`); el dueño la revisa;
  recién después se diseña el asistente. La sesión del 2026-12-17 cerró sin él. El inventario de decisiones (A1–A7,
  B1–B9, C1–C3) que se le mostró sigue en el registro de esa sesión (s-7985ee-83b7ec).
- **Qué es (lo pidió el dueño):** una base de conocimiento de qué mods necesitan configurarse en el servidor y cómo, y
  para cada servidor una checklist con la ayuda para hacer cada paso. «Que aparezca un checklist con asistencias para
  realizarlo».
- **De dónde sale:** el primer pack armado con el CLI, un vanilla+ para un servidor de amigos, terminó con una lista de
  pasos a mano que nadie le recuerda a quien instala:
  - el puerto UDP de Simple Voice Chat, que es otra asignación en Pterodactyl y la misma en su configuración;
  - la versión de Java que pide el loader;
  - los datapacks puestos antes del primer arranque;
  - `view-distance` y `simulation-distance` en `server.properties`;
  - pre-generar el mundo con Chunky y después `/dh pregen` de Distant Horizons (la wiki de Distant Horizons dice que
    Chunky solo puede dejar huecos);
  - el texto de MiniMOTD y de First Join Message (si no se escribe, sale el de ejemplo, en inglés);
  - el borde de Chunky Border;
  - spark antes de abrir.
- **Lo que ya existe y se reutiliza:**
  - `KnownIssue` es una base de conocimiento global, por mod y por rango de versiones, con estados (sugerida,
    confirmada, descartada) y un operador que confirma. Una entrada de configuración tiene la misma forma.
  - El cliente de Pterodactyl ya lista y descarga archivos de un servidor (`server_files`, `server_files_download`),
    así que leer un archivo para ver si un paso ya está hecho no necesita escribir nada.
  - Escribir pasa por `PTERODACTYL_WRITES` y por `dangerous_action`.
  - Las notas por build (`VersionNote`) y el escaneo del servidor saben qué mods tiene instalados.
- **Lo que falta construir:**
  1. **La base:** una entrada por mod, con su rango de versiones, el loader y el lado, más el tipo de paso:
     - un puerto o asignación;
     - una clave de un archivo de configuración;
     - un comando que se corre una vez;
     - un archivo puesto antes del primer arranque;
     - una variable de arranque, como Java;
     - un texto que escribe el dueño.

     Cada entrada lleva sus instrucciones y, si se puede, cómo comprobarla: el archivo y la clave por leer, o «manual».
  2. **La checklist del servidor:** se calcula cruzando el lock instalado con la base, más los pasos que valen para
     cualquier pack (Java según el loader, `server.properties`). Guarda el estado de cada paso: pendiente, hecho,
     comprobado solo u omitido con su motivo. Cada build nuevo la recalcula, y un mod nuevo trae sus pasos.
  3. **La asistencia de cada paso:** el comando para copiar, el valor y el enlace a la página del mod. La comprobación
     automática lee el archivo por Pterodactyl. Aplicarlo, escribiendo, va detrás de `PTERODACTYL_WRITES`.
  4. **La API y el CLI:** leer la checklist de un servidor y marcar un paso, para que una IA lo guíe.
  5. **El contenido inicial:** los pasos del pack que lo originó.
- **Decisiones abiertas, para su revisión de decisiones antes de un plan:**
  - **El alcance de la primera entrega:** solo la checklist con instrucciones, o también la comprobación automática, o
    también aplicar los pasos.
  - **Quién escribe la base:** un editor la sugiere y un operador la confirma, como `KnownIssue`; o una IA la propone
    leyendo la página del mod, con el texto de terceros tratado como dato.
  - **La relación con los overrides (i-7985ee-943b5e):** un valor de configuración del servidor puede ser un paso de la
    checklist o un override del pack de servidor (O4). Hay que elegir uno, para no tener dos mecanismos para lo mismo.
  - **Dónde aparece:** en la página del servidor, en el flujo de instalación de un build, o en los dos.
  - **Qué le falta al cliente de Pterodactyl:** leer las variables de arranque (`/startup`) y las asignaciones de red
    (`/network/allocations`), para comprobar Java y el puerto.
- **Estimación (supuesta, sin medir):**
  - la base y la checklist con instrucciones: unas 2 a 3 sesiones;
  - la comprobación automática: 1 más;
  - aplicar los pasos: 2 más, con su revisión de seguridad.

  Se corta en esas tres entregas.

### Guardar overrides para crear y exportar modpacks — Planeada, con decisiones abiertas · i-7985ee-943b5e
- **Investigación:** `docs/research/2026-10-09-guardar-overrides.md`.
- **Decidido (2026-10-09):** en MongoDB por sha512 (O2); al desplegar se respeta una edición hecha
  en el servidor: solo se escribe lo que el pack cambió y el servidor no tocó, y un conflicto se
  respalda y se avisa (O3); además del `.mrpack` para jugadores, un pack de servidor que solo bajan
  operadores (O4).
- **Abierto:** qué se guarda (O1: el dueño lo consulta con el tester; su inclinación, que para
  exportar el pack base no hacen falta los binarios), los lados (O5) y qué trae la importación
  (O6).

### Mapa de documentos y `docs-drift` en el gate — Hecha (2026-10-12) · i-7985ee-020ca9
- **En qué quedó:** `docs-map.toml` en la raíz mapea AGENTS.md, decisions, references, la guía y el
  runbook de despliegue contra el código que describen; ninguna regla bloquea todavía.
  `bundle.py verify` (en el gate) revisa el mapa y las rutas que AGENTS.md nombra; `docs-drift
  --range BASE..HEAD` avisa en un cierre, y `--report --since 7d` dirá qué reglas volver
  bloqueantes. Las ranuras del registro y la línea *Estimación* también quedaron.
- **Origen:** el bundle 0.0.30/0.0.31 trae `bundle.py docs-drift` y `docs-map.toml` (qué documento
  describe qué código, y si un cambio sin él bloquea o avisa). La auditoría del 2026-10-12 encontró
  muchos documentos desfasados que esto habría atrapado.
- **Lo que falta:** escribir `docs-map.toml` (AGENTS.md, decisions, references, la guía, los runbooks
  contra sus globs) y sumarlo al gate. También, del mismo bundle: las ranuras *Cards*, *Review* y
  *Learned* del registro de sesión (hoy van dentro de los campos en español, ver `carrier.toml`
  `adapted`) y la línea *Estimate* en los ítems grandes del roadmap.
- **Fricción vista al actualizar (2026-10-12):** el sandbox de Bash niega escribir los archivos del
  bundle (por los deny `Edit` de `.claude/settings.json`), `.claude/skills/`, `.claude/agents/` y el
  propio settings; esos pasos de la actualización, y cambiar de rama cuando el settings difiere, los
  corre el dueño con `!`.

### Lo que dejó la revisión de la release 0.3.0 — Planeada (2026-10-12) · i-7985ee-89ea1c
- Sin `activity.read`, cada escaneo es completo y solo queda un aviso en el log: guardar en el escaneo
  por qué fue completo, o avisar una vez en la ficha del servidor.
- Una transferencia entre nodos no deja evento: guardar el `node` del servidor en el escaneo y forzar
  el completo cuando cambia (la investigación de la actividad lo sugiere).
- `bundle.py trailers` en CI lee 0 commits (el clon es superficial y no hay upstream): para que cuente
  allí, `fetch-depth: 0` y el rango `origin/main..HEAD`.
- La fila de una importación terminada muestra «Pendientes de tu decisión (N)» del momento en que
  terminó; la ficha del servidor baja ese número al decidir, la fila no.
- De la revisión de la tanda 1 de la ronda 2 (2026-10-12), menores:
  - quitar un mod lee la resolución dos veces (la ruta para el aviso, el servicio para borrar): entre
    las dos, el aviso puede contradecir lo borrado, y un pin fijado en medio se borra sin figurar en
    `cleared`. Arreglo: que `project_remove` devuelva los dependientes que usó;
  - si el servidor se borra mientras «Crear modpack desde este servidor» corre, `server_get` da 404
    después de crear el pack y el pack vacío queda sin vincular ni borrar.

### Proteger los mundos al desplegar — Planeada (2026-10-12), después de T8 · i-7985ee-e87afa
- **Estimación:** tres entregas (rollback por backup; migración de MC/loader; manifiesto desplegado
  con rutas intocables), una sesión cada una, del orden de 3e5 tokens en total; se apoya en lo que
  costaron T1 y T4 en la sesión del 2026-10-12, y supone que la prueba de punta a punta sigue
  siendo con un panel simulado.
- **Origen:** las investigaciones del 2026-10-12 (`docs/research/2026-10-12-construccion-de-modpacks.md`
  R3–R8, R12–R13; `2026-10-12-minecraft-y-sus-jugadores.md`, «Qué implica», 1, 5, 6, 11, 12). El
  dueño las dejó para después de T8 (2026-10-12): hoy la app es de solo lectura sobre los servidores.
- **Recomendaciones, por impacto:**
  - **Rollback de un servidor que ya cargó el mundo = restaurar el backup previo** (archivos y
    mundo), no desplegar el build viejo encima; el de solo jars, solo si no llegó a cargar.
  - **Cambio de versión de MC o de loader = migración aparte**, con backup obligatorio y aviso de
    que no hay vuelta (como mrpack-install, que se niega a actualizar en ese caso).
  - **Manifiesto desplegado por servidor** (ruta → sha512, overrides incluidos): no tocar lo
    idéntico, borrar lo que el build nuevo ya no trae, no pisar lo que el admin editó; rutas
    intocables fijas (`world*/`, `server.properties`, `ops.json`, `whitelist.json`, `eula.txt`,
    `*/serverconfig/`). Se cruza con i-7985ee-943b5e (O3).
  - Una baja de un mod con datos en el mundo pide confirmación y backup (F27 hoy solo avisa).
  - Validar el Java de la imagen según la versión de MC (8/16/17/21/25), backups con
    `save-off`/`save-all flush`, avisos de RAM y del puerto UDP de Simple Voice Chat.
  - Reemplazo Fabric API → QFAPI solo hasta MC 1.21: QuiltMC retiró QFAPI desde 26.1.
  - Decir en la interfaz que ATM, RLCraft, SkyFactory y Vault Hunters solo están en CurseForge.
  - Prueba de arranque de un build en un servidor de prueba (minutos por build: decisión del dueño).

## Seguridad y despliegue

### Fijar las versiones de las dependencias — Hecha (2026-10-01) · i-7985ee-bb2fde
`requirements.txt` no fijaba ninguna versión y repetía `fastapi`: CI y la imagen instalaban lo más
nuevo cada vez. Es S1 de `plan-de-trabajo.md`.
- **En qué quedó:** las 12 dependencias con `==`, en las versiones con las que el gate ya pasaba;
  `fastapi` una sola vez. La regla `pinned_requirements` del audit lo exige (d-7985ee-cd8f73) y se
  vio fallar sobre el archivo anterior (14 fallos).
- **Lo que falta:** las dependencias transitivas siguen sin fijar (no hay lockfile; decisión
  consciente, como en `bluetooth-sync`). Authlib avisa que su integración con `httpx` está
  deprecada en favor de `httpx2`. **Cambiado a `httpx2==2.13.1`** (2026-10-01): Authlib 1.8 lo
  usa si está y cae a `httpx` deprecado si no. Un test lo exige sin la advertencia. No verificado:
  el login real con authentik sobre `httpx2`.

### Los datos de MongoDB sobreviven y sus puertos no se publican — Hecha (2026-10-01), desplegada en 0.3.1 (2026-10-13) · i-7985ee-e21d5d
- **En qué quedó:** volúmenes con nombre `mongodb-data` y `mongodb-config`; `mongo:${MONGO_VERSION:?}` sin
  default; 27017 y 8081 atados a `127.0.0.1`; healthcheck con `mongosh` y `service_healthy`. El
  despliegue sigue `docs/runbooks/migrar-mongo-a-volumen.md` (respaldo, versión, restaurar).
- **Lo que falta:** desplegarlo en el servidor siguiendo el runbook.
`docker/docker-compose.yaml` tiene el volumen de Mongo **comentado**: recrear el contenedor borra la
base. Además publica 27017 y 8081 al host, usa `mongo:latest` y no tiene healthchecks.
- **Qué decidir primero:** si producción ya corre así, respaldar antes de tocar el compose.

### Usuario de servicio dedicado en Pterodactyl — Planeada · i-7985ee-63226e
Una clave `ptlc_` de un usuario **no admin**, subusuario de cada servidor con los permisos justos y
`allowed_ips`. Entre los permisos, `activity.read`: el escaneo lee la actividad del servidor para
detectar una restauración (d-7985ee-894b2c); sin él, cada escaneo sería completo. La clave de un root admin pasa también la Application API
(`research/2026-10-operacion-pterodactyl.md` §1).

### El despliegue no recrea el contenedor de la API tras reconstruir la imagen — Hecha (2026-12-01) · i-7985ee-8fdbdc (rescatado el 2026-11-30 de la rama local `chore/harvest-2026-10-05`; sin revisar si sigue vigente)
- **Qué pasó:** en el deploy local del 2026-10-05, con podman-compose, `up -d` dejó corriendo el
  contenedor de la API con la imagen vieja después de `docker build`: el panel siguió mostrando la
  versión anterior hasta forzar la recreación. El comando terminó bien; solo lo delató mirar el
  panel.
- **Lo que cuesta:** `./scripts/update.sh` (git pull + build + run) probablemente reporta un
  despliegue exitoso con la versión vieja corriendo, también en producción. Sin verificar.
- **Opciones:** `--force-recreate` en `run.sh`/`update.sh` (lo que se ofreció), o comparar después
  del `up` el id de imagen del contenedor que corre con el recién construido y fallar si difieren.
  **Chequeo:** reconstruir con un cambio visible, correr `update.sh` y comprobar la versión que
  responde. Ninguna se aplicó: el script no cambió.

### La lista de servidores pide reintentar ante una credencial rechazada — Hecha (2026-12-01) · i-7985ee-b3f343 (rescatado el 2026-11-30 de la rama local `chore/harvest-2026-10-05`; sin revisar si sigue vigente)
- **Qué pasó:** en el deploy local del 2026-10-04 la clave del panel era primero de una IP no
  permitida (403) y después una `ptla_` (401 en la Client API). La API arrancó sana
  (`/health/ready` 200) y la lista de servidores decía "vuelve a intentarlo en un momento"
  (`servers/list.html`), como si fuera una caída pasajera. El diagnóstico tomó varias idas y
  vueltas con el dueño.
- **Qué falta:** ese aviso distingue 401/403 ("el panel rechazó la credencial"), como ya lo hace
  `upstream_message`; y un chequeo al arrancar del prefijo de `PTERODACTYL_TOKEN` (`ptlc_`), que
  falle nombrando la variable. **Chequeo:** arrancar con una clave `ptla_` y ver el fallo.

### Tests contra un MongoDB real en CI — Hecha (2026-10-01) · i-7985ee-ade111
- **En qué quedó:** `services: mongo` (`mongo:8.0`) en el job `gate` y el fixture `mongo` de
  `tests/conftest.py`, que inicializa Beanie sobre bases con prefijo propio y las borra
  (`init_databases` en `src/model/__init__.py`). Sin `TEST_MONGODB_URI` se salta en local y falla
  en CI. En local: `./scripts/test-mongo.sh` (d-7985ee-1a2f53).
- **Lo que encontró:** la migración de usuarios antiguos de S3 reventaba (ver i-7985ee-c64e06).
- **Lo que falta:** nada de lo planeado. CI no sigue a producción: producción sube a 8.0 y CI se
  queda en 8.0 (d-7985ee-83eb5b).
`services: mongo` con versión fija en `check.yml` y una base descartable por sesión. mongomock-motor
no sirve con el cliente async de PyMongo que usa Beanie 2 (`research/2026-10-arquitectura.md` §2).

### La imagen Docker arranca: copia main.py y recibe su configuración — Hecha (2026-10-01), desplegada en 0.3.1 (2026-10-13) · i-7985ee-a77cdc
- **En qué quedó:** el Dockerfile copia `main.py` y `src/`; `.env.yaml` se monta de solo lectura
  (d-7985ee-358aa6); `run.sh` falla si falta. El job `image` de CI construye la imagen, importa
  `main` dentro y valida el compose (también que rechace un `MONGO_VERSION` vacío).
- **Lo que falta:** desplegar. El healthcheck de la API ya usa `/health/ready` (i-7985ee-90f944).
`COPY src .` deja `main.py` fuera y aplana `src/`. `docker-compose.yaml` no entrega `.env.yaml` ni
un `env_file`.
- **Qué decidir primero:** ¿la configuración llega montando `.env.yaml` o con `env_file`?
- **Chequeo:** construir la imagen en CI e importar `main` dentro de ella.

### Quién puede iniciar sesión — Hecha (2026-10-01), desplegada en 0.3.1 (2026-10-13); sin confirmar el login real de editor y de operador · i-7985ee-c64e06
- **En qué quedó:** `authorize` (grupo de `OIDC_ALLOWED_GROUPS`, o email verificado de
  `OIDC_ALLOWED_EMAILS`; d-7985ee-8befe2); identidad `iss` + `sub` con migración en el primer
  login (d-7985ee-361ed0); sesión `https_only` y 12 h; CORS solo con orígenes nombrados; una sesión
  sin usuario da 401. Diez tests en `tests/test_auth.py`.
- **Lo que falta:** crear el grupo en authentik y la variable en `.env.yaml` (runbook §4).
- **Corregido en S4 (sin desplegar todavía):** la migración nunca funcionó. Un usuario guardado
  antes de S3 no tiene `provider.sub`, Beanie no lo podía validar y su login daba 500. Ahora se
  busca y migra en crudo con un `find_one_and_update`. Tres tests en `tests/test_database.py`.
`user_from_provider` crea a cualquier usuario que llegue del IdP, y todos los endpoints solo piden
sesión. Cualquier cuenta del proveedor opera los servidores de Pterodactyl.
- **Qué decidir primero:** una lista permitida, un grupo o rol del IdP, o que el IdP ya restrinja el
  login.

### Los routers pasan por un servicio — Hecha (2026-10-01) · i-7985ee-2bbbfd
- **En qué quedó:** las 14 inyecciones pasaron a métodos de `ModpackService`, `ModrinthService`,
  `PterodactylService` y `UsersService`, sin cambiar lo que devuelve cada endpoint.
  `LAYERING_BASELINE` está vacía. Antes del cambio se escribió `tests/test_routes_auth.py`: toda
  ruta de `/v1` sin sesión da 401 (se vio fallar abriendo una ruta).
- **Mecanismo:** la regla y el audit existen (d-7985ee-16ed28).
- **Contenido que falta:** nada de lo planeado: `LAYERING_BASELINE` está vacía.

## Proceso y herramientas

### Tests que dependen del orden — Hecha (2026-12-22) · i-7985ee-ae87ec
- **Hecho:** la causa era `tests/test_api_key_audit.py`, que usa el `setup()` de `tests/test_web_activity.py` (sustituye
  servicios de `main.container`) sin el fixture que los repone. Un fixture de `tests/conftest.py` repone ahora toda
  sustitución después de cada test; la combinación del chequeo pasa y el gate completo también (3391).
- **Qué:** dos tests fallan según con qué otros archivos se corren, y pasan solos y en el gate completo (que los
  ordena distinto):
  - `tests/test_routes_roles.py::test_no_operator_route_lets_an_editor_through`, después de
    `tests/test_api_key_*.py` (sin los archivos nuevos de i-7985ee-fbe0d3 también): un editor recibe 200 en las rutas
    de operador;
  - `tests/test_startup.py::test_the_worker_runs_every_kind_a_service_queues`, después de los mismos: `FakeJobs` no
    tiene `handlers`;
  - `tests/test_routes_roles.py::test_every_write_route_reaches_a_method_of_the_table`, una vez en el gate completo del
    2026-12-21 (s-7985ee-0f3db3): `PUT /v1/replacement/{project_id}` no llegaba a ningún método de la tabla; pasa solo.
- **Por qué importa:** un estado global que un test deja (un override del contenedor, un monkeypatch de módulo) puede
  esconder una regresión real del barrido de roles.
- **Chequeo:** `hatch run tests -q $(ls tests/test_api_key*.py) tests/test_routes_roles.py tests/test_startup.py` en
  verde; después, `pytest-randomly` o un orden invertido en CI, si el dueño lo autoriza (dependencia nueva).
- **Estimación:** 45 a 90 minutos, encontrar el estado que queda y limpiarlo en su fixture.


Fricción vista al menos dos veces, con su costo.

### La VM de podman apagada detiene la mezcla en `main` — Abierta (2026-12-09) · i-7985ee-16ccf6
- **Dos incidentes** (contados en el registro): el 2026-10-05 la VM estaba apagada al empezar; el 2026-12-09 lo
  estaba al final, y `feat/shared-errors` quedó revisada y subida pero sin mezclar, porque el protocolo de una corrida
  pide `scripts/test-mongo.sh` en verde antes.
- **Arreglo:** que una corrida larga pregunte al empezar si la VM está encendida (`podman machine start`), en la tanda
  de preguntas de antes de irse; o que `scripts/test-mongo.sh` diga en una línea qué correr cuando no conecta. Unos
  10 min cada uno.

### Ids de registro escritos a mano en vez de acuñados — Abierta (2026-12-08) · i-7985ee-2575e7
- **Seis incidentes** (contados en el registro, no de memoria): un id de decisión como marcador en un docstring; un
  id de roadmap como marcador en un informe; i-7985ee-c7a2f1 (2026-12-02); dos ids de decisión en el borrador de la
  guía de textos (2026-12-03); i-7985ee-570636 y un id de decisión en la guía de textos (los dos el 2026-12-08). Todos se vieron antes del commit, ninguno por un chequeo.
- **Por qué no lo ve nada:** `bundle.py ids` avisa de un id citado y no definido, pero un título de roadmap o una fila
  de decisiones *define* el id que trae, inventado o no.
- **Arreglo:** que `bundle.py id` anote cada id acuñado en un registro local de la máquina, y que un chequeo del gate
  falle en un id definido en el diff que no está en ese registro. Es del bundle: propuesta en la próxima cosecha,
  unos 60 min allá. Mientras tanto, disciplina: el id se acuña antes de escribir la fila.

### `.env.yaml` alcanzado por un comando fuera del sandbox — Abierta (2026-12-02) · i-7985ee-5bf19e
- **Dos incidentes** (contados en el registro, no de memoria): el 2026-10-04 un agente cargó `.env.yaml` dentro del
  contenedor del deploy local; el 2026-12-02 `scripts/test-mongo.sh`, que corre fuera del sandbox, hizo que
  `main.py` cargara el `.env.yaml` real del dueño dentro de los tests (arreglado en 75218d6: `tests/conftest.py` ya no
  lo carga).
- **Lo que falta:** un test que falle si un test importa `main` con `load_env(".env.yaml")` activo (por ejemplo,
  que `conftest` reemplace `load_env` y el test lo compruebe), y revisar los otros comandos de `excludedCommands`
  (`visual-sweep.sh`, `visual-probe.sh`) por el mismo camino. Costo: unos 30 min.

### Desarrollo más autónomo: cada verificación en su herramienta — Investigada (2026-12-03), por decidir · i-7985ee-6ecbad
El dueño pidió que los agentes avancen más solos y que cada regla la haga cumplir una herramienta, no su atención. La
investigación (`docs/research/2026-12-03-autonomia-y-verificaciones.md`) numera 78 reglas (46 solo escritas) y propone
E1 a E13, con costo. Pendiente: revisarla con el dueño tema por tema. Primero el push automático (E1, E2, E4) y lo que
siguen siendo sus decisiones.

### Más delegados a la vez que el tope de `carrier.toml` — Abierta (2026-12-03) · i-7985ee-d1ffe0
- **Dos incidentes** (contados con `bundle.py count` en el registro): la sesión del 2026-12-02 (4 a la vez, 83
  lanzados) y la del 2026-12-03 (4 a la vez, 116 lanzados), cada uno visto solo por `bundle.py close`, nunca al lanzar.
  La causa en los dos: se cuentan los agentes que escriben y no los de lectura (un extractor, un revisor) que corren
  al mismo tiempo.
- **Lo que falta:** que el aviso llegue al lanzar, no al cerrar: un hook `PreToolUse` sobre el lanzamiento de un
  agente que cuente los vivos contra `[delegates]` y avise, o una línea en AGENTS.md que diga que el tope cuenta
  también los de lectura. Costo: unos 10 min la línea, unos 45 min el hook con su test.

### El chequeo de Ctrl+clic del panel del mod falla a veces en el barrido — Abierta (2026-12-03) · i-7985ee-466380
- **Tres incidentes** (contados en el registro): 2 de 4 barridos el 2026-10-30, y 1 de 4 el 2026-12-03 (a 360 px,
  `operator-light-360-mod-drawer`), sin cambios en ese panel; el barrido siguiente pasó. Un barrido rojo por esto
  cuesta una corrida de 10 a 15 min y obliga a descartarlo a mano.
- **Lo que falta:** reproducirlo con `./scripts/visual-probe.sh` en bucle sobre ese contexto y ver si el clic llega
  antes de que el panel enlace su manejador; arreglarlo en el chequeo (esperar al manejador) o en `app.js`. Costo:
  unos 60 min.

### Un deny global sobre la plantilla de configuración deja el gate en rojo — Hecha (2026-10-12) · i-7985ee-a900ec
- **En qué quedó (d-7985ee-9b97fa):** el dueño angostó su deny de usuario a los archivos con secretos;
  `.env.default` vuelve a leerse. Para que `.env.yaml` no se filtre por un `grep -r`, el repo activa el
  sandbox de Bash con `denyRead` (probado con un canario). El bundle 0.0.31 (en `.agents/incoming/`)
  avisa de este caso con `verify`.
- **Qué pasa:** el deny de `~/.claude/settings.json` sobre `./.env.*` (pensado para `.env.yaml`)
  también tapa `.env.default`, y el audit `env_template` exige que toda variable obligatoria esté
  en esa plantilla. Cada cambio que suma una variable obligatoria deja el gate (y CI) en rojo
  hasta que el dueño edita la plantilla a mano: del 2026-10-02 al 2026-10-04 con
  `OIDC_OPERATOR_GROUPS`. Los agentes, como manda d-7985ee-794d11, no lo rodearon.
- **Lo que cuesta:** un CI rojo que no dice nada nuevo durante días, y el riesgo de dejar de
  mirarlo (cualquier otro fallo queda tapado por el que ya se conoce).
- **Opciones, del dueño:** (a) un `allow` de lectura y edición de `./.env.default` en
  `.claude/settings.json` del proyecto, si el deny global lo permite, o un deny global más
  angosto (`./.env.yaml`); (b) dejarlo así y que el mensaje de `env_template` diga que la línea
  la agrega el dueño. **Chequeo:** pedirle a un agente que lea `.env.default`.
- **Visto el 2026-10-12:** el deny no tapa un `grep -r` desde Bash: un agente de auditoría imprimió
  sin querer una línea de `.env.default` (la de `SESSION_HTTPS_ONLY`) y avisó. Si el deny protege
  secretos de verdad, hace falta también un hook o un deny de Bash (decisión del dueño).
- Propuesto al bundle, en general, como `a-deny-for-secrets-catches-their-template`.

### Fricciones de la sesión del panel — Planeada
- **El código de base antes que su test visto fallar** (contado con `bundle.py count` al cerrar el
  2026-10-13: 4 incidentes en s-7985ee-fa3813 y s-7985ee-0fa504). Causa: `test-mongo.sh` tarda de 2 a 6
  minutos y mypy corta antes de pytest si falta la firma, así que el método se escribe antes. Se
  corrigió cada vez con el mismo paso a mano: la firma sola (un stub), `test-mongo.sh` en rojo por la
  aserción, y recién después el cuerpo. **Propuesta, decisión del dueño:** escribir ese paso en
  `AGENTS.md` («Verificación») como el procedimiento para un test de base. Costo: una línea; nada lo
  hace cumplir (peldaño 1).
  **Siguió (cosecha del 2026-10-21, leyendo el registro):** en las tandas A y sus menores, B y C hubo
  más (en C, varias veces, y un test de base sin `@pytest.mark.network` que atrapó el conftest). La
  propuesta sigue pendiente.
- **Comandos que esperan stdin:** un heredoc canalizado a `cat` colgó a un subagente dos veces.
  Cuesta una sesión de subagente detenida a mano. Ya es regla en `AGENTS.md`.
  **La regla no basta (cierre del 2026-10-12, contado con `bundle.py count` en el registro):** después
  de escrita hubo heredocs en 2026-10-05 (el revisor hacia `cat`, el barrido hacia `python3`) y dos
  veces en 2026-10-12 (propuestas hacia `cat`; en la tanda 1, tres comandos y un heredoc vacío), y otra
  vez en 2026-10-13 (tanda A: dos heredocs vacíos, contados en s-7985ee-1602e4): tres sesiones seguidas
  con al menos un incidente, siempre del agente principal, que conoce la regla. La cosecha del
  2026-10-21 cuenta 5 de 5 sesiones del 2026-10-12 al 2026-10-14 (las tandas B y C suman dos). La sesión
  del 2026-10-21/22 suma tres heredocs vacíos de delegados a los que el prompt se lo prohibía, y una docena
  del agente principal (scripts hacia `cat` y `python3`, hasta que lo notó). La sesión del 2026-10-27 al 30
  suma tres del agente principal (`python3 -`, un heredoc a `cat >>`, `cat > /dev/null`) y cuatro de
  delegados, uno de los cuales colgó y se detuvo a mano. Ninguno de los del agente principal
  colgó, pero es disciplina sin nada que la haga cumplir (peldaño 1). **Propuesta, decisión del dueño:**
  un hook `PreToolUse` sobre Bash en `.claude/settings.json` que rechace un comando con `<<` y diga
  «escribe el script a un archivo». Costo: un script de ~15 líneas, su test y una fila de decisión;
  menos de una hora. Choca con el rechazo de hooks de `.agents/carrier.toml` (`declined`), cuyo motivo
  era «revisar cuando una regla necesite correr en un evento del ciclo de vida»: este es ese caso, así
  que por la regla del dueño ese rechazo se le vuelve a poner delante. Recomendado: el hook.
  **Siguió (cierre del 2026-12-01, `bundle.py count "heredoc"`: 7 entradas antes de esta):** en F2, tres delegados
  con la regla en el prompt (un `python3 -` sin entrada, un heredoc para agregar un test, dos heredocs, uno de ellos
  rechazado); ninguno colgó. El hook ya está instalado (d-7985ee-cd52fa, `scripts/hooks/no_stdin.py`).
- **`shell-check --hook` (bundle 0.0.37), pendiente de un segundo incidente:** hubo un solo incidente de partición
  de palabras de zsh (arriba, «La shell es fish», 2026-10-21). Se suma al hook de d-7985ee-cd52fa cuando haya un
  segundo.
- **Procesos que se quedan:** se encontraron procesos y contenedores sobrantes de subagentes dos
  veces. Cuesta puertos ocupados y resultados que mienten. Ya es regla en `AGENTS.md`.
- **El gate rojo toda la sesión** (ya es i-7985ee-a900ec): el deny sobre `.env.default` dejó `audit`
  en rojo durante tres planes; cada plan lo parchó en lugar de arreglarlo en el origen y un
  implementador se saltó la suite completa, que el controlador tuvo que repetir.
- **Planes versionados que apuntan a scripts de la sesión:** los planes citan
  `scratchpad/mongo/with-mongo.sh` y `scratchpad/shots/run.sh`, que no viven en el repositorio.
  Cuesta punteros muertos en la sesión siguiente. Decisión del dueño: un modo "solo tests" de
  `./scripts/test-mongo.sh` (y el barrido visual ya es `./scripts/visual-sweep.sh`).
- **El ledger del plan va a mano** (2026-10-13): los scripts `task-start`/`task-done` del plugin de
  planes buscan «Task N» y los planes de aquí dicen «Tarea N». Costo: unas líneas a mano por tarea.
- **El push va a mano — Resuelto (2026-12-08, d-7985ee-603731):** el agente hace el push; `git push *` corre fuera del sandbox y el guardia pregunta antes de uno forzado. Antes: el sandbox niega SSH, así que el dueño corrió cada push del período (4). Costo:
  un mensaje por push; es el límite del sandbox, no del repositorio. El 2026-10-30, otra vez: con el host
  permitido tampoco sale, porque el sandbox no deja leer `~/.ssh/id_*`.
  El 2026-12-03/04, otra vez: el dueño corrió tres pushes, tres borrados de ramas remotas y un listado del remoto,
  todos preparados por el agente. Con este período ya son más de diez comandos devueltos. Lo trata la investigación
  i-7985ee-6ecbad (E1) y la propuesta al bundle p-42cb8476f9, que pide una tabla de bloqueos intencionales y
  accidentales.
- **Hatch dentro del sandbox — Resuelto (2026-12-08, d-7985ee-603731):** las carpetas de hatch y uv están en `allowWrite`. Antes (i-7985ee-68d947, dos incidentes contados): el 2026-12-04, el gate falló al escribir los
  metadatos de hatch tras actualizarlo, y el dueño lo corrió; el 2026-12-07, el paquete nuevo del CLI hizo que hatch
  quisiera reinstalar el entorno, y el sandbox no deja escribir en `~/.cache/uv` ni en
  `~/Library/Application Support/hatch`: ningún gate ni commit dentro del sandbox, y el gate, los commits y el push del
  cierre los corrió el dueño. Costo: un comando del dueño por commit mientras dure. Arreglo, del dueño: agregar esas dos
  rutas a `sandbox.filesystem.allowWrite` de `.claude/settings.json` (5 min).
- **Git dentro del sandbox** (dos incidentes contados): el 2026-10-30, `git checkout` entre ramas que difieren en
  `.agents/` (el bundle) falla a mitad, porque el sandbox no deja escribir ahí, y deja la copia de trabajo a medias
  (91 archivos), también con `!` ese día. Se recupera con `git restore --staged --worktree .` (lo corre el dueño).
  El 2026-11-30, `git worktree remove`/`prune` y borrar el `[branch]` de `.git/config` fallan (no deja escribir
  `.git/worktrees` ni `.git/config`); el dueño los corrió con `!`. El 2026-12-04, tercer incidente: el dueño quitó los
  28 worktrees de agentes y sus ramas, y borró las secciones `[branch]` sobrantes de las 7 ramas locales que borró el
  agente. Lo que sí sale dentro: un merge de avance rápido
  sin checkout (`git fetch . <rama>:main`) y un commit sobre otra rama sin sacarla (un índice aparte, `git
  commit-tree` y `git update-ref`). Costo: unos mensajes del dueño por cierre; es la configuración del sandbox
  (decisión del dueño), no del repositorio.
- **Un script envoltorio y el worktree de un delegado quedan dentro del sandbox** (2026-10-13):
  `test-mongo.sh` llamado desde otro script no queda exento, y el worktree de un delegado no puede
  crear su entorno de hatch. Los rojos del delegado se vieron en el árbol principal, commit por commit.
  Antes de delegar en un worktree, preparar su entorno o planear verlo desde el árbol principal.
  **Siguió (2026-10-21/22, seis delegados en dos rondas):** el worktree de un delegado sale de `main`, no
  de la rama en curso (dos rondas: la primera no vio el documento de observaciones; la segunda se
  arregló en el prompt con un reset); `git reset --hard` falla en el worktree porque el sandbox niega
  `.claude/agents/researcher.md` (tres delegados: `reset --mixed` y `checkout -- .`); `git worktree
  remove` lo corre el dueño (dos veces, la primera dejó los worktrees a medio borrar). El gate de los
  delegados con el Python del entorno de hatch y el cherry-pick de cada commit sobre el gate se armaron a
  mano dos veces: **hechos (2026-10-25)**, `scripts/delegate-gate.sh` (el gate sin hatch, para un worktree,
  con el Python del entorno del árbol principal) y `scripts/pick-through-gate.sh` (cherry-pick, gate y
  commit con el mensaje original; `tests/test_pick_through_gate.py`).
- **Un pipe esconde el código de salida del gate** (2026-10-21, un delegado: `pytest | tail` en la cadena
  del commit). Primera vez; los prompts ya lo prohíben.
- **El barrido visual pasa los 10 min** del límite de un comando (2026-10-22, 242 capturas): se corre en
  segundo plano.
- **macOS quitó el acceso a `~/Desktop`** a la sesión a mitad de trabajo (2026-10-22): la shell y la
  lectura de archivos dieron `Operation not permitted` hasta reiniciar Claude Code. Primera vez.
- **La shell es fish:** una sustitución `$(…)` no se parte en palabras, y un `cherry-pick` recibió toda la
  lista como un argumento (2026-10-21). Primera vez; pasar los argumentos escritos.
- **El barrido visual en paralelo con la suite da timeouts** (2026-10-14): se corre solo.
- ~~**Los datos de uso no se guardan:**~~ **resuelto (2026-12-02, d-7985ee-38376a):** `bundle.py usage` escribía
  en una carpeta que el sandbox negaba (4 cierres, el último el 2026-10-22). El dueño dejó escribir solo la
  carpeta de uso de este portador (`.claude/settings.json`, commit 6334fd6); probado el mismo día: la escritura pasó,
  una carpeta hermana siguió negada y no hizo falta reiniciar. Propuesto al bundle como regla estándar
  (p-6dcb654509); investigación en `docs/research/2026-12-02-datos-de-uso-y-sandbox.md`.

### La plantilla de configuración no lista las variables opcionales — Hecha (2026-12-01) · i-7985ee-200672 (rescatado el 2026-11-30 de la rama local `chore/harvest-2026-10-05`; sin revisar si sigue vigente)
- **Qué pasó:** al reordenar `.env.default` el 2026-10-04, cruzada con todo `getenv` del código,
  faltaban unas diez variables de unas treinta, todas opcionales. El audit `env_template` solo exige
  las obligatorias (`getenv` sin default), así que estuvo verde mientras la plantilla se desviaba.
- **Qué falta:** que `env_template` exija también cada variable con default, idealmente con su
  default. **Chequeo:** quitar una opcional de la plantilla y ver el audit en rojo. Como la
  plantilla la edita el dueño (i-7985ee-a900ec), cada variable nueva vuelve a pasar por él.

### Ramas ya fusionadas que quedan vivas — Planeada · i-7985ee-559112 (rescatado el 2026-11-30 de la rama local `chore/harvest-2026-10-05`; sin revisar si sigue vigente)
- `fase-0`, local y en `origin`, está fusionada en `main` desde el 2026-10-01 y sigue ahí. Cuesta
  poco, pero confunde al leer `git branch -a`. Borrarla es decisión del dueño (no se borra una rama
  sin que lo pida).

### Conteo por plan de tareas, rondas de corrección y hallazgos de la revisión final — A medias · i-7985ee-b87c1d (rescatado el 2026-11-30 de la rama local `chore/harvest-2026-10-05`; sin revisar si sigue vigente)
- **Respondida el 2026-12-02 por d-7985ee-9409ac:** desde el plan de F3, un plan de más de una sesión usa la
  plantilla de plan del bundle (estimado y real por tarea, `plan calibrate`, `plan page`). Queda abierto hasta
  que F3 lo use y el primer plan mida su razón real/estimado.
- El registro del controlador (`.superpowers/sdd/`) se borra al terminar cada plan, y con él las
  cifras: cuántas tareas tuvieron rondas de corrección y cuántos hallazgos por severidad encontró la
  revisión final. Pasó en los cuatro planes del panel. Sin eso no se puede medir lo que cuesta el
  proceso (fila 6 de la evaluación del 2026-10-04). Qué falta: una línea por plan en la entrada del
  registro de cambios, antes de borrar el registro del controlador.

## Decisiones pendientes del dueño

Salen de la evaluación del 2026-10-04 (`.agents/evaluation-2026-10-04-5e58c1.md`); ninguna se
aplica sin su respuesta.
1. ~~Agregar `OIDC_OPERATOR_GROUPS` a `.env.default`~~: hecho por el dueño, en el repositorio desde el 2026-10-05.
2. Los dictámenes como parte de la aprobación del diseño, antes de ejecutar un plan: cada opción
   con ejemplos, una por vez. Se anota en `AGENTS.md` solo si el dueño lo aprueba. (En la sesión
   del 2026-10-04 el dueño pidió revisar la spec así, por temas; quedó en la rutina de
   `docs/plan-de-trabajo.md`, paso 2. `AGENTS.md` no cambió.)
3. Un comando del repositorio que reemplace los scripts de la sesión (un modo "solo tests" de
   `./scripts/test-mongo.sh`).
4. Una revisión cruzada a mitad de plan después de las tareas que comparten una máquina de
   estados (rollback, lectura de configuración): +0,5 h por plan.
5. Un hook `PreToolUse` (o el sandbox) que rechace comandos de shell con `.env.yaml` o
   `.env.default`; `carrier.toml` ya no rechaza hooks (hay uno, d-7985ee-cd52fa), pero este es decisión
   suya (d-7985ee-794d11, d-7985ee-57db37).
6. Aprobar en el próximo release las 7 propuestas de la cosecha.
7. La cosecha del 2026-10-21 (bundle 0.0.32) dejó 12 propuestas más en `.agents/proposals/`, elegidas
   por el dueño una por una; esperan el próximo release del home.

8. **Probar sobre el deploy real, o poder dar excepciones a "un permiso denegado no se esquiva"**
   (pedido del dueño del 2026-10-04 (rescatado el 2026-11-30 de la rama local `chore/harvest-2026-10-05`; sin revisar si sigue vigente), a mitad de turno, que quedó sin respuesta: "usa el real o
   modifica las instrucciones para que yo pueda generar excepciones"). Ese día el modo automático
   rechazó entrar al deploy local aun después de la autorización en el chat: una autorización
   escrita en la conversación no llega a la capa de permisos. Opciones:
   - (a) **Recomendada:** las pruebas siguen en una instancia descartable (configuración falsa,
     Modrinth real, Pterodactyl simulado), y para validar en el deploy real el dueño entra con su
     navegador o genera la cookie él. No cambia ninguna regla; cuesta unos minutos del dueño por
     validación.
   - (b) Una excepción la escribe el dueño en `.claude/settings.local.json` (no versionado), acotada
     a un comando y retirada al terminar, y `AGENTS.md` dice que solo eso es una excepción, nunca
     una frase en el chat. Unos 15 minutos; el riesgo es una excepción que queda puesta.
   - (c) Un login de prueba solo para el deploy local (una ruta activada por una variable). Es
     código, y una puerta así puede llegar a producción por error.
   - (d) Nada: se queda como está.
   En ningún caso un agente lee `.env.yaml` (d-7985ee-57db37).
9. **La cabecera de una clave en el panel** (revisión en contexto limpio del 2026-12-03, hallazgo 2): d-7985ee-9118ec dice
   que si una petición trae `Authorization` y la cookie, decide la cabecera; en el panel, `get_web_actor` lee solo la
   sesión, así que una clave inválida con una cookie válida pasa. No es una vía de entrada (la sesión ya vale). Opciones:
   (a) acotar la fila a `/v1`, 5 min, recomendada: el panel nunca recibe claves de un script; (b) rechazar también en el
   panel una cabecera `Authorization` inválida, unos 30 min con su test.

## Cerradas por medición

Ninguna todavía.

## Lo que cada una le cuesta a una invariante

| ¿Rompe alguna invariante? | Idea |
|---|---|
| toca escrituras sobre servidores reales: d-7985ee-05d032 (ya es un fallo del audit desde S6) las cubre | i-7985ee-43df2f opción 2/3 |
| cambia un índice con datos en producción: no se puede probar solo con el gate | i-7985ee-be55dd |
| cambia el ciclo de vida de los clientes: el test de arranque (d-7985ee-313583) debe cubrir el cierre | i-7985ee-57034c |
| escribe sobre servidores reales: d-7985ee-05d032 ya es un fallo, no un aviso (desde S6) | i-7985ee-495708 |
| cambia el modelo de datos de modpacks: los bundles existentes necesitan migración | i-7985ee-098611 |
| toca el compose de producción: respaldar la base antes | i-7985ee-e21d5d |
