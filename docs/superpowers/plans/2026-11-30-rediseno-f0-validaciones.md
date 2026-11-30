# Plan: F0 de la ronda de rediseño, las validaciones primero

> **Para quien lo ejecute:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (recomendado) o
> superpowers:executing-plans, tarea por tarea. Test primero, visto fallar, y un commit por tarea encadenado al gate
> (`./scripts/check.sh > $TMPDIR/log 2>&1 && git commit …`). **Sin MongoDB:** nada de este plan lo necesita salvo
> la primera corrida del barrido (tarea 6, paso final), que espera a que el dueño lo pida. Se marca cada tarea hecha
> en «Estado».

**Meta:** que cada principio verificable de la ronda (P1 a P18, con las respuestas D1 a D15) tenga un test que pase
con lo que el panel tiene hoy y falle con cualquier problema **nuevo**. Cada fase siguiente vacía su parte. Nada
visible cambia.

**Arquitectura:** tres archivos de tests por capa (visual, textos, acciones) sobre un módulo de ayuda común,
`tests/web_rules.py`. Ese módulo trae:
- la extracción del texto visible de plantillas y de Python;
- la conversión de tokens `oklch()` y con transparencia a sRGB;
- el trinquete de excepciones.

El trinquete sigue el patrón de `LAYERING_BASELINE` (`scripts/audit.py:22-24`): una violación nueva falla, y una
excepción que ya no ocurre también falla, para que quien la arregla la saque en el mismo commit.
- Las reglas que se cuentan llevan un conteo por archivo.
- Las reglas de sí o no que hoy fallan se marcan `xfail(strict=True)`: el día que pasan, el test falla hasta quitar
  la marca.

El barrido visual (`scripts/visual_sweep.py`, fuera del gate) suma las medidas que necesitan navegador.

**Tech stack:** pytest, Jinja2 (`src/web/templates`), Tailwind v4 (`src/web/assets/app.css`), Playwright (env
`visual` de hatch).

**Spec:** `docs/superpowers/specs/2026-11-30-rediseno-panel-design.md` («Principios», «Validaciones», «Decisiones»).
Decisiones: d-7985ee-2b9e31 (el dueño), d-7985ee-9352c3 (el agente). ~1,5 sesiones.

**Rama:** `design/f0-validaciones`, desde `design/ronda-rediseno`.

## Restricciones globales

- Ningún cambio en `src/` salvo `scripts/visual_sweep.py`: F0 no cambia nada visible.
- Cada excepción se arma **corriendo el chequeo sobre el árbol de hoy**; ninguna fase la agranda (spec, «Lo que queda
  para quien construye»).
- Los umbrales son los de la spec, sin redondear a favor:
  - texto, 4,5:1;
  - lo que no es texto (bordes de controles, foco), 3:1;
  - texto mínimo, 13 px (D7);
  - objetivos de 44 × 44 en táctil y 28 × 28 en escritorio (D6).
- Los mensajes de los tests van en español y nombran la constante que hay que achicar.
- Sin red ni MongoDB en ningún test nuevo; nada de `@pytest.mark.network`.
- Comandos: un test con `hatch run tests tests/<archivo>.py -k <nombre>`; el gate con `./scripts/check.sh`.

## Review Focus

1. **Texto que no está entre etiquetas.** Mucho de lo visible vive en literales de Jinja (`ui.button("Instalar
   build…")`, los diccionarios `SIDE` de `_mods.html:14-18` y `JOB_KIND` de `_macros.html`) y en Python
   (`src/web/help.py`). Si el extractor los pierde, las reglas de textos pasan en vacío. Test en la tarea 1.
2. **Lo que parece texto y no lo es.** Los comentarios `{# … #}`, los valores de `class=`, `href=` e `id=`, y
   `<script>`, no cuentan. Si cuentan, «pack» en `data-vista="puente"` o un id dispara falsos positivos. Test en la
   tarea 1.
3. **Colores con transparencia.** `--danger-soft` en oscuro es `oklch(… / 0.6)` y `--success-soft` es `#08241499`.
   Su contraste se mide **compuesto** sobre `surface` y sobre `raised`, no tomando el valor opaco. Test en la tarea 1.
4. **`oklch` fuera de gamut.** `--danger-solid` claro (`oklch(57.7% 0.245 27.325)`) cae fuera de sRGB. Hay que
   recortar como el navegador; si no, la luminancia sale mal. Test en la tarea 1, contra el hex conocido de
   Tailwind.
5. **Una excepción vieja.** Un archivo renombrado o borrado que sigue en una lista debe fallar con un mensaje que
   nombre la constante; si no, la lista se pudre. Test en la tarea 1.

---

### Tarea 1: `tests/web_rules.py`, las herramientas comunes

**Archivos:**
- Crear: `tests/web_rules.py`
- Crear: `tests/test_web_rules.py`
- Modificar: `tests/test_web_style.py`, que pasa a importar `contrast` de `web_rules`; la función local se borra.

**Interfaces (Produces):**
- `ROOT: Path`, `TEMPLATES: Path`, `APP_CSS: Path`.
- `ratchet(found: Counter[str], baseline: Mapping[str, int], name: str) -> list[str]`: un problema por cada clave
  cuyo conteo supera la excepción («nuevo: …») y por cada clave de la excepción cuyo conteo bajó o desapareció
  («`<name>`: `<clave>` bajó de N a M; achica la excepción en el mismo commit»).
- `visible_strings(path: Path) -> list[tuple[int, str]]`: para una plantilla devuelve:
  - los nodos de texto entre etiquetas, sin bloques Jinja;
  - los literales de cadena dentro de `{{ }}` y `{% %}`;
  - los valores de `title`, `aria-label`, `placeholder` y `alt`.

  Para un `.py` devuelve las constantes de cadena (`ast`) que no son docstrings. En ambos casos se salta:
  - los comentarios `{# #}`;
  - `<script>`;
  - los atributos `class`, `id`, `href`, `hx-*`, `data-*` y `name`;
  - los literales que son nombres de clases de Tailwind, rutas («/…») o identificadores (`^[a-z_][a-z0-9_.-]*$`).
- `web_sources() -> list[Path]`: las plantillas, más `src/web/*.py` y `src/routers/web/*.py`.
- `parse_colour(value: str, under: str | None = None) -> str`: devuelve `#rrggbb` a partir de:
  - `#rrggbb`;
  - `#rrggbbaa`;
  - `oklch(L% C H)`;
  - `oklch(L% C H / a)`.

  Con alfa, compone sobre `under`. Sin `under`, el alfa lanza `ValueError`. `oklch` → OKLab → sRGB lineal con las
  matrices de Ottosson, recorte por canal a [0, 1] y gamma sRGB.
- `contrast(a: str, b: str) -> float`: movido sin cambios desde `test_web_style.py`.
- `tokens(dark: bool) -> dict[str, str]`: igual que `scheme_block` de `test_web_style.py`, que pasa a usarla.

- [ ] **Paso 1: los tests que fallan**, en `tests/test_web_rules.py`:
  - `test_ratchet_flags_a_new_violation_and_a_shrunk_one`:
    - `ratchet(Counter({"a.html": 3, "b.html": 1}), {"a.html": 2, "c.html": 1}, "X")` devuelve tres problemas;
    - uno nombra `a.html` como nuevo;
    - uno nombra `b.html` como nuevo;
    - uno dice `X` y `c.html`, que bajó de 1 a 0.
  - `test_ratchet_is_quiet_when_nothing_changed`: el mismo conteo da `[]`.
  - `test_visible_strings_reads_jinja_literals_and_dict_labels`: sobre un archivo temporal con
    `{% set SIDE = {"exclude": ("Desactivado", "neutral")} %}{{ ui.button("Instalar build…") }}<p title="Ayuda">Hola</p>`,
    los textos incluyen «Desactivado», «Instalar build…», «Ayuda» y «Hola», y no incluyen «neutral» ni «exclude».
  - `test_visible_strings_skips_comments_classes_and_ids`:
    - entrada: `{# pack #}<div class="pack text-sm" id="pack" data-vista="puente" hx-post="/pack">x</div>`;
    - salida: `[(1, "x")]`.
  - `test_visible_strings_reads_python_constants_but_not_docstrings`.
  - `test_parse_colour_matches_tailwind_red`:
    - `parse_colour("oklch(57.7% 0.245 27.325)")` queda a ±2 por canal de `#e7000b`;
    - `parse_colour("oklch(63.7% 0.237 25.331)")`, de `#fb2c36`.
    - Los dos son el red-600 y el red-500 de Tailwind v4. **SUPUESTO:** verificar los hex en
      `node_modules/tailwindcss/theme.css` antes de fijarlos; si difieren, gana ese archivo.
  - `test_parse_colour_composites_alpha`:
    - `parse_colour("#00000080", under="#ffffff")` queda a ±1 de `#808080`;
    - sin `under` lanza `ValueError`.
- [ ] **Paso 2:** `hatch run tests tests/test_web_rules.py`. Se espera FAIL, porque `web_rules` no existe.
- [ ] **Paso 3:** escribir `tests/web_rules.py` con las interfaces de arriba, y cambiar `tests/test_web_style.py`
  para que importe `contrast` y `tokens`.
- [ ] **Paso 4:** `hatch run tests tests/test_web_rules.py tests/test_web_style.py`. Se espera PASS.
- [ ] **Paso 5:** el commit, `test(web): shared helpers for the redesign's rules: visible text, colour parsing and the ratchet`.

### Tarea 2: las reglas visuales (F1: P1 a P8, D1, D6, D7, D13)

**Archivos:**
- Crear: `tests/test_redesign_visual.py`

**Interfaces (Consumes):** todo `web_rules`.

Cada regla, con su forma y su excepción. La excepción se arma corriendo la regla sobre el árbol de hoy.

| Test | Qué mira | Excepción de hoy |
|---|---|---|
| `test_the_contrast_matrix` | Ver la lista de pares debajo de esta tabla. | `CONTRAST_BASELINE: frozenset[str]` con las claves `"<tema>:<texto>/<fondo>"` que hoy fallan. Lo esperado según el inventario: `dark:on-danger/danger-solid`, `dark:on-danger/danger-solid-hover`, `light:control/raised`, `dark:control/raised`. Falla si aparece un par nuevo bajo su umbral, o si uno de la lista ya cumple. |
| `test_dark_borders_have_two_weights` | En oscuro, `line` ≠ `line-soft` y `subtle` ≠ `line`. | `xfail(strict=True, reason="F1, P4")` |
| `test_a_raised_surface_is_lighter_in_dark` | La luminancia de `raised` es mayor que la de `surface` en oscuro. | Ninguna: ya pasa. |
| `test_the_panel_honours_reduced_motion_and_more_contrast` | `app.css` tiene `@media (prefers-reduced-motion: reduce)` y `@media (prefers-contrast: more)`. | `xfail(strict=True, reason="F1, P6")` |
| `test_motion_only_inside_motion_safe` | Por archivo: las clases `transition*`, `animate-*`, `duration-*` y `rotate-*` sin `motion-safe:`, más `behavior: "smooth"` en `app.js`. | `MOTION_BASELINE: dict[str, int]` |
| `test_no_text_under_13px` | El tamaño de `text-xs` (el `--text-xs` de `@theme` en `app.css`; sin override, 12 px) y las clases `text-[Npx]` o `text-[Nrem]` bajo 13 px. | `SMALLEST_TEXT_TODAY = 12`: falla si baja y, cuando F1 lo suba a 13, pide borrar la constante. |
| `test_body_and_h2_sizes` | El cuerpo de `base.html` es `text-sm`, de 15 px tras F1; el `H2` de `_macros.html` es mayor que el cuerpo. | `xfail(strict=True, reason="F1, D7")` |
| `test_control_macros_carry_the_touch_target` | Los macros `button`, `link_button`, `next_step` y `help_toggle`, y el cierre de `notice`, llevan la clase `touch-target`, que F1 define en `app.css` (D6). | `xfail(strict=True, reason="F1, D6")` |
| `test_every_control_macro_has_a_visible_focus` | Los mismos macros, más `SELECT` de `_row_selects.html`, contienen `focus-visible:outline`. | Ninguna, si ya pasa; si no, una excepción por macro. |
| `test_the_accent_is_not_a_status_colour` | El tono OKLCH de `accent` y el de `primary` están a ≥ 30° de los de `success`, `warning`, `danger` e `info`, en los dos temas. | `xfail(strict=True, reason="F1, D1")` |
| `test_no_filled_danger_outside_a_dialog` | Por archivo: las llamadas `ui.button(…, kind="danger"…)` fuera de un bloque `{% call ui.confirm_dialog %}`. | `DANGER_FILL_BASELINE: dict[str, int]`; hoy incluye `servers/_update.html`. |
| `test_aria_labels_contain_the_visible_text` | Por archivo: un `aria-label` literal que no contiene el texto visible de su elemento, y un `aria-label` en un `<span>` o un `<div>` sin `role`. | `ARIA_BASELINE: dict[str, int]` |
| `test_the_current_section_has_two_cues` | En `base.html`, el enlace con `aria-current="page"` lleva clases de al menos dos familias distintas entre fondo, peso o subrayado, y borde o marca. | `xfail(strict=True, reason="F1, P5")` |

Los pares de `test_the_contrast_matrix`, en cada tema:
- `ink`, `ink-soft`, `muted` y `link` sobre `surface` y `raised`: 4,5.
- `on-primary` sobre `primary` y `primary-hover`: 4,5.
- `on-danger` sobre `danger-solid` y `danger-solid-hover`: 4,5.
- `success`, `warning`, `danger` e `info`, y sus `-ink`, sobre su `-soft` compuesto sobre `raised`: 4,5.
- `control` sobre `raised` y `surface`: 3.
- `accent` sobre `surface` y `raised` (el foco): 3.
- `faint` como texto queda fuera de la matriz: lo mide la tarea 3 (`FAINT_TEXT_BASELINE`).

- [ ] **Paso 1:** escribir los tests de la tabla, con las excepciones vacías.
- [ ] **Paso 2:** `hatch run tests tests/test_redesign_visual.py`.
  - **Se espera:** fallan los de excepción, cada uno con su lista de hoy, y los `xfail` quedan en XFAIL.
  - **Si un `xfail` sale XPASS:** la regla está mal escrita, o el panel ya cumple. Revisar antes de seguir.
- [ ] **Paso 3:** copiar a las constantes lo que cada fallo listó, y comparar las cifras con el inventario
  (`docs/research/2026-11-30-inventario-rediseno-panel.md`). Una cifra muy distinta del inventario se investiga, no se
  copia.
- [ ] **Paso 4:** `hatch run tests tests/test_redesign_visual.py`. Se espera PASS más XFAIL.
- [ ] **Paso 5:** un test que demuestra que cada regla con excepción muerde, `test_each_visual_rule_sees_a_planted_violation`:
  - corre la función de chequeo de cada regla sobre un texto sembrado;
  - por ejemplo `<button class="transition">`, `text-[11px]` o `ui.button("X", kind="danger")`;
  - comprueba que la cuenta da 1.
  - Para eso, cada regla separa `def count_<regla>(text: str) -> int` de su test.
- [ ] **Paso 6:** el commit, `test(web): the redesign's visual rules with today's exceptions (F0)`.

### Tarea 3: las reglas de textos (F2: P9 a P12, D2, D3, D12, D15)

**Archivos:**
- Crear: `tests/test_redesign_copy.py`

**Interfaces (Consumes):** `visible_strings`, `web_sources`, `ratchet`.

**Produces:** `GLOSSARY: dict[str, re.Pattern[str]]`, del término que pierde a su patrón. Lo usan F2, que lo vacía, y
el barrido.

`GLOSSARY` (D2, d-7985ee-2b9e31). Todos los patrones son sin distinguir mayúsculas y con límites de palabra:

| Pierde | Patrón | Gana |
|---|---|---|
| pack | `\bpacks?\b` | modpack |
| backup | `\bbackups?\b` | respaldo |
| rollback | `\brollbacks?\b`, `\brevert\w*`, `\bvolver atrás\b` | volver al build anterior / restaurar el respaldo |
| pin | `\bpin(?:es|s)?\b` | fijar |
| de prueba | `\bbuilds? de prueba\b` | sin aprobar |
| traer | `\btraer (?:los mods|del panel|de modrinth)\b` | importar / Consultar Modrinth |
| actualizar un servidor | `#actualizar\b`, `\bactualizar el servidor\b` | instalar |
| jar | `\bjars?\b` | archivo |
| desactivado | `\bdesactivad[oa]s?\b` | Solo en el cliente |
| revisión | `\brevisi[oó]n(?:es)?\b` | buscar actualizaciones |
| loader secundario | `\bloaders? secundarios?\b` | puente |

| Test | Qué mira | Excepción de hoy |
|---|---|---|
| `test_the_glossary` | Por archivo y por término que pierde, en `visible_strings` de `web_sources()`. | `GLOSSARY_BASELINE: dict[str, int]` con la clave `"<archivo>::<término>"` |
| `test_no_english_in_visible_text` | Por archivo: las palabras de `ENGLISH = {"slug", "changelog", "lock", "worker", "hash", "sha512", "overrides", "issues", "rollback", "backup"}`. | `ENGLISH_BASELINE` |
| `test_service_errors_reaching_the_panel_are_spanish` | Por archivo de `src/services/` y `src/routers/web/`: los literales pasados a `HTTPException(detail=…)` o a una excepción propia del proyecto con dos o más palabras de `{"the", "is", "has", "not", "requires", "must", "cannot", "no", "to", "of", "a", "an"}`. **No** cuenta los de `src/routers/v1/`, que siguen en inglés (d-7985ee-9352c3). | `ENGLISH_ERRORS_BASELINE` |
| `test_no_dashes_or_straight_quotes` | Por archivo: «—» y «–» en lo visible, y `"` dentro de un nodo de texto. | `DASH_BASELINE`, `QUOTE_BASELINE` |
| `test_faint_is_not_text` | Por archivo: `text-faint` en un elemento con texto propio. | `FAINT_TEXT_BASELINE` |
| `test_dates_go_through_when` | Por archivo: `strftime(` y `isoformat()` fuera del macro `when`. | `DATE_BASELINE` |
| `test_plurals_come_from_the_helper` | Por archivo: `== 1 else`, `!= 1`, `(s)`, `(es)`. | `PLURAL_BASELINE` (el inventario cuenta 29) |
| `test_no_raw_enums` | Por archivo: `{{ … .kind }}`, `.status`, `.state`, `.side`, `.loader` o `.mode` impresos sin pasar por un diccionario o un filtro (`DICT[x]`, `x \| label`). | `RAW_ENUM_BASELINE` |
| `test_labels_start_with_a_capital` | Por archivo: el primer argumento literal de `ui.badge(` que empieza en minúscula, y la clase `uppercase`. | `CASE_BASELINE` (D12) |
| `test_buttons_start_with_an_infinitive` | Por archivo: el primer argumento literal de `ui.button(`, `ui.link_button(` y `ui.next_step(` cuya primera palabra no termina en `-ar`, `-er` o `-ir` (con un clítico opcional, `-lo`, `-la`, `-los`, `-las`, `-le`) o está en `IMPERATIVES = {"crea", "busca", "agrega", "quita", "elige", "pega", "importa", "instala", "revisa", "marca", "abre", "mira", "usa", "prueba", "guarda", "sube", "baja", "fija", "descarta", "borra", "vuelve", "cambia", "trae", "aprueba"}`. | `VERB_BASELINE` (D15) |

- [ ] **Paso 1:** escribir los tests con las excepciones vacías y, para cada regla, el contraejemplo sembrado (como
  el paso 5 de la tarea 2), en `test_each_copy_rule_sees_a_planted_violation`.
- [ ] **Paso 2:** `hatch run tests tests/test_redesign_copy.py`. Se espera FAIL con las listas de hoy; los sembrados,
  PASS.
- [ ] **Paso 3:** revisar cada lista contra el inventario antes de copiarla. **Un falso positivo se arregla en el
  patrón, no en la excepción.** Por ejemplo, «revisar» de «sospechas por revisar» no es «revisión».
- [ ] **Paso 4:** copiar las listas. `hatch run tests tests/test_redesign_copy.py`. Se espera PASS.
- [ ] **Paso 5:** el commit, `test(web): the redesign's copy rules: glossary, English, dashes, dates, plurals, case and verbs (F0)`.

### Tarea 4: las reglas de acciones (F3: P13 a P18, D4, D5, D13)

**Archivos:**
- Crear: `tests/test_redesign_actions.py`

**Interfaces (Consumes):** `ratchet`, `TEMPLATES`, el entorno Jinja del panel. Se construye como en
`tests/test_web_base.py`, o se renderiza el macro con `jinja2.Environment(loader=FileSystemLoader(TEMPLATES))` y un
`asset_url` falso.

| Test | Qué mira | Excepción de hoy |
|---|---|---|
| `test_no_native_confirm` | Por archivo: `hx-confirm`. | `HX_CONFIRM_BASELINE` (el inventario cuenta 7); F3 lo deja vacío. |
| `test_dialogs_confirm_with_a_verb` | Por archivo: cada `ui.confirm_dialog(` cuyo `confirm_label` falta (el default «Confirmar») o es «Aceptar», «OK», «Sí» o «Confirmar». | `DIALOG_VERB_BASELINE` |
| `test_a_disabled_reason_is_visible` | Renderiza `ui.button("Instalar", disabled_reason="Falta un build")` y comprueba que «Falta un build» está en un nodo de texto que no es `sr-only`. | `xfail(strict=True, reason="F3, P15")` |
| `test_notices_go_to_the_stack_only_when_global` | Por archivo de `src/routers/web/`: las respuestas que mandan un `ui.notice`/`ui.success` fuera de banda a la pila (`hx-swap-oob` hacia el contenedor de avisos de `base.html`; buscar su id). | `STACK_NOTICE_BASELINE` (el inventario cuenta 12 fuentes; D5) |
| `test_install_is_not_the_primary` | En `servers/_update.html`, el botón «Simular instalación» es `kind="primary"` y ningún `kind="danger"` está fuera de un diálogo. | `xfail(strict=True, reason="F3, D13")` |

Tampoco entra en F0 «sin "0" crudo» (P12). No se puede encontrar mirando las plantillas, y su test va con el helper de
plurales en el plan de F2.

P18, el par confirmar y deshacer, **no** se prueba en F0: depende del mecanismo de deshacer, que no existe. Su test
lo escribe el plan de F3, con la lista de acciones de los grupos globales y del servidor de D4.

- [ ] **Paso 1:** escribir los tests y los sembrados.
- [ ] **Paso 2:** correrlos. Se espera FAIL con las listas; XFAIL en los marcados.
- [ ] **Paso 3:** copiar las listas. **Si `HX_CONFIRM_BASELINE` no suma 7, se explica la diferencia en el commit.**
- [ ] **Paso 4:** correrlos. Se espera PASS más XFAIL.
- [ ] **Paso 5:** el commit, `test(web): the redesign's action rules: native confirms, dialog verbs, disabled reasons and notices (F0)`.

### Tarea 5: el barrido mide lo que necesita navegador

**Archivos:**
- Modificar: `scripts/visual_sweep.py`
- Modificar: `tests/test_visual_sweep.py`

**Interfaces (Produces):**
- `MEASURE_JS: str`: una función de página que devuelve un dict. Sus claves:
  - `small_targets`: lista de `{selector, w, h}` de cada `a`, `button`, `select`, `input`, `summary` y
    `[role=button]` visible bajo el mínimo del contexto;
  - `crowded`: pares de vecinos a menos de 8 px;
  - `primaries`: cuántos `button`/`a` con la clase del principal de `BUTTON_KINDS["primary"]` son visibles;
  - `low_contrast`: lista de `{selector, ratio}`, con el color calculado contra el fondo efectivo, subiendo por los
    padres hasta uno opaco.
- `FOCUS_WALK_JS: str` y `walk_focus(page, steps: int = 40) -> list[str]`: presiona Tab `steps` veces. En cada paso
  anota un problema si:
  - el foco no tiene `outline` ni `box-shadow` visibles;
  - su contraste contra el fondo es menor que 3;
  - un elemento `position: fixed` lo tapa (`elementFromPoint` en su centro).
- `layout_shift(page) -> float`: la suma de `layout-shift` de un `PerformanceObserver` inyectado con
  `add_init_script`, mientras corren los indicadores de htmx.
- `check_redesign(browser, base, out, ids, cookies) -> dict[str, dict[str, Any]]`: los contextos nuevos.
  - **Siempre:** 360 con `has_touch=True` e `is_mobile=True` (mínimo 44), y 1280 (mínimo 28).
  - **Una vez, en claro:**
    - `reduced_motion="reduce"`;
    - `forced_colors="active"`;
    - texto al 200 %, con `bypass_csp=True` y `add_style_tag(content="html{font-size:200%}")`. Ese contexto salta el
      chequeo de CSP y lo dice en su informe.
  - Cada página de `pages(ids)` se mide con `MEASURE_JS`, más `walk_focus` y `layout_shift`.
  - Las capturas se guardan con el sufijo del contexto.
- `SWEEP_KNOWN: dict[str, int]`: los conteos de hoy por `"<contexto>:<página>:<medida>"`. El informe marca «nuevo»
  lo que los supera. Queda **vacío** hasta la primera corrida con MongoDB (ver el paso final).

- [ ] **Paso 1: los tests que fallan**, en `tests/test_visual_sweep.py`:
  - `test_the_sweep_measures_the_redesign_rules`:
    - `"small_targets"`, `"primaries"` y `"low_contrast"` están en `sweep.MEASURE_JS`;
    - `check_redesign` es invocado por `shoot`;
    - se lee con `inspect.getsource`, como los tests vecinos.
  - `test_the_text_zoom_context_says_it_skips_the_csp_check`.
  - `test_targets_use_the_minimum_of_their_context`: `sweep.TARGET_MIN == {360: 44, 1280: 28}`.
- [ ] **Paso 2:** `hatch run tests tests/test_visual_sweep.py`. Se espera FAIL.
- [ ] **Paso 3:** implementar las interfaces y llamar a `check_redesign` al final de `shoot`, antes de
  `check_jobs_in_place`.
- [ ] **Paso 4:** `hatch run tests tests/test_visual_sweep.py` y `./scripts/check.sh`. Se espera PASS.
- [ ] **Paso 5:** el commit, `test(sweep): measure targets, focus, layout shift, primaries and contrast in the browser (F0)`.
- [ ] **Paso final, solo cuando el dueño lo pida (necesita MongoDB):**
  - `./scripts/visual-sweep.sh $TMPDIR/sweep-f0`, solo, sin otras corridas en paralelo;
  - copiar los conteos del informe a `SWEEP_KNOWN`;
  - el commit, `test(sweep): today's counts as the known baseline (F0)`.
  - Hasta entonces, el roadmap lo lista como pendiente de F0.

### Tarea 6: los documentos y el cierre de F0

**Archivos:**
- Modificar: `README.md`, sección «Revisión visual». Agregar los contextos nuevos y qué mide cada uno.
- Modificar: `docs/superpowers/specs/2026-11-30-rediseno-panel-design.md`, sección «Validaciones». Junto a cada regla,
  el test que la cumple.
- Modificar: `docs/roadmap.md`, entrada `i-7985ee-722527`:
  - F0 hecha, salvo `SWEEP_KNOWN`;
  - después, el plan de F1.
- Modificar: `docs/decisions.md`, filas d-7985ee-2b9e31 y d-7985ee-9352c3, «Se cumple en»: los tres archivos de tests
  y el barrido.
- Modificar: `.claude/logs/agent-changelog.md`, la entrada de la sesión.

- [ ] **Paso 1:** las ediciones.
- [ ] **Paso 2:** `./scripts/check.sh`. Se espera PASS: `bundle ids` valida los ids nuevos.
- [ ] **Paso 3:** el commit, `docs: F0 of the redesign round: which test holds each rule`.
- [ ] **Paso 4:** una revisión en contexto limpio de la rama entera, contra la spec. Lo que encuentre se arregla antes
  de proponer el merge al dueño.

## Estado

- [x] Tarea 1 · [x] Tarea 2 · [x] Tarea 3 · [x] Tarea 4 · [x] Tarea 5 (sin `SWEEP_KNOWN`) · [x] Tarea 6 (2026-11-30, 23476c9..1e0f355; revisión en contexto limpio con 13 hallazgos arreglados)
