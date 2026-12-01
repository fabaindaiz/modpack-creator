# Ronda de rediseño del panel: visual, textos e interacciones

**Estado:** decidida, 2026-11-30, rama `design/ronda-rediseno`. El dueño respondió las decisiones una por turno
(d-7985ee-2b9e31); las del agente están en d-7985ee-9352c3. Solo D11 queda para F4. **Fuentes:**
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
  color con ningún estado. Excepción del dueño (d-7985ee-21c25a): el tema verde opcional de Ajustes comparte el tono
  de «ok», y por eso en él cada estado «ok» lleva además un ✓ (P2).
- P2. Nunca el color solo: cada estado lleva texto o un ícono propio.

**Contraste y accesibilidad**
- P3. Contraste WCAG 2.2 AA en claro y en oscuro: 4,5:1 para texto y 3:1 para lo que no es texto (bordes de
  controles, foco). Meta de las HIG: 7:1 para texto chico en oscuro.
- P4. Superficies en niveles y bordes en dos grosores, también en oscuro; en oscuro, una superficie más alta es más
  clara.
- P5. Lo elegido o abierto se marca con más de un indicio.
- P6. El claro y el oscuro siguen al sistema, sin selector propio. Ajustes elige solo el color de acento
  (d-7985ee-21c25a), y los detalles técnicos y las fechas (D16, D17). Se respetan las preferencias de reducir
  movimiento y de más contraste.
- P7. Objetivos de toque de 44 × 44 en pantallas táctiles (`pointer: coarse`) y de 28 × 28 en escritorio, donde el
  área crece sin agrandar lo visible (D6), y espacio entre ellos. Los controles tienen un alto fijo y reservan lugar para lo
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
- P11. Botones y enlaces en infinitivo («Crear build»); explicaciones, ayudas y estados vacíos en imperativo tuteado
  («Crea uno desde la lista de mods»), sin mezclar los dos en una misma superficie (D15). Mayúscula solo al inicio,
  también en insignias y encabezados de tabla (D12), sin rayas, comillas «».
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
- P18. Una acción muy destructiva confirma **y además** ofrece deshacer, o el camino de vuelta; si no hay vuelta
  posible, el diálogo lo dice («Esto no se puede deshacer») (el dueño, 2026-11-30, al revisar D4).
- P19. Lo resumido tiene un «ver más» que muestra lo exacto: la fecha y hora absolutas y los detalles técnicos (ids,
  slugs, `sha512`, la versión exacta del loader). Funciona con el puntero, el dedo y el teclado, nunca solo con
  `title`. Los ajustes «Detalles técnicos» (D16) y «Fechas» (D17) los dejan siempre a la vista (el dueño,
  2026-12-01: «que en general el ver más muestre en detalle info absoluta y detalles técnicos»).

## Objetivos, no objetivos y lo que la haría fracasar

**Objetivos**
- Que el panel cumpla P1 a P18.
- Que cada principio que se pueda verificar sin persona tenga un test.
- Que las cinco pantallas más densas se lean de un vistazo.

**No objetivos**
- No hay una identidad nueva: la familia Modrinth de d-7985ee-8763b7 queda, salvo el acento, que pasa a índigo
  (D1).
- No cambia el stack (htmx, Tailwind, Inter, Lucide) ni entran recursos de Apple (licencia).
- No hay funciones nuevas, salvo Cancelar escaneos, importaciones y búsquedas (D10) y deshacer (D4).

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

El dueño eligió A (D14).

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

## Validaciones

**Dónde vive cada una** (F0, rama `design/f0-validaciones`):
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
- `SWEEP_KNOWN` espera la primera corrida con MongoDB.

**Solo en el barrido**, porque necesitan una página renderizada con datos: «como mucho dos botones principales por
página», el contraste del texto de los avisos y los placeholders tal como se pintan, y los objetivos medidos. Mientras
`SWEEP_KNOWN` esté vacía, el barrido los informa sin fallar.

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
- ningún `hx-confirm` nuevo (la lista de hoy se vacía en F3), y toda acción de los grupos globales y del servidor de
  D4 con su diálogo y su deshacer o su «no se puede deshacer» (P18);
- ningún `danger` relleno fuera de un diálogo (D13), y ningún token de estado usado como acento (D1);
- nada bajo 13 px (D7), y la clase de área de toque en cada botón de solo ícono (D6);
- toda fecha por `ui.when` (D3);
- botones sin imperativos de una lista conocida (D15);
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

**Del dueño**, respondidas una por turno el 2026-11-30 (d-7985ee-2b9e31):

| # | Decisión | Respuesta |
|---|---|---|
| D14 | El enfoque y el orden de fases | A, por capas, F0 a F5 |
| D1 | El acento verde también es «ok» y «Operador» | El acento pasa a índigo (≈ `#4f46e5` claro, `#818cf8` oscuro; valores finales medidos en F1); el verde solo para «ok»; «Operador» neutro con ícono. Las capturas de F1 muestran índigo junto a verde antes del merge. El dueño eligió índigo y dejó el verde como tema opcional en Ajustes, con ✓ en los estados «ok» (d-7985ee-21c25a) |
| D7 | Tamaño del texto | Cuerpo 15 px, chico 13 px, `h2` 18 px; nada bajo 13 px |
| D6 | Objetivos de toque | 44 × 44 en `pointer: coarse`; 28 × 28 en escritorio sin agrandar el ícono (24) |
| D13 | «Instalar build…» rojo y relleno en reposo | «Simular instalación» principal (índigo); «Instalar build…» secundario con texto rojo; el rojo relleno solo en el botón final del diálogo; Enter en el campo del nombre no instala |
| D2 | El glosario (12 términos) | modpack (no «pack»); respaldo (no «backup»); volver al build anterior (la reversión A) y restaurar el respaldo (la B), sin «rollback»; fijar (no «pin»); build «sin aprobar» (no «de prueba») y «simular» solo para lo que no toca nada; instalar un build en un servidor, actualizar solo un mod; importar lo que entra de un servidor o del panel, y «Consultar Modrinth» en vez de «Traer de Modrinth»; archivo (no «jar»); un verbo por sentido: quitar (se deshace), borrar (para siempre), descartar (rechaza una propuesta); «Solo en el cliente» (no «Desactivado»); buscar actualizaciones (no «revisión»); puente (no «loader secundario») |
| D3 | Fechas | Relativa («hace 2 h», «ayer, 14:42», «12 nov») con la absoluta local al pasar el puntero; la auditoría en absoluta; sin JavaScript, UTC dicho; los filtros de la auditoría en hora local |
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

## Lo que queda para quien construye

- Los nombres de los tests y de los helpers.
- El orden dentro de cada fase.
- Cómo medir en el barrido, sin bajar sus umbrales.
- Las listas de excepciones de F0 se arman corriendo cada chequeo sobre `main`; ninguna fase las agranda.
