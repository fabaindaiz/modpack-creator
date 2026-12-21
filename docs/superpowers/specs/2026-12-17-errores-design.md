# Errores que dicen qué pasó: diseño (2026-12-17)

Pedido del dueño: «que los errores expongan más información de qué ocurrió (stacktraces, mensajes, códigos de error)
y en general mejorar el debug». Decidido en d-7985ee-4a7337. Diseño aprobado por el dueño el 2026-12-17; falta
implementarlo.

## Intención

Hoy un error inesperado deja a ciegas a quien lo encuentra:
- **El usuario:** el panel dice «error del servidor» con un id de petición, y `/v1` devuelve un 500 genérico.
- **El operador:** el traceback existe, pero solo dentro del archivo de diagnóstico que se descarga entero.
- **Un trabajo que falla** (escaneo, actualización, importación): guarda una línea, `str(error)`, y pierde el tipo, la
  causa y la pila.

La meta es que un error diga de entrada qué pasó, y que el operador llegue a la causa desde el mismo error, sin
descargar nada.

## Metas, no metas y anti-metas

**Metas.**
- Todo error, del panel, de `/v1` o del CLI, trae a cualquier usuario una versión reducida.
- El operador ve la versión completa en la misma respuesta.
- Un trabajo que falló guarda lo mismo que una petición que falló.
- Un error pasado se busca por su id.

**No metas.**
- Cambiar los textos de los errores que ya existen.
- Un panel de errores con búsqueda y gráficos.
- Mandar errores a un servicio externo (Sentry o similar).

**Anti-metas.** Sería un fracaso aunque funcionara:
- que un secreto (token, clave de API, cookie, query string) aparezca en una respuesta o en lo guardado;
- que un usuario que no es operador vea un traceback o la respuesta cruda de Pterodactyl;
- que la respuesta de un error controlado cambie de forma para un cliente de `/v1` que ya la lee (`detail` y `code`
  siguen donde están).

## Restricciones

- **La redacción ya existe:** `redact`, `clip` y `clip_tail` en `src/library/diagnostics.py`. Todo texto nuevo pasa por
  ellas; no se escribe una segunda.
- **Quién es operador** lo dice el `Actor` (`actor.is_operator`), tanto en sesión como con clave de API. Una clave solo lo es si se marcó «De operador» y su dueño sigue en el grupo (d-7985ee-8c565a, d-7985ee-1488b6, d-7985ee-8333a3, agregado el 2026-12-21): hasta entonces ninguna clave lo era, y el CLI, que solo usa claves, no habría recibido `debug` ni podido usar `modpack error`. El manejador de
  errores tiene que obtenerlo de la petición sin volver a autenticar ni fallar de nuevo si la autenticación fue la que
  falló.
- **Los eventos** `DiagnosticEvent` (`src/model/diagnostics.py`) ya guardan `request_id`, `error_type`, `message` y
  `traceback` con TTL de `RETENTION_DAYS`. Se reutilizan; no hay colección nueva.
- **La respuesta de error de `/v1`** es `{detail, code, ...extra}` (`src/exceptions.py`). Los campos nuevos se agregan;
  ninguno se renombra.
- **Un texto nuevo del panel** sigue `docs/guia-de-textos.md` y entra «sin ver».
- **Una ruta nueva** de `/v1` o del panel pasa por el barrido de roles (`tests/test_routes_roles.py`), y su método de
  servicio tiene su fila en `## Acciones y roles`.

## Enfoques

1. **Elegido: dos niveles en la misma respuesta, con búsqueda por id.**
   - Cualquier usuario: el manejador arma la versión reducida.
   - Operador: le agrega un objeto `debug`.
   - Lo mismo se guarda como evento, y se consulta por `request_id`.
   - Costo: 1,5 a 2 sesiones.
2. **Solo búsqueda por id.** La respuesta trae el id y el operador consulta aparte. Es más simple, pero obliga a un paso
   más en cada error. Descartado porque el pedido es ver qué pasó de entrada.
3. **Traceback para todo usuario autenticado, o un interruptor `DEBUG_ERRORS`.** El dueño los descartó
   (d-7985ee-4a7337): un traceback puede nombrar rutas, ids y datos de otros packs.

## El diseño

### La versión reducida, para todo usuario

Todo error de `/v1` agrega a `detail` y `code`:
- `request_id`: el mismo de la cabecera `X-Request-ID`.
- `error_type`: el nombre de la clase de la excepción, solo en un 5xx inesperado (por ejemplo `ConnectionError`,
  `KeyError`). Un error controlado ya tiene su `code`.

Un 500 inesperado pasa a decir `detail: "Unexpected error: <tipo>"`, con `code: "internal_error"` y el `request_id`, en
lugar del cuerpo genérico de Starlette.

En el panel, el aviso de error del servidor muestra la frase, el tipo y el id, con un botón para copiar el id.

### La versión completa, solo para operadores

Si quien hizo la petición es operador, la respuesta agrega un objeto `debug` con:
- `traceback`: redactado y acotado, como en el diagnóstico.
- `causes`: la cadena de `__cause__` y `__context__`, cada una con su tipo y su mensaje redactado.
- Para un `UpstreamError`: `service`, `upstream_status` y `raw` (la respuesta cruda del servicio, ya saneada).
- `route` y `method`.

En el panel, el aviso agrega «Ver detalle», que despliega ese objeto. En el CLI, `--debug` o el modo JSON lo muestran
cuando viene.

### Los trabajos

Un trabajo que falla guarda, además del texto de hoy, `error_type`, `request_id` (el de la petición que lo creó, si lo
hay) y el traceback redactado. El evento `job` del diagnóstico ya los recibe.

El operador ve «Ver detalle» en la fila del trabajo fallido (`/jobs/{id}`), y quien no es operador ve el tipo y el
mensaje.

### Buscar un error pasado

- `GET /v1/diagnostics/errors/{request_id}`, solo para operadores: los eventos `error` y `job` con ese id.
- El CLI: `modpack error <request_id>`.
- El panel: un campo «Buscar un error por su id» en la página de actividad del operador.
- Un id que ya pasó su retención da 404 con un mensaje que lo dice.

### Lo que lo hace cumplir

Los tests del plan:
- Un no operador nunca recibe `debug`, ni en un 5xx inesperado, ni en un `UpstreamError`, ni en un trabajo.
- Un secreto sembrado en el mensaje de la excepción no aparece en ninguna respuesta ni en el evento.
- La forma `{detail, code}` de un error controlado no cambia: los tests de contrato de `/v1` existentes siguen en
  verde.
- La ruta nueva pasa el barrido de roles.

## Lo que queda para quien lo construya

- Cómo obtiene el manejador el `Actor` sin repetir la autenticación: por ejemplo, el middleware lo deja en
  `request.state` cuando ya lo resolvió.
- La forma exacta de `causes` y sus límites de tamaño, dentro de los de `MAX_MESSAGE` y `MAX_TRACEBACK`.
- Si `modpack error` reutiliza el formateo del modo JSON del CLI.
- Los textos nuevos del panel, que entran «sin ver».
