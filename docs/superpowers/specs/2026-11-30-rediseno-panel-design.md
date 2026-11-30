# Ronda de rediseño del panel: visual, textos e interacciones

**Estado:** borrador, 2026-11-30, rama `design/ronda-rediseno`. Las decisiones marcadas **del dueño** esperan su
respuesta, una por turno, antes del plan. **Fuentes:**
- `docs/research/2026-11-30-apple-hig-panel.md`: las HIG de Apple, leídas de la fuente;
- `docs/research/2026-11-30-inventario-rediseno-panel.md`: el panel hoy, con evidencia;
- los estándares de diseño y la guía de textos que el dueño sigue en otro proyecto, resumidos en «Principios».

## Por qué

El dueño pidió una ronda de rediseño «con las nuevas informaciones» (los estándares y la guía de textos de su otro
proyecto) y las HIG de Apple, y un roadmap de lo visual y de las interfaces con sus validaciones. Del otro proyecto
viene también la medida de éxito: **el riesgo que más le pesa es que la herramienta sea complicada**, así que cada
superficie debe leerse de un vistazo y no como un formulario.

## Principios (lo que la ronda adopta)

**Color**
- P1. Un color por significado (ok, aviso, falla, información, inactivo), siempre el mismo; el acento no comparte
  color con ningún estado.
- P2. Nunca el color solo: cada estado lleva texto o un ícono propio.

**Contraste y accesibilidad**
- P3. Contraste WCAG 2.2 AA en claro y en oscuro: 4,5:1 para texto y 3:1 para lo que no es texto (bordes de
  controles, foco). Meta de las HIG: 7:1 para texto chico en oscuro.
- P4. Superficies en niveles y bordes en dos grosores, también en oscuro; en oscuro, una superficie más alta es más
  clara.
- P5. Lo elegido o abierto se marca con más de un indicio.
- P6. El tema sigue al sistema, sin selector propio (ya se cumple). Se respetan las preferencias de reducir
  movimiento y de más contraste.
- P7. Objetivos de toque de 44 × 44 y espacio entre ellos. Los controles tienen un alto fijo y reservan lugar para lo
  pasajero (indicador, mensaje), así que nada salta.
- P8. Foco siempre visible y nunca tapado; cada control tiene un nombre accesible que contiene su texto visible.

**Textos**
- P9. Un término por idea, en un glosario del panel. Nada de jerga ni de inglés en lo visible; los mensajes en
  inglés de los servicios se traducen antes de mostrarse.
- P10. Registro por superficie:
  - vistazo (etiqueta, título de tarjeta): de 2 a 5 palabras;
  - etiqueta de campo: un sustantivo;
  - explicación o estado vacío: una oración con el paso siguiente;
  - error: qué pasó y qué hacer, sin culpa, junto a lo que lo causó.
- P11. «Tú» con imperativos, sin infinitivos al lado. Mayúscula solo al inicio, sin rayas, comillas «».
- P12. El cero tiene su palabra, los plurales salen de un solo helper y las medidas van humanizadas (fechas, duraciones,
  tamaños).

**Acciones**
- P13. Deshacer en vez de confirmar lo que se puede deshacer. Se confirma solo lo poco común e irreversible, con un
  verbo específico y «Cancelar». Una acción peligrosa sigue siendo una sugerencia que se confirma (d-7985ee-56a529,
  no cambia).
- P14. Uno o dos botones destacados por vista. El destructivo nunca es el más destacado en reposo. Los botones
  empiezan con un verbo.
- P15. Un control deshabilitado muestra su motivo a la vista. Cambiar un control nunca cambia de vista. Cada ajuste
  trae una recomendación.
- P16. El progreso de un trabajo tiene una descripción específica, un lugar estable y, donde tiene sentido, Cancelar.
- P17. Un reorganizar no quita ninguna función.

## Objetivos, no objetivos y lo que la haría fracasar

**Objetivos**
- Que el panel cumpla P1 a P17.
- Que cada principio que se pueda verificar sin persona tenga un test.
- Que las cinco pantallas más densas se lean de un vistazo.

**No objetivos**
- No hay una identidad nueva: la familia Modrinth de d-7985ee-8763b7 queda, salvo lo que el dueño cambie en D1.
- No cambia el stack (htmx, Tailwind, Inter, Lucide) ni entran recursos de Apple (licencia).
- No hay funciones nuevas, salvo Cancelar un trabajo si el dueño lo pide (D10).

**Lo que la haría fracasar aunque funcione**
- Un panel más lindo pero con más pasos.
- Funciones escondidas al reorganizar.
- Textos cambiados sin que el dueño los vea.
- Una regla nueva sin test, que vuelve a romperse en la próxima tanda.

## Enfoques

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

El agente propone A (decisión D14 del dueño).

## Fases (el roadmap de esta ronda)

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
- deshacer en vez de `hx-confirm` donde se puede (D4), y los irreversibles con diálogo propio;
- la jerarquía de botones (D13);
- avisos junto a lo que describen (D5);
- motivos de deshabilitado visibles;
- ajustes con recomendación;
- el progreso en un lugar y con descripción;
- Cancelar un trabajo, si D10 lo pide.

**F4. Densidad**: la página del modpack, la del servidor, el diálogo de decidir un build, la auditoría y «Marcar
como sospechoso» (D11). Cada una pasa por un user-walk y por bocetos que el dueño elige antes de construirse; un
hecho por vistazo y divulgación progresiva, sin quitar funciones (P17).

**F5. Navegación angosta**: el menú a 360 y 768 px (D9) y lo que resulte de F4.

## Validaciones

**Estáticas, sin navegador** (pytest, en el gate):
- la matriz de contraste completa desde los tokens, con transparencia compuesta y hover;
- en cada tema, `line` distinto de `line-soft`, y `raised` más clara que `surface` en oscuro;
- las preferencias de movimiento y contraste presentes, y toda transición dentro de ellas;
- alto mínimo en los macros de controles (botón, enlace botón, «?», cerrar aviso, selects de fila, casillas);
- foco con un token de 3:1 o más en todo control;
- como mucho dos botones principales por página renderizada, con datos de ejemplo;
- `aria-label` que contiene el texto visible, y ninguno en un `span` sin rol;
- la sección actual del menú con dos indicios;
- sin rayas ni comillas rectas en lo visible ni en los mensajes;
- una lista de inglés prohibido, y los 4xx de servicios y rutas en español;
- el glosario: los dos términos de una familia no aparecen a la vez;
- los botones empiezan con un verbo de una lista;
- `hx-confirm` solo en una lista de acciones irreversibles;
- las etiquetas desde un diccionario, nunca un enum crudo;
- fechas, duraciones y conteos por un solo filtro y un solo helper de plurales, sin «0» crudo;
- todo `disabled` con su motivo visible.

**En el barrido** (Playwright, `./scripts/visual-sweep.sh`, fuera del gate):
- cada control interactivo medido a 360 px contra 44 × 44, y la separación entre vecinos;
- el foco nunca tapado por los avisos;
- recorrido con Tab: contorno visible con 3:1 contra su fondo real;
- corrimiento al cargar mientras corren los indicadores;
- capturas con movimiento reducido y con colores forzados;
- texto al 200 %, sin desborde ni recortes;
- el menú a 360 y 768;
- contraste de los colores computados.

**Revisión humana, por fase:**
- el dueño mira las capturas de cada fase y aprueba los textos;
- en F4, un user-walk por pantalla.

Lo que ninguna validación cubre se dice en cada reporte: un lector de pantalla real (VoiceOver o NVDA), Firefox y
Safari, y un teléfono real.

## Decisiones

**Del dueño**, en orden de dependencia, cada una con la recomendación del agente:

| # | Decisión | Recomendación |
|---|---|---|
| D14 | El enfoque y el orden de fases | A, F0 a F5 |
| D1 | El acento verde también es «ok» y «Operador» | Correr el acento a otro tono y dejar el verde para «ok» |
| D7 | Tamaño del cuerpo (hoy 14 px) y jerarquía de títulos | Cuerpo 15 a 16 px, `h2` más grande que el cuerpo |
| D6 | Objetivos de 44 × 44 | 44 en pantallas táctiles (`pointer: coarse`); en escritorio, el área de toque crece sin agrandar lo visible |
| D13 | «Instalar build…» rojo y relleno en reposo | Secundario con texto rojo en reposo; el rojo relleno solo en el diálogo final |
| D2 | El glosario: qué término gana en cada una de las 11 familias | Un tema de cuatro decisiones por turno, con ejemplos |
| D3 | Fechas: UTC crudo o hora local, absoluta o relativa | Relativa con la absoluta local al pasar el puntero |
| D12 | Mayúsculas de las etiquetas | Mayúscula inicial en todas |
| D4 | Qué confirmaciones pasan a deshacer | Las seis de la tabla del inventario; quedan las irreversibles y las peligrosas |
| D5 | Dónde van los avisos y los errores de validación | Errores junto al campo; avisos junto a la sección que cambió; la pila de arriba a la derecha solo para lo global |
| D10 | Cancelar un trabajo en curso | Sí para escaneos e importaciones; no para instalar (deja el servidor a medias) |
| D9 | El menú en pantallas angostas | Un botón «Menú» que despliega todas las secciones, en vez de la fila con desplazamiento |
| D11 | Densidad de las cinco pantallas | Se decide en F4, con user-walk y bocetos por pantalla |

**Del agente** (decididas, para que el dueño las revise):
- los valores de los tokens que arreglan el contraste, sin cambiar los tonos salvo en D1;
- un estilo de foco único;
- reducir movimiento y más contraste;
- elipsis en el medio para las versiones, con el valor completo en `title`;
- el helper de plurales;
- los tests con listas de excepciones que se vacían por fase;
- traducir los mensajes de servicios en el borde del panel, sin tocar los de `/v1`: van a scripts y siguen en
  inglés;
- cada texto nuevo va a la lista para el dueño.

## Lo que queda para quien construye

- Los nombres de los tests y de los helpers.
- El orden dentro de cada fase.
- Cómo medir en el barrido, sin bajar sus umbrales.
- Las listas de excepciones de F0 se arman corriendo cada chequeo sobre `main`; ninguna fase las agranda.
