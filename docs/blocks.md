# Bloqueos

Cada restricción que encuentra un agente en este repositorio, con lo que la hace cumplir (plantilla del bundle,
`.agents/method/templates/blocks.md`, desde la 0.0.43). `bundle.py check-local` compara esta tabla con la
configuración: una fila `intended` que nombra una regla, un guardia o una variable que ninguna configuración tiene es
un aviso. La palabra de la tercera columna (`intended`, `accidental`) queda en inglés porque el chequeo la lee tal
cual.

El modo es el (b) del bundle: el sandbox encendido (`.claude/settings.json`) y el guardia conectado como hook de Bash
(d-7985ee-603731).

| Acción | Restricción, y dónde está | Tipo | Regla que sostiene | Qué la cumple si se levanta | Quién la instala |
|---|---|---|---|---|---|
| Un push forzado a `main`, un `--mirror`, borrar el `main` remoto | el guardia (guard hook, `bundle.py hook guard`) pregunta; ask `Bash(git push --force:*)` en la configuración del usuario | intended | un push forzado reescribe lo que otra máquina ya tiene (d-7985ee-603731) | la protección de rama del remoto | el dueño |
| Saltarse los hooks de git, descartar trabajo sin commit, borrar recursivamente fuera del repositorio | el guardia (guard hook) lo rechaza | intended | el trabajo sin commit y lo que está fuera del control de versiones no se recupera | — | — |
| Leer o editar `.env.yaml` | deny `Read(./.env.yaml)` y `Edit(./.env.yaml)` en `.claude/settings.json`; el `denyRead` del sandbox | intended | los secretos nunca los lee un agente (d-7985ee-57db37) | el `denyRead` del sandbox | el dueño |
| Subir algo desde el disco, o una descarga que va a una shell | el guardia (guard hook) | intended | ningún canal de salida para un secreto | la red filtrada del sandbox | — |
| Un comando que espera stdin (un heredoc a `cat`, `python -`) | `scripts/hooks/no_stdin.py`, hook de Bash | intended | un comando así colgó a un subagente dos veces (d-7985ee-cd52fa) | — | el dueño |
| Editar el bundle (`.agents/method`, `knowledge`, `tools`, `README.md`, `CHANGELOG.md`) | deny `Edit(./.agents/method/**)` y los demás en `.claude/settings.json` | intended | el bundle lo genera la home; una mejora es una propuesta | — | el dueño |
| `git push` | corre fuera del sandbox (`excludedCommands`: `git push *`), solo si el comando empieza así | accidental | el sandbox no deja leer la clave SSH ni salir a `github.com:22`. Solo `git push` sale: `git ls-remote` y `git fetch` siguen dentro y fallan, y eso no dice nada del push (el 2026-12-08 un agente lo dedujo sin probar y le pasó al dueño un push que podía correr él) | el guardia, para lo forzado | el dueño (hecho 2026-12-08) |
| Escribir en `.claude/skills/` (una versión nueva del bundle) | el sandbox, fijo del harness | accidental | protege las skills de una escritura de un comando | — | la mezcla la corre el dueño con `!` |
| Escribir en `.git/worktrees` y `.git/config` (quitar un worktree, borrar la sección de una rama) | el sandbox, fijo del harness | accidental | — | — | el dueño con `!` |
| Docker, podman, `scripts/test-mongo.sh`, `scripts/visual-sweep.sh`, `scripts/visual-probe.sh` | corren fuera del sandbox (`excludedCommands`), escritos tal cual | accidental | necesitan el socket de podman | — | el dueño |
