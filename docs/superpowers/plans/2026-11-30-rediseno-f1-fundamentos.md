# Plan: F1 de la ronda de rediseño, los fundamentos visuales

> **Para quien lo ejecute:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development (hasta tres agentes en
> paralelo, por tandas; el dueño lo pidió así para F0) o superpowers:executing-plans. Test primero, visto fallar.
> Los agentes no hacen commits: el orquestador corre el gate (`./scripts/check.sh > $TMPDIR/log 2>&1 && git commit
> …`) y hace un commit por tarea. **Sin MongoDB**, salvo la tarea 7, que espera a que el dueño lo pida. Sin heredocs
> ni `python -`: los archivos de prueba se escriben con la herramienta de escritura. Se marca cada tarea en «Estado».

**Meta:** que el panel cumpla P1 a P8 con las respuestas D1, D6 y D7. El trabajo consiste en:
- contraste AA en los dos temas;
- dos grosores de borde;
- movimiento reducido y modo de más contraste;
- un único estilo de foco;
- objetivos de toque de 44 px en táctil y 28 px en escritorio;
- texto de 15, 13 y 18 px;
- la sección actual marcada con dos indicios;
- lugar reservado para el indicador;
- puntos suspensivos en el medio de las versiones;
- el acento índigo.

Las reglas de F0 dicen cuándo está hecho:
- **Excepciones que se vacían:** `CONTRAST_BASELINE`, `MOTION_BASELINE`, `SMALLEST_TEXT_TODAY`, `FOCUS_BASELINE`,
  `TOUCH_TARGET_BASELINE`, `FOCUS_OUTSIDE_MACROS_BASELINE` (en `tests/test_redesign_visual.py`) y
  `FAINT_TEXT_BASELINE` (en `tests/test_redesign_copy.py`).
- **Marcas `xfail` que se quitan:** los seis tests marcados «F1».

**Arquitectura:** todo color sale de los tokens de `src/web/assets/app.css`, y todo control de los macros de
`src/web/templates/_macros.html`; F1 cambia esas dos fuentes y unas pocas plantillas. Los valores se eligen en OKLCH:
se conserva el tono y se mueve solo la luminosidad hasta cumplir el umbral, salvo el acento (D1), que cambia de tono.
El tamaño del texto se cambia en `@theme`, redefiniendo `text-xs` y `text-sm`, sin tocar los 388 usos.

**Tech stack:** Tailwind v4 (variables de `@theme`, `@media`, variantes `motion-safe:` y `pointer-coarse:`), Jinja2,
`src/web/static/app.js`, pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-rediseno-panel-design.md` (P1 a P8; D1, D6 y D7; «Fases», F1).
Decisiones: d-7985ee-2b9e31 y d-7985ee-9352c3. Rama: `design/f1-fundamentos`, desde `design/f0-validaciones`.
Alrededor de 2 sesiones.

## Restricciones globales

- **Umbrales:**
  - texto, 4,5:1;
  - lo que no es texto (bordes de controles, foco), 3:1;
  - meta de las HIG para texto chico en oscuro: 7:1 (se informa, no se exige).
- **D1, valores de partida:** el acento índigo ≈ `#4f46e5` en claro y ≈ `#818cf8` en oscuro. La matriz de contraste
  decide los finales.
  - El verde queda solo para estados («ok», compatible, listo).
  - «Operador» pasa a una insignia neutra con ícono.
- **D7:** cuerpo de 15 px (`text-sm`), texto chico de 13 px (`text-xs`) y `h2` de 18 px; nada bajo 13 px.
- **D6:** con `pointer: coarse`, cada control mide al menos 44 × 44 de verdad (las filas crecen). Con puntero fino, el
  área de toque crece a 28 × 28 con un pseudoelemento y lo visible no cambia (el ícono sigue en 24).
- **Ninguna excepción de F0 crece.** Una excepción que F1 no termina de vaciar se explica en el commit y en el
  roadmap.
- **Los tests que fijan valores viejos** (la paleta verde de `tests/test_web_style.py`) se actualizan citando
  d-7985ee-2b9e31; ninguno se borra sin reemplazo.
- **Sin texto visible nuevo,** salvo el `title` de la insignia «Operador», que ya existe y no cambia.
- **Cada valor final** (hex u OKLCH) se anota en un comentario de `app.css` con su contraste medido, y la lista va al
  informe de la tarea para el dueño.

## Review Focus

1. **Los estados que hoy usan el tono `accent`.** «Listo» de `JOB_STATUS`, el veredicto «funciona» y las insignias de
   compatibilidad usan hoy el tono `accent`. Si el tono pasa a índigo sin separar estado de marca, «Listo» queda
   índigo y deja de leerse como «ok». La tarea 1 clasifica cada uso; test incluido.
2. **El modo de más contraste en oscuro.** Se puede escribir `prefers-contrast: more` solo para el tema claro y dejar
   el oscuro igual. El test lee los dos bloques.
3. **El pseudoelemento de toque recortado.** Dentro de un contenedor con `overflow: hidden` (tablas, tarjetas,
   `truncate`) el `::after` no recibe toques fuera de la caja. El barrido debe medir el área efectiva; la tarea 3
   ajusta `MEASURE_JS` para que cuente el `::after`.
4. **Los puntos suspensivos del medio en la vista angosta.** Una versión con `+` o `-mc` (`0.5.13+mc1.20.1`) debe
   conservar su principio y su final; el valor completo queda en `title` y en el texto para lectores de pantalla.
   Test con versiones reales de las fixtures.
5. **El indicador que reserva lugar.** Con `visibility: hidden` el indicador ocupa espacio siempre. Un indicador
   dentro de una fila de botones no debe dejar un hueco permanente que parezca un error: se comprueba en las capturas
   de la tarea 7.

---

## Tandas

| Tanda | Tareas, en paralelo | Archivos de cada una (sin solaparse) |
|---|---|---|
| A | 1 · 4 · 6 | 1: los bloques `:root` de `app.css`, `BUTTON_KINDS`, `BADGE_TONES` y `VERDICTS` de `_macros.html`, la insignia de `base.html`, `tests/test_web_style.py`, `tests/test_redesign_visual.py` (matriz, bordes, acento). 4: `src/web/__init__.py` (filtro), las plantillas de versiones, un test nuevo. 6: las plantillas de `FAINT_TEXT_BASELINE` salvo `_macros.html`, `tests/test_redesign_copy.py`. |
| B | 2 · 3 · 5 | 2: `@theme` y `@media` de `app.css`, `app.js`, el `H2` del macro `section`, `<body>`. 3: `@layer components` de `app.css`, los macros de controles, las plantillas de controles a mano, `scripts/visual_sweep.py`. 5: el `<nav>` de `base.html` y el indicador en `@layer components` (con la 3, de a un bloque cada una). |
| C | 7 | Las capturas (con MongoDB), los documentos y la revisión. |

Cada tarea quita de los tests de F0 solo su propia marca `xfail` y vacía solo sus propias excepciones.

### Tarea 1: tokens de contraste y el acento índigo (P1 a P4, P8 y D1)

**Archivos:**
- `src/web/assets/app.css`: los dos bloques `:root` y `@theme inline`.
- `src/web/templates/_macros.html`: `BUTTON_KINDS`, `BADGE_TONES`, `VERDICTS`, `JOB_STATUS`.
- `src/web/templates/base.html`: solo la insignia del rol.
- Las plantillas que llaman `ui.badge(…, "accent")` para un estado.
- `tests/test_web_style.py`, `tests/test_redesign_visual.py`.

**Interfaces (Produces):**
- Tokens nuevos, en los dos temas y en `@theme inline`:
  - `--accent-soft`, `--accent-ink` (la insignia de marca; `--accent-line` se quitó en la revisión porque nada lo usaba);
  - `--focus` (el anillo de foco único; igual a `--accent` salvo que la matriz pida otro).
- `BADGE_TONES` gana `"success"` (`bg-success-soft text-success ring-success/20`). `"accent"` pasa a
  `bg-accent-soft text-accent-ink ring-accent/20`.
- En `BUTTON_KINDS`, los cuatro tipos usan `focus-visible:outline-focus`.

**Valores:**
- **Peligro en oscuro:** `--danger-solid` y `--danger-solid-hover` bajan de luminosidad hasta 4,5 con `--on-danger`
  blanco.
- **Bordes de controles:** `--control` sube a 3:1 contra `surface` y `raised` en los dos temas.
- **`--placeholder`:** sube a 4,5 en claro.
- **`--line-soft` en oscuro:** queda entre `raised` y `line`, distinto de los dos; `subtle` distinto de `line`.
- **Acento, primario y enlace:**
  - `--accent`, `--primary`, `--primary-hover` y `--link` pasan a índigo;
  - `--on-primary` es blanco en claro y oscuro (`#111316`) sobre el índigo claro del tema oscuro, lo que dé 4,5.

**Pasos:**
- [ ] **1.** Escribir `test_status_badges_take_the_success_tone`.
  - Un estado no usa el tono `accent`: «Listo» (`JOB_STATUS["done"]`), el veredicto «works», «Compatible» y
    cualquier `ui.badge` cuyo texto describa un resultado.
  - El tono `accent` queda para marcas, como «Recomendado» o «Estable».
  - Recorrer `ui.badge(` con tono `"accent"` en las plantillas y clasificar cada uso **a mano** en una tabla del
    test, `ACCENT_USES = {"<archivo>:<texto>": "marca" | "estado"}`. Ningún «estado» puede quedar en `"accent"`.
  - Escribir también `test_the_operator_badge_is_neutral_with_an_icon`: la insignia de `base.html` usa el tono
    `"neutral"` y lleva un ícono de `icons.txt` (por ejemplo `shield`; si no está, agregarlo a `icons.txt` como manda
    `tests/test_web_style.py`).
- [ ] **2.** Ver fallar esos tests. Quitar las entradas de `CONTRAST_BASELINE` y las marcas `xfail` de
  `test_borders_have_two_weights[oscuro]` y de `test_the_accent_is_not_a_status_colour`, y verlos fallar.
- [ ] **3.** Cambiar los tokens y los macros. El macro `badge` acepta un `icon_name=None` para «Operador».
- [ ] **4.** Actualizar los tests de paleta de `tests/test_web_style.py` que fijan el verde, citando d-7985ee-2b9e31.
- [ ] **5.** Correr `hatch run tests tests/test_redesign_visual.py tests/test_web_style.py`.
  - **Se espera:** `CONTRAST_BASELINE` vacía, sin `xfail` en bordes ni acento, y todo en verde.
  - Informar cada valor final con su contraste.

### Tarea 2: tipografía y movimiento (P6, P7 y D7)

**Archivos:**
- `src/web/assets/app.css`: `@theme` y los `@media` nuevos.
- `src/web/static/app.js`: la línea 302.
- `src/web/templates/_macros.html`: el `H2` de `section` y los chevrones.
- `src/web/templates/modpacks/_mods.html`: su chevron.
- `src/web/templates/base.html`: solo `<body>`.
- `tests/test_redesign_visual.py`.

**Interfaces (Produces):**
- **Tamaños en `@theme`:**
  - `--text-xs: 0.8125rem` (13 px) con `--text-xs--line-height: 1.125rem`;
  - `--text-sm: 0.9375rem` (15 px) con `--text-sm--line-height: 1.375rem`.
- **Cuerpo y título:** `<body>` lleva `text-sm`. El `h2` de `section` lleva `text-lg` (18 px) y `font-semibold`.
- **Movimiento reducido:** `@media (prefers-reduced-motion: reduce)` lleva las transiciones y animaciones a `0.01ms`
  y `scroll-behavior: auto`.
- **Más contraste:** `@media (prefers-contrast: more)`, en claro y en oscuro (anidado en el `@media` oscuro).
  Redefine:
  - `--muted` = `--ink-soft`;
  - `--control` a 4,5:1;
  - `--line` = `--control`.
- **Los chevrones:** pasan a `motion-safe:transition-transform` y `group-open:rotate-90`. Girar sin transición es un
  cambio de estado, no movimiento.
  - Ajustar `count_motion` en `tests/test_redesign_visual.py` para que cuente `rotate-*` solo con una transición
    fuera de `motion-safe:`.
  - Agregar un caso sembrado: `transition-transform rotate-90` cuenta 1, `motion-safe:transition-transform rotate-90`
    cuenta 0.
- **`app.js`:** `behavior` sale de `matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth'`.

**Pasos:**
- [ ] **1.** Escribir `test_more_contrast_redefines_muted_control_and_line_in_both_schemes`. El test lee los bloques
  `prefers-contrast: more` y comprueba:
  - `control` en 4,5 contra `surface` y `raised`;
  - `muted` en 7 contra `raised`.
- [ ] **2.** Ver fallar ese test. Quitar las marcas `xfail` de `test_the_panel_honours_reduced_motion_and_more_contrast`
  y de `test_body_and_h2_sizes`, borrar `SMALLEST_TEXT_TODAY` (el test pasa a exigir 13 como mínimo) y vaciar
  `MOTION_BASELINE`. Verlos fallar.
- [ ] **3.** Implementar.
- [ ] **4.** Correr `hatch run tests tests/test_redesign_visual.py tests/test_web_style.py` y
  `hatch run tests -k "web_"`. Se espera PASS.
  - Un test de plantilla que fije una clase de tamaño vieja se actualiza citando D7.

### Tarea 3: objetivos de toque y foco (P7, P8 y D6)

**Archivos:**
- `src/web/assets/app.css`: `@layer components`, la regla `.touch-target`.
- `src/web/templates/_macros.html`: `button`, `link_button`, `next_step`, `help_toggle`, `notice` y un macro nuevo,
  `close_button`.
- Las plantillas con controles hechos a mano:
  - `modpacks/_mods.html` (dos «×»);
  - `modpacks/_undo_notice.html`;
  - `notes/_archived.html`;
  - `modpacks/_builds.html` (la estrella);
  - `modpacks/_row_selects.html` (dos selects);
  - `modpacks/_versions.html` (el select de fijar).
- `scripts/visual_sweep.py`: `MEASURE_JS`.
- `tests/test_visual_sweep.py`, `tests/test_redesign_visual.py`.

**Interfaces (Produces):**
- **La regla `.touch-target`:**
  - `position: relative`;
  - su `::after` (`content: ""`, `position: absolute`, centrado) mide `max(100%, 28px)` de alto y de ancho;
  - dentro de `@media (pointer: coarse)`, el elemento mismo lleva `min-height: 44px` y `min-width: 44px`, y el
    `::after` no hace falta.
- **El macro de cierre:** `{% macro close_button(label, attrs={}) %}` dibuja el «×» con su `aria-label`, la clase
  `touch-target` y `focus-visible:outline-focus`. Reemplaza las cuatro copias a mano, que deben quedar iguales a la
  vista.
- **El foco global:** `:where(a, button, select, input, textarea, summary):focus-visible` usa `outline: 2px solid
  var(--focus)` y `outline-offset: 2px`.
- **`MEASURE_JS`:** el tamaño de un control es el mayor entre su caja y la de su `::after`
  (`getComputedStyle(el, '::after')`). Esto sigue el Review Focus 3.

**Pasos:**
- [ ] **1.** Escribir `test_close_buttons_come_from_the_macro`: ningún `&times;` ni «×» dentro de un `<button>` fuera de
  `close_button`. En `tests/test_visual_sweep.py`, escribir `test_targets_count_the_after_box` (que `MEASURE_JS` lee
  `'::after'`). Verlos fallar.
- [ ] **2.** Quitar la marca `xfail` de `test_control_macros_carry_the_touch_target` y vaciar `TOUCH_TARGET_BASELINE`,
  `FOCUS_OUTSIDE_MACROS_BASELINE` y `FOCUS_BASELINE`. Verlos fallar.
- [ ] **3.** Implementar.
- [ ] **4.** Correr `hatch run tests tests/test_redesign_visual.py tests/test_visual_sweep.py` y `hatch run tests -k "web_"`.
  Se espera PASS.

### Tarea 4: puntos suspensivos en el medio para las versiones

**Archivos:**
- `src/web/__init__.py`: un filtro nuevo.
- Las plantillas que muestran una versión con `truncate`:
  - `modpacks/_mods.html:109`;
  - las demás se buscan con `grep -rn "truncate" src/web/templates`, en los elementos que imprimen `version`,
    `version_number` o `build`.
- `tests/test_web_text.py`, que se crea.

**Interfaces (Produces):**
- `def middle_ellipsis(value: str, limit: int = 18) -> str`, registrado como el filtro de Jinja `middle_ellipsis`.
  - Con `len(value) <= limit`, devuelve el valor igual.
  - Si no, devuelve `value[:head] + "…" + value[-tail:]`, con `head = limit // 2` y `tail = limit - 1 - head`.
- En cada plantilla: el texto visible pasa por `| middle_ellipsis`, el `title` conserva el valor completo, y un
  `<span class="sr-only">` lleva el valor completo para los lectores de pantalla. El texto recortado va con
  `aria-hidden="true"`.

**Pasos:**
- [ ] **1.** Escribir los tests:
  - `test_middle_ellipsis_keeps_both_ends`: `middle_ellipsis("1.20.1-0.5.13+mc1.20.1", 14) == "1.20.1-…1.20.1"`;
  - `test_middle_ellipsis_leaves_short_values`: `middle_ellipsis("0.5.13", 14) == "0.5.13"`;
  - `test_version_cells_cut_in_the_middle`: renderizar la fila de un mod con una versión larga (los fakes de
    `tests/test_web_base.py`) y comprobar que el texto visible contiene «…», que el `title` y el `sr-only` tienen el
    valor completo, y que la celda ya no lleva `truncate`.
- [ ] **2.** Verlos fallar.
- [ ] **3.** Implementar.
- [ ] **4.** Correr `hatch run tests tests/test_web_text.py` y `hatch run tests -k "web_"`. Se espera PASS.

### Tarea 5: la sección actual y el indicador (P5 y P7)

**Archivos:**
- `src/web/templates/base.html`: solo el `<nav>`.
- `src/web/assets/app.css`: las reglas de `.htmx-indicator`.
- `tests/test_redesign_visual.py`, `tests/test_web_loading.py`.

**Interfaces (Produces):**
- **La sección actual** suma, al fondo `bg-subtle`, `font-semibold` y una barra inferior
  `shadow-[inset_0_-2px_0_var(--color-accent)]`. Son dos familias más, según `CUE_FAMILIES`.
- **`.htmx-indicator`** pasa de `display: none` a `visibility: hidden`, y a `visibility: visible` durante la petición,
  así que ocupa su lugar siempre.

**Pasos:**
- [ ] **1.** Escribir `test_the_indicator_keeps_its_place`: `app.css` no tiene `display: none` en `.htmx-indicator` y sí
  tiene `visibility`. Quitar la marca `xfail` de `test_the_current_section_has_two_cues`. Verlos fallar.
- [ ] **2.** Implementar.
- [ ] **3.** Correr `hatch run tests tests/test_redesign_visual.py tests/test_web_loading.py`. Se espera PASS.

### Tarea 6: `faint` fuera del texto (P3)

**Archivos:**
- Las plantillas de `FAINT_TEXT_BASELINE` (`tests/test_redesign_copy.py`), salvo `_macros.html`, que lo hace la
  tarea 2 en la tanda B.
- `tests/test_redesign_copy.py`.

**Pasos:**
- [ ] **1.** Vaciar `FAINT_TEXT_BASELINE`, salvo la entrada de `_macros.html`, que vacía la tarea 2, y ver fallar el
  test.
- [ ] **2.** En cada uso que lleva texto, cambiar `text-faint` por `text-muted`. Los guiones de «sin dato» (`—`)
  también pasan a `text-muted`.
- [ ] **3.** Correr `hatch run tests tests/test_redesign_copy.py` y `hatch run tests -k "web_"`. Se espera PASS.

### Tarea 7: capturas, documentos y revisión

- [ ] **1. Las capturas, solo cuando el dueño lo pida (necesita MongoDB):**
  - `./scripts/visual-sweep.sh $TMPDIR/sweep-f1`, solo, sin otras corridas en paralelo;
  - mostrar al dueño las páginas del tablero, el modpack y el servidor a 360 y 1280, en claro y oscuro;
  - para cada una, la de `main` al lado, con el verde (D1: el índigo se confirma o se revierte antes del merge);
  - llenar `SWEEP_KNOWN` con los conteos de la corrida (paso final de F0), en un commit aparte.
- [ ] **2. Los documentos:**
  - `docs/decisions.md`: en la fila de d-7985ee-9352c3, los valores finales de los tokens; en la de d-7985ee-8763b7,
    una nota de que el acento cambió por D1;
  - el roadmap (F1 hecha, el plan de F2);
  - la entrada del registro.
- [ ] **3. La revisión en contexto limpio** de la rama contra la spec. Lo que encuentre se arregla antes de proponer
  el merge.

## Estado

- [x] Tarea 1 · [x] Tarea 2 · [x] Tarea 3 · [x] Tarea 4 · [x] Tarea 5 · [x] Tarea 6 · [ ] Tarea 7
