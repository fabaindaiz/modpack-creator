"""The CLI's HTTP client: httpx, with the transport injectable so the tests answer from the app itself
(tests/cli_harness.py).

- `Client.build` makes a request without the key: what `--dry-run` shows.
- `Client.send` adds `Authorization: Bearer <key>` and sends it once. It never retries (a lost answer does not say
  whether a write happened; retrying a read is `call`'s, which knows from the schema which is which) and never
  follows a redirect (the key would go with it). A request to any other scheme, host or port than the configured
  server is refused before the key is added: an absolute URL in a schema would otherwise win over the base URL.
- `Client.read` and `Client.chunks` read a streamed body; a connection that breaks meanwhile is the same error as one
  that never answered (exit code 9), never a traceback.
- `Client.request` builds, sends, and raises `CliError` for an answer that is not a success.

The key is in no repr and no message of this module."""
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

import httpx

from modpack_cli import __version__
from modpack_cli.config import Config, load
from modpack_cli.errors import CliError, Exit, from_response
from modpack_cli.output import Printer
from modpack_cli.schema import SchemaCache

USER_AGENT = f"modpack-cli/{__version__}"
# Connecting is quick or the server is down; an answer can take a while (a resolution asks Modrinth); an upload of
# up to 1 GiB is written in parts, each part against `write`.
TIMEOUT = httpx.Timeout(60.0, connect=10.0)


class Client:
    def __init__(self, config: Config, *, transport: httpx.BaseTransport | None = None,
                 timeout: httpx.Timeout = TIMEOUT) -> None:
        self.config = config
        self.timeout = timeout
        self._http = httpx.Client(base_url=config.require_url(), headers={"User-Agent": USER_AGENT},
                                  transport=transport, timeout=timeout, follow_redirects=False,
                                  # A proxy from the environment would carry the key; http goes only to localhost.
                                  trust_env=False)

    def __repr__(self) -> str:
        return f"Client({self.config.url!r})"

    def build(self, method: str, path: str, *, params: Any = None, json: Any = None, content: Any = None,
              files: Any = None, headers: dict[str, str] | None = None) -> httpx.Request:
        """The request as it would go, without the key."""
        return self._http.build_request(method, path, params=params, json=json, content=content, files=files,
                                        headers=headers)

    def send(self, request: httpx.Request, *, stream: bool = False) -> httpx.Response:
        """Send `request` once, with the key; any answer comes back, a success or not."""
        base = self._http.base_url
        if (request.url.scheme, request.url.host, request.url.port) != (base.scheme, base.host, base.port):
            raise CliError(Exit.USAGE, f"Refused to send the API key to {request.url.scheme}://{request.url.host}: "
                                       f"it goes only to {self.config.url}")
        request.headers["Authorization"] = f"Bearer {self.config.require_key()}"
        with self._transport_errors():
            return self._http.send(request, stream=stream)

    def read(self, response: httpx.Response) -> bytes:
        """A streamed body, whole."""
        with self._transport_errors():
            return response.read()

    def chunks(self, response: httpx.Response) -> Iterator[bytes]:
        """A streamed body, part by part."""
        with self._transport_errors():
            yield from response.iter_bytes()

    @contextmanager
    def _transport_errors(self) -> Iterator[None]:
        try:
            yield
        except httpx.TimeoutException:
            raise CliError(Exit.SERVER, f"{self.config.url} did not answer in time") from None
        except httpx.TransportError as error:
            # The error's own text names the host and the system's reason, never a header.
            raise CliError(Exit.SERVER, f"Cannot reach {self.config.url}: {type(error).__name__}") from None

    def request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        """Build and send; an answer that is not a success raises `CliError` with the API's body."""
        response = self.send(self.build(method, path, **kwargs))
        if not response.is_success:
            raise from_response(response)
        return response

    def close(self) -> None:
        self._http.close()


class Connection:
    """What a command needs to talk to the server. The configuration is read on first use, so a command that needs
    no server (`--help`) needs no configuration; the tests hand a ready `Config` and their transport."""

    def __init__(self, config: Config | None = None, *, transport: httpx.BaseTransport | None = None,
                 clock: Callable[[], float] = time.time,
                 sleep: Callable[[float], None] = time.sleep) -> None:
        self._config = config
        self._transport = transport
        self._client: Client | None = None
        self._schema: SchemaCache | None = None
        # What the schema's cache measures its hour with (`schema.py`).
        self.clock = clock
        # How a retry and a wait pause (`call.py`, `jobs.py`).
        self.sleep = sleep
        # How the running command writes, its errors included (`output.py`); a command with `--json` or `--fields`
        # sets its own with `output()`.
        self.printer = Printer()

    def output(self, *, force_json: bool = False, fields: str | None = None) -> Printer:
        self.printer = Printer(force_json=force_json, fields=fields)
        return self.printer

    @property
    def config(self) -> Config:
        if self._config is None:
            self._config = load()
        return self._config

    @property
    def client(self) -> Client:
        if self._client is None:
            self._client = Client(self.config, transport=self._transport)
        return self._client

    @property
    def schema(self) -> SchemaCache:
        if self._schema is None:
            self._schema = SchemaCache(self.client, self.config.require_url(), self.config.cache_dir, self.clock)
        return self._schema

    def close(self) -> None:
        if self._client is not None:
            self._client.close()
