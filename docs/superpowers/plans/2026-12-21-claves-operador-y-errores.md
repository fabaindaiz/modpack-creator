# Plan: claves de operador y errores que dicen qué pasó

<!-- Plantilla del bundle (`.agents/method/templates/plan.md`). `bundle.py plan page` lee los títulos en inglés. -->

State on 2026-12-21: M1 hecho (K1 a K4, dos rondas de revisión) y E1 a E5 hechos; M2 en revisión en contexto limpio. Rama `feat/claves-y-errores`, desde `main` 0ad683e.

## The question now

**Lo próximo que el dueño puede probar: crear una clave marcada «De operador» e instalar un build con el CLI.**

1. **Claves de operador (M1)**: K1 a K4 del plan; unas 3,3 horas.
2. **Errores (M2)**: E1 a E5; unas 6,3 horas.

Note: los dos salen en el próximo parche (d-7985ee-8ff9cd). El corte y el despliegue son del dueño.

## Where we are

- **Decisiones:** en `main` 0ad683e. Diseño de errores: `docs/superpowers/specs/2026-12-17-errores-design.md`.
- **Código:** M1 en a5af43f..1c84587 (con los arreglos de la revisión, a0ead2d y 1c84587); M2 en d39bb62, 19cc4b1, 6cd4be1, 9d846b1 y 178641b.

## Device runs

| Version | What ran | Result | What it is |
|---|---|---|---|
| none | — | — | sin dispositivos: un servicio web; lo real (Pterodactyl, OIDC) no se prueba desde aquí |

## Milestones

- **M1** · una clave marcada «De operador» hace lo del operador por `/v1` y el CLI · done — K1 a K4; dos rondas de revisión.
- **M2** · un error dice tipo e id a todos, y el detalle al operador, en `/v1`, el panel, los trabajos y el CLI · running — E1 a E5 hechos; la revisión en curso.

## Running now

### Vía A · claves de operador

- K1, K2, K3, K4 · done
- → M1 · done

### Vía B · errores

- E1, E2, E3, E4, E5 · done; la revisión de M2 · running
- → M2

## The owner's

- [when you like] **Textos nuevos «sin ver»**: la casilla «De operador», la etiqueta «Operador», el aviso de error con
  tipo e id, «Copiar id», «Ver detalle», «Buscar un error por su id». No detienen nada: entran «sin ver»
  (d-7985ee-70ee61).
- [before the release] **Cortar el parche y desplegarlo**: el número y la etiqueta; ninguna tarea espera.

## Needs, risks and the fresh read

- **Needs from unmerged work:** none: todo parte de `main` 0ad683e.
- **Risks the review probes:**
  1. Una clave no marcada, o marcada de un dueño que ya no está en `OIDC_OPERATOR_GROUPS`, sigue sin llegar a nada de
     operador: los barridos de `tests/test_routes_key_scopes.py` corren con las dos.
  2. Quien no es operador nunca crea una clave marcada, ni por `/v1` ni por el panel.
  3. Una clave no marcada sigue recibiendo `dangerous_action`; la marcada recibe la 409 de confirmar, como el panel.
  4. Ningún no operador recibe `debug`; un secreto sembrado en la excepción no aparece en ninguna respuesta ni evento.
  5. La forma `{detail, code}` de un error controlado no cambia.
- **Spike:** none: lo que había que saber se leyó en el código (`Actor`, `scopes.py`, `RequestIdMiddleware`).
- **Fresh read:** none antes de empezar; cada hito cierra con una revisión en contexto limpio.

## Tasks: claves de operador (i-7985ee-fbe0d3)

| # | Task | State | Waits on | Milestone | Est. (min) | Actual (min) | Est. (ktok) | Actual (ktok) | Rounds |
|---|---|---|---|---|---|---|---|---|---|
| K1 | `ApiKey.operator`; `key_create(operator=)` la rechaza a quien no es operador; `Actor` deja pasar el operador con clave; `_actor_of` lo calcula con los grupos guardados y `OIDC_OPERATOR_GROUPS` (d-7985ee-1488b6, 8333a3) | done (a5af43f) | — | M1 | 60 | pending: b99b1b0..a5af43f | 150 | pending | — |
| K2 | `key_closed` deja pasar la clave de operador; `key_dangerous` y los caminos `is_key` de lo peligroso la tratan como al panel (d-7985ee-734fba, ac53bb) | done (d3be7db) | K1 | M1 | 60 | pending: b99b1b0..d3be7db | 150 | pending | — |
| K3 | `/v1` y el panel: el campo `operator` al crear, la casilla y la etiqueta («sin ver»); los barridos de rutas con clave marcada y sin marcar; OpenAPI, `llms.txt`, README del CLI | done (706568c) | K2 | M1 | 60 | pending: b99b1b0..706568c | 150 | pending | — |
| K4 | Documentos: celdas «Se cumple en» de las filas, d-7985ee-8b8143 enmendada, roadmap; revisión de M1 en contexto limpio | done (e3165f3; arreglos a0ead2d, 1c84587) | K3 | M1 | 20 | pending: e3165f3..1c84587 | 60 | pending | 2 |

## Tasks: errores que dicen qué pasó (i-7985ee-5ccf45)

| # | Task | State | Waits on | Milestone | Est. (min) | Actual (min) | Est. (ktok) | Actual (ktok) | Rounds |
|---|---|---|---|---|---|---|---|---|---|
| E1 | `/v1`: `request_id` en todo error; un 5xx inesperado como JSON con `error_type`; `debug` para el operador (traceback, causas, ruta, método, servicio externo); el `Actor` en `request.state` | done (d39bb62) | K1 | M2 | 90 | pending: d39bb62 | 250 | pending | — |
| E2 | Trabajos: `error_type`, `request_id` y traceback redactado al fallar; el evento `job` los lleva; quien no es operador no ve el traceback | done (19cc4b1) | E1 | M2 | 75 | pending: 1c84587..19cc4b1 | 200 | pending | — |
| E3 | Buscar por id: `DiagnosticsService.error_find`, `GET /v1/diagnostics/errors/{request_id}` (operador), 404 que dice la retención; barrido de roles | done (6cd4be1) | E1 | M2 | 75 | pending: 19cc4b1..6cd4be1 | 200 | pending | — |
| E4 | Panel: aviso con tipo, id y «Copiar id»; «Ver detalle» del operador; detalle del trabajo fallido; campo de búsqueda en Actividad («sin ver») | done (9d846b1) | E2, E3 | M2 | 75 | pending: 6cd4be1..9d846b1 | 200 | pending | — |
| E5 | CLI: muestra `debug` con `--debug` o JSON; `modpack error <id>`; revisión de M2 en contexto limpio | done (178641b) | E3 | M2 | 60 | pending: 9d846b1..178641b | 150 | pending | — |

Calibration: uncalibrated (`bundle.py plan calibrate` sobre los planes de `docs/superpowers/plans/`: ninguno tiene lo
real anotado junto a la estimación).

An unattended run writes an actual it may not yet record as `pending: <start>..<end>` (the task's first and
last commit, or the delegate's id), and asks the consents for all of them in its final message.
