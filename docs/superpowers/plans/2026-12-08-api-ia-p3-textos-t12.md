# Textos aprobados de T12

**Aprobados sin cambios por el dueño el 2026-12-08 (d-7985ee-5ceab4).**

Plan `2026-12-08-api-ia-p3.md`, carril A (T12, la paginación). Cada texto entra «sin ver» (d-7985ee-47cbd1): el dueño
lo aprueba o lo cambia en la página de textos al final de la corrida. Van en inglés, como todo `/v1` y el CLI.

## Los parámetros (`src/routers/v1/params.py`)

- `limit`: «How many items, 1 to 200; when more remain, a `Link` header names the next page.»
- `before`: «The `_id` of the last item read; the page starts after it.»

## `knowledge_find` (`src/routers/v1/knowledge.py`), reemplaza «20 at a time; the next page is `before` and `before_id` of the last entry read»

- «The knowledge base, newest created first, by pages, optionally of one mod, status or Minecraft version; while more
  remain, a `Link` header names the next page.»

## `/llms.txt` (`src/web/llms.md`): la sección `## Pagination` reemplaza a `## Lists`

«Every list that grows is read by pages: [bundle_find], [build_find], [note_find], [knowledge_find] and
[modrinth_project_find]. The body is still a JSON list, newest first. `limit` takes 1 to 200 items, 100 by default.
When more remain, the answer carries `Link: </v1/...?limit=100&before=...>; rel="next"`: request that URL, which keeps
your other parameters, until an answer comes without `Link`. `before` is the `_id` of the last item read.
[bundle_audit] takes the same `limit` and `before`, 50 by default, and has no `Link`: its page is shorter than `limit`
only at the end. The other lists are small and answer whole.»

## El CLI (`clients/modpack/`)

- Ayuda de `call`: «Call any operation of the API by its operationId. A list answers one page, as the server sends it:
  pass before=<the last _id> for the next one (the shortcuts, such as `modpack modpacks`, follow every page).»
- Ayuda de `modpacks`: «List every modpack the key reaches, following the pages to the last one.»
- Errores: «The next page of {path} is not on the same list: {url}» · «The next page of {path} names no new cursor:
  {url}» · «{operation_id} answered something that is not a list».
- README: la fila de `modpacks` dice «`bundle_find`, every page»; la lista de `call` suma «A list answers one page, as
  the server sends it (`limit` items, 100 by default). For the next page, pass `before=<the last _id>`.»; y una sección
  nueva `### Pages`: «A list that grows answers by pages, and while more remain the server sends a `Link` header with
  `rel="next"`. `modpack modpacks` follows it until the last page and prints every item at once. A `Link` to another
  server or another list, or one without a new cursor, ends the command with code 9 rather than be followed.»
