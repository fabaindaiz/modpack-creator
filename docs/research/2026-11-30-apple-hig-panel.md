# Las Human Interface Guidelines de Apple, leídas para el panel web

**Pregunta** (dueño, 2026-11-30, al pedir una ronda de rediseño): ¿qué dicen las Human Interface Guidelines
(HIG) de Apple que sirva a este panel, una web renderizada en el servidor (htmx y Tailwind, tema claro y
oscuro) que no es una app de Apple? **Cómo se hizo:** un agente investigador de solo lectura, 2026-11-30.
Cada página se leyó desde su JSON (`https://developer.apple.com/tutorials/data/design/human-interface-guidelines/<tema>.json`),
sin resumidor de por medio. Lo que no se leyó de la fuente dice **SUPUESTO**.

**No se leyó:** la página de principios de diseño (jerarquía, armonía, consistencia), las de menús, campos de
búsqueda y notificaciones, y ninguna cifra de márgenes, espaciado o largo de línea (la página de layout solo dice
que se limite el ancho del texto, sin número). Tampoco el texto de la licencia de SF Symbols.

## Lo que dicen, por tema

**Layout** (`layout`). Lo importante arriba y al inicio; alinear para leer de un vistazo; agrupar con espacio,
contenedores o separadores; mostrar de a poco (divulgación progresiva). El layout depende del espacio disponible, no
del dispositivo, y **la funcionalidad no cambia con el ancho**: solo cuánto se ve (por ejemplo, una barra de
pestañas que pasa a barra lateral). Prepararse para texto más grande: filas que crecen y vistas que se apilan.

**Tipografía** (`typography`). Tamaños por defecto y mínimos: iOS 17 y 11 pt, macOS 13 y 10 pt. Evitar los pesos
Ultralight, Thin y Light. Jerarquía con peso, tamaño y color, que se mantiene al agrandar el texto. Pocas fuentes.
Interlineado holgado desde tres líneas. Con texto grande, menos recortes y más apilado.

**Color y modo oscuro** (`color`, `dark-mode`). Un color nunca con dos significados; el color de estado e
interacción, constante. **Nunca el color solo**: con texto o forma (rojo-verde y azul-naranja, difíciles para
daltónicos). Colores semánticos por propósito, sin reutilizar uno de fondo como texto. El modo oscuro sigue al
sistema, **sin ajuste propio de la app**; no es una inversión: fondos más tenues, texto más brillante, superficies
elevadas más claras. Contraste en oscuro: 4,5:1 como mínimo y 7:1 como meta para texto chico.

**Accesibilidad** (`accessibility`). Contraste WCAG AA: 4,5:1 hasta 17 pt, 3:1 desde 18 pt o en negrita, en los dos
temas. Controles: iOS 44 × 44 pt por defecto y 28 × 28 mínimo; macOS 28 × 28 y 20 × 20. Unos 12 pt alrededor de un
control con borde y 24 pt sin él. Toda acción por gesto tiene una alternativa. Reducir movimiento: sin animaciones
automáticas ni repetidas, con fundidos en vez de desplazamientos. Cada control con nombre accesible.

**Botones** (`buttons`). Zona de toque de 44 × 44 pt, con estado presionado. Uno o dos botones destacados por
vista; la preferencia se marca con estilo, no con tamaño. Roles: normal, principal (el color de acento), cancelar y
destructivo (rojo). **Un botón destructivo nunca es el principal**, aunque sea lo más probable. Etiquetas que
empiezan con un verbo. Si la acción tarda, un indicador dentro del botón y la etiqueta cambia («Guardar» →
«Guardando…»).

**Navegación** (`sidebars`, `tab-bars`, `toolbars`). Barra lateral para muchas secciones, con dos niveles como
máximo, ocultable pero visible por defecto. Barra de pestañas solo para navegar, pocas, con una palabra y sin
«Más». No se deshabilitan ni esconden secciones: una vacía explica por qué. Insignias solo para lo crítico. Barra
lateral y pestañas se transforman entre sí según el ancho, con los mismos destinos. Barras de herramientas sin
amontonar; lo secundario en un menú «Más».

**Modales, alertas, deshacer y respuesta** (`modality`, `alerts`, `sheets`, `undo`, `feedback`). Un modal solo
con beneficio claro, corto, de a uno. Alertas escasas, críticas y con acción; **nunca solo para informar**, nunca al
arrancar, y **no para una acción destructiva que se puede deshacer**: solo para una poco común que no se puede.
Título específico (no «Error»), hasta tres botones, verbos («Borrar») en vez de «OK», «Cancelar» para cancelar,
salida con Esc. Deshacer varias veces, diciendo qué se deshace. El estado se muestra junto a lo que describe, y la
interrupción se mide por la importancia; confirmar solo lo significativo; más de un canal (color y texto).

**Progreso** (`progress-indicators`). Indicadores con porcentaje cuando se puede, que no se detienen; no pasar
de una rueda a una barra; descripciones específicas, no «Cargando»; siempre en el mismo lugar; con Cancelar, y
avisar si cancelar pierde trabajo.

**Listas, tablas y campos** (`lists`, `text-fields`). Filas con texto breve. **Elipsis en el medio** para
conservar el principio y el final de un nombre (sirve para versiones). Encabezados de columna como sustantivos, sin
punto. Filas alternadas en tablas grandes. Un campo de texto lleva su etiqueta aparte (el placeholder desaparece),
con un ancho acorde a lo esperado, apilados con anchos parejos y orden de tabulación lógico.

**Escritura** (`writing`). Claro, simple, en activo; verbos en botones y enlaces, nunca «Haz clic aquí». Un estilo
de mayúsculas por tipo de elemento, siempre el mismo. Errores junto al campo, sin culpa, diciendo cómo arreglarlo y
sin «ups». Un estado vacío da el siguiente paso. Un ajuste describe qué hace cuando está activado. Flujos de varios
pasos con las mismas palabras (Continuar, Siguiente, Listo).

**Materiales y Liquid Glass** (`materials`). Liquid Glass es un material dinámico de las plataformas de Apple para
controles y navegación que flotan sobre el contenido; no va en el contenido, y el color sobre él se reserva para la
acción principal y los estados. No es un estándar web: solo se traslada la idea de separar los controles del
contenido y mantener legible el texto sobre fondos difusos.

**Licencias** (`sf-symbols`; `https://developer.apple.com/fonts/`). La fuente SF se licencia «solo para crear
maquetas de interfaces» de software que corre en sistemas de Apple, a desarrolladores registrados: **no se puede
servir en el panel**. SF Symbols, según citas de segunda mano (**SUPUESTO**, foro
`https://developer.apple.com/forums/thread/739523`), igual. El panel sigue con Inter y Lucide; una pila de fuentes
del sistema (`system-ui`) es libre, porque la resuelve el navegador del usuario.

## Qué se traslada al panel

**Directo:**
- objetivos de toque de 44 × 44 y espacio entre ellos;
- contraste WCAG en los dos temas, con 7:1 como meta para texto chico en oscuro;
- un estado nunca solo con color;
- uno o dos botones destacados por vista, y el destructivo nunca como principal;
- verbos en botones, y «Cancelar» en vez de «OK»;
- deshacer en vez de confirmar lo que se puede deshacer;
- progreso con descripción y Cancelar;
- sin pesos finos;
- errores junto al campo y con el arreglo;
- sin alertas solo informativas;
- secciones siempre visibles, nunca deshabilitadas;
- tema según el sistema;
- un estilo de mayúsculas por tipo de elemento;
- un término por idea.

**Con traducción:**

| HIG | En el panel |
|---|---|
| pt | `rem`, probado con el texto del navegador agrandado |
| clases de tamaño | puntos de quiebre o *container queries*, con las mismas funciones en todo ancho |
| barra lateral y pestañas | menú arriba o lateral en ancho y abajo o plegado en angosto, con los mismos destinos |
| aumentar contraste | `prefers-contrast` |
| reducir movimiento | `prefers-reduced-motion` |
| hojas y alertas | `<dialog>` con foco atrapado y Esc |
| indicador en un botón | el indicador de htmx, con la etiqueta cambiada y el botón deshabilitado |
| versiones recortadas | elipsis en el medio, con el valor completo en `title` |

**No aplica:** Liquid Glass y sus efectos de borde, Dynamic Type como tal, áreas seguras, barra de menús, agitar
para deshacer, visionOS, tvOS y watchOS, SF Pro y SF Symbols como recursos, háptica y «tirar para actualizar».

## Qué queda por contrastar con el panel

Esta nota no mira el panel; eso lo hace el inventario de la ronda de rediseño. Dos choques a revisar ahí:
- si el panel tiene un selector de tema propio, contra «sin ajuste propio de la app»;
- los tamaños de los controles chicos (íconos de fila, «?»), contra 44 × 44.
