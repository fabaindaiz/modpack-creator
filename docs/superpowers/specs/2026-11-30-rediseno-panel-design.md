# Ronda de rediseño del panel: visual, textos e interacciones

**Estado:** decidida, 2026-11-30, rama `design/ronda-rediseno`. El dueño respondió las decisiones una por turno
(d-7985ee-2b9e31); las del agente están en d-7985ee-9352c3. Solo D11 queda para F4. **Fuentes:**
- `docs/research/2026-11-30-apple-hig-panel.md`: las HIG de Apple, leídas de la fuente;
- `docs/research/2026-11-30-inventario-rediseno-panel.md`: el panel hoy, con evidencia;
- los estándares de diseño y la guía de textos que el dueño sigue en otro proyecto, resumidos en los principios (P1 a P19, en «Requirements»).

**Formato:** la spec sigue el formato opcional del bundle (`.agents/method/templates/spec.md`, convertida el
2026-12-02 por elección del dueño). Los encabezados de sección y las palabras clave que lee `bundle.py spec`
(*shall*, `Decided in:`, `Scenario:`, WHEN, THEN) quedan en inglés; el resto, en castellano (`.agents/carrier.toml`,
`adapted`). Cada principio Pn es el requisito REQ-n; REQ-20 a REQ-22 son decisiones del dueño que ningún principio
nombra, y REQ-23 (texto al 200 %) es una respuesta del dueño del 2026-12-02.

## Summary

El dueño pidió una ronda de rediseño «con las nuevas informaciones» (los estándares y la guía de textos de su otro
proyecto) y las HIG de Apple, y un roadmap de lo visual y de las interfaces con sus validaciones. Del otro proyecto
viene también la medida de éxito: **el riesgo que más le pesa es que la herramienta sea complicada**, así que cada
superficie debe leerse de un vistazo y no como un formulario.

## For a newcomer

La spec usa tres series de nombres:
- **P1 a P19, los principios** (lo que la ronda adopta), agrupados en color, contraste y accesibilidad, textos y
  acciones; cada uno es un requisito (REQ-1 a REQ-19).
- **D1 a D17, las decisiones del dueño**, en la tabla de «Constraints»; D2 es el glosario del panel.
- **F0 a F5, las fases**, en «Scope and non-goals»: cada una es una rama y un plan propio.

**Un ejemplo** (el dueño, d-7985ee-661782): se quita un mod y, en vez de una confirmación, su sección muestra «Se
quitó sodium. [Deshacer]» (REQ-13, REQ-21).

## Goal and users

**Objetivos**
- Que el panel cumpla P1 a P18.
- Que cada principio que se pueda verificar sin persona tenga un test.
- Que las cinco pantallas más densas se lean de un vistazo.

**Lo que la haría fracasar aunque funcione**
- Un panel más lindo pero con más pasos.
- Funciones escondidas al reorganizar.
- Textos cambiados sin que el dueño los vea.
- Una regla nueva sin test, que vuelve a romperse en la próxima tanda.

**Usuarios** (el dueño, d-7985ee-661782): el dueño, los editores y los operadores, como los definen los roles de
OIDC; el dueño decide los casos ambiguos.

## Scope and non-goals

**No objetivos**
- No hay una identidad nueva: la familia Modrinth de d-7985ee-8763b7 queda, salvo el acento, que pasa a índigo
  (D1).
- No cambia el stack (htmx, Tailwind, Inter, Lucide) ni entran recursos de Apple (licencia).
- No hay funciones nuevas, salvo Cancelar escaneos, importaciones y búsquedas (D10) y deshacer (D4).

### Enfoques

- **A. Por capas, de abajo hacia arriba** (recomendado): fundamentos visuales, después lenguaje, después
  interacciones y al final la densidad de cada pantalla. Cada capa arregla todo el panel de una vez y deja su test.
  Las pantallas densas se rediseñan al final, sobre bases ya sanas. Su costo es que el dueño ve el cambio grande
  recién en la última fase.
- **B. Pantalla por pantalla:** el modpack primero, después el servidor, y así. Se ve antes un resultado completo,
  pero los arreglos de capa (contraste, términos, confirmaciones) se repiten en cada pantalla, y una pantalla nueva
  hereda lo viejo.
- **C. Un sistema de diseño nuevo de una vez:** tokens, componentes y textos rehechos juntos. Es lo más coherente,
  pero toca casi todos los archivos en una rama larga, sin entregas intermedias, y choca con «una reorganización no
  quita funciones», que se verifica mal en un cambio así.

El dueño eligió A (D14).

### Fases (el roadmap de esta ronda)

Cada fase es una rama y un plan propio, con sus tests antes del código. Termina con el gate, el barrido visual en
360, 768 y 1280 px en claro y oscuro, y una revisión en contexto limpio. Las capturas van al dueño.

**F0. Validaciones primero** (no cambia nada visible). Los tests estáticos de la sección «Validaciones», cada uno
con su lista de excepciones de hoy, al estilo de `LAYERING_BASELINE`: el test pasa con lo que ya existe y falla con
cualquier violación nueva, y cada fase vacía su parte de la lista. También el barrido ampliado: medir objetivos,
foco, corrimiento al cargar, movimiento reducido, colores forzados y texto al 200 %. No necesita MongoDB.

**F1. Fundamentos visuales** (P1 a P8):
- contraste del destructivo en oscuro, de los bordes de controles y del foco;
- `faint` fuera del texto;
- dos grosores de borde en oscuro;
- reducir movimiento y más contraste;
- un estilo de foco único;
- dos indicios para la sección actual del menú;
- objetivos de 44 (D6);
- alto fijo y lugar reservado para los indicadores;
- tamaños de texto y jerarquía (D7);
- elipsis en el medio para las versiones;
- el color de acento frente a «ok» (D1).

**F2. Lenguaje** (P9 a P12):
- el glosario (D2) aplicado en todo el panel;
- los mensajes de servicios traducidos y con paso siguiente;
- el error de un trabajo legible;
- sin ids ni enums crudos;
- sin rayas;
- el cero, los plurales y las fechas (D3);
- etiquetas con un estilo de mayúsculas (D12);
- errores de validación junto al campo (D5).

Cada texto nuevo o cambiado va en una lista para el dueño antes de mezclarse.

**F3. Interacciones** (P13 a P16):
- los tres grupos de D4 y P18: deshacer en las locales, diálogo propio y deshacer en las globales, el camino de vuelta
  en el resultado de las del servidor; ningún `hx-confirm` nativo;
- la jerarquía de botones (D13);
- avisos junto a lo que describen (D5);
- motivos de deshabilitado visibles;
- ajustes con recomendación;
- el progreso en un lugar y con descripción;
- Cancelar escaneos, importaciones y búsquedas (D10).

**F4. Densidad**: la página del modpack, la del servidor, el diálogo de decidir un build, la auditoría y «Marcar
como sospechoso» (D11). Cada una pasa por un user-walk y por bocetos que el dueño elige antes de construirse; un
hecho por vistazo y divulgación progresiva, sin quitar funciones (P17).

**F5. Navegación angosta**: lo que resulte de F4 (el menú angosto, D9, pasó a F1: aparece bajo 640 px; a 768 la fila de secciones cabe).

## Requirements

**Color**

### REQ-1 · P1 Un color por significado

El panel shall cumplir P1: un color por significado (ok, aviso, falla, información, inactivo), siempre el mismo; el
acento no comparte color con ningún estado. El tema verde opcional de Ajustes (d-7985ee-21c25a) comparte el tono de
«ok»: ya no es una excepción, porque desde la ronda visual todo estado lleva su ícono en todos los temas (REQ-2). Los
temas violeta y fucsia quedan a 30° o más de todo estado (d-7985ee-2e2be0).

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D1), d-7985ee-21c25a

- Scenario: WHEN el panel pinta el acento y un estado «ok» en el tema predeterminado THEN el acento es índigo, el
  verde es solo de «ok» y ningún token de estado se usa como acento (D1).

### REQ-2 · P2 Nunca el color solo

El panel shall cumplir P2: nunca el color solo; cada estado lleva un ícono propio (✓, ⚠, ✕, ●) además de su texto, en todos los temas, y las insignias tienen una forma por categoría: estado, dato y marca del panel.

Decided in: d-7985ee-4ccdff, d-7985ee-21c25a, d-7985ee-d57c08

- Scenario: WHEN el tema verde opcional de Ajustes está elegido THEN cada estado «ok» lleva un ✓ además del color.
- Scenario: WHEN una página muestra un estado en cualquier tema THEN su insignia lleva el ícono de ese estado, y un dato (loader, versión) va en un rectángulo neutro sin ícono.

**Contraste y accesibilidad**

### REQ-3 · P3 Contraste WCAG 2.2 AA

El panel shall cumplir P3: contraste WCAG 2.2 AA en claro y en oscuro: 4,5:1 para texto y 3:1 para lo que no es
texto (bordes de controles, foco). Meta de las HIG: 7:1 para texto chico en oscuro.

Decided in: d-7985ee-4ccdff, d-7985ee-9352c3

- Scenario: WHEN se calcula la matriz de contraste desde los tokens THEN el texto llega a 4,5:1 y los bordes de
  controles y el foco a 3:1, en claro y en oscuro, con transparencia compuesta y hover.

### REQ-4 · P4 Superficies en niveles

El panel shall cumplir P4: superficies en niveles y bordes en dos grosores, también en oscuro; en oscuro, una
superficie más alta es más clara.

Decided in: d-7985ee-4ccdff

- Scenario: WHEN se leen los tokens de cada tema THEN `line` es distinto de `line-soft`, y en oscuro `raised` es más
  clara que `surface`.

### REQ-5 · P5 Más de un indicio

El panel shall cumplir P5: lo elegido o abierto se marca con más de un indicio.

Decided in: d-7985ee-4ccdff, d-7985ee-21c25a

- Scenario: WHEN una sección del menú es la actual THEN se marca con dos indicios.

### REQ-6 · P6 Claro y oscuro del sistema

El panel shall cumplir P6: el claro y el oscuro siguen al sistema, sin selector propio. Ajustes elige solo el color
de acento (d-7985ee-21c25a), y los detalles técnicos y las fechas (D16, D17). Se respetan las preferencias de reducir
movimiento y de más contraste.

Decided in: d-7985ee-4ccdff, d-7985ee-21c25a, d-7985ee-8903d2 (D16, D17), d-7985ee-9352c3

- Scenario: WHEN el sistema pide reducir movimiento o más contraste THEN las preferencias están presentes y toda
  transición queda dentro de ellas; las capturas con movimiento reducido y con colores forzados lo muestran.

### REQ-7 · P7 Objetivos de toque y alto fijo

El panel shall cumplir P7: objetivos de toque de 44 × 44 en pantallas táctiles (`pointer: coarse`) y de 28 × 28 en
escritorio, donde el área crece sin agrandar lo visible (D6), y espacio entre ellos. Los controles tienen un alto fijo
y reservan lugar para lo pasajero (indicador, mensaje), así que nada salta.

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D6)

- Scenario: WHEN el barrido mide cada control interactivo a 360 px THEN mide 44 × 44 o más, con separación entre
  vecinos, y cada botón de solo ícono lleva la clase de área de toque.
- Scenario: WHEN corren los indicadores mientras la página carga THEN el corrimiento al cargar no crece, porque los
  macros de controles (botón, enlace botón, «?», cerrar aviso, selects de fila, casillas) tienen alto mínimo.

### REQ-8 · P8 Foco visible y nombre accesible

El panel shall cumplir P8: foco siempre visible y nunca tapado; cada control tiene un nombre accesible que contiene su
texto visible.

Decided in: d-7985ee-4ccdff, d-7985ee-9352c3

- Scenario: WHEN se recorre la página con Tab THEN el contorno es visible con 3:1 contra su fondo real y los avisos
  nunca lo tapan.
- Scenario: WHEN un control lleva `aria-label` THEN contiene el texto visible, y ningún `span` sin rol lo lleva.

### REQ-23 · Texto al 200 %

El panel shall mostrar todo con el texto al 200 % sin que nada se corte ni desborde.

Decided in: d-7985ee-661782

- Scenario: WHEN el barrido pone el texto al 200 % THEN ninguna página se corta ni desborda.

**Textos**

### REQ-9 · P9 Un término por idea

El panel shall cumplir P9: un término por idea, en un glosario del panel. Nada de jerga ni de inglés en lo visible;
los mensajes en inglés de los servicios se traducen antes de mostrarse.

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D2), d-7985ee-9352c3, d-7985ee-74424b

- Scenario: WHEN una página muestra un término de una familia del glosario (D2) THEN no aparece a la vez el otro
  término de esa familia.
- Scenario: WHEN un servicio o una ruta responde un 4xx THEN el panel lo muestra en español, sin palabras de la lista
  de inglés prohibido, y las etiquetas salen de un diccionario, nunca de un enum crudo.

### REQ-10 · P10 Registro por superficie

El panel shall cumplir P10, el registro por superficie:
- vistazo (etiqueta, título de tarjeta): de 2 a 5 palabras;
- etiqueta de campo: un sustantivo;
- explicación o estado vacío: una oración con el paso siguiente;
- error: qué pasó y qué hacer, sin culpa, junto a lo que lo causó.

Un error traducido dice lo mismo que el original, sin agregar pasos (d-7985ee-74424b, que enmienda el «paso
siguiente» de P10 para los errores traducidos).

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D5), d-7985ee-74424b, d-7985ee-661782

- Scenario: WHEN un formulario rechaza un campo THEN el error dice qué pasó y qué hacer, sin culpa, bajo ese campo.

### REQ-11 · P11 Forma de los verbos y mayúsculas

El panel shall cumplir P11: botones y enlaces en infinitivo («Crear build»); explicaciones, ayudas y estados vacíos
en imperativo tuteado («Crea uno desde la lista de mods»), sin mezclar los dos en una misma superficie (D15).
Mayúscula solo al inicio, también en insignias y encabezados de tabla (D12), sin rayas, comillas «».

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D15, D12)

- Scenario: WHEN se renderiza un botón THEN no lleva ningún imperativo de la lista conocida (D15), y ni lo visible ni
  los mensajes llevan rayas ni comillas rectas.

### REQ-12 · P12 El cero, los plurales y las medidas

El panel shall cumplir P12: el cero tiene su palabra, los plurales salen de un solo helper y las medidas van
humanizadas (fechas, duraciones, tamaños).

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D3), d-7985ee-9352c3

- Scenario: WHEN el panel muestra una fecha, una duración o un conteo THEN pasa por un solo filtro y un solo helper
  de plurales (toda fecha por `ui.when`, D3), sin «0» crudo.

**Acciones**

### REQ-13 · P13 Deshacer en vez de confirmar

El panel shall cumplir P13: deshacer en vez de confirmar lo que se puede deshacer. Se confirma solo lo poco común e
irreversible, con un verbo específico y «Cancelar». Una acción peligrosa sigue siendo una sugerencia que se confirma
(d-7985ee-56a529, no cambia).

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D4), d-7985ee-56a529

- Scenario: WHEN se quita un mod, se suelta una fijación o se quita una regla de reemplazo (las locales de D4) THEN no
  hay confirmación y se ofrece deshacer; «Crear build» deja de confirmar, y no entra ningún `hx-confirm` nuevo.

### REQ-14 · P14 Uno o dos botones destacados

El panel shall cumplir P14: uno o dos botones destacados por vista; un botón tintado cuenta como destacado. El
destructivo nunca es el más destacado en reposo. Los botones empiezan con un verbo.

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D13), d-7985ee-17848a

- Scenario: WHEN una página se renderiza con datos de ejemplo THEN tiene como mucho dos botones principales, cada
  botón empieza con un verbo de una lista, y ningún `danger` va relleno fuera de un diálogo.
- Scenario: WHEN se ofrece instalar un build THEN «Simular instalación» es el principal (índigo), «Instalar build…» es
  secundario con texto rojo, el rojo relleno solo va en el botón final del diálogo y Enter en el campo del nombre no
  instala (D13).

### REQ-15 · P15 Motivo, vista y recomendación

El panel shall cumplir P15: un control deshabilitado muestra su motivo a la vista. Cambiar un control nunca cambia de
vista. Cada ajuste trae una recomendación.

Decided in: d-7985ee-4ccdff, d-7985ee-8903d2

- Scenario: WHEN un control está `disabled` THEN su motivo se ve.

### REQ-16 · P16 Progreso de un trabajo

El panel shall cumplir P16: el progreso de un trabajo tiene una descripción específica, un lugar estable y, donde
tiene sentido, Cancelar.

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D10)

- Scenario: WHEN corre un escaneo, una importación o una búsqueda THEN su progreso tiene una descripción, un lugar y
  Cancelar; una instalación no se cancela (D10).

### REQ-17 · P17 Un reorganizar no quita funciones

El panel shall cumplir P17: un reorganizar no quita ninguna función.

Decided in: d-7985ee-4ccdff

- Scenario: WHEN F4 reorganiza una de las cinco pantallas THEN no quita ninguna función (P17).

### REQ-18 · P18 Confirmar y además deshacer

El panel shall cumplir P18: una acción muy destructiva confirma **y además** ofrece deshacer, o el camino de vuelta;
si no hay vuelta posible, el diálogo lo dice («Esto no se puede deshacer») (el dueño, 2026-11-30, al revisar D4).

Decided in: d-7985ee-4ccdff, d-7985ee-2b9e31 (D4)

- Scenario: WHEN se elige una acción de los grupos globales o del servidor de D4 THEN tiene su diálogo y su deshacer,
  o su «no se puede deshacer».

### REQ-19 · P19 Ver más

El panel shall cumplir P19: lo resumido tiene un «ver más» que muestra lo exacto: la fecha y hora absolutas y los
detalles técnicos (ids, slugs, `sha512`, la versión exacta del loader). Funciona con el puntero, el dedo y el
teclado, nunca solo con `title`. Los ajustes «Detalles técnicos» (D16) y «Fechas» (D17) los dejan siempre a la vista
(el dueño, 2026-12-01: «que en general el ver más muestre en detalle info absoluta y detalles técnicos»).

Decided in: d-7985ee-4ccdff, d-7985ee-8903d2

- Scenario: WHEN el ajuste «Fechas» está en «Relativas» THEN la absoluta está en el «ver más» (D17).

**Decisiones que ningún principio nombra**

### REQ-20 · D7 Tamaño del texto

El panel shall cumplir D7: cuerpo 15 px, chico 13 px, `h2` 18 px; nada bajo 13 px.

Decided in: d-7985ee-2b9e31 (D7)

- Scenario: WHEN se leen los estilos del panel THEN nada queda bajo 13 px (D7).

### REQ-21 · D5 Avisos y errores

El panel shall cumplir D5: errores bajo su campo; resultados y «[Deshacer]» en la sección que cambió; sin avisos solo
informativos; la pila de arriba a la derecha solo para lo global.

Decided in: d-7985ee-2b9e31 (D5)

- Scenario: WHEN un cambio local termina THEN su resultado y «[Deshacer]» aparecen en la sección que cambió, no en la
  pila de avisos.

### REQ-22 · D9 Menú angosto

El panel shall cumplir D9: un botón «Menú» con `<details>` que despliega las 7 secciones en lista vertical de 44 px.
El dueño lo adelantó de F5 a F1 (2026-12-01), al ver el encabezado a 360 px; en angosto, además, la fila de arriba usa
íconos con su nombre accesible (`docs/research/2026-12-01-hig-barra-y-tablas.md`).

Decided in: d-7985ee-2b9e31 (D9), d-7985ee-8903d2, d-7985ee-dcc0da

- Scenario: WHEN el barrido mira el menú a 360, 768 y 1024 px THEN a 360 aparece el botón «Menú», y a ningún ancho
  la fila de secciones se desplaza de lado: se compacta por tramos y, si aun así no cabe, se parte en dos líneas
  (d-7985ee-dcc0da, d-7985ee-9fb1d0).

## Interfaces

**Dónde vive cada validación** (F0, rama `design/f0-validaciones`):
- `tests/test_redesign_visual.py`: color, contraste, movimiento, tamaños, objetivos, foco, acento, destructivo
  relleno, `aria-label` y el menú;
- `tests/test_redesign_copy.py`: el glosario (`GLOSSARY`), el inglés, los errores de servicios, rayas y comillas,
  `faint` como texto, fechas, plurales, enums crudos, mayúsculas y verbos;
- `tests/test_redesign_actions.py`: `hx-confirm`, verbos de diálogo, el motivo de deshabilitado, los avisos en la
  pila y la jerarquía de instalar;
- `scripts/visual_sweep.py` (`check_redesign`): lo del barrido.

Las ayudas comunes están en `tests/web_rules.py`. Cada regla que se cuenta tiene su excepción de hoy, que solo se
achica; cada regla de sí o no que hoy falla está marcada `xfail(strict=True)` con la fase que la cumple. Fuera de F0:
- «sin "0" crudo» va con el helper de plurales de F2;
- P18 va con el mecanismo de deshacer de F3;
- `SWEEP_KNOWN` ya está llena: se bajó con dos corridas idénticas, y el barrido es determinista desde 6793e03 y 0a17c24.

## Quality attributes

Cada número sale de un principio o de una decisión, y se mide como dice «Definition of done»:
- contraste: 4,5:1 para texto y 3:1 para lo que no es texto, en claro y en oscuro (REQ-3); meta de 7:1 para texto
  chico en oscuro;
- objetivos de toque: 44 × 44 en `pointer: coarse` y 28 × 28 en escritorio, sin agrandar el ícono (24) (REQ-7);
- texto: cuerpo 15 px, chico 13 px, `h2` 18 px, nada bajo 13 px (REQ-20);
- como mucho dos botones principales por página (REQ-14);
- un vistazo: de 2 a 5 palabras (REQ-10);
- el barrido en 360, 768 y 1280 px, en claro y oscuro, y el texto al 200 %, sin desborde ni recortes (REQ-23).

«Que las cinco pantallas más densas se lean de un vistazo» y «un panel más lindo pero con más pasos» se miden en F4:
el user-walk de D11 fija la medida, por ejemplo ningún flujo con más pasos que hoy (el dueño, d-7985ee-661782).

## Constraints

**Lo que queda para quien construye**
- Los nombres de los tests y de los helpers.
- El orden dentro de cada fase.
- Cómo medir en el barrido, sin bajar sus umbrales.
- Las listas de excepciones de F0 se arman corriendo cada chequeo sobre `main`; ninguna fase las agranda.

### Decisiones

**Del dueño**, respondidas una por turno el 2026-11-30 (d-7985ee-2b9e31):

| # | Decisión | Respuesta |
|---|---|---|
| D14 | El enfoque y el orden de fases | A, por capas, F0 a F5 |
| D1 | El acento verde también es «ok» y «Operador» | El acento pasa a índigo (≈ `#4f46e5` claro, `#818cf8` oscuro; valores finales medidos en F1); el verde solo para «ok»; «Operador» neutro con ícono. Las capturas de F1 muestran índigo junto a verde antes del merge. El dueño eligió índigo y dejó el verde como tema opcional en Ajustes, con ✓ en los estados «ok» (d-7985ee-21c25a) |
| D7 | Tamaño del texto | Cuerpo 15 px, chico 13 px, `h2` 18 px; nada bajo 13 px |
| D6 | Objetivos de toque | 44 × 44 en `pointer: coarse`; 28 × 28 en escritorio sin agrandar el ícono (24) |
| D13 | «Instalar build…» rojo y relleno en reposo | «Simular instalación» principal (índigo); «Instalar build…» secundario con texto rojo; el rojo relleno solo en el botón final del diálogo; Enter en el campo del nombre no instala |
| D2 | El glosario (12 términos) | modpack (no «pack»); respaldo (no «backup»); volver al build anterior (la reversión A) y restaurar el respaldo (la B), sin «rollback»; fijar (no «pin»); build «sin aprobar» (no «de prueba») y «simular» solo para lo que no toca nada; instalar un build en un servidor, actualizar solo un mod; importar lo que entra de un servidor o del panel, y «Consultar Modrinth» en vez de «Traer de Modrinth»; archivo (no «jar»); un verbo por sentido: quitar (se deshace), borrar (para siempre), descartar (rechaza una propuesta); «Solo en el cliente» (no «Desactivado»); buscar actualizaciones (no «revisión»); puente (no «loader secundario») |
| D3 | Fechas | Relativa («hace 2 h», «ayer, 14:42», «el 12 nov») con la absoluta local al pasar el puntero; la auditoría en absoluta; sin JavaScript, UTC dicho; los filtros de la auditoría en hora local |
| D12 | Mayúsculas | Inicial en todo, sin `uppercase` de CSS |
| D15 | Forma de los verbos | Infinitivo en botones y enlaces; imperativo tuteado en explicaciones |
| D4 | Confirmar o deshacer | Tres grupos (P18): **locales** (quitar un mod, soltar una fijación, quitar una regla de reemplazo) solo deshacer; **globales** (descartar una dependencia en todos los modpacks, recomendar el último estable) diálogo propio con verbo **y** deshacer; **del servidor** (instalar, restaurar el respaldo, ejecutar de verdad) siguen pidiendo el nombre, y el resultado ofrece el camino de vuelta («Volver al build anterior…») o el diálogo dice «Esto no se puede deshacer». «Crear build» deja de confirmar. El dueño eligió primero «solo las tres locales» y lo corrigió con la regla P18 |
| D5 | Avisos y errores | Errores bajo su campo; resultados y «[Deshacer]» en la sección que cambió; sin avisos solo informativos; la pila de arriba a la derecha solo para lo global |
| D10 | Cancelar un trabajo | Escaneos, importaciones y búsquedas; una instalación no se cancela |
| D9 | Menú angosto | Un botón «Menú» con `<details>` que despliega las 7 secciones en lista vertical de 44 px. El dueño lo adelantó de F5 a F1 (2026-12-01), al ver el encabezado a 360 px; en angosto, además, la fila de arriba usa íconos con su nombre accesible (`docs/research/2026-12-01-hig-barra-y-tablas.md`) |
| D11 | Densidad de las cinco pantallas | Diferida a F4: user-walk y bocetos por pantalla |
| D16 | Detalles técnicos | Un ajuste «Detalles técnicos», apagado por defecto, en una cookie; con él apagado siguen en el «ver más» de cada fila (P19) |
| D17 | Fechas absolutas | Un ajuste «Fechas», «Relativas» por defecto o «Fecha y hora»; con relativas, la absoluta en el «ver más» (P19) |

**Textos nuevos para que el dueño apruebe** al revisar cada fase: «Instalar en el servidor», «Volver al build
anterior…», «Restaurar el respaldo…», «Importación cancelada; no se guardó nada», «Esto no se puede deshacer»,
«Consultar Modrinth», «Solo en el cliente».

**Del agente** (d-7985ee-9352c3, para que el dueño las revise):
- los valores de los tokens que arreglan el contraste, sin cambiar los tonos salvo en D1;
- un estilo de foco único;
- reducir movimiento y más contraste;
- elipsis en el medio para las versiones, con el valor completo en `title`;
- el helper de plurales;
- los tests con listas de excepciones que se vacían por fase;
- traducir los mensajes de servicios en el borde del panel, sin tocar los de `/v1`: van a scripts y siguen en
  inglés;
- cada texto nuevo va a la lista para el dueño.

## Open questions

Ninguna. Las seis de la conversión las respondió el dueño el 2026-12-02, cada una con la recomendada:
- los principios P1 a P19 quedan adoptados tal como están escritos (d-7985ee-4ccdff);
- REQ-10 toma la enmienda de d-7985ee-74424b y D3 se lee «el 12 nov»; el ejemplo para quien llega nuevo, los
  usuarios, la medida en F4 y REQ-23 (texto al 200 %) están en d-7985ee-661782.

## Definition of done

Cada fase termina con el gate (`./scripts/check.sh`), el barrido visual (`./scripts/visual-sweep.sh`) y una revisión
en contexto limpio (ver «Fases»).

### Validaciones

**Solo en el barrido**, porque necesitan una página renderizada con datos: «como mucho dos botones principales por
página», el contraste del texto de los avisos y los placeholders tal como se pintan, y los objetivos medidos. Mientras
`SWEEP_KNOWN` está llena (se baja con dos corridas idénticas; el barrido es determinista desde 6793e03 y 0a17c24), el barrido los compara con ella y falla si empeoran.

**Estáticas, sin navegador** (pytest, en el gate):
- la matriz de contraste completa desde los tokens, con transparencia compuesta y hover (REQ-3);
- en cada tema, `line` distinto de `line-soft`, y `raised` más clara que `surface` en oscuro (REQ-4);
- las preferencias de movimiento y contraste presentes, y toda transición dentro de ellas (REQ-6);
- alto mínimo en los macros de controles (botón, enlace botón, «?», cerrar aviso, selects de fila, casillas) (REQ-7);
- foco con un token de 3:1 o más en todo control (REQ-8);
- como mucho dos botones principales por página renderizada, con datos de ejemplo (REQ-14);
- `aria-label` que contiene el texto visible, y ninguno en un `span` sin rol (REQ-8);
- la sección actual del menú con dos indicios (REQ-5);
- sin rayas ni comillas rectas en lo visible ni en los mensajes (REQ-11);
- una lista de inglés prohibido, y los 4xx de servicios y rutas en español (REQ-9);
- el glosario: los dos términos de una familia no aparecen a la vez (REQ-9);
- los botones empiezan con un verbo de una lista (REQ-14);
- ningún `hx-confirm` nuevo (la lista de hoy se vacía en F3), y toda acción de los grupos globales y del servidor de
  D4 con su diálogo y su deshacer o su «no se puede deshacer» (P18) (REQ-13, REQ-18);
- ningún `danger` relleno fuera de un diálogo (D13), y ningún token de estado usado como acento (D1) (REQ-14, REQ-1);
- nada bajo 13 px (D7), y la clase de área de toque en cada botón de solo ícono (D6) (REQ-20, REQ-7);
- toda fecha por `ui.when` (D3) (REQ-12);
- botones sin imperativos de una lista conocida (D15) (REQ-11);
- las etiquetas desde un diccionario, nunca un enum crudo (REQ-9);
- fechas, duraciones y conteos por un solo filtro y un solo helper de plurales, sin «0» crudo (REQ-12);
- todo `disabled` con su motivo visible (REQ-15).
- el trinquete de cajas: ninguna caja escrita a mano fuera de `ui.panel` y `ui.dialog_frame`
  (`HAND_CARD_BASELINE` vacía) (d-7985ee-00aefe, d-7985ee-00fa04);
- cada tarjeta con borde de estado lleva la insignia de ese estado (d-7985ee-a2b193);
- el tope de dos destacados por página cuenta también el botón tintado (d-7985ee-f52fe3, d-7985ee-17848a);
- todo estado vacío por `ui.empty`, con su paso siguiente (`EMPTY_BASELINE` solo baja) (d-7985ee-4a33c9);
- ninguna clase de Tailwind armada por concatenación: cada clase literal en la plantilla;
- las insignias de estado con ícono y las de dato en rectángulo neutro, cada uso clasificado (d-7985ee-d57c08);
- un texto corto no se parte en líneas (REQ-23 aparte, con texto al 200 %).

**En el barrido** (Playwright, `./scripts/visual-sweep.sh`, fuera del gate):
- cada control interactivo medido a 360 px contra 44 × 44, y la separación entre vecinos (REQ-7);
- el foco nunca tapado por los avisos (REQ-8);
- recorrido con Tab: contorno visible con 3:1 contra su fondo real (REQ-8);
- corrimiento al cargar mientras corren los indicadores (REQ-7);
- capturas con movimiento reducido y con colores forzados (REQ-6);
- texto al 200 %, sin desborde ni recortes (REQ-23);
- el menú a 360 y 768 (REQ-22);
- contraste de los colores computados (REQ-3).
- la fila de secciones del menú no se desplaza (`section_scroll`), a 1024 px también (d-7985ee-9fb1d0);
- ningún texto corto partido ni palabra cortada (`wrapped_short`, `split_words`);
- un contexto por tema de acento.

**Revisión humana, por fase:**
- el dueño mira las capturas de cada fase y aprueba los textos;
- en F4, un user-walk por pantalla (REQ-17).

Lo que ninguna validación cubre se dice en cada reporte: un lector de pantalla real (VoiceOver o NVDA), Firefox y
Safari, y un teléfono real.

Sin validación en esta lista: REQ-2, REQ-10, REQ-16, REQ-19 y REQ-21.
