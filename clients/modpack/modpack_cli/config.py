"""Where the server is and which API key to send (docs/superpowers/specs/2026-12-07-cli-design.md, «Configuración y
credencial»).

- The server: `MODPACK_URL`, else `url` in the config file.
- The key: `MODPACK_API_KEY`, else the file `MODPACK_API_KEY_FILE` names, else the file `api_key_file` names in the
  config file. Never a flag: a flag stays in the shell's history and in the process list.
- The config file: `$XDG_CONFIG_HOME/modpack/config.toml`, or `~/.config/modpack/config.toml`. It takes `url` and
  `api_key_file` only; the key itself never goes in it.

The environment wins over the file. A key file other users can open gets one warning on stderr, and is used."""
import ipaddress
import os
import re
import stat
import sys
import tomllib
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from modpack_cli.errors import CliError, Exit

SETTINGS = ("url", "api_key_file")
# What an API key can hold: printable ASCII, no spaces. Anything else would be refused by the server or break the
# header, and an error of the HTTP library would print it.
KEY_SHAPE = re.compile(r"[!-~]+")
LOCAL_HOSTS = ("localhost",)


@dataclass(frozen=True)
class Config:
    url: str | None = None
    api_key: str | None = field(default=None, repr=False)
    # Where the schema is kept between runs (`schema.py`); None keeps it for this run only.
    cache_dir: Path | None = None

    def require_url(self) -> str:
        if self.url is None:
            raise CliError(Exit.USAGE, "No server: set MODPACK_URL, or url in the config file "
                                       "(~/.config/modpack/config.toml)")
        return self.url

    def require_key(self) -> str:
        if self.api_key is None:
            raise CliError(Exit.AUTH, "No API key: set MODPACK_API_KEY_FILE to a file that holds it (or "
                                      "MODPACK_API_KEY), or api_key_file in the config file")
        return self.api_key


def config_path(env: Mapping[str, str]) -> Path:
    """The config file: under `XDG_CONFIG_HOME`, else under `~/.config`."""
    return _xdg(env, "XDG_CONFIG_HOME", ".config") / "modpack" / "config.toml"


def cache_path(env: Mapping[str, str]) -> Path:
    """The schema's cache: under `XDG_CACHE_HOME`, else under `~/.cache`."""
    return _xdg(env, "XDG_CACHE_HOME", ".cache") / "modpack"


def _xdg(env: Mapping[str, str], variable: str, fallback: str) -> Path:
    """An XDG base directory: the variable when it is an absolute path (the XDG Base Directory specification ignores
    a relative one), else `fallback` under the home."""
    value = env.get(variable, "")
    return Path(value) if value and Path(value).is_absolute() else _home(env) / fallback


def load(env: Mapping[str, str] | None = None, *, warn: Callable[[str], None] | None = None) -> Config:
    """The configuration from `env` (the process's by default) and the config file. Raises `CliError` for a
    configuration that cannot be used; a missing server or key is not an error until a command needs it."""
    env = os.environ if env is None else env
    warn = warn or _warn
    settings = _read_settings(config_path(env), env)
    url = env.get("MODPACK_URL") or settings.get("url")
    if url is not None:
        url = _checked_url(url)
    api_key = None
    if env.get("MODPACK_API_KEY"):
        api_key = _checked_key(env["MODPACK_API_KEY"], "MODPACK_API_KEY")
    elif env.get("MODPACK_API_KEY_FILE"):
        api_key = _read_key_file(Path(_expand(env["MODPACK_API_KEY_FILE"], env)), warn)
    elif settings.get("api_key_file"):
        api_key = _read_key_file(Path(settings["api_key_file"]), warn)
    return Config(url=url, api_key=api_key, cache_dir=cache_path(env))


def _home(env: Mapping[str, str]) -> Path:
    return Path(env["HOME"]) if env.get("HOME") else Path.home()


def _expand(path: str, env: Mapping[str, str]) -> str:
    if path == "~" or path.startswith("~/"):
        return str(_home(env)) + path[1:]
    return path


def _read_settings(path: Path, env: Mapping[str, str]) -> dict[str, str]:
    try:
        text = path.read_text()
    except FileNotFoundError:
        return {}
    except OSError as error:
        raise CliError(Exit.USAGE, f"Cannot read the config file {path}: {error.strerror}") from None
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise CliError(Exit.USAGE, f"The config file {path} is not valid TOML: {error}") from None
    unknown = sorted(set(data) - set(SETTINGS))
    if unknown:
        # The name only, never the value: `api_key = "mpc_…"` is the mistake this catches.
        raise CliError(Exit.USAGE, f"The config file {path} has {', '.join(unknown)}, which it does not take: it "
                                   f"takes url and api_key_file (the key goes in its own file)")
    for name, value in data.items():
        if not isinstance(value, str):
            raise CliError(Exit.USAGE, f"In the config file {path}, {name} must be a string")
    return {name: _expand(value, env) if name == "api_key_file" else value for name, value in data.items()}


def _checked_url(url: str) -> str:
    """https anywhere; plain http only to this machine, where the key does not cross a network."""
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.hostname:
        return url.rstrip("/")
    if parts.scheme == "http" and parts.hostname and _is_local(parts.hostname):
        return url.rstrip("/")
    raise CliError(Exit.USAGE, "MODPACK_URL must be https://host (plain http only to localhost: the API key "
                               "would cross the network in clear)")


def _is_local(host: str) -> bool:
    if host in LOCAL_HOSTS:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def _checked_key(key: str, source: str) -> str:
    if not KEY_SHAPE.fullmatch(key):
        raise CliError(Exit.AUTH, f"The API key in {source} has characters no key has (spaces, control or "
                                  f"non-ASCII characters)")
    return key


def _read_key_file(path: Path, warn: Callable[[str], None]) -> str:
    try:
        mode = stat.S_IMODE(path.stat().st_mode)
        key = path.read_text().strip()
    except (OSError, UnicodeDecodeError) as error:
        reason = error.strerror if isinstance(error, OSError) else "not text"
        raise CliError(Exit.AUTH, f"Cannot read the API key file {path}: {reason}") from None
    if not key:
        raise CliError(Exit.AUTH, f"The API key file {path} is empty")
    if mode & 0o077:
        warn(f"warning: the API key file {path} can be opened by other users (mode {mode:o}); "
             f"run chmod 600 {path}")
    return _checked_key(key, str(path))


def _warn(message: str) -> None:
    print(message, file=sys.stderr)
