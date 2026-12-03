# Plan: la ronda visual del panel

<!-- Plantilla del bundle (`.agents/method/templates/plan.md`, d-7985ee-9409ac): los títulos de sección quedan en
inglés porque `bundle.py plan page` los busca así; el cuerpo va en castellano. La página se arma con
`python3 -I .agents/tools/bundle.py plan page docs/superpowers/plans/2026-12-02-ronda-visual.md --out <fuera del repo>`. -->

State on 2026-12-02: la ronda está decidida (siete filas de `docs/decisions.md`, más las cinco respuestas del dueño a
este plan) y no tiene código. El dueño tiene en la mano los bocetos en claro y oscuro; nada corre todavía. Corre en
paralelo con la línea de las API keys, que escribe su propio plan. Una revisión en contexto limpio leyó el plan contra
el código y sus hallazgos están atendidos.

**Para quien lo ejecute.** Test primero, visto fallar, con `.agents/method/topics/implementation.md` abierto. Los
agentes no hacen commits: el orquestador corre el gate (`./scripts/check.sh > $TMPDIR/gate.log 2>&1 && git commit …`).
Sin heredocs, sin `python -`, sin `sed` sobre plantillas: se edita con Edit, releyendo antes de cada edición en un
archivo compartido. El barrido (`./scripts/visual-sweep.sh`) corre solo, sin otro proceso que use puertos, y la sesión
detiene todo lo que arrancó. Spec: `docs/superpowers/specs/2026-11-30-rediseno-panel-design.md` (REQ-1, REQ-2, REQ-3,
REQ-14 y REQ-22). Investigación: `docs/research/2026-12-02-ronda-visual.md`. Decisiones: d-7985ee-dcc0da (la barra),
d-7985ee-d57c08 (las insignias), d-7985ee-a2b193 (el color), d-7985ee-00aefe (las tarjetas), d-7985ee-17848a (el
tintado), d-7985ee-3032c1 (las filas alternadas) y d-7985ee-9fb1d0 (el barrido); y las respuestas del dueño a este
plan: d-7985ee-2e2be0 (violeta y fucsia), d-7985ee-377535 (○ para «inactivo»), d-7985ee-f52fe3 (REQ-14 con el
tintado), d-7985ee-4a33c9 (los estados vacíos entran) y d-7985ee-00fa04 (diálogos y desplegable a `ui.dialog_frame`).
Roadmap: i-7985ee-0402c1.

**Tailwind solo ve clases escritas enteras** (`@source "../templates"`, `app.css:2`): ningún macro arma una clase
concatenando (`"border-l-" ~ tone`); cada variante sale de un diccionario de clases literales, como `BUTTON_KINDS`.

## The question now

**Lo primero que el dueño puede probar es la barra en dos filas: faltan las tareas 1 y 2, unos 135 minutos, y una
corrida de capturas.**

1. **La medida (tarea 1)**: el contexto de 1024 px y la medida «la fila de secciones no se desplaza», vista fallar
   hoy en el texto al 200 %. Sin empezar; 90 minutos con la corrida que llena sus claves.
2. **La barra (tarea 2)**: dos filas a todo ancho, secciones compactadas por tramos y partidas como red. Sin empezar;
   45 minutos.
3. **Las capturas de la barra (tarea 13, primera corrida)**: 360, 768, 1024 y 1280 px, claro y oscuro, para el gate
   del dueño. 25 minutos.

Note: con la barra aprobada siguen las insignias y los botones (M2), el macro de tarjeta con el tablero y los estados
vacíos (M3) y las 49 cajas (M4). Los temas de acento (M5) ya están elegidos (d-7985ee-2e2be0) y corren después de la
tarea 8, que pasa la caja de Ajustes.

## Where we are

- **Diseño:** decidido el 2026-12-02 sobre bocetos en claro y oscuro (`47a0e0d`); la investigación en `34eff84`.
  REQ-2, REQ-14 y REQ-22 ya dicen lo nuevo.
- **Código:** nada. El barrido tiene diez contextos a 360 y 1280 px (`REDESIGN_CONTEXTS`), ninguno cerca de 1024, y
  no mira el desplazamiento interno de la fila de secciones.
- **Lo que este plan encontró al leer el código:**
  - las cajas escritas a mano son 49, contando las tres de `_macros.html` (abajo, por archivo). Once son diálogos,
    una es un desplegable, doce son `ul` de listas más el marco de `table`, y dos son estados vacíos: no todas son
    tarjetas. El dueño decidió (d-7985ee-00fa04) que los once diálogos y el desplegable van a `ui.dialog_frame` y las
    otras 37 a `ui.panel`;
  - `home`, `server` y `server-new` ya tienen tres botones principales en los diez contextos (`primaries_over: 1` en
    `SWEEP_KNOWN`), antes de cualquier tintado;
  - en el tablero, falla y aviso usan el mismo ícono (`triangle-alert`, `home.html:14-15`), y las tarjetas de atención
    de gravedad 0 y 1 llevan cada una un enlace principal;
  - `CASE_BASELINE` guarda los dos `uppercase` de `_macros.html` (`:160` y `:390`);
  - `ui.card` ya existe (la tarjeta que se abre); el macro nuevo necesita otro nombre: `ui.panel`.
- **API keys:** diseñadas (i-7985ee-426068), con su plan escrito en paralelo por otro agente.

## Device runs

| Version | What ran | Result | What it is |
|---|---|---|---|
| ninguna | ninguna corrida todavía | — | el barrido corre en la tarea 1 (claves del contexto nuevo), en cada gate de capturas (tarea 13) y dos veces al cierre (tarea 14) |

## Milestones

- **M1** · La barra en dos filas, sin desplazarse a ningún ancho · waiting — tareas 1 y 2 y las primeras capturas, 160 min.
- **M2** · Insignias con forma e ícono, el botón tintado y el estado presionado · waiting — tareas 3 y 4, 135 min.
- **M3** · El macro de tarjeta, el tablero con mosaicos, bordes de estado e íconos propios, las tablas anchas alternadas y los estados vacíos · waiting — tareas 5, 6, 7 y 7b, 270 min.
- **M4** · Las 49 cajas en sus macros, sin ninguna escrita a mano · waiting — tareas 8 a 11 (la de Ajustes incluida, en la 8), 365 min.
- **M5** · Violeta y fucsia en Ajustes (d-7985ee-2e2be0) · waiting — tarea 12, después de la tarea 8, 65 min.
- **M6** · Dos corridas iguales, `SWEEP_KNOWN` bajado, revisión en contexto limpio y documentos · waiting — tarea 14, 150 min.

## Running now

**Lanes.** Las dos líneas comparten pocos archivos, pero los que comparten son de los que más se tocan. La propuesta:

- **La línea visual es dueña de `base.html`, `_macros.html`, `app.css`, `settings.html` y `scripts/visual_sweep.py`.**
  La de API keys no los edita; los usa.
- **Ajustes:** las claves tienen una página propia, `/ajustes/claves` (d-7985ee-309db6), con su plantilla y su router;
  esta línea no los toca. La línea de API keys agrega a `settings.html` **un solo enlace**, en un commit de una línea,
  **después** de las tareas 8 (la caja de Ajustes a `ui.panel`) y 12 (los temas).
- **El macro de tarjeta primero:** la página de claves se escribe con `ui.panel` (tarea 5). Desde que la tarea 5
  llega, el trinquete rechaza una caja nueva escrita a mano; la línea de API keys rebasa sobre ella antes de escribir
  su plantilla.
- **`base.html`:** si la línea de API keys necesita algo en la barra (no lo pide el diseño), lo pide a esta línea
  después de la tarea 2.
- **`scripts/visual_sweep.py`:** si la línea de API keys siembra claves para capturar Ajustes, edita solo la función de
  sembrado, después de la tarea 1, y deja las claves de `SWEEP_KNOWN` de `settings` a la tarea 14.
- **`activity/audit.html`:** las dos líneas lo tocan. La tarea 7 pide ahí las filas alternadas (la llamada a
  `ui.card_list`, `:84`); la línea de API keys agrega «con la clave …» junto al nombre de quien actuó, que se escribe en
  la plantilla (`:89`, `event.actor.name`). Se coordina: cada una edita solo su línea, con Edit sobre texto exacto, y
  el orquestador las commitea en serie; la que llega segunda rebasa sobre la otra.
- **Los registros** (`docs/decisions.md`, `docs/roadmap.md`, `.claude/logs/agent-changelog.md`): cada línea agrega
  sus filas y su entrada; el orquestador los commitea en serie.
- **Los tests del rediseño** (`tests/test_redesign_*.py`): la línea de API keys no agranda ninguna excepción; la
  visual edita la regla del ✓ verde (tarea 3) y `CASE_BASELINE` (tarea 7).
- **Concurrencia:** el tope es tres agentes a la vez (`[delegates]` de `.agents/carrier.toml`). Mientras la línea de
  API keys corra, esta usa dos.

Archivos que tocan las dos líneas: `src/web/templates/settings.html` (de la otra, solo el enlace),
`src/web/__init__.py` (solo el bloque `ACCENTS` de este lado), `src/web/templates/base.html` (solo si la otra lo pide),
`scripts/visual_sweep.py` (solo el sembrado del otro lado), `src/web/templates/activity/audit.html` (una línea cada
una, coordinado arriba), `tests/test_web_settings.py` (la otra escribe `tests/test_web_api_keys.py`),
`tests/test_redesign_copy.py`, `tests/test_redesign_visual.py`, `docs/decisions.md`, `docs/roadmap.md` y
`.claude/logs/agent-changelog.md`. De esta línea, además: `src/routers/web/home.py` (tarea 6).

```toml
# lanes
[visual]
branch = "design/f3-visual-y-api"
files = ["src/web/assets/**", "src/web/templates/**", "src/web/__init__.py", "src/routers/web/home.py",
         "scripts/visual_sweep.py", "tests/test_visual_*.py", "tests/test_redesign_*.py", "tests/test_web_*.py",
         "tests/web_rules.py", "docs/superpowers/specs/2026-11-30-rediseno-panel-design.md",
         "docs/superpowers/plans/2026-12-02-ronda-visual.md"]
shared = ["src/web/templates/settings.html", "src/web/templates/activity/audit.html", "src/web/__init__.py",
          "docs/decisions.md", "docs/roadmap.md", ".claude/logs/agent-changelog.md"]
```

La línea de API keys declara su propio bloque en su plan; si las dos van en la misma rama, `lanes check` no puede
separarlas (una línea es una rama), y conviene que la de API keys tenga una rama propia.

### Línea visual · la rama `design/f3-visual-y-api`

- Tarea 1, el barrido · waiting
- Tarea 2, la barra · waiting
- → M1

### Línea de API keys · su propio plan

- El plan, escrito por otro agente · running
- → los archivos compartidos y el orden, arriba

## The owner's

- [decided] **Cómo corre esta tanda** (el dueño, 2026-12-03, al pedir «verifica el plan e implementa con hasta 3 agentes
  paralelos»): el agente corre `test-mongo.sh` y el barrido aquí con podman, solos y en serie, y detiene lo que
  arranca. Las capturas se publican después de cada hito y el trabajo sigue: nada va a `main` sin su visto bueno. Los
  textos nuevos los proponen los agentes con la guía de F2, marcados «sin ver», y el dueño los aprueba en una tanda
  antes del merge. Primero van los primeros hitos de cada plan (visual M1 a M3, API keys M1 y M2) y después el resto.
  Cada tarea la hace un agente en su propio worktree; el orquestador corre el gate ahí, hace el commit y lo integra en
  `design/f3-visual-y-api`, con hasta tres agentes a la vez.
- [decided] **Cómo cabe el tintado en REQ-14** (d-7985ee-f52fe3): tintado solo en «Actualizaciones»; en el tablero,
  solo la primera tarjeta de atención queda principal; el servidor, el servidor nuevo y el modpack, sin tintado hasta
  F4; el barrido cuenta `data-prominent`. Va en las tareas 4, 6 y 9.
- [decided] **El ícono de un estado inactivo** (d-7985ee-377535): ○, par de ● «en curso». Va en la tarea 3.
- [decided] **Los temas de acento** (d-7985ee-2e2be0): violeta (305°) y fucsia (330°), sin verde azulado. Va en la
  tarea 12; sus nombres visibles siguen en el gate de textos.
- [decided] **Los estados vacíos** (d-7985ee-4a33c9): entran en la ronda. Va en la tarea 7b; sus textos, al gate de
  textos.
- [decided] **Diálogos y desplegable** (d-7985ee-00fa04): los once diálogos y el desplegable a `ui.dialog_frame`, las
  otras 37 cajas a `ui.panel`, y el trinquete cuenta las 49. Va en las tareas 5 y 8 a 11.
- [after tarea 2] **Aprobar las capturas de la barra** a 360, 768, 1024 y 1280 px, claro y oscuro. Lo primero que
  se mira; las tareas 5 en adelante no esperan, pero nada se mezcla sin esto.
- [after tareas 3 y 4] **Aprobar las capturas de insignias y botones**, con el ícono de cada estado en índigo y en
  verde.
- [after tareas 5 a 8] **Aprobar las capturas del tablero y de la primera tanda**: mosaicos, bordes, chips, el macro
  de tarjeta, los estados vacíos y las tablas alternadas.
- [after tareas 9 a 11] **Aprobar las capturas de las tandas B y C**, en especial las pantallas de F4 (modpack,
  servidor, decidir un build, «Marcar como sospechoso»).
- [before merge] **Los textos nuevos**: los rótulos de los mosaicos («N fallas», «N avisos», «N al día»), los nombres
  de los temas en Ajustes («Violeta», «Fucsia»), las oraciones y los botones nuevos de los estados vacíos, y cualquier
  `title` nuevo de un chip o un ícono. Van en una lista con antes y después, como en F2.
- [before merge] **El merge a `main` y el deploy**: el merge es un avance rápido cuando lo pidas; el deploy,
  `./scripts/update.sh`, sin cambios de datos, modelo ni Docker.

## Needs, risks and the fresh read

- **Needs from unmerged work:** de este lado, ninguna: la ronda no usa nada de la línea de API keys. Del otro lado, la
  página de claves (`/ajustes/claves`, d-7985ee-309db6) necesita `ui.panel` (tarea 5), y su enlace en `settings.html`
  entra después de las tareas 8 y 12.
- **Risks the review probes:**
  - **El contraste de los bordes y los chips.** Los `-line` de hoy no llegan a 3:1 como borde de estado (en claro,
    `success-line` `#6ce9a6` sobre blanco queda cerca de 1,6:1). La tarea 6 crea tokens `-edge` por estado y los
    suma a `contrast_pairs` a 3:1 contra `surface` y `raised`, en claro, oscuro, más contraste y cada tema de acento;
    el chip suma `accent-ink` sobre `accent-soft`. Se ve fallar plantando un `-line` como borde.
  - **El tintado desborda REQ-14.** El barrido cuenta hoy la primera clase de `BUTTON_KINDS["primary"]`
    (`primary_class()`), y el tintado comparte `bg-accent-soft` con la insignia de acento: contarlo por la clase es
    leer una forma, no un hecho (`merge-by-shared-fact-not-shared-shape`). La tarea 4 marca `data-prominent` en el
    primario y el tintado, el barrido cuenta esa marca, y un test estático lo exige en ambos estilos. Se ve fallar con
    una página sembrada con tres destacados.
  - **Una tanda rompe un objetivo de htmx o un id.** `#server-summary`, `note-{id}` con `hx-swap-oob="outerHTML"`,
    `#import-target`, `#replacements`, los `id` de los diálogos que abre `data-dialog-open`. Antes de cada tanda, un
    test congela por archivo los `id`, los `hx-target`, `hx-select`, `hx-swap-oob`, `aria-labelledby` y los `data-`
    que lee `app.js`; la tanda lo deja igual. Se ve fallar quitando un `id`.
  - **Un borde de estado sin su texto (P2).** `ui.panel(tone=…)` exige `tone_label` y escribe la insignia él mismo: un
    borde sin texto no se puede escribir. Test: el macro con `tone` y sin `tone_label` falla al renderizar, y ningún
    `border-l-*-edge` aparece fuera de los macros.
  - **La barra por tramos pierde una marca o un objetivo.** Sin íconos bajo 1024 y con menos relleno bajo 768, la
    sección actual debe seguir con dos indicios (`test_the_current_section_has_two_cues`), cada enlace con 28 px de
    objetivo a 1024 (`TARGET_MIN[1024]`) y sin partir su rótulo (`wrapped_labels`). Los tres miden en la tarea 1.
- **Spike:** ninguno. La duda grande de la barra (si a 768 cabe en una línea) no hace falta resolverla antes: la medida
  de la tarea 1 lo dice, y el `flex-wrap` es la red para cualquier respuesta.
- **Fresh read:** una revisión en contexto limpio leyó el plan contra el código el 2026-12-02. Sus hallazgos, cada
  uno atendido aquí:
  - la tarea 2 rompía `tests/test_web_help.py:99`, que exige `2xl:order-none 2xl:w-auto 2xl:flex-1` en el `nav`:
    ahora la tarea lo declara y lo cambia;
  - Tailwind solo ve clases literales: `ui.dialog_frame` y el `tone` de `ui.panel` eligen de un diccionario, con un
    test (tareas 5 y 6);
  - M4 prometía las 49 pero la caja de Ajustes estaba en la tarea 12: pasó a la tarea 8;
  - la tarea 7 omitía `activity/jobs.html`, que debe pedir las franjas: está en sus archivos;
  - las notas de las líneas: `audit.html:89` se coordina con la línea de API keys, las claves tienen página propia
    (sin `{% include %}`) y `src/routers/web/home.py` está entre los archivos.

**REQ-14 con el tintado, página por página.** El tintado cuenta como destacado (d-7985ee-17848a); el límite es dos.
Los conteos de hoy salen de `SWEEP_KNOWN`; los candidatos, de la investigación (6A) y de los botones secundarios de
acciones frecuentes. La columna de la derecha la decidió el dueño (d-7985ee-f52fe3).

| Página | Destacados hoy | Candidato a tintado | Con el tintado | Cómo se resuelve (d-7985ee-f52fe3) |
|---|---|---|---|---|
| `home` | 3, en los diez contextos | ninguno | 3 | Las tarjetas de atención de gravedad 0 y 1 son principales cada una (`SEVERITY`): solo la primera lo queda y las demás pasan a secundarias; la gravedad la dicen el borde y el ícono (tarea 6). Queda en 1 |
| `server` | 3, en los diez contextos | «Escanear ahora», «Simular instalación» | 4 o 5 | Sin tintado en esta ronda. El exceso de hoy queda en `SWEEP_KNOWN` para F4, que rediseña esta pantalla |
| `server-new` | 3, en los diez contextos | «Escanear para deducir» | 4 | Igual que `server` |
| `modpack` | 2 cuando hay servidores por simular («Crear build» y la primera «Simular instalación…») | «Buscar actualizaciones de mods», «Consultar Modrinth» | hasta 4 | Sin tintado: es pantalla de F4 |
| `updates` | 1 («Crear build») | «Buscar actualizaciones» | 2 | Tintado. Cabe |

La tarea 1 suma al detalle del barrido qué botones cuenta (selector y texto), para que esta tabla se compruebe con
datos y no solo con el código.

**Las 49 cajas, por archivo.** La clase `rounded-xl border border-line bg-raised`, escrita a mano. Cada una va a la
tarea que es dueña de su archivo. Por d-7985ee-00fa04, los once diálogos y el desplegable van a `ui.dialog_frame` y
las otras 37 a `ui.panel` (los estados vacíos, a `ui.empty`, que se dibuja sobre `ui.panel`).

| Archivo | Cajas | Qué son | Tarea |
|---|---|---|---|
| `_macros.html` | 3 | el marco de `table`, `confirm_dialog` y `card_list` | 5 |
| `home.html` | 4 | dos tarjetas (atención, «Todo en orden») y dos estados vacíos | 6 |
| `settings.html` | 1 | formulario | 8 |
| `_onboarding.html` | 1 | tarjeta | 8 |
| `_my_jobs.html` | 1 | desplegable de la barra | 8 |
| `activity/_job_row.html` | 1 | tarjeta | 8 |
| `notes/_note.html` | 1 | tarjeta (`hx-swap-oob`) | 8 |
| `notes/_dialog.html` | 1 | diálogo | 8 |
| `knowledge/_exists.html` | 1 | diálogo | 8 |
| `knowledge/_edit_dialog.html` | 1 | diálogo | 8 |
| `modpacks/list.html` | 1 | formulario | 9 |
| `modpacks/import.html` | 1 | `fieldset` | 9 |
| `modpacks/_import_forms.html` | 3 | formularios | 9 |
| `modpacks/compare.html` | 1 | lista | 9 |
| `modpacks/build.html` | 1 | lista | 9 |
| `modpacks/updates.html` | 3 | dos tarjetas y una lista | 9 |
| `modpacks/_replacements.html` | 1 | formulario | 9 |
| `modpacks/_pin_confirm.html` | 1 | diálogo | 9 |
| `modpacks/_via_confirm.html` | 1 | diálogo | 9 |
| `modpacks/_bridge_dialog.html` | 1 | diálogo | 9 |
| `mods/_card.html` | 2 | listas | 9 |
| `mods/_suggestion.html` | 1 | diálogo | 9 |
| `modpacks/detail.html` | 2 | tarjeta y lista | 10 |
| `modpacks/_mods.html` | 1 | lista | 10 |
| `modpacks/_pending.html` | 1 | lista | 10 |
| `modpacks/_changes.html` | 1 | lista | 10 |
| `modpacks/_channels.html` | 1 | tarjeta | 10 |
| `modpacks/_bridges.html` | 1 | tarjeta | 10 |
| `modpacks/_suggestions.html` | 1 | lista | 10 |
| `modpacks/_via_tab.html` | 1 | lista | 10 |
| `modpacks/_decide_dialog.html` | 1 | diálogo | 10 |
| `servers/detail.html` | 4 | tarjetas (una es `#server-summary`) | 11 |
| `servers/_update.html` | 1 | tarjeta | 11 |
| `servers/_link_confirm.html` | 1 | diálogo | 11 |
| `knowledge/_mark_dialog.html` | 1 | diálogo | 11 |

Suma: 3 + 4 + 8 + 17 + 10 + 7 = 49; de ellas, 12 a `ui.dialog_frame` (once diálogos y el desplegable) y 37 a
`ui.panel`. Fuera de la cuenta, con borde de estado propio: `modpacks/_problem.html:66`
(`border-danger-line`) y las cajas de aviso (`NOTICE_TONES`); la tarea 10 decide si `_problem.html` pasa a
`ui.panel(tone="danger")`.

**Diálogos y desplegable: del dueño (d-7985ee-00fa04).** Once de las 49 son `<dialog>` y una es el desplegable de
trabajos. No son tarjetas: comparten la forma, no el significado (`merge-by-shared-fact-not-shared-shape`). Pasan a
`ui.dialog_frame` en `_macros.html`, sobre el que también se apoya `confirm_dialog`; el desplegable es su variante
`popover` (un `div`, no un `<dialog>`). El trinquete cuenta las 49.

**Con F4.** F4 rediseña la página del modpack, la del servidor, el diálogo de decidir un build, la auditoría y
«Marcar como sospechoso». Para no hacerlas dos veces, las tandas C1 y C2 (tareas 10 y 11) **solo cambian el marco**:
el mismo orden, el mismo contenido, los mismos `id`, sin mover títulos de `ui.section` al encabezado de la tarjeta, y
el borde de estado solo donde la caja ya muestra un estado. F4 parte de `ui.panel` en sus bocetos y reordena tarjetas,
no reescribe marcos. Van al final de M4 para que F4 vea el macro ya probado en las páginas simples.

## Tasks: la medida y la barra

| # | Task | State | Milestone | Est. (min) | Actual (min) | Est. (ktok) | Actual (ktok) | Rounds |
|---|---|---|---|---|---|---|---|---|
| 1 | El barrido a 1024 px y la medida de la fila de secciones | waiting | M1 | 90 | | 120 | | |
| 2 | La barra en dos filas, compactada por tramos | waiting | M1 | 45 | | 70 | | |

**Tarea 1, el barrido** (d-7985ee-9fb1d0). Archivos: `scripts/visual_sweep.py`, `tests/test_visual_sweep.py`.
- Tests primero, en `tests/test_visual_sweep.py`: `light-desktop-1024` está en `REDESIGN_CONTEXTS`;
  `TARGET_MIN == {360: 44, 1024: 28, 1280: 28}` (el test de hoy fija dos anchos y cambia); `MEASURE_JS` devuelve
  `section_scroll` (los píxeles de `scrollWidth - clientWidth` del `nav[aria-label="Secciones"]` visible y de su
  lista) y `check_redesign` lo cuenta; el detalle de `primaries` lista selector y texto; `WIDTHS` del barrido viejo
  suma 1024, así las capturas salen en claro y oscuro a 360, 768, 1024 y 1280.
- Verlos fallar. Implementar.
- Una corrida del barrido llena las claves de `light-desktop-1024` y de `section_scroll` en `SWEEP_KNOWN` (el test que
  exige claves para cada contexto lo pide). Lo esperado, y lo que muestra que la medida muerde: `section_scroll` mayor
  que 0 en `light-text-200-1280` con la barra de hoy.
- `hatch run tests tests/test_visual_sweep.py`; el gate.

**Tarea 2, la barra** (d-7985ee-dcc0da). Archivos: `src/web/templates/base.html`, un test nuevo
`tests/test_visual_round_bar.py`, `tests/test_web_help.py` y `tests/test_web_style.py` si el test de 8 px entre
enlaces cambia de selector.
- **Un test de hoy cambia:** `tests/test_web_help.py:99` exige `2xl:order-none 2xl:w-auto 2xl:flex-1` en el `nav`
  de secciones, es decir, la fila única desde 1536 px que d-7985ee-dcc0da quita. Pasa a exigir lo contrario (ninguna
  clase `2xl:` que la devuelva a la fila del nombre), citando la decisión; sus otras aserciones quedan.
- Tests primero: la fila de secciones nunca tiene `overflow-x-auto` y sí `flex-wrap`; no hay variante `2xl:` que la
  vuelva a la fila del nombre (dos filas a todo ancho); el ícono de cada enlace lleva `max-lg:hidden`; el relleno
  baja bajo `md:`; cada enlace sigue `whitespace-nowrap`; «Menú» sigue bajo `sm:`. Verlos fallar.
- Implementar en `base.html:39-55`. La fila de arriba queda como está.
- `hatch run tests -k "bar or style or redesign_visual or web_help"`; el gate; la corrida de capturas de la tarea 13 con
  `section_scroll` en 0 en todos los contextos.

## Tasks: insignias, botones y color

| # | Task | State | Milestone | Est. (min) | Actual (min) | Est. (ktok) | Actual (ktok) | Rounds |
|---|---|---|---|---|---|---|---|---|
| 3 | Insignias con forma por categoría e ícono por estado | waiting | M2 | 75 | | 120 | | |
| 4 | El botón tintado, el estado presionado y la marca de destacado | waiting | M2 | 60 | | 90 | | |
| 5 | El macro de tarjeta, el marco de diálogo y el trinquete | waiting | M3 | 90 | | 130 | | |
| 6 | Bordes de estado, chips, mosaicos e íconos propios en el tablero | waiting | M3 | 90 | | 140 | | |
| 7 | Filas alternadas en las tablas anchas y encabezados sin `uppercase` | waiting | M3 | 30 | | 50 | | |
| 7b | Los estados vacíos: `ui.empty` y su paso siguiente | waiting | M3 | 60 | | 90 | | |

**Tarea 3, las insignias** (d-7985ee-d57c08). Archivos: en `_macros.html` solo `BADGE_TONES`, `badge`, `verdict` y
`ok_check`; `src/web/assets/icons.txt`; `tests/test_redesign_visual.py` (la regla del ✓ verde); un test nuevo
`tests/test_visual_round_badges.py`.
- Tests primero: cada tono de estado escribe su ícono (✓ `circle-check`, ⚠ `triangle-alert`, ✕ un ícono de falla de
  Lucide, ● uno lleno o con punto, ○ uno vacío para «inactivo») y en píldora; un dato (loader, versión, canal, rol) va en rectángulo neutro sin
  ícono de estado; una marca (`accent`) va en contorno de acento sin relleno; el ícono se ve sin el tema verde, así
  que `test_in_the_green_accent_every_ok_state_carries_a_check` pasa a «en todo tema» (ya sin `hidden
  accent-green:inline`). `verdict` usa los mismos íconos. Verlos fallar.
- Implementar. La categoría sale del tono, salvo los estados neutros, que se marcan a mano en una tabla como la de
  `ACCENT_USES`. Un estado inactivo («Sin escaneo», «Sin comparar», «sin probar») lleva ○, par de ● «en curso»
  (d-7985ee-377535).
- Íconos nuevos de `lucide-static` (ya aprobado, d-7985ee-01ad81); `test_the_licenses_name_feather…` dice si alguno
  viene de Feather.
- `hatch run tests -k "badge or redesign_visual or web_style"`; el gate.

**Tarea 4, los botones** (d-7985ee-17848a). Archivos: en `_macros.html` solo `BUTTON_KINDS`, `button`, `link_button`
y `next_step`; `src/web/assets/app.css` (tokens `accent-soft-hover` y los de presionado, en los dos esquemas y en el
tema verde); `scripts/visual_sweep.py` (`primary_class` pasa a contar `[data-prominent]`); un test nuevo
`tests/test_visual_round_buttons.py`.
- Tests primero: `BUTTON_KINDS` tiene `tinted`; cada estilo tiene una clase `active:` (el paso más oscuro, y
  `motion-safe:active:scale-[.98]` si se usa escala); el primario y el tintado escriben `data-prominent` y los demás
  no; `accent-ink` sobre `accent-soft-hover` y sobre su presionado llega a 4,5:1 en la matriz de contraste; el
  barrido cuenta la marca y no la clase. Verlos fallar.
- Implementar. **Esta tarea no cambia ningún botón de una página:** el tintado lo aplica la tanda dueña de cada
  página, según la tabla de REQ-14 (d-7985ee-f52fe3): solo «Buscar actualizaciones» en `updates.html` (tarea 9).
- `hatch run tests -k "button or redesign_visual or visual_sweep"`; el gate.

**Tarea 5, el macro de tarjeta** (d-7985ee-00aefe). Archivos: en `_macros.html` los macros nuevos y el marco de
`table`, `confirm_dialog` y `card_list`; un test nuevo `tests/test_visual_round_cards.py`.
- **Interfaz:** `{% call(part) ui.panel(title=None, icon=None, count=None, tone=None, tone_label=None, tag="section",
  id=None, attrs={}, flush=False) %}` con las partes `"actions"`, `"body"` y `"footer"`, como `ui.card`.
  Con `title`, un encabezado con el ícono en chip, el título, el conteo y las acciones a la derecha; `flush` quita el
  relleno del cuerpo para una lista; `tone` pone el borde de estado y exige `tone_label`; `tag` deja escribir
  `form`, `fieldset`, `article` o `li` con sus atributos. `ui.dialog_frame(id, width="narrow", scroll=False,
  kind="dialog", attrs={})` es el marco de los once diálogos y, con `kind="popover"`, del desplegable
  (d-7985ee-00fa04).
- **Clases literales:** `width` elige de `DIALOG_WIDTHS` (`"narrow"`, `"medium"`, `"wide"`, cada valor la clase entera,
  p. ej. `w-[min(32rem,calc(100vw-2rem))]`), `kind` de `DIALOG_KINDS` y `tone` de `PANEL_TONES` (el borde de cada
  estado, entero); un valor fuera del diccionario falla al renderizar.
- Tests primero: el trinquete `HAND_CARD_BASELINE`, por archivo, con los 46 de hoy fuera de `_macros.html` (solo
  baja), y las 49 contadas con las tres de `_macros.html`; `_macros.html` sin la clase fuera de `panel` y
  `dialog_frame`; el macro renderiza cada parte, el `id` y los atributos; `tone` sin `tone_label` falla; ningún borde
  de estado sin insignia (P2); **ninguna clase armada por concatenación** en `panel`, `dialog_frame`, `chip` ni
  `empty` (ningún `"…-" ~ variable` dentro de un `class=`), y cada valor de `DIALOG_WIDTHS`, `DIALOG_KINDS` y
  `PANEL_TONES` aparece literal en `_macros.html`, donde `@source` lo ve. Verlos fallar, y ver que una caja nueva
  escrita a mano en un archivo sembrado sube la cuenta y que un `"border-l-" ~ tone` sembrado se detecta.
- Implementar. Los tres marcos de `_macros.html` pasan a los macros nuevos con su aspecto de hoy.
- `hatch run tests -k "cards or tables or redesign"`; el gate.

**Tarea 6, el color en el tablero** (d-7985ee-a2b193). Archivos: `src/web/templates/home.html` (sus cuatro cajas
incluidas), `src/web/assets/app.css` (los tokens `-edge`), en `_macros.html` solo un macro nuevo `chip`,
`src/web/assets/icons.txt`, `src/routers/web/home.py` (los conteos de los mosaicos, si no salen de la plantilla), y
un test nuevo `tests/test_visual_round_color.py`. Corre después de la tarea 7b.
- Tests primero: falla y aviso con íconos distintos en `SEVERITY`; los mosaicos de conteo con número, ícono y fondo
  `-soft` de su tono; los tokens `-edge` a 3:1 contra `surface` y `raised` en claro, oscuro, más contraste y cada
  acento; las tarjetas de atención con borde de su gravedad y la palabra de la gravedad; solo la primera tarjeta con
  su acción principal (d-7985ee-f52fe3); el tono de los mosaicos y de `SEVERITY` sale de diccionarios de clases
  literales (`TILE_TONES`, y el borde de `PANEL_TONES`), con el mismo test de no concatenar de la tarea 5. Verlos
  fallar.
- Implementar. Los dos estados vacíos del tablero pasan a `ui.empty` (tarea 7b).
- Los rótulos de los mosaicos van a la lista de textos para el dueño.
- `hatch run tests -k "color or home or redesign"`; el gate.

**Tarea 7, las tablas** (d-7985ee-3032c1, D12). Archivos: en `_macros.html` solo los encabezados y las filas de
`table` y `card_list` (después de las tareas 5 y 7b); `activity/audit.html` (solo la llamada a `ui.card_list`, `:84`;
la línea `:89` es de la línea de API keys); `activity/_jobs_table.html`; `activity/jobs.html`;
`tests/test_redesign_copy.py` (`CASE_BASELINE`); `app.css` si la franja necesita un token propio.
- `_jobs_table.html` lo incluyen `home.html:116` y `activity/jobs.html:52`. La página de trabajos pone
  `{% set striped_jobs = true %}` antes del `include` y `_jobs_table.html` pasa `striped=striped_jobs | default(false)`
  a `ui.card_list`; el tablero no lo pone.
- Tests primero: `CASE_BASELINE` queda vacía; `card_list(striped=True)` alterna el fondo con una clase literal; la
  auditoría y `/jobs` renderizan con franjas y el tablero sin ellas (un test por página); el texto llega a 4,5:1 sobre
  la franja y la franja se distingue del `hover`. Verlos fallar.
- Implementar; `hatch run tests -k "tables or redesign_copy or redesign_visual or jobs"`; el gate.

**Tarea 7b, los estados vacíos** (d-7985ee-4a33c9). Corre después de la tarea 5 y antes de las tareas 6, 7 y las
tandas. Archivos: en `_macros.html` un macro nuevo `empty` y el texto vacío de `table` y `card_list`;
`src/web/assets/icons.txt`; las plantillas con un estado vacío que ninguna tanda posee (`servers/list.html`,
`knowledge/list.html`, `servers/_compare.html`, `mods/_versions.html`, `modpacks/_local_files.html`,
`modpacks/_builds.html`); un test nuevo `tests/test_visual_round_empty.py`.
- **Interfaz:** `ui.empty(icon, text, action=None)`: el ícono en chip, una oración y el paso siguiente como botón o
  enlace, dibujado sobre `ui.panel`. `table` y `card_list` aceptan el mismo `action` junto a su `empty`.
- Tests primero: todo estado vacío renderizado pasa por `ui.empty` (un trinquete `EMPTY_BASELINE`, por archivo, que
  cuenta los vacíos escritos a mano: un `text-muted` que empieza con «No hay», «Sin » o «Todavía no» fuera del
  macro, y cada `empty=` sin `action`); todo vacío lleva su paso siguiente salvo los de una lista corta
  `EMPTY_WITHOUT_ACTION`, cada uno con su motivo (p. ej. un filtro de la auditoría sin resultados, que ya dice qué
  cambiar). Verlos fallar.
- Implementar en sus archivos; cada tanda (8 a 11) y la tarea 6 vacían su parte de `EMPTY_BASELINE` en sus archivos.
- Las oraciones y los botones nuevos van a la lista de textos para el dueño; hasta su aprobación quedan con el texto
  de hoy cuando ya tiene paso siguiente.
- `hatch run tests -k "empty or tables or redesign_copy"`; el gate.

## Tasks: las tarjetas por tandas

| # | Task | State | Milestone | Est. (min) | Actual (min) | Est. (ktok) | Actual (ktok) | Rounds |
|---|---|---|---|---|---|---|---|---|
| 8 | Tanda A: Ajustes, raíz, actividad, notas y conocimiento (8 cajas) | waiting | M4 | 70 | | 100 | | |
| 9 | Tanda B: modpacks fuera de F4 y mods (17 cajas) | waiting | M4 | 120 | | 180 | | |
| 10 | Tanda C1: la página del modpack y decidir un build (10 cajas, solo el marco) | waiting | M4 | 100 | | 160 | | |
| 11 | Tanda C2: el servidor y «Marcar como sospechoso» (7 cajas, solo el marco) | waiting | M4 | 75 | | 120 | | |

**Las cuatro siguen el mismo procedimiento**, cada una en sus archivos (la tabla de las 49, arriba) y en sus claves de
`HAND_CARD_BASELINE`:
- **Antes de tocar nada**, un test congela por archivo los `id`, `hx-target`, `hx-select`, `hx-swap-oob`,
  `aria-labelledby`, `data-dialog-open` y los `data-` que lee `app.js` (`tests/test_visual_round_cards.py`, una clave
  por tanda). Pasa sobre el código de hoy; se ve fallar quitando un `id`.
- Cada diálogo y el desplegable pasan a `ui.dialog_frame`; el resto, a `ui.panel` (d-7985ee-00fa04). Donde una caja
  tiene un estado, lleva `tone` y su `tone_label`. El tintado, solo donde lo dice d-7985ee-f52fe3: «Buscar
  actualizaciones» en `updates.html`, tanda B.
- Los estados vacíos de sus archivos pasan a `ui.empty` (tarea 7b).
- La tanda A incluye la caja de `settings.html` (solo el marco; las opciones de tema son de la tarea 12, que corre
  después).
- Las claves de la tanda en `HAND_CARD_BASELINE` y `EMPTY_BASELINE` quedan en 0; ningún test se borra.
- `hatch run tests -k "web_ or redesign or cards"`; el gate.
- Las tandas A y B corren a la vez (archivos disjuntos); C1 y C2 después, también a la vez. C1 y C2 no mueven títulos
  ni reordenan (ver «Con F4»).

## Tasks: temas de acento y cierre

| # | Task | State | Milestone | Est. (min) | Actual (min) | Est. (ktok) | Actual (ktok) | Rounds |
|---|---|---|---|---|---|---|---|---|
| 12 | Violeta y fucsia en Ajustes | waiting | M5 | 65 | | 100 | | |
| 13 | Corridas de capturas en cada gate (cuatro) | waiting | M1 | 100 | | 40 | | |
| 14 | Documentos, dos corridas iguales, `SWEEP_KNOWN` y revisión | waiting | M6 | 150 | | 200 | | |

**Tarea 12, los temas** (d-7985ee-a2b193, 2D; d-7985ee-2e2be0: violeta a 305° y fucsia a 330°, sin verde azulado).
Corre después de las tareas 2 y 8. Archivos: `src/web/assets/app.css` (un bloque por tema, en claro y oscuro, como el
verde), `src/web/__init__.py` (solo `ACCENTS`), `base.html` (solo la línea de `data-accent`), `settings.html` (sus
opciones y su muestra de color; la caja ya pasó en la tarea 8), `scripts/visual_sweep.py` (el contexto de cada tema),
`tests/test_redesign_visual.py`, `tests/test_web_settings.py`.
- Valores de partida, de un script de borrador (los finales los mide el test): violeta `#862acc` en claro (6,09 sobre
  `surface`) y `#af7ce5` en oscuro (5,51 sobre `raised`); fucsia `#a806a3` en claro (6,08) y `#cd70c6` en oscuro
  (5,42). Más contraste no redefine el acento, así que sus pares quedan igual.
- Los nombres visibles («Violeta», «Fucsia») van al gate de textos.
- Tests primero: `test_the_green_accent_meets_the_contrast_matrix` se vuelve uno por tema de `ACCENTS`, en claro, en
  oscuro y con más contraste; cada tema nuevo a 30° o más de cada estado (`count_accent_clashes`, sin la excepción del
  verde); cada tema redefine los ocho tokens del acento; Ajustes ofrece cada tema con su muestra y su nombre; una
  cookie con un tema desconocido vuelve a índigo. Verlos fallar.
- Implementar; un contexto del barrido por tema nuevo (oscuro a 1280, donde el `accent-soft` translúcido se compone
  sobre el fondo), con sus claves de `SWEEP_KNOWN` en la tarea 14.
- `hatch run tests -k "accent or settings or redesign_visual"`; el gate.

**Tarea 13, las capturas.** Una corrida del barrido por gate: la barra (después de la tarea 2), insignias y botones
(3 y 4), el tablero y la tanda A (5 a 8), las tandas B y C (9 a 11). Cada una sube las capturas de 360, 768, 1024 y
1280 px, claro y oscuro, de las páginas que cambiaron a un artifact privado para el dueño, como en F1. Ningún número de
`SWEEP_KNOWN` sube; uno que baja se anota para la tarea 14.

**Tarea 14, el cierre.**
- Dos corridas del barrido seguidas, con todos los conteos iguales; `SWEEP_KNOWN` solo baja (y `server` y
  `server-new` conservan su `primaries_over` para F4). Una página en 0 en todo pasa a `SWEEP_CLEAN`.
- La spec: las validaciones nuevas en «Definition of done» (el trinquete de cajas, el borde con su insignia, el
  destacado que incluye el tintado, la fila de secciones que no se desplaza, todo vacío con su paso siguiente, ninguna
  clase concatenada) y la excepción del tema verde de REQ-1, que ahora es la regla de REQ-2.
- `docs/decisions.md`: «Se cumple en» de las doce filas (las siete de la ronda y las cinco respuestas a este plan),
  con sus tests.
- El roadmap: la ronda hecha y lo que quede para F4.
- La entrada del registro, con lo que salió mal.
- La revisión en contexto limpio de la rama contra la spec y las decisiones, si el dueño la pide; sus hallazgos,
  atendidos antes del merge.
- Lo que el gate no cubre, dicho en el reporte: cómo se ve en Firefox y Safari, un lector de pantalla real, un
  teléfono real y la letra grande del navegador del dueño.

Calibration: uncalibrated. Ningún plan anterior tiene reales; este es el primero con la plantilla
(d-7985ee-9409ac). Total estimado: 15 tareas, 1220 minutos (unas 20 horas de agente) y 1710 ktok, sin contar las
esperas del dueño.
