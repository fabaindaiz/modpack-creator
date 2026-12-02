# Ronda visual: más color, mejores tarjetas y listas, y la barra superior en dos filas

**Pregunta** (dueño, 2026-12-02): «otra ronda de rediseño visual para añadir más colores y mejorar las tarjetas,
listas y elementos en general, sobre todo ahora que tenemos muchas más herramientas, basándote en los principios de
time-manager y HIG». Y un problema visto usando el panel: «La barra superior no se muestra entera y requiere scroll
lateral», en una laptop o ventana mediana (768 a 1100 px). Quiere dos barras: arriba «Modpack Creator», la persona y
«Salir»; debajo, las páginas. El dueño decidió que el arreglo de la barra entra en esta ronda.

**Cómo se hizo** (2026-12-02, un agente, solo lectura sobre el código; este archivo es lo único escrito):
- Se leyeron los documentos de diseño del otro proyecto del dueño (time-manager), con su permiso para citar:
  `docs/research/2026-11-11-design-standards.md`, `2026-11-14-design-round.md`, `2026-11-12-copy-guide.md`,
  `2026-11-13-owner-comments.md`, `2026-11-13-owner-observations-e2f6c58.md` y las filas de diseño de su
  `docs/decisions.md`. Las citas van en inglés, como están escritas allá; cada una dice de qué archivo sale.
- Se leyeron las HIG de Apple desde su JSON (`https://developer.apple.com/tutorials/data/design/human-interface-guidelines/<tema>.json`)
  a través de una herramienta que resume y devuelve citas. **ASSUMPTION:** las citas no se cotejaron contra el
  archivo completo; de `color` y `typography` solo se leyeron los primeros 100 000 caracteres.
- Se leyó el diseño vigente: la spec `docs/superpowers/specs/2026-11-30-rediseno-panel-design.md` (REQ-1 a REQ-23,
  D1 a D17), `2026-11-30-inventario-rediseno-panel.md`, `2026-11-30-apple-hig-panel.md`,
  `2026-12-01-hig-barra-y-tablas.md`, la sección del rediseño de `docs/roadmap.md`, `src/web/assets/app.css`,
  `src/web/templates/base.html`, `_macros.html`, `home.html` y `modpacks/list.html`.
- La barra se midió **por cálculo**, no en un navegador: ver «La barra, medida».

Nada de esto está decidido. Las decisiones van al dueño una por turno (`decision-review`), la recomendada primero.

## Lo que el dueño ya dijo en time-manager

time-manager es una app de teléfono y reloj (Compose, Material 3). Sus estándares de diseño se tradujeron, a su vez,
de un panel web del dueño (`2026-11-11-design-standards.md`: «The other project's only interface is a web panel
(Preact, Tailwind), so every rule below is translated from CSS and the web to Compose»). Por eso varios ya están en
este panel como P1 a P19. Lo **nuevo** para esta ronda es cómo el dueño usó el color en time-manager: como medida y
como marca sobre el elemento, no solo como insignia.

### Color

1. **Un tono por significado, nunca solo.** «One hue per meaning, reused everywhere: ok, warning, failure, inactive,
   information. A new status reuses one; colour is never the only cue — a label or icon goes with it.»
   (`2026-11-11-design-standards.md`). Ya es P1 y P2.
2. **El acento lejos de «información».** «The accent never shares a hue with the "information" colour, so
   "selected" and "informative" are not confused.» (ídem). Aquí el acento índigo (OKLCH 277°) y `info` (≈ 240°) son
   dos azules vecinos: hoy no chocan porque `info` casi no se usa como marca, pero cualquier color nuevo debe
   respetar esta distancia.
3. **El color mide.** Para el tiempo libre: «a continuous scale: the shade deepens with the length, with no bands;
   the text «Libre 3 h» always goes with it» (`2026-11-14-design-round.md`, A2). Y el pedido original: «distinct
   colours for the free times between activities» (`2026-11-13-owner-comments.md`, 3); «it should say **how long the
   break is and how heavy what comes after it is**» (`2026-11-13-owner-observations-e2f6c58.md`, 2026-11-14).
4. **Un borde de color marca dónde empieza el problema, sobre el elemento mismo.** «a warm edge — amber from 4 h
   busy in a row, red from 6 h — plus «Después: 5 h seguidas»; the fill keeps telling the length»
   (`2026-11-14-design-round.md`, A3), y la decisión que lo fijó: «a bar along the top edge of the activity that
   begins a heavy run […] `HEAVY` 4 dp in `warning`, `VERY_HEAVY` 6 dp in `error`», respuesta del dueño «Arriba del
   bloque» (time-manager `docs/decisions.md`, d-cb33ef-34048c). El borde es el patrón que más se traslada.
5. **Las categorías que solo organizan pueden tener su color.** «A tag without effects only organizes (name,
   colour)» (d-cb33ef-f92508); «imported events in their own colour» (d-cb33ef-80847c).
6. **Nada parpadea.** «Nothing flashes more than three times a second; an alarm holds its colour instead of
   blinking.» (`2026-11-11-design-standards.md`).

### Superficies, selección y densidad

7. **Superficies en niveles, bordes en dos grosores.** «Surfaces in levels, borders in two strengths; in dark mode
   a higher surface is lighter» (ídem). Ya es P4.
8. **Lo elegido, con varios indicios.** «A selected or expanded item shows more than one cue at once (the other
   project uses three: strong border, raised surface, side bar).» (ídem). Ya es P5; el panel usa dos.
9. **Nada salta.** «Controls keep a fixed minimum height and reserve room for transient content (a badge, a
   message), so nothing resizes or shifts when it appears.» (ídem). Ya es P7.
10. **Un hecho por vistazo.** «A glance holds one fact.» y, para un estado vacío, «one conversational sentence»:
    «Aún no tienes actividades. Crea una con +.» (`2026-11-12-copy-guide.md`). Ya es P10.
11. **Controles visuales antes que texto.** «Recurrence by visual filters (days, frequency) rather than typed text.»
    (`2026-11-13-owner-comments.md`, 2); las plantillas como «a row of chips at the top of the empty editor; one tap
    fills the form» (`2026-11-14-design-round.md`, D1).

### Navegación y acciones

12. **Reorganizar no quita nada, y un control no cambia de vista.** «Changing a control never switches the view.»
    «A reorganisation removes no feature.» (`2026-11-11-design-standards.md`). Ya son P15 y P17.
13. **Las secciones, siempre a la vista.** «On a phone, views are tabs at the bottom (the owner chose the same
    here).» (ídem).
14. **Verificar sobre lo renderizado, en una matriz.** «Layout invariants are checked on the rendered screen across a
    matrix: sizes (a small and a large phone, landscape), both languages, font scale 1.0 and 2.0, light and dark»
    (ídem). Es justo lo que no cubrió la barra: ver abajo.

### Qué se traslada a un panel web y qué no

| Principio | ¿Se traslada? | Por qué |
|---|---|---|
| 1, 2, 6, 7, 8, 9, 10, 12 | Sí, y ya están (P1 a P19) | Nacieron en un panel web |
| 3, el color como medida continua | En parte | El panel tiene pocas magnitudes continuas (días sin escanear, mods por actualizar); una escala de un solo tono con su número sirve ahí, no en estados discretos |
| 4, el borde de color sobre el elemento | Sí | Una tarjeta o fila con un estado lleva un borde del tono del estado, además de su insignia |
| 5, color propio por categoría | Con cuidado | Choca con P1 si el tono se parece a un estado; ver «Color», opción B |
| 11, controles visuales | Sí | Filtros como chips en vez de selects (auditoría, trabajos, mods) |
| 13, pestañas abajo | No | En un teléfono Android abajo; en la web, las secciones van arriba o a un lado, y en angosto ya están tras «Menú» (D9) |
| 14, la matriz | Sí, ampliada | Falta un ancho intermedio (≈ 1024 px) en el barrido |
| Objetivos de 48 dp | No | El panel usa 44 × 44 en táctil y 28 × 28 en escritorio (D6) |
| Barra de reloj, complicaciones | No | No hay superficie equivalente |

## Lo que dicen las HIG

**Color** ([color](https://developer.apple.com/design/human-interface-guidelines/color)):
- «Avoid using the same color to mean different things.» y «Use color consistently throughout your interface,
  especially when you use it to help communicate information like status or interactivity.»
- «Avoid relying solely on color to differentiate between objects, indicate interactivity, or communicate essential
  information.» «For example, you can use text labels or glyph shapes to identify objects or states.»
- Sobre el vidrio y el fondo, color con mesura: «If you apply color, reserve it for elements that truly benefit from
  emphasis, such as status indicators or primary actions.» «Refrain from adding color to the background of multiple
  controls.»
- «Use background color when you have something to communicate, rather than as a solely visual flourish.» (watchOS)
- El acento de macOS colorea «buttons, selection highlighting, and sidebar icons»; y «a fixed-color sidebar icon uses
  a specific color to provide meaning», por eso el sistema no lo cambia. «Consider choosing a limited color palette
  that coordinates with your app logo.» (tvOS)
- «Make sure all your app's colors work well in light, dark, and increased contrast contexts.»

**Modo oscuro** ([dark-mode](https://developer.apple.com/design/human-interface-guidelines/dark-mode)):
- «Avoid offering an app-specific appearance setting.»
- Fondos base y elevados: «the elevated colors are brighter, making foreground interfaces appear to advance.»
- «At a minimum, make sure the contrast ratio between colors is no lower than 4.5:1.» «strive for a contrast ratio
  of 7:1, especially in small text.»

**Layout** ([layout](https://developer.apple.com/design/human-interface-guidelines/layout)):
- «Group related items to clearly express related information or functions.» «you might use negative space,
  container shapes, or separator lines».
- «Use progressive disclosure to make layouts cleaner and easier to interact with.»
- «Don't change your app's functionality based on the space it occupies. However, you can change the amount of
  functionality that's visible onscreen as the amount of space changes.»

**Cajas** ([boxes](https://developer.apple.com/design/human-interface-guidelines/boxes)), lo más cercano a una
tarjeta:
- «A box creates a visually distinct group of logically related information and components.»
- «Prefer keeping a box relatively small in comparison with its containing view.»
- «adding nested boxes to define subgroups can make your interface feel busy and constrained.»
- «Provide a succinct introductory title if it helps clarify the box's contents.» con mayúscula de oración.

**Listas y tablas** ([lists-and-tables](https://developer.apple.com/design/human-interface-guidelines/lists-and-tables)):
- «Keep item text succinct so row content is comfortable to read.»
- «Use descriptive column headings in a multicolumn table.» con sustantivos y sin punto final. (Las HIG piden
  mayúsculas de título en inglés; en castellano, D12 dice inicial sola.)
- «Consider using alternating row colors in a multicolumn table.» «Alternating colors can help people track row
  values across columns, especially in a wide table.»
- «Provide appropriate feedback when people select a list item.»; una tabla que lleva a un detalle resalta la fila
  elegida de forma persistente.
- «If you need to let people drill into a list or table row's subviews, use a disclosure indicator».

**Navegación** ([sidebars](https://developer.apple.com/design/human-interface-guidelines/sidebars),
[tab-bars](https://developer.apple.com/design/human-interface-guidelines/tab-bars),
[toolbars](https://developer.apple.com/design/human-interface-guidelines/toolbars)):
- Barra lateral: «A sidebar requires a large amount of vertical and horizontal space. When space is limited […] a
  more compact control such as a tab bar may provide a better navigation experience.» «Consider using familiar
  symbols to represent items in the sidebar.» «Make sure any sidebar icon colors you choose serve a clear purpose.»
- Pestañas: «Use a tab bar to support navigation, not to provide actions.» «Avoid overflow tabs.» «The More tab makes
  it harder for people to reach and notice content on tabs that are hidden». «Include tab labels to help with
  navigation.» «Use single words whenever possible.» «Don't disable or hide tab bar buttons, even when their content
  is unavailable.» «If a section is empty, explain why its content is unavailable.» «Reserve badges for critical
  information».
- Barra de herramientas: «define which items move to the overflow menu as the toolbar becomes narrower.» «avoid
  layouts that cause toolbar items to overflow by default.» «Minimize the number of groups. […] aim for a maximum of
  three.» El borde final guarda «important items that need to remain available».

**Botones** ([buttons](https://developer.apple.com/design/human-interface-guidelines/buttons)):
- «Use style — not size — to visually distinguish the preferred choice among multiple options.»
- «Keep the number of prominent buttons to one or two per view.»
- «Don't assign the primary role to a button that performs a destructive action, even if that action is the most
  likely choice.»
- «Always include a press state for a custom button.» «Without a press state, a button can feel unresponsive».
- «Configure a button to display an activity indicator when you need to provide feedback about an action that
  doesn't instantly complete.»

**Tipografía** ([typography](https://developer.apple.com/design/human-interface-guidelines/typography)):
- «Adjust font weight, size, and color as needed to emphasize important information and help people visualize
  hierarchy.»
- «Reduce the number of columns when the font size increases to avoid truncation and enhance readability.»

**Accesibilidad** ([accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility)):
- «Offer visual indicators, like distinct shapes or icons, in addition to color to help people perceive differences
  in function and changes in state.»
- Contraste: 4,5:1 hasta 17 pt; 3:1 desde 18 pt o en negrita.
- «Ideally, give people the option to enlarge text by at least 200 percent».
- «add about 12 points of padding around elements that include a bezel».

## La barra, medida

**No hay contexto cerca de 1024 px.** `probe_args` (`scripts/visual_sweep.py:2310`) solo acepta los nombres de
`REDESIGN_CONTEXTS` (`:1332`), todos a 360 o a 1280 px. Por eso no se corrió `./scripts/visual-probe.sh`. Se intentó
medir los textos con el Chromium de Playwright desde el sandbox, y el sandbox lo impidió (`bootstrap_check_in …
Permission denied`). El cálculo sale del CSS y de las anchuras de Inter. **ASSUMPTION:** anchuras de Inter de
memoria, ± 5 %.

**Cómo está hecha** (`src/web/templates/base.html:39-91`): entre `sm:` (640) y `2xl:` (1536), las secciones ya
están en una segunda fila (`order-last w-full`). Esa fila usa `overflow-x-auto` (`:44`) y `whitespace-nowrap`
(`:45`), así que **no se parte: se desplaza de lado**. Desde 1536 px va en la misma fila que el nombre.

**Cuánto mide la fila de secciones**, con cuerpo de 15 px y Inter `font-medium`:

| Parte | Cálculo | px |
|---|---|---|
| Fijo por enlace | `px-2.5` (10 + 10) + ícono 16 + `gap-1.5` 6 | 42 × 7 = 294 |
| Separación | `gap-2`, 8 × 6 | 48 |
| Textos | «Tablero» ≈ 55, «Modpacks» ≈ 74, «Servidores» ≈ 77, «Conocimiento» ≈ 100, «Trabajos» ≈ 62, «Auditoría» ≈ 66, «Cómo funciona» ≈ 110 | ≈ 545 |
| **Total** | | **≈ 890 (850 a 930)** |

**Cuánto lugar tiene:** el contenedor es `max-w-7xl px-6` y la fila `-mx-1`, así que el ancho es el de la ventana
menos 40 px (y menos unos 15 px más donde la barra de desplazamiento ocupa lugar: Windows, Linux, o macOS con «mostrar
siempre»).

**Resultado:**
- **Se desplaza de lado bajo unos 930 px de ventana** (entre 890 y 985, según las anchuras reales y la barra de
  desplazamiento).
- A 768 px caben ≈ 728 px de 890: quedan ocultos unos 160 px, casi «Auditoría» y todo «Cómo funciona».
- A 1024 px, con el zoom al 100 % y la letra por defecto, cabría con ≈ 100 px de sobra. Que el dueño lo viera hasta
  1100 px se explica si la ventana tiene zoom o letra más grande: todo está en `rem`, así que la fila crece con la
  letra del navegador. Con zoom al 110 % hacen falta ≈ 1020 px; con la letra «Grande» de Chrome (20 px) hacen falta
  ≈ 1110 px. **No verificado**: falta saber el zoom y la letra del dueño.
- La primera fila (nombre, trabajos, persona, rol, «Salir») no se desplaza: se parte (`sm:flex-wrap`, `:59`).

**Por qué ninguna validación lo vio:**
- El barrido mide el desborde de la página (`document.documentElement.scrollWidth - clientWidth`,
  `visual_sweep.py:1914`). Una caja con `overflow-x-auto` desborda **dentro de sí misma** y la página no crece.
- REQ-22 dice «a 768 la fila de secciones cabe», pero ningún chequeo lo mide: `scripts/visual_sweep.py` no busca el
  `nav` de «Secciones» en ningún lado. Según el cálculo, la afirmación de la spec es falsa a 768.
- Los contextos de la ronda son 360 y 1280; 768 solo está en el barrido viejo (`WIDTHS`, `:50`), que captura pero no
  mide la fila.

## Dónde se queda corto el panel hoy

**Color**
- El color vive casi solo en insignias de 13 px y en un ícono de 16 px. Las tarjetas son todas iguales
  (`rounded-xl border border-line bg-raised`, escrito a mano 49 veces en las plantillas). Una tarjeta «Desviado» o un
  trabajo «Falló» se distinguen de uno sano solo por la insignia.
- En el tablero, falla y aviso usan el mismo ícono (`triangle-alert`) y solo los separa el color
  (`home.html:13-18`). El inventario ya lo había señalado (punto 7) y sigue igual: incumple P2 y la cita de
  accesibilidad («distinct shapes or icons»).
- El acento índigo aparece en el botón principal, los enlaces, la marca del nombre y la sección actual; ningún
  encabezado de sección ni estado vacío usa color.
- El sprite tiene 24 íconos (`src/web/assets/icons.txt`): no hay uno para «falló» distinto de «aviso», ni para
  «información», ni para cada tipo de cosa (build, mod, nota).

**Tarjetas**
- No hay macro de tarjeta con encabezado: cada página arma la suya. El título va fuera (`ui.section`), así que la
  caja no dice qué contiene.
- Las tarjetas de «Necesita atención» (`home.html:29-41`) son iguales en forma para las cuatro gravedades.
- Las sombras se usan a mano y sin regla (`shadow-xs` 12, `shadow-sm` 5, `shadow-xl` 12, `shadow-lg` 1).

**Listas y tablas**
- Encabezados en mayúsculas por CSS (`uppercase`, `_macros.html:160` y `:390`), contra D12. La regla los cuenta en su
  lista de excepciones (`tests/test_redesign_copy.py:379`), pero sigue pendiente.
- Las tablas anchas (auditoría, trabajos) no alternan el fondo de las filas.
- El indicador de las tarjetas que se abren es un carácter «▸» (`_macros.html:412`), no un ícono.
- Una fila elegida o abierta solo cambia el fondo al pasar el puntero (`hover:bg-tint`).

**Botones**
- Cuatro estilos (`_macros.html:8-13`): principal, secundario, peligro y fantasma. Falta un estilo intermedio con
  color que no sea «principal»: hoy, para dar color, hay que gastar uno de los dos principales de REQ-14.
- Ningún estado presionado (`active:`) en todo el panel, contra «Always include a press state».

**La barra**
- La fila de secciones se desplaza de lado entre 640 y unos 930 px (arriba), y la sección actual se marca con borde
  inferior y fondo `subtle`, que en oscuro casi no se ve (el inventario lo dijo de la versión anterior).

**Estados vacíos**
- Una oración gris en una caja (`home.html:75`, `:124`; `servers/list.html:9`; `knowledge/list.html:56`); algunos sin
  paso siguiente como botón («No hay problemas en la resolución vigente.»).

## Propuestas, por elemento

Costo: **S** es una tanda de una sesión corta; **M**, una sesión; **L**, más de una. Cada propuesta dice qué REQ
toca. La recomendada va primero.

### 1. La barra superior

**1A (recomendada): dos barras desde `sm:` hasta cualquier ancho, y la segunda se parte en vez de desplazarse.**
- Arriba: la marca, los trabajos en curso, la persona (abre «Ajustes»), el rol y «Salir».
- Debajo, en una banda propia de fondo `surface` con borde inferior: las siete secciones, con `flex-wrap` en vez de
  `overflow-x-auto`. Donde no caben en una línea (bajo unos 930 px, o con la letra grande), pasan a dos líneas. Nunca
  se esconden ni se desplazan.
- Desde 1536 px deja de haber una sola fila: siempre dos barras, como pidió el dueño.
- La sección actual con tres indicios: borde inferior de 2 px en acento, fondo `accent-soft` y texto `accent-ink`
  seminegrita (P5, y la cita de time-manager de tres indicios).
- Ejemplo a 768 px: «Tablero · Modpacks · Servidores · Conocimiento · Trabajos» en la primera línea, «Auditoría ·
  Cómo funciona» en la segunda.
- Costo **S**. Cumple REQ-22 de verdad y REQ-23 (texto al 200 %: se parte). Cambia el texto de REQ-22 («a 768 la
  fila de secciones cabe» pasa a «a ningún ancho la fila de secciones se desplaza de lado») y suma una medida al
  barrido: `scrollWidth <= clientWidth` del `nav` de «Secciones», y un contexto nuevo `light-desktop-1024`
  (`REDESIGN_CONTEXTS` y sus claves en `SWEEP_KNOWN`).

**1B: dos barras, y la segunda se compacta por tramos.** Bajo 1024 px los enlaces pierden el ícono (≈ 150 px menos);
bajo 768, el relleno baja a 8 px. Una sola línea a 768 con la letra por defecto, al límite (≈ 730 de 728). Con texto
grande no alcanza, así que igual necesita el `flex-wrap` de 1A como red. Costo **S**. Más frágil: cada sección nueva
la rompe.

**1C: dos barras, y lo menos usado bajo «Más».** «Tablero, Modpacks, Servidores, Trabajos» siempre, y «Conocimiento,
Auditoría, Cómo funciona» tras un `<details>` «Más» bajo 1024 px. Una línea siempre. Costo **S**. Las HIG lo
desaconsejan («Avoid overflow tabs», «The More tab makes it harder […] to reach and notice content»), y esconde
funciones al cambiar el ancho (P17, en su espíritu).

**1D: barra lateral desde `lg:` (1024).** Las siete secciones en una columna fija a la izquierda, con íconos; la
barra superior queda solo con la marca, la persona y «Salir». Las HIG la piden para muchas secciones y en ventanas
anchas. Costo **M**: cambia el ancho útil de todas las páginas y el barrido de las cinco pantallas densas. No es lo
que pidió el dueño (dos barras).

**1E: llevar «Menú» (D9) hasta 1024 px.** Bajo 1024 las secciones van tras el botón. Costo **S**. Esconde la
navegación en una laptop, justo donde el dueño trabaja.

### 2. Color

La rueda ya tiene cinco tonos ocupados: índigo (acento), verde (ok), ámbar (aviso), rojo (falla) y celeste
(información). Por eso la propuesta recomendada agrega color **sin agregar significados**: usa más los tonos que ya
existen, en más lugares y con más superficie.

**2A (recomendada): el color con significado, más presente.**
- **Borde de estado:** una tarjeta o fila con un estado lleva un borde izquierdo de 3 px en el tono de ese estado,
  además de su insignia. Es el «warm edge» del dueño en time-manager, sobre el elemento mismo. Ejemplo: en el
  tablero, el servidor «Desviado» con borde ámbar; un trabajo «Falló», rojo; «Coincide», sin borde (lo sano no
  grita).
- **Íconos en chip:** el ícono de cada sección y de cada encabezado de tarjeta, dentro de un cuadrado de 28 px en
  `accent-soft` con el ícono en `accent-ink`. Ejemplo: «Servidores» con el ícono `server` en un chip índigo claro.
- **Mosaicos de conteo en el tablero:** «2 fallas · 3 avisos · 5 al día», cada uno con su fondo `-soft`, su ícono y
  su número.
- Costo **M**. Cumple REQ-1 a REQ-3 sin cambiarlos: son tokens que ya existen, medidos a 3:1 como elementos que no
  son texto. La regla nueva de test: un borde de estado siempre va con una insignia o un texto del mismo estado
  (P2).

**2B: además, un color de identidad por tipo de cosa.** Modpack, servidor, trabajo y conocimiento, cada uno con su
tono, solo en su ícono en chip, nunca en texto ni en insignias. Es el «own colour» de las etiquetas y de los eventos
importados de time-manager, y el «fixed-color sidebar icon» de las HIG. Ejemplo: modpack violeta, servidor
verde azulado. Costo **M**, más dos familias de tokens medidas en claro, oscuro y más contraste. **Cambia REQ-1**:
suma una categoría «identidad» que no es estado. Riesgo: quedan pocos tonos libres; el violeta está a unos 30° del
índigo y el verde azulado entre el verde y el celeste, así que se confunden con el acento o con un estado. Las HIG:
«Make sure any sidebar icon colors you choose serve a clear purpose.»

**2C: colores por loader o por canal.** Fabric, Forge, NeoForge y Quilt, o release, beta y alpha, cada uno con su
color. Costo **S**. **Cambia REQ-1** y choca de frente: Modrinth pinta release, beta y alpha en verde, naranja y
rojo, los mismos tonos que ok, aviso y falla aquí. No recomendada.

**2D: más temas de acento en «Ajustes».** Ya está en el roadmap («más esquemas de color»), y cada tema lleva el ✓ de
REQ-1 si comparte tono con un estado. Costo **S** por tema. Agrega color a elección de cada quien, no al panel por
defecto. Compatible con cualquiera de las anteriores.

### 3. Tarjetas

**3A (recomendada): un macro de tarjeta con encabezado.** `ui.panel(title, icon, tone=None, count=None)` con:
- un encabezado propio (ícono en chip, título de 2 a 5 palabras, conteo, acciones a la derecha);
- el cuerpo;
- un pie opcional (el «Ver todos…»);
- el borde de estado de 2A cuando lleva `tone`.

Reemplaza las 49 cajas escritas a mano, con un test que no deje volver a escribirlas fuera del macro (al estilo de
`LAYERING_BASELINE`, con una lista que solo se achica). Las HIG: «Provide a succinct introductory title», sin
anidar cajas.
- Ejemplo: «Servidores · 3» con el ícono `server`, y el enlace «Ver todos» en el pie.
- Costo **M** el macro y su test; **L** pasar las 49 cajas, mejor por tandas, junto a F4.
- Cumple REQ-10 (vistazo de 2 a 5 palabras) y REQ-17.

**3B: sombra y niveles.** En claro, la tarjeta lleva `shadow-xs` y el fondo de la página es `surface`; en oscuro, sin
sombra y más clara (`raised`), como ya pide REQ-4. Una sola regla de sombras: `xs` las tarjetas, `xl` los diálogos.
Costo **S**. Sin cambio de REQ.

**3C: tarjetas de atención por gravedad.** Las cuatro gravedades de `home.html:13-18` con ícono propio (falla
`octagon-x` o `circle-x`, aviso `triangle-alert`, información `info`, el resto `circle`), borde de estado y la
palabra de la gravedad. Costo **S**, más tres íconos de Lucide en el sprite. Arregla el punto 7 del inventario (P2).

### 4. Listas y tablas

**4A (recomendada): encabezados y filas más legibles.**
- Encabezados con inicial mayúscula, sin `uppercase` (D12), en `ink-soft` seminegrita. Vacía esa parte de la lista de
  excepciones.
- Filas alternadas solo en las tablas anchas de muchas columnas (auditoría, trabajos), como dicen las HIG; las
  demás, con separador.
- El «▸» pasa a un ícono `chevron-right` que gira al abrir (con movimiento reducido, sin giro).
- La fila abierta con dos indicios: fondo `tint` y borde izquierdo de acento.
- Costo **S**. Cumple REQ-5 y D12.

**4B: un ícono al inicio de cada fila.** El loader del modpack, el estado del servidor o el tipo de trabajo, en un
chip de 24 px. Ayuda a escanear y agrega color con significado. Costo **S** si se combina con 2A. Más ancho por
fila: a 360 px quita espacio al nombre.

**4C: listas que se apilan por su ancho, no por la ventana.** Las consultas de contenedor de Tailwind (`@container`)
en vez de `sm:`, como ya anotó el roadmap para F5 (el tablero desborda 88 px con texto al 200 %). Las HIG: «Reduce
the number of columns when the font size increases». Costo **M**. Arregla REQ-23 donde hoy falla.

### 5. Insignias y estados

**5A (recomendada): forma por categoría, ícono por estado.**
- **Estado** (ok, aviso, falla, información, en curso): píldora con ícono propio y fondo `-soft`. Ejemplo: «✓
  Coincide», «⚠ Desviado», «✕ Falló», «● En curso».
- **Dato** (loader, versión, canal): rectángulo de esquinas chicas, neutro, sin anillo.
- **Marca del panel** (recomendado, en uso): contorno en acento, sin relleno.
- Ejemplo de fila: «Fabric» (dato) · «#12 recomendado» (marca) · «✓ Coincide» (estado).
- Costo **S** más cuatro íconos. Cumple REQ-2 con forma e ícono, no solo con color (HIG: «text labels or glyph
  shapes»). Hoy el ✓ solo aparece en el tema verde (`_macros.html:117-121`); con 5A va siempre, y la excepción del
  tema verde de REQ-1 se vuelve la regla. **Cambia la letra de REQ-2** (de «texto o ícono» a «ícono propio por
  estado»).

**5B: «En curso» con un punto que no parpadea.** Un trabajo que corre lleva un punto lleno en `info`, sin animación
(time-manager: «holds its colour instead of blinking»). Costo **S**.

### 6. Botones

**6A (recomendada): un estilo «tintado» y el estado presionado.**
- Un quinto estilo, `tinted`: fondo `accent-soft`, texto `accent-ink`, sin anillo. Para acciones frecuentes que
  merecen color pero no son la principal («Buscar actualizaciones», «Escanear»). Ejemplo, en la página de un
  servidor: «Instalar build…» secundario rojo, «Simular instalación» principal, «Escanear» tintado.
- `active:` en los cuatro estilos de hoy y en el nuevo: un paso más oscuro, o `scale-[.98]` fuera de movimiento
  reducido.
- Costo **S**. REQ-14 cuenta solo los «principales»; hace falta decir que el tintado no cuenta como destacado. Si el
  dueño quiere que cuente, **cambia REQ-14**.

**6B: solo el estado presionado.** Sin estilo nuevo. Costo **S**. No agrega color.

### 7. Estados vacíos

**7A (recomendada): ícono, una oración y el paso siguiente como botón.**
- Ejemplo: el chip con el ícono `server`, «Todavía no hay servidores.» y el botón «Agregar del panel».
- Lo sano también se ve: «Todo en orden» con el chip verde y la hora de la última búsqueda, como hoy, pero dentro
  del macro de 3A.
- Un macro `ui.empty(icon, text, action)` en vez de las oraciones grises sueltas, con un test: todo vacío lleva un
  paso siguiente, salvo una lista corta de excepciones.
- Costo **S**. Cumple REQ-10 («una oración con el paso siguiente») y la cita de las pestañas («If a section is empty,
  explain why»). Los textos nuevos van a la lista del dueño.

## Cómo encaja con las fases

- F2 (lenguaje) está en curso en `design/f2-lenguaje`. F3 (interacciones) ya tiene el progreso dentro del botón y
  el alto fijo; F4 (densidad) rediseña las cinco pantallas densas sobre bocetos.
- Esta ronda usa piezas que F4 necesita (tarjeta, insignias, estados vacíos). Hacerla **antes de F4** evita
  rediseñar dos veces las mismas pantallas.
- La barra (1A) es chica y se puede adelantar sola.

## Decisiones abiertas para el dueño

Una por turno, con `decision-review`. La recomendada va primero en cada una.

1. **La barra:** 1A (dos barras siempre; la de secciones se parte en dos líneas cuando no cabe), 1B, 1C, 1D o 1E.
2. **Desde 1536 px:** siempre dos barras (recomendado: lo mismo a todo ancho), o una sola fila como hoy.
3. **Qué medir:** sumar al barrido el contexto `light-desktop-1024` y la medida «la fila de secciones no se desplaza»
   (recomendado), o solo mirar la captura de 768.
4. **El color:** 2A (los tonos de hoy, en más lugares) sola (recomendado), 2A + 2B (identidad por tipo, cambia
   REQ-1), 2C (no recomendada), y 2D aparte, compatible con todas.
5. **La tarjeta:** el macro con encabezado de 3A, pasado por tandas junto a F4 (recomendado), o pasar las 49 cajas de
   una vez.
6. **Las insignias:** forma por categoría e ícono por estado (5A, recomendado; cambia la letra de REQ-2), o solo el
   ícono de falla distinto en el tablero (3C).
7. **El botón tintado:** sí, y no cuenta como destacado en REQ-14 (recomendado); sí, y cuenta; o no (6B).
8. **Filas alternadas:** solo en las tablas anchas (recomendado), en todas, o en ninguna.
9. **Cuándo:** la barra primero, en una rama chica apenas F2 llegue a `main`, y el resto como una fase visual antes de
   F4 (recomendado); todo junto antes de F4; o todo dentro de F4.

Antes de construir, las capturas en un artifact con bocetos de 2A, 3A y 5A en claro y oscuro, como se hizo el
2026-12-01 con el tema verde.

## Lo que queda sin verificar

- **La barra no se midió en un navegador.** No hay contexto cerca de 1024 en la sonda, y el sandbox impidió abrir
  Chromium. Las anchuras de Inter son de memoria (**ASSUMPTION**, ± 5 %). El umbral real puede estar entre 890 y
  985 px.
- **El zoom y la letra del navegador del dueño:** explicarían por qué lo vio hasta 1100 px. No se sabe.
- **Las citas de las HIG** se leyeron con una herramienta que resume; de `color` y `typography` solo la primera
  mitad. Varias citas de `color` son de las secciones de vidrio (Liquid Glass), watchOS y tvOS, no de una regla
  general para la web.
- **Ningún contraste de lo propuesto está medido**: los bordes de estado y los chips se miden contra REQ-3 al
  construirse, con la matriz de `tests/test_redesign_visual.py`.
- **Los tonos libres para 2B** (violeta y verde azulado) son una estimación de distancia de tono en OKLCH, no una
  prueba con personas daltónicas.
- **Cómo se ven** las propuestas: solo un boceto o el barrido lo dicen; nada de esto se renderizó.
