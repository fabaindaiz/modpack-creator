# Plan: F2 de la ronda de rediseño, el lenguaje

> **Para quien lo ejecute:** REQUIRED SUB-SKILL: superpowers:subagent-driven-development, con hasta tres agentes en
> paralelo (el dueño lo pidió así). **Cada agente es dueño de archivos distintos:** en F1, tareas por tema sobre los
> mismos archivos obligaron a un commit por tanda. Test primero, visto fallar. Los agentes no hacen commits: el
> orquestador corre el gate (`./scripts/check.sh > $TMPDIR/log 2>&1 && git commit …`). Sin MongoDB. Sin heredocs,
> `python -`, `python3 -c` con comillas invertidas ni `sed` sobre plantillas: se edita con Edit. Se marca cada tarea en
> «Estado».

**Meta:** que el panel cumpla P9 a P12 con D2 (el glosario), D3 (las fechas), D5 (los errores de un formulario junto
a su campo), D12 (las mayúsculas) y D15 (los verbos). Está hecho cuando las excepciones de
`tests/test_redesign_copy.py` quedan vacías:

| Excepción | Usos hoy | Archivos |
|---|---|---|
| `GLOSSARY_BASELINE` | 195 | 37 |
| `ENGLISH_BASELINE` | 49 | 23 |
| `ENGLISH_ERRORS_BASELINE` | 41 | 10 |
| `DASH_BASELINE` | 20 | 11 |
| `QUOTE_BASELINE` | 38 | 8 |
| `DATE_BASELINE` | 7 | 5 |
| `PLURAL_BASELINE` | 18 | 13 |
| `RAW_ENUM_BASELINE` | 18 | 14 |
| `CASE_BASELINE` | 28 | 16 |
| `VERB_BASELINE` | 12 | 10 |

Además:
- todo texto cambiado o nuevo pasa por el dueño **antes del merge**;
- se escribe el test de «sin "0" crudo» que F0 dejó para esta fase.

**Arquitectura:**
- **Errores:**
  - Los mensajes en inglés de los servicios se quedan como están, porque `/v1` los lee en inglés (d-7985ee-9352c3).
  - El panel los traduce en su borde, en `WebRoute` de `src/web/__init__.py`, con un catálogo nuevo,
    `src/web/messages.py`.
  - El error de un trabajo (`TipoDeError: mensaje`, `src/services/jobs.py:162`) se guarda igual y se muestra pasado
    por el mismo catálogo.
- **Fechas:** pasan por `ui.when`. El servidor escribe `<time datetime>` con la hora UTC dicha («UTC»). `app.js` la
  convierte en relativa, con la hora local en `title`, salvo en la auditoría, que la deja absoluta en hora local.
- **Plurales y cero:** salen de un filtro, `plural`.
- **Mecánico frente a texto nuevo:**
  - lo mecánico (glosario, rayas, comillas, mayúsculas, verbos) sigue las reglas ya decididas;
  - lo nuevo (los mensajes con su paso siguiente, los estados vacíos con su paso siguiente) se redacta y va a la
    lista del dueño.

**Tech stack:** Jinja2, FastAPI (`WebRoute`), `src/web/static/app.js` (`Intl.RelativeTimeFormat` y
`Intl.DateTimeFormat`), pytest.

**Spec:** `docs/superpowers/specs/2026-11-30-rediseno-panel-design.md` (P9 a P12; D2, D3, D5, D12, D15; F2).
Decisiones: d-7985ee-2b9e31, d-7985ee-9352c3, d-7985ee-21c25a. Rama: `design/f2-lenguaje`, desde
`design/f1-fundamentos`, después de cerrar F1 (las capturas vistas y `SWEEP_KNOWN` lleno). Alrededor de 3 sesiones.

## Restricciones globales

- **El glosario es la tabla `GLOSSARY` de `tests/test_redesign_copy.py`, ya decidida:**
  - modpack, respaldo, fijar, archivo, puente;
  - «sin aprobar» y «simular»;
  - instalar (un build) y actualizar (un mod);
  - importar, y «Consultar Modrinth»;
  - «Volver al build anterior…» (la reversión A) y «Restaurar el respaldo…» (la B);
  - «Solo en el cliente»;
  - buscar actualizaciones;
  - un verbo por sentido: quitar, borrar, descartar.
- **Registro (P10, P11, D15):**
  - botones y enlaces en infinitivo; explicaciones y estados vacíos en imperativo tuteado;
  - un error dice qué pasó y qué hacer, sin culpa;
  - un estado vacío dice el paso siguiente;
  - sin rayas («—», «–»); comillas «»; mayúscula solo al inicio (D12);
  - el cero tiene palabra («Sin builds», nunca «0 builds»).
- **`/v1` no cambia:** ningún mensaje de un servicio se traduce en el servicio.
- **Ningún texto nuevo entra a `main` sin aprobación:** la tarea 7 arma la lista para el dueño.
- **Ninguna excepción de F0 crece,** y ninguna regla se afloja para pasar: un falso positivo se arregla en el patrón,
  con su caso sembrado.

## Review Focus

1. **Un mensaje en inglés que el catálogo no conoce.** Debe verse como «No se pudo completar la acción.», con el
   original en «Ver detalle». Nunca debe aparecer el inglés crudo ni un mensaje vacío. Test en la tarea 2.
2. **Mensajes con datos.** «Bundle 'x' has no build» lleva un nombre: el catálogo empareja por patrón y conserva el
   dato. Un patrón demasiado amplio traduciría mal otro mensaje: test con dos mensajes parecidos.
3. **La fecha sin JavaScript, o dentro de un fragmento de htmx que llega después.** Sin JS queda «2026-11-30 17:42
   UTC»; un fragmento cambiado por htmx también se convierte (`htmx:afterSwap`). Test en la tarea 1.
4. **El glosario dentro de valores que el código compara.** «pack» en `?pack=`, `data-vista="puente"` o un `value=`
   que lee una ruta no se cambia: cambiar un valor de formulario rompe la ruta. Solo cambia lo visible; un test por
   cada ruta que recibe uno de esos valores.
5. **Lo que se borra al traducir.** Un error con su paso siguiente no puede perder el `request_id` ni el detalle que
   hoy ve el operador. Test en la tarea 2.

---

## Decisiones antes de empezar (el dueño, una por turno)

**Decididas el 2026-12-01** (d-7985ee-8903d2):
- **D16:** un ajuste «Detalles técnicos» en Ajustes, apagado por defecto y guardado en una cookie como el acento.
  Encendido, muestra ids, slugs, `sha512` y la versión exacta del loader en su línea.
- **D17:** un ajuste «Fechas», con «Relativas» por defecto y «Fecha y hora» como alternativa. Lo lee el helper de la
  tarea 1.
- **P19, el «ver más»:** aunque el ajuste esté apagado, cada fila resumida tiene un «ver más» que muestra lo exacto:
  la fecha absoluta y los detalles técnicos. Funciona con el puntero, el dedo y el teclado, nunca solo con `title`.

Lo que cambia en las tareas:
- **Tarea 1:**
  - `ui.when` lee la cookie `dates` (`absolute` o nada).
  - Con fechas relativas, la fecha se abre con un `<button aria-expanded>` (o un `<details>`) que muestra la hora
    local completa.
- **Nueva tarea 1b (tanda A):**
  - El ajuste «Detalles técnicos» en `settings.html` y `src/routers/web/settings.py`: la cookie `tech` y
    `data-tech="on"` en `<html>`.
  - El ajuste «Fechas», con la cookie `dates`.
  - El macro `ui.more(id)` para el «ver más» de una fila, y la variante de Tailwind `tech-on:` para mostrar los
    detalles en línea.
  - Los textos nuevos de Ajustes van a la lista del dueño.
  - Dueña de `settings.*` y `tests/test_web_settings.py`.
- **Tareas 4 a 6:** la jerga va dentro de `ui.more` de su fila, y no se borra.

## Tandas y dueños de archivos

| Tanda | Tarea | Archivos de los que es dueña |
|---|---|---|
| A | 1. Fechas y plurales | `app.js`; los macros `when` y uno nuevo, `count`, en `_macros.html`; un módulo nuevo, `src/web/text.py`; `tests/test_web_text.py` |
| A | 2. Catálogo de errores | `src/web/messages.py` (nuevo); la parte `WebRoute` y `upstream_message` de `src/web/__init__.py`; `tests/test_web_messages.py` (nuevo) |
| A | 3. Errores junto al campo (D5) | un macro nuevo, `field_error`, en `_macros.html`; los formularios que hoy terminan en `INVALID_FORM`; `tests/test_web_forms.py` (nuevo) |
| B | 4. Textos de `modpacks/` y `mods/` | esas plantillas; `src/routers/web/modpacks.py` y `mods.py`; sus entradas en las excepciones |
| B | 5. Textos de `servers/`, `activity/`, `knowledge/` y `notes/` | esas plantillas; sus routers; sus entradas |
| B | 6. Textos de la raíz | `base.html`, `home.html`, `help.html`, `error.html`, `_onboarding.html`, `_job_progress.html`, `_my_jobs.html`, `_notice*.html`, `settings.html`, `src/web/help.py`, `src/web/audit_labels.py`; sus entradas |
| C | 7. La lista para el dueño, la revisión y los documentos | — |

`_macros.html` y `src/web/__init__.py` se comparten en la tanda A: cada tarea edita solo sus macros o funciones, con
Edit sobre texto exacto y releyendo antes de cada edición. En la tanda B, cada agente edita solo **sus claves** en
`tests/test_redesign_copy.py`.

### Tarea 1: fechas y plurales (D3, P12)

**Interfaces (Produces):**
- **`ui.when(value, absolute=False)`:** escribe `<time datetime="{iso}" data-when{{ " data-absolute" if absolute }}
  class="whitespace-nowrap tabular-nums">{YYYY-MM-DD HH:MM} UTC</time>`. Sin valor, escribe «Sin fecha» en
  `text-muted`.
- **`app.js`, `formatWhen(root)`:** convierte cada `time[data-when]`.
  - Relativa con `Intl.RelativeTimeFormat("es", {numeric: "auto"})`:
    - «hace un momento» bajo 1 minuto;
    - minutos y horas hasta 24 h;
    - «ayer, 14:42»;
    - «12 nov» en el año, y «12 nov 2025» antes de él.
  - El `title` lleva la hora local completa («30 nov 2026, 14:42»).
  - Con `data-absolute`, la absoluta local. Lo usan la auditoría y las tablas de trabajos.
  - Se aplica al cargar y en `htmx:afterSwap`.
- **`src/web/text.py`:** `def plural(n: int, one: str, many: str, zero: str) -> str` («Sin builds», «1 build»,
  «3 builds»), registrado como filtro de Jinja. El macro `ui.count(n, one, many, zero)` lo envuelve.
- **El filtro `ago` y las llamadas `ago(...)` en Python** (`routers/web/modpacks.py`) pasan a `ui.when`, o a un
  `<time>` armado por `when_html(value)` en Python.
- **Test de «sin "0" crudo»:** `test_counts_go_through_plural` cuenta `{{ x | length }}` y `{{ n }}` junto a un
  sustantivo contable de una lista (mods, builds, servidores, archivos, problemas, notas) fuera de `plural`/`count`,
  con su trinquete `RAW_COUNT_BASELINE`. La tanda B lo vacía.

**Pasos:**
- [ ] **1.** Escribir los tests:
  - `test_when_writes_utc_said_and_a_datetime`;
  - `test_when_without_a_value_says_so`;
  - `test_plural_has_a_word_for_zero`;
  - en `tests/test_web_text.py`, `test_app_js_formats_when_on_load_and_after_swap` (el código de `app.js` tiene
    `htmx:afterSwap` y `RelativeTimeFormat`);
  - `test_audit_dates_are_absolute`.
- [ ] **2.** Verlos fallar.
- [ ] **3.** Implementar.
- [ ] **4.** Correr `hatch run tests tests/test_web_text.py` y `hatch run tests -k "web_"`. Se espera PASS.
  - `DATE_BASELINE` queda vacía.
  - `PLURAL_BASELINE` se vacía en la tanda B.

### Tarea 2: el catálogo de errores (P10, P9)

**Interfaces (Produces):**
- **`src/web/messages.py`:**
  - `MESSAGES: list[tuple[re.Pattern[str], str]]`, que va del inglés de un servicio a la plantilla en español con
    `{0}`, `{1}` para los datos capturados;
  - `def translate(detail: str) -> tuple[str, Optional[str]]` devuelve `(texto en español, original o None)`;
  - un mensaje desconocido en inglés devuelve `("No se pudo completar la acción.", original)`;
  - uno que ya está en español pasa igual.
- **`WebRoute`:** pasa `error.detail` por `translate`; el original va a `detail` («Ver detalle»), junto al
  `request_id`.
- **`job_error_text(error: str) -> tuple[str, str]`:** un filtro para el error guardado de un trabajo. Quita el prefijo
  `TipoDeError:`, traduce, y deja el original como detalle.
- **Cada texto del catálogo dice qué hacer.** Ejemplo: «This action requires the operator role» pasa a «Esto lo hace
  un operador. Pídele a uno que lo haga, o que te dé el rol.».

**Pasos:**
- [ ] **1.** Escribir los tests:
  - `test_every_english_service_error_has_a_spanish_text`: recorre los literales que hoy cuenta
    `count_english_errors` en `src/services/` y `src/routers/web/`, y cada uno empareja con una entrada;
  - `test_an_unknown_english_message_is_generic_with_the_original_in_detail`;
  - `test_patterns_keep_their_data_and_do_not_match_a_neighbour`;
  - `test_the_job_error_drops_the_type_prefix`;
  - `test_v1_still_answers_in_english` (una ruta `/v1` con un 4xx mantiene su `detail`).
- [ ] **2.** Verlos fallar.
- [ ] **3.** Implementar. `ENGLISH_ERRORS_BASELINE` queda vacía: la regla cambia para contar los literales en inglés
  **sin entrada en el catálogo**, con un caso sembrado.
- [ ] **4.** Correr `hatch run tests tests/test_web_messages.py tests/test_redesign_copy.py` y `hatch run tests -k "web_ or v1"`.
  Se espera PASS.

### Tarea 3: errores junto al campo (D5)

**Interfaces (Produces):**
- **El macro `ui.field_error(id, message)`:** escribe `<p id="{id}-error" class="text-sm text-danger">` con el texto.
  El campo lleva `aria-invalid="true"` y `aria-describedby="{id}-error"`.
- **Un 422 de validación:** en los formularios que lo reciben, la ruta vuelve a dibujar el formulario con el error bajo
  su campo, en lugar del aviso genérico `INVALID_FORM`. Cuáles son se busca con `RequestValidationError` y con los
  formularios que hacen `hx-post`.
  - Los formularios que no se puedan volver a dibujar se listan, con el motivo, en la entrega.
- **`INVALID_FORM`** queda solo como último recurso.

**Pasos:**
- [ ] **1.** Escribir `test_<formulario>_shows_its_error_under_the_field` para cada formulario (al menos agregar por id,
  importar un modpack, vincular un servidor y Ajustes) y verlos fallar.
- [ ] **2.** Implementar.
- [ ] **3.** Correr `hatch run tests -k "web_"`. Se espera PASS.

### Tareas 4, 5 y 6: los textos, por carpeta

Las tres siguen el mismo procedimiento, cada una en sus archivos:
- [ ] **1.** Correr `tests/test_redesign_copy.py` con las claves propias de cada excepción quitadas, y ver la lista de lo
  que falla en sus archivos.
- [ ] **2.** Arreglar cada caso por su regla:
  - el glosario;
  - el inglés visible: jerga a español, o detrás de «Ver detalle» según D16;
  - rayas y comillas;
  - mayúsculas;
  - verbos;
  - plurales y cero con `ui.count`;
  - enums por diccionario;
  - fechas con `ui.when`.
- [ ] **3.** Agregar el paso siguiente a cada estado vacío y a cada error en español de sus routers que no lo tenga. El
  inventario cuenta unos 25 estados vacíos y 8 que ya lo dan.
- [ ] **4.** Anotar cada texto cambiado en `$TMPDIR/f2-textos-<tarea>.json` con estas claves: `archivo`, `línea`,
  `antes`, `después` y `regla` (glosario, raya, verbo, nuevo…). Esa lista alimenta la tarea 7.
- [ ] **5.** Correr `hatch run tests -k "web_ or redesign"`. Se espera PASS con sus claves vacías.
  - Un test de plantilla que fije un texto viejo se actualiza al texto nuevo, citando D2 o la regla.
  - **Ningún test se borra.**

### Tarea 7: la lista para el dueño, la revisión y los documentos

- [ ] **1. La lista.** Juntar los JSON de las tareas 2 a 6 en un artifact con `db`, como el de las decisiones de F1:
  - una fila por texto, con antes y después y la regla que lo cambió;
  - los textos nuevos (mensajes del catálogo, estados vacíos, el ajuste de D16 o D17 si entra) primero;
  - cada fila con «Aprobar» o «Cambiar», y una nota.

  El dueño aprueba ahí. Las respuestas se leen con `ArtifactData` y se aplican en un commit propio.
- [ ] **2. Las capturas** de las pantallas con más texto cambiado, con el barrido. Usa MongoDB, así que se corre solo
  si el dueño lo pide.
- [ ] **3. La revisión en contexto limpio** de la rama contra la spec y contra la lista aprobada.
- [ ] **4. Los documentos:**
  - `docs/decisions.md`: D16, D17 y la aprobación de los textos;
  - el roadmap: F2 hecha y el plan de F3;
  - la entrada del registro.

## Estado

- [x] D16 · [x] D17 · [ ] Tarea 1 · [ ] Tarea 1b · [ ] Tarea 2 · [ ] Tarea 3 · [ ] Tarea 4 · [ ] Tarea 5 · [ ] Tarea 6 · [ ] Tarea 7
