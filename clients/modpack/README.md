# modpack

The modpack-creator API from a terminal, for AI agents and people. Every command calls the API with your personal API
key, so it can do only what the key can; output is JSON when stdout is not a terminal. The design is
`docs/superpowers/specs/2026-12-07-cli-design.md`.

## Install

```bash
uv tool install ./clients/modpack     # or: pipx install ./clients/modpack
```

## Example: an agent's first steps

```bash
export MODPACK_URL=https://modpacks.example
export MODPACK_API_KEY_FILE=~/.config/modpack/key     # chmod 600
modpack guide                        # the flow to follow, and a page per operation
modpack modpacks --fields _id,name   # pick a modpack by its _id
modpack resolve <id> --wait          # resolve it; if the catalog lacks something, wait and resolve again
modpack add <id> sodium lithium      # add Modrinth projects, then resolve again
modpack build <id> --wait            # build it and wait for the job (exit 10 if it fails)
```

Before an operation you have not used, read it: `modpack describe <operationId>`.

## Commands

The operations of the API, by their `operationId`:

| Command | What it does |
|---|---|
| `modpack ops [--tag T]` | lists the operations, with `x-access` (who may call it) and `x-safety` (what it does) |
| `modpack describe <operationId>` | prints the operation's page: parameters, body, answers, errors, marks; on an older server without pages, its schema and a warning |
| `modpack call <operationId> [name=value ...]` | calls any operation (below) |
| `modpack guide` | prints the server's guide for agents, `/llms.txt` |
| `modpack schema [--tag T] [--operation ID]` | prints the OpenAPI schema, whole or cut (cut by the CLI when the server does not) |
| `modpack refresh` | downloads the schema and the guide again |
| `modpack help [--json]` | the help; with `--json`, every command and its arguments |

The shortcuts, for the usual flow:

| Command | Operations |
|---|---|
| `modpack modpacks` | `bundle_find`, every page |
| `modpack modpack <id>` | `bundle_get`, with every server the modpack is on (`server_find`) |
| `modpack mods <id>` | `mod_list` |
| `modpack resolve <id> [--wait] [--summary]` | `modpack_resolve`; with `--wait`, a 202 is followed and the modpack resolved again; with `--summary`, the problems, the mods waiting for a server decision, the dependencies left out with a notice and the suggestions by title (`mod_list`), and whether it is ready to build |
| `modpack add <id> <ref>...` | `project_add`; a ref may hold several, split by spaces or commas |
| `modpack build <id> [--wait]` | `build_create` |
| `modpack job <id> [--wait]` | `job_get` |
| `modpack error <request_id>` | `error_find` (a key marked as operator) |
| `modpack servers [--modpack <id>]` | `server_find`; with `--modpack`, every server that modpack is on |

### `call`

- `name=value` goes to the path or query parameter of that name; repeat a name for a list. A name the operation
  does not take is a usage error, before anything is sent.
- `--body '<json>'`, `--body @file.json`, or `--body -` to read it from stdin.
- `--file field=@path` uploads a file (multipart), never retried. `-o path` writes the answer to a file; a file
  answer is never written to a terminal.
- `--dry-run` prints the method, URL and body, without the key, and sends nothing.
- `--yes` runs an operation marked `destructive`; without it the CLI stops with code 2.
- An operation marked `operator` reaches only a key marked as operator; any other key gets 403 from the server (code
  4). A schema from before operator keys marks them `panel-only`: the CLI refuses those with code 4 without sending.
- A list answers one page, as the server sends it (`limit` items, 100 by default). For the next page, pass
  `before=<the last _id>`.

### Pages

A list that grows answers by pages, and while more remain the server sends a `Link` header with `rel="next"`.
`modpack modpacks` follows it until the last page and prints every item at once. A `Link` to another server or
another list, or one without a new cursor, ends the command with code 9 rather than be followed.

### Waiting for a job

A request that queues work answers 202 with a job. `--wait` (on `call`, `resolve` and `build`) and `modpack job
<id> --wait` read the job every 2 s until it is `done` or `failed`, for up to 600 s (`--timeout S`). A failed job
ends with code 10 and the timeout with 11; in JSON, the error carries the job's last state.

### Retries

A read (`x-safety` `read-only`) answered 429 waits what `Retry-After` says and tries again, three times at most. A
write is never sent twice: a lost answer does not say whether it happened.

## Output

- **JSON** when stdout is not a terminal, or with `--json`: the API's answer as it came.
- **For a person** in a terminal: a table for a list, `key: value` lines for an object. Colour only there, never with
  `NO_COLOR` set.
- `--fields a,b.c` keeps only those fields, dots for nesting, in both.
- **Errors go to stderr**: in JSON, the API's error body as it came (`{"detail", "code", …}`); the CLI's own errors as
  `{"detail", "code"}`, the code being the exit code's name (`usage`, `forbidden`, `job_failed`, `timeout`, …). In a
  terminal, `code: detail`.

## The schema in cache

`ops`, `describe`, `call` and the shortcuts read the server's schema from `$XDG_CACHE_HOME/modpack/` (or
`~/.cache/modpack/`), one file per server, kept for an hour. An operation the cache does not know makes the CLI
download the schema again before it fails; `modpack refresh` does it at once. The cache holds the schema and the
guide, never the key.

## `help --json`

There is no standard for this; the form is:

```json
{"name": "modpack", "help": "…", "exit_codes": {"0": "success", "…": "…"},
 "commands": [{"name": "call", "help": "…",
               "params": [{"name": "operation_id", "kind": "argument", "flags": [], "required": true,
                           "type": "str", "multiple": false, "default": null, "help": "…"}]}]}
```

`kind` is `argument` or `option`; `flags` are an option's spellings (`--body`, `-o`).

## Configure

| Where | What |
|---|---|
| `MODPACK_URL` | the server, `https://…` (plain `http://` only to `localhost`) |
| `MODPACK_API_KEY_FILE` | a file that holds the API key; `chmod 600` it, or the CLI warns |
| `MODPACK_API_KEY` | the API key itself, when a file is not possible |
| `$XDG_CONFIG_HOME/modpack/config.toml` (or `~/.config/modpack/config.toml`) | `url` and `api_key_file`, never the key |

The environment wins over the file. The key is never a flag and never appears in any output.

The key goes only to `MODPACK_URL`: never through a proxy from the environment, never after a redirect, never to
another host a schema or a `Location` names. The CLI ignores the proxy variables, `.netrc`, `SSL_CERT_FILE` and
`SSL_CERT_DIR` (httpx's `trust_env=False`): it trusts the system's and certifi's certificates only.

## Exit codes

| Code | When |
|---|---|
| 0 | success |
| 1 | an error none of the codes below names |
| 2 | usage: a malformed command, parameter or body; destructive without `--yes`; a 400 of the API |
| 3 | 401: no API key, or the key does not authenticate |
| 4 | 403: the key does not reach it, or it is done in the panel only |
| 5 | 404 |
| 6 | 409: a conflict with the current state |
| 7 | 422 of the API |
| 8 | 429, after the retries of a read, or on a write |
| 9 | 5xx, an external service down, the server unreachable, or a connection cut while answering |
| 10 | a job ended in `failed` |
| 11 | `--timeout` ran out waiting for a job |

## Dependencies

Typer and httpx, pinned exactly in `pyproject.toml` (d-7985ee-59220e), and what they bring. Each license was read on
2026-12-07 from the package's metadata on PyPI (the URL in the last column: `license_expression`, else `license`,
else the classifier). The version is the one installed in the gate's environment, next to the server's
`requirements.txt`; where the CLI installed alone resolves another one, it is given too. `tests/test_cli_package.py`
checks that every package the install brings is in this table at the version installed.

| Package | Version | License | Source |
|---|---|---|---|
| `typer` | 0.29.3 | MIT | https://pypi.org/pypi/typer/0.29.3/json |
| `httpx` | 0.29.0 | BSD-3-Clause | https://pypi.org/pypi/httpx/0.29.0/json |
| `rich` | 15.0.0 | MIT | https://pypi.org/pypi/rich/15.0.0/json |
| `pydantic` | 2.13.5 (alone: 2.14.4) | MIT | https://pypi.org/pypi/pydantic/2.13.5/json, https://pypi.org/pypi/pydantic/2.14.4/json |
| `pydantic-core` | 2.46.5 (alone: 2.50.5) | MIT | https://pypi.org/pypi/pydantic-core/2.46.5/json, https://pypi.org/pypi/pydantic-core/2.50.5/json |
| `annotated-types` | 0.8.0 | MIT | https://pypi.org/pypi/annotated-types/0.8.0/json |
| `typing-inspection` | 0.4.5 | MIT | https://pypi.org/pypi/typing-inspection/0.4.5/json |
| `typing-extensions` | 4.16.0 | PSF-2.0 | https://pypi.org/pypi/typing-extensions/4.16.0/json |
| `shellingham` | 1.5.4 | ISC | https://pypi.org/pypi/shellingham/1.5.4/json |
| `annotated-doc` | 0.0.7 | MIT | https://pypi.org/pypi/annotated-doc/0.0.7/json |
| `markdown-it-py` | 4.3.0 | MIT (classifier) | https://pypi.org/pypi/markdown-it-py/4.3.0/json |
| `mdurl` | 0.1.2 | MIT (classifier) | https://pypi.org/pypi/mdurl/0.1.2/json |
| `pygments` | 2.21.0 | BSD-2-Clause | https://pypi.org/pypi/pygments/2.21.0/json |
| `httpcore` | 1.0.9 | BSD-3-Clause | https://pypi.org/pypi/httpcore/1.0.9/json |
| `h11` | 0.16.0 | MIT | https://pypi.org/pypi/h11/0.16.0/json |
| `anyio` | 4.16.0 | MIT | https://pypi.org/pypi/anyio/4.16.0/json |
| `idna` | 3.21 | BSD-3-Clause | https://pypi.org/pypi/idna/3.21/json |
| `certifi` | 2026.11.20 | MPL-2.0 | https://pypi.org/pypi/certifi/2026.11.20/json |
| `colorama` | 0.4.6 (Windows only) | BSD (classifier) | https://pypi.org/pypi/colorama/0.4.6/json |

Notes:
- **certifi is MPL-2.0**, a file-level copyleft: using it unchanged, as here, asks nothing of this repository; a
  change to its own files would have to be published under MPL-2.0.
- **Typer 0.29.3 carries its own copy of Click** instead of depending on it: `typer/_click/`, «taken and adapted
  from Click 8.3.1» (its `__init__.py`), with Click's BSD-3-Clause license as `typer/_click/LICENSE.txt` (Copyright
  2014 Pallets) in the wheel. Click itself is not installed by the CLI (Typer's `requires_dist` names none), and the
  CLI never imports it (`tests/test_cli_package.py`); in the gate's environment it is there for the server's uvicorn.
- anyio 4.16.0 no longer depends on sniffio: it is not installed.
- **httpx, not httpx2.** The owner's decision names httpx; the server's `requirements.txt` has `httpx2` (Authlib and
  Starlette's `TestClient` use it). Both install side by side (different modules: `httpx`/`httpcore` and
  `httpx2`/`httpcore2`), and `tests/cli_harness.py` bridges the two.
