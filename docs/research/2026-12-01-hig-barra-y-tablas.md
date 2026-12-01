# Las HIG sobre la barra superior angosta, el texto cortado y las tablas

**Por qué** (dueño, 2026-12-01, al revisar las capturas de F1). Sus dos notas:
- «La barra superior corta texto y hay multilínea innecesario; puedes achicar el texto y los tamaños de la barra».
- En el tablero, «el estado tiene muy poco espacio para el tamaño del texto; dale más espacio y verifica que no
  ocurra en más sitios».

Pidió también confirmar con las HIG.

**Cómo se leyó.** Se leyeron las páginas de las Human Interface Guidelines desde su JSON
(`https://developer.apple.com/tutorials/data/design/human-interface-guidelines/<tema>.json`), a través de una
herramienta que resume. **ASSUMPTION:** las citas no se verificaron contra el archivo completo.
- De `typography` se leyó solo la primera parte.
- Las páginas `navigation-bars` y `badges` no se encontraron con esos nombres.

## Lo que dicen

| Tema | Cita (resumida, ASSUMPTION) | Para el panel |
|---|---|---|
| `toolbars` | «Choose items deliberately to avoid overcrowding… define which items move to the overflow menu as the toolbar becomes narrower» | En angosto, lo secundario de la barra pasa a ícono o a un menú |
| `toolbars` | «Prefer simple, recognizable symbols for items instead of text» | Trabajos en curso, la persona, el rol y «Salir» como íconos en angosto |
| `toolbars` | «Keep the title under 15 characters»; «avoid layouts that cause toolbar items to overflow by default» | Nada en la barra se desborda |
| `tab-bars` | «Aim for a default list of five or fewer»; «Avoid overflow tabs» | Las siete secciones no caben a 360 px: D9, el botón «Menú», pasa a F1 |
| `typography` | «Avoid truncating text… unless people can open a separate view to read the rest»; «configuring it to use as many lines as needed» | Los títulos de columna no se cortan: pasan a dos líneas |
| `typography` | «Consider using a stacked layout…»; «Reduce the number of columns when the font size increases to avoid truncation» | El texto largo de una fila va debajo de ella, a lo ancho, y no dentro de una columna angosta |
| `typography`, `accessibility` | Mínimo de 11 pt en iOS; texto ampliable al 200 % | El panel mantiene su piso de 13 px (D7): no se achica para que quepa |
| `lists-and-tables` | «Keep item text succinct»; listar títulos y llevar el detalle a una vista propia | El error de un trabajo va bajo su fila; el texto completo, al abrir la tarjeta |
| `lists-and-tables` | Títulos de columna con sustantivos, sin puntuación | Ya se cumple |
| `accessibility` | «Consider spacing between controls as important as size»; unos 12 pt de margen alrededor de un elemento con borde | Las etiquetas de estado ganan margen interior |
| `buttons` | Área de toque de 44 × 44; si un texto corto se entiende mejor que un ícono, usar texto | Cada ícono lleva su nombre para el lector de pantalla y en `title` |

**No encontrado:**
- una regla sobre el margen de una etiqueta de estado;
- una regla sobre cortar una palabra en medio;
- una frase explícita de «no achicar el texto para que quepa». Se deduce de la guía de agrandar y reacomodar.

## Lo que se decidió

Con el dueño, el 2026-12-01:
- D9, el botón «Menú» en angosto, pasa de F5 a F1.
- En angosto, la fila de arriba usa íconos con su nombre accesible.
- Los títulos de columna no se cortan.
- El error de un trabajo va bajo su fila.
- Las etiquetas de estado ganan margen.
- El barrido cuenta los textos cortados y las etiquetas partidas en todas las pantallas.
