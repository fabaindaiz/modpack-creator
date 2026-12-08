# modpack

The modpack-creator API from a terminal, for AI agents and people. The design is
`docs/superpowers/specs/2026-12-07-cli-design.md`; installing, configuring and the commands are written here as the
commands land (task 10 of `docs/superpowers/plans/2026-12-07-cli.md`).

## Install

```bash
uv tool install ./clients/modpack     # or: pipx install ./clients/modpack
```

## Configure

| Where | What |
|---|---|
| `MODPACK_URL` | the server, `https://…` (plain `http://` only to `localhost`) |
| `MODPACK_API_KEY_FILE` | a file that holds the API key; `chmod 600` it, or the CLI warns |
| `MODPACK_API_KEY` | the API key itself, when a file is not possible |
| `$XDG_CONFIG_HOME/modpack/config.toml` (or `~/.config/modpack/config.toml`) | `url` and `api_key_file`, never the key |

The environment wins over the file. The key is never a flag and never appears in any output.

## Exit codes

| Code | When |
|---|---|
| 0 | success |
| 1 | an error none of the codes below names |
| 2 | usage: a malformed command, parameter or body; destructive without `--yes` |
| 3 | 401: no API key, or the key does not authenticate |
| 4 | 403: the key does not reach it, or it is done in the panel only |
| 5 | 404 |
| 6 | 409: a conflict with the current state |
| 7 | 422 of the API |
| 8 | 429, after the retries of a read, or on a write |
| 9 | 5xx, an external service down, or the server unreachable |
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
