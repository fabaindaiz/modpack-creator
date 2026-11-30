# Inventario del panel para la ronda de rediseño

**Pregunta** (dueño, 2026-11-30): ¿dónde está el panel frente a los estándares de diseño y la guía de textos que
el dueño sigue en otro proyecto, y frente a las HIG de Apple (`2026-11-30-apple-hig-panel.md`)? **Cómo se hizo:**
dos agentes de solo lectura sobre `main` en `be1605b`. Uno revisó lo visual y la accesibilidad, con el contraste
calculado desde los tokens de `src/web/assets/app.css` (oklch a sRGB, la transparencia compuesta sobre `raised`).
El otro revisó textos e interacciones en todas las plantillas y los 115 `HTTP_4xx(...)` de servicios, rutas y
autenticación. Los conteos de textos son aproximados (un script que quita comentarios y clases): dicen el tamaño de
cada problema, no un total exacto. **Nada se renderizó**: el aspecto, el foco por defecto de cada navegador y el
texto al 200 % quedan para el barrido visual.

## Lo visual y la accesibilidad

**Lo más grave**
1. **Botón destructivo en oscuro bajo AA:** `on-danger` sobre `danger-solid` da 3,82:1, y 2,89:1 en hover
   (`app.css:135-137`). Afecta «Instalar build…», «Ejecutar de verdad…», «Rollback B», «Fijar igual», «Pasar igual».
2. **Bordes de controles bajo 3:1:**
   - `control` sobre `raised` da 1,67 en claro y 1,59 en oscuro: campos, casillas y botón secundario.
   - Los anillos de los selects de fila quedan entre 1,25 y 2,32.
3. **`faint` como texto:**
   - da 2,43 a 3,54 según el tema;
   - lo usan «Sin modpack» (`home.html:86`, `servers/list.html:17`), «Sin builds» (`home.html:133`) y la línea de la
     auditoría (`activity/audit.html:103`);
   - el placeholder en claro da 2,61.
4. **Foco:**
   - el foco del secundario y del fantasma (`outline-faint`) da 2,61 en claro;
   - 29 controles tienen estilo de foco propio y unos 255 usan el del navegador.
5. **Objetivos de toque:**
   - 63 botones chicos de 24 px;
   - el «?» mide 24 × 24;
   - el «×» de los avisos y la estrella del build, unos 14 × 16;
   - los selects de fila, unos 20 a 22 de alto;
   - los enlaces del menú, 32;
   - la separación entre controles es de 4 a 8 px.
6. **Preferencias del sistema:** sin `prefers-reduced-motion` ni `prefers-contrast` (el chevron rota y hay un
   `scrollIntoView` suave, `app.js:302`).
7. **Un color, tres significados:**
   - el verde es acento, «ok» y el rol «Operador» (`_macros.html:17`, `base.html:49`);
   - en el tablero, falla y advertencia usan el mismo ícono y solo las separa el color (`home.html:14-15`);
   - el ícono de aviso es también el de la sección «Conocimiento».
8. **Dos grosores de borde que en oscuro son uno:** `line`, `line-soft` y `subtle` valen `#2a2e33`
   (`app.css:104,112,115`).

**Lo que cumple:**
- el tema sigue al sistema y no hay selector propio;
- no hay pesos finos;
- todo está en `rem`;
- nada destella;
- hay enlace para saltar al contenido;
- los diálogos son `showModal()` nativos, cierran con Esc y vuelven el foco en la ficha;
- la pestaña elegida tiene dos indicios;
- los íconos decorativos están ocultos para lectores de pantalla.

**Parcial:**
- La sección actual del menú se marca solo con el relleno, casi invisible en oscuro.
- El `h2` mide lo mismo que el cuerpo (14 px), y el texto más chico es de 12 px (172 usos).
- Hay textos largos sin tope de ancho.
- Las versiones se cortan al final y no en el medio.
- El indicador de htmx pasa de oculto a bloque y empuja el contenido, y las etiquetas que cambian («Subiendo…»)
  hacen saltar el ancho.
- No hay estado presionado (`active:`).
- Un aviso fijo arriba a la derecha puede tapar el foco.

## Los textos

**Un término por idea**, con conteos de apariciones/archivos:

| Familia | Conteo |
|---|---|
| modpack / pack | 217/51 frente a 106/33; mezclados en la misma pantalla |
| backup / respaldo | el diálogo de instalar y su «?» dicen uno cada uno |
| rollback / revertir / volver atrás | tres palabras para la misma acción |
| fijar / «pin» | «pin» aparece en lo visible |
| prueba / simulación | «build de prueba» es real, «simular instalación» no |
| actualizar / instalar | el ancla `#actualizar` y el título «Instalar» |
| importar / traer | el botón «Traer los mods» y la ayuda «Importar el servidor» |
| jar / archivo | el mismo objeto con dos nombres |
| quitar / borrar / descartar / desactivar | cuatro verbos; «desactivado» significa «solo cliente» |
| revisión / buscar actualizaciones | la misma acción con dos nombres |
| loader secundario / puente | el título de la sección y su contenido dicen uno cada uno |

**Jerga e inglés visible:**
- build 186/40, loader 27/13, jar, rollback, backup, slug, changelog, lock («congela ese lock»), worker, sha512,
  hash, Overrides e Issues;
- unos 33 mensajes de error en inglés que llegan al panel («This action requires the operator role», «Bundle '…'
  has no build»);
- el error de un trabajo se guarda como `TipoDeError: mensaje` (`services/jobs.py:162`);
- ids crudos («trabajo {id} · servidor {id}»);
- estados de Pterodactyl sin traducir.

**Errores:**
- De 108 mensajes, la mayoría solo dice qué falló («'x' no es un id de Modrinth» ×10, «Ese modpack no existe»).
- Sin paso siguiente: «{servicio} respondió con un error ({estado})», «No se pudo completar la acción.» y la página
  «Error 404.».
- Los de validación salen en el aviso de arriba a la derecha, no junto al campo.
- Buenos ejemplos: «Escanea el servidor antes de comparar», «El build N es una prueba: apruébalo primero.».

**Forma:**
- 18 rayas «—» como «nada» en plantillas, más prosa y Discord;
- 37 comillas rectas `'x'` en mensajes, contra «» en plantillas;
- el punto final, mezclado;
- etiquetas con mayúscula y sin ella («Recomendado» frente a «estable»);
- encabezados forzados a mayúsculas por CSS en 4 lugares.

**Registro:**
- no hay «usted» ni «nosotros»;
- hay infinitivos junto a imperativos («Traer del panel» frente a «búscalos… o agrégalos»);
- «requiere operador» como fragmento en minúscula, 10 veces.

**Un hecho por vistazo:**
- etiquetas con varios hechos («fijado 1.4.2 · servidor», «versión del pack, fuera de las etiquetas de Modrinth»);
- una fila de build con hasta 10 piezas;
- una fila de mod con hasta 7 etiquetas y 2 selects;
- el título de la comparación encadena unos 6 hechos por lado.

**Cero y plurales:**
- el cero como número («Por decidir 0», «(0)», «Mods agregados: 0», «hace 0 s»);
- seis maneras de decir «nada»;
- 29 plurales armados a mano;
- al menos 9 conteos sin singular («N mods de», «N archivos»).

**Medidas:**
- 21 fechas en UTC crudo (`%Y-%m-%d %H:%M`);
- los filtros de la auditoría dicen «(UTC)»;
- `ago` se queda en horas («hace 72 h»);
- solo los archivos locales tienen tamaños humanizados.

## Las interacciones

**Confirmaciones:** 7 `hx-confirm` (el confirm nativo del navegador, con botones en su idioma) y 9 diálogos.

| Dónde | Acción | ¿Se deshace? | Propuesta |
|---|---|---|---|
| `_mods.html:214`, `_problem.html:149` | quitar un mod | sí | deshacer |
| `_mods.html:237` | soltar un pin huérfano | sí | deshacer, como ya hace la fila |
| `_replacements.html:37` | borrar una regla (muestra el id crudo) | sí | deshacer |
| `_problem.html:155` | descartar una dependencia en todos los packs | sí, pero global | deshacer, o un verbo específico |
| `updates.html:47` | crear un build nuevo | solo agrega | sin confirmación |
| `_builds.html:95` | recomendar el último estable | sí | deshacer (la fila no confirma) |
| `_update.html:107` | rollback B | no | diálogo con verbo |
| instalar, rollback B tras A, ejecutar de verdad | escriben el nombre del servidor | no | se quedan |
| bajar de versión, cambiar de vía, puente, sugerencia | | | se quedan: acción peligrosa (d-7985ee-56a529) |

**Avisos:**
- los resultados van a una pila fija arriba a la derecha, lejos de lo que describen, desde 12 fuentes;
- 8 avisos de éxito solo informan;
- los 22 `ui.notice` en línea están bien puestos.

**Botones:**
- No empiezan con verbo: «.mrpack», «Todos al servidor», «Es este», «← {título}», y enlaces de navegación con
  forma de botón.
- Hay demasiados principales: cada resultado de búsqueda, cada fila del panel, tres en importar y 1 a 3 por tarjeta
  de problema.
- El destructivo es el más visible en reposo: un «Instalar build…» rojo junto a un «Simular instalación» secundario.
  Enter en el campo del nombre lo dispara.

**Controles:**
- 10 motivos de deshabilitado solo en `title`, invisibles al tocar;
- tres controles deshabilitados sin motivo;
- el filtro de trabajos recarga la página entera;
- ajustes sin recomendación: canales, el select de canal de la fila, la versión del loader y el loader por
  defecto.

**Progreso:**
- Lo bueno: la barra «N de M» con su descripción y la subida con porcentaje.
- Lo que falta:
  - no hay Cancelar en ningún trabajo;
  - el progreso aparece en 4 lugares a la vez;
  - hay 10 «Cargando…» genéricos.

**Estados vacíos:** unos 25, y unos 8 dan el paso siguiente. Faltan en «Todavía no hay servidores/modpacks/builds/notas.»,
«Ningún mod coincide con los filtros.» (sin «Limpiar») y «Nada que mostrar.».

**Las pantallas más densas:**
1. **La página de un modpack:** unas 8 secciones. Mods tiene búsqueda, agregar por id, la barra de resolución, 5
   pestañas, 7 filtros y filas cargadas. Builds tiene hasta 7 controles por fila.
2. **La página de un servidor:** 5 secciones, dos caminos de instalación, rollback A/B y una barra de 5 hechos.
3. **El diálogo de decidir un build.**
4. **La auditoría:** 5 filtros y el formulario del diagnóstico.
5. **«Marcar como sospechoso»:** 7 campos.

## Lo que ya se prueba y lo que se puede agregar

**Hoy:**
- `tests/test_web_style.py`: la paleta, los tokens, sin colores crudos, el contraste de `ink`, `ink-soft` y `muted`,
  y las licencias;
- `test_web_tables.py`, `test_web_help.py`, `test_web_base.py` y `test_web_loading.py`;
- el barrido (`scripts/visual_sweep.py`): 360, 768 y 1280 px, claro y oscuro, sin desborde, sin errores de consola
  ni de CSP, la posición del «?» y el foco de vuelta.

**Sin navegador** (pytest, estáticos):
- una matriz de contraste completa desde los tokens;
- `line` distinto de `line-soft` en cada tema;
- las preferencias de movimiento y contraste presentes;
- alto mínimo en los macros de controles;
- foco con token de 3:1 o más;
- como mucho uno o dos principales por página renderizada;
- `aria-label` que contiene el texto visible;
- la sección actual del menú con dos indicios;
- sin rayas;
- una lista de inglés prohibido y los 4xx en español;
- «» en vez de comillas rectas;
- botones que empiezan con verbo;
- `hx-confirm` solo en una lista de acciones irreversibles;
- etiquetas desde un diccionario y nunca un enum crudo;
- fechas y conteos por un solo filtro humanizador y un solo helper de plurales;
- todo `disabled` con motivo visible;
- un glosario que no deja aparecer los dos términos de una familia.

**Con el barrido** (Playwright):
- medir cada control bajo 44 × 44 a 360 px y la separación entre vecinos;
- el foco no tapado por los avisos;
- recorrer con Tab y medir el contorno del foco y su contraste;
- el corrimiento al cargar;
- capturas con movimiento reducido y colores forzados;
- texto al 200 %;
- el menú a 360 y 768;
- el contraste de los colores computados, con hover y transparencias.

**Revisión humana:**
- qué término gana en cada familia (los textos son del dueño);
- el tono y la calidad de cada explicación;
- la densidad;
- deshacer frente a confirmar en las acciones peligrosas;
- el aspecto.
