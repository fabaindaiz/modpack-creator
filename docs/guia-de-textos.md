# Guía de textos

Cómo se escribe cada texto que lee una persona en el panel, y cada texto que lee un cliente de `/v1`. Reúne en un
solo lugar lo que estaba repartido entre la spec del rediseño (P9 a P12), el plan de F2 y los tests, y lo completa
con los patrones de los 202 textos que el dueño aprobó sin cambios el 2026-12-03 (d-7985ee-70ee61). Los ejemplos son
textos reales del panel.

Cuando esta guía y un test no coinciden, manda el test, y la guía se corrige en el mismo commit.

## 1. Para qué sirve un texto

Un texto existe para que la persona sepa **qué pasa** y **qué puede hacer**. Antes de escribirlo, responde tres
preguntas:

1. ¿Qué ve la persona aquí, y qué quiere hacer?
2. ¿Qué dato le falta para decidir?
3. ¿Cuál es el paso siguiente, y dónde está?

Si el texto no responde ninguna, sobra.

## 2. Reglas de base

Estas reglas son invariantes, y cada una tiene un test que la hace cumplir.

| Regla | Ejemplo | Lo hace cumplir |
|---|---|---|
| Un término por idea, del glosario (P9) | «modpack», nunca «pack»; «fijar», nunca «pin» | `GLOSSARY` de `tests/test_redesign_copy.py` |
| Sin inglés ni jerga visibles en el panel | «Escaneo», no «Scan» | `tests/test_redesign_copy.py` |
| Botones y enlaces en infinitivo (P11) | «Crear la clave», «Revocar» | `tests/test_redesign_copy.py` |
| Explicaciones y ayudas en imperativo tuteado (P11) | «Cópiala ahora: no se vuelve a mostrar.» | revisión |
| Mayúscula solo al inicio, también en insignias y encabezados (D12) | «Quién y cuándo» | `tests/test_redesign_copy.py` |
| Sin rayas («—», «–»); comillas «» | Clave «ci-script» | `tests/test_redesign_copy.py` |
| El cero tiene palabra; plurales con `ui.count` (P12) | «Sin builds», nunca «0 builds» | `tests/test_redesign_copy.py` |
| Fechas con `ui.when`; estados por diccionario | «hace 2 h», «Desviado» | `tests/test_redesign_copy.py` |
| Un texto corto no se parte en dos líneas | «servidores al día» baja entero | `tests/test_visual_round_wrapping.py`, el barrido |

## 3. Cada tipo de texto

### Etiqueta, título y encabezado de columna

Va un sustantivo, o de 2 a 5 palabras (P10). Si dos datos se leen juntos, van en una sola columna.

- «Prefijo», «Caduca», «Último uso», «Permisos».
- «Quién y cuándo» reemplaza a las columnas «Pedido por» y «Creado».

### Subtítulo de una sección

Una oración dice **para qué sirve** la sección, empezando por «Para que…» o por el resultado:

- «Para que un script o una herramienta de IA use la API del panel en tu nombre.»
- «Lo que necesita atención, servidores, builds y trabajos recientes.»

### Botón y enlace

Se escribe en infinitivo, con su objeto cuando no queda claro por el contexto. Un enlace que lleva a otra página
termina en «→».

- «Crear un modpack →», «Ver los builds →», «Escribir una regla →».
- «Crear la clave», «Ver todos los builds».

### Estado vacío

Lleva dos partes:
- una oración con **el dato preciso**: qué no hay, o desde cuándo;
- **el paso siguiente**, como enlace o botón.

Nunca es un genérico «No hay datos».

| Antes | Después |
|---|---|
| «Nada que comparar.» | «Ninguna diferencia con el build 3.» |
| «Todavía no se ha escaneado.» | «Nunca se ha escaneado.» |
| «Crear o importar uno» | «Crear uno →» · «Importar uno →» (un enlace por acción) |

Lo que falta en una fila («Sin detalles.») no es un estado vacío. Es un dato de esa fila y va en una línea, sin
bloque (d-7985ee-a119c2).

### Error

Tiene tres partes, sin culpa:

1. **Qué pasó**, nombrando las causas posibles si son pocas: «fue revocada, caducó o se borró».
2. **Qué no pasó**, cuando importa: «No se hizo nada.»
3. **Qué hacer**: «hazlo desde el panel», «borra una revocada o caducada para crear otra».

Ejemplos:

- «La clave de API que pidió este trabajo ya no vale: fue revocada, caducó o se borró, o las claves de API están
  apagadas. No se hizo nada.»
- «Tienes 10 claves, contando las revocadas y las caducadas: borra una revocada o caducada para crear otra.»
- «Elige Índigo, Verde, Violeta o Fucsia.» Un error de campo nombra las opciones válidas.

### Confirmación de una acción que no se deshace

Tiene cuatro piezas, en este orden:

1. **Un título** con el verbo y el objeto nombrado: «Revocar la clave «ci-script»».
2. **El efecto**, en concreto: «Deja de funcionar al instante: lo que la use recibe un error.»
3. **Si se puede deshacer**: «No se puede deshacer.»
4. **De quién es**, si no es de la persona: «Es de Ana.»

Una acción que no destruye dice qué conserva: «Sale de la lista y deja lugar para otra clave. La actividad conserva su
nombre.»

### Ayuda y aviso

- **Lo que se ve una sola vez** se dice en el momento: «Cópiala ahora: no se vuelve a mostrar.»
- **Un límite** dice la cifra y cómo salir de él.
- **Una opción recomendada** lleva «(recomendado)» junto a su nombre.
- **Un nombre técnico** (una variable de entorno, una cabecera) aparece solo donde lo lee quien administra, escrito
  como código: «quien lo administra las enciende con `API_KEYS`».
- **Una regla de seguridad** se dice como hecho, no como prohibición: «Una clave nunca es de operador ni escribe en un
  servidor.»

### Insignia

Va en una o dos palabras, con mayúscula solo al inicio. Hay dos clases (d-7985ee-e13f83):

- **De estado**, con círculo e ícono, dice cómo está algo: «Falla», «Aviso», «Por hacer», «Al día», «Activa»,
  «Revocada».
- **De dato**, un rectángulo gris sin punto, solo informa: «Vía Sinytra», «Fijado 0.6.2», «Cliente».

El color nunca va solo: cada estado lleva su ícono y su palabra. Para un lector de pantalla, el veredicto se dice
con palabras («funcionó», «falló», «con problemas», «sin probar»).

### Mensaje de resultado

Es corto, en participio y con el objeto: «Clave revocada.», «Clave borrada.»

## 4. Los dos puntos

Los dos puntos unen un hecho con su consecuencia o con lo que hay que hacer. Es el patrón más usado en los textos
aprobados:

- «Cópiala ahora: no se vuelve a mostrar.»
- «Una clave de API no puede hacer esto: hazlo desde el panel.»
- «Deja de funcionar al instante: lo que la use recibe un error.»

Se usan dos puntos, nunca raya ni paréntesis largo.

## 5. Textos de la API `/v1`, en inglés

El lector es un programa, o una IA que lo escribe (d-7985ee-9352c3, d-7985ee-2730aa). La API se lee en inglés de
punta a punta.

**Cada error** lleva dos campos: `detail` para personas, `code` estable para el código. El `detail` sigue el patrón
de §3: qué pasó y qué hacer.
- `"An API key cannot confirm a downgrade; do it in the panel."`, con `code` `dangerous_action`.

**El estándar de `/v1`** (el dueño, 2026-12-08, d-7985ee-5ceab4): los 57 grupos de textos de la prioridad 3 de «lista
para IA», aprobados sin cambios, fijan cómo se escribe todo texto de `/v1`. Es un estándar vivo: un texto nuevo lo
sigue, y una mejora que se encuentre se agrega aquí, con su ejemplo, para todos.

La idea de fondo: el lector no puede preguntar. Cada texto le dice lo que haría falta preguntar: qué es, cuándo falta,
qué pasa si repite, y qué hacer después.

**La descripción de cada operación**, en al menos tres frases (`tests/test_openapi.py`), dice:
- qué hace, y en qué orden devuelve una lista;
- el área y el nivel que pide la clave;
- qué no cambia, cuando importa: una lectura nunca escribe;
- en un POST, si se puede repetir, en su última frase (`x-safety`, `tests/test_openapi.py`):
  - «Safe to repeat: the same `key` sent twice is one note, answered again; a `key` another note holds is a 409.»
  - «Not safe to repeat: … once it ended asking again queues another build; after a lost answer, read `build_find` or
    the job first.» Un «no» siempre dice qué leer antes de volver a pedir.
- en una lista que crece, cómo seguir: «…by pages; while more remain, a `Link` header names the next page.»

**Una propiedad de una respuesta** tiene su descripción, de una frase (`tests/test_llm_docs.py`):
- qué es, con la unidad o el formato cuando no es obvio: «The document id, a 24-hex ObjectId.»
- cuándo es `null`, vacío o cero, y qué significa entonces: «The id of the API key it was done with; null when it was
  done in a session.» Un `null` sin explicar es la pregunta que el lector no puede hacer.
- cómo se lee junto con otra, cuando solo juntas dicen algo: «The person's id at that provider (OIDC `sub`); with
  `iss`, who it is.»
- lo que dura o cambia con el tiempo: «The worker that holds it while it runs, and the last one once it ended.»

**Un parámetro** se describe en una frase, con su efecto y su rango: «How many items, 1 to 200; when more remain, a
`Link` header names the next page.»

**Un error** nombra lo que falta o lo que choca, para que el siguiente paso sea obvio: un 403 `insufficient_scope` trae
el permiso exacto (`scope="modpacks:edit"`); un 409 nombra la entrada que ya ocupa el lugar.

**Un ejemplo de respuesta** usa valores que el esquema publicado acepta (`enum` incluidos), revisados por
`tests/test_openapi.py`, y datos verosímiles, no `string` ni `0`.

**`/llms.txt`** cuenta el flujo de trabajo, no repite el esquema: cómo paginar, qué no cambia dentro de `/v1`, cómo se
anuncia lo que se va, qué se puede repetir. Cada regla con un ejemplo literal, como `Deprecation: @1767225600`. Cada
`operationId` que nombra existe (`tests/test_openapi.py`).

## 6. Cómo entra un texto nuevo

1. **Propuesta.** Quien lo escribe sigue esta guía y lo marca como **«sin ver»** en su reporte, con su lugar y el
   texto que reemplaza.
2. **Revisión.** Antes de mezclar en `main`, los textos «sin ver» se juntan en una página por grupos. El dueño aprueba
   o cambia cada uno (d-7985ee-08db25).
3. **Su test.** Un test de plantilla que fija un texto se actualiza al texto aprobado. Ningún test se borra.

Un texto que el dueño escribió no se cambia sin preguntarle.
