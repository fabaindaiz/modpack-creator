"""The CLI's transport and errors (task 3 of `docs/superpowers/plans/2026-12-07-cli.md`): a `Client` over httpx that
sends the key as `Authorization: Bearer`, names itself `modpack-cli/<version>`, never retries nor follows a redirect,
and turns an HTTP answer into the design's exit code (0 to 11) with the API's error body untouched. The key is in no
repr, no message and no request that is only built (what `--dry-run` shows).

Through `tests/cli_harness.py` the client answers real `/v1` routes of the app."""
from collections.abc import Iterator
from typing import Any

import httpx
import pytest

import modpack_cli
from modpack_cli.config import Config
from modpack_cli.errors import EXIT_CODES, CliError, Exit, exit_code, from_response
from modpack_cli.transport import TIMEOUT, USER_AGENT, Client, Connection
from src.exceptions import ERROR_CODES
from tests.cli_harness import (
    BUILD_JOB_A, BUILD_JOB_B, CATALOG_JOB_B, FAILED_ERROR, PACK_A, PACK_B, SERVER_OF_B, SERVERS_OF_A, UNKNOWN_PACK,
    Harness, build_harness,
)

KEY = "mpc_" + "K" * 43


@pytest.fixture
def harness(monkeypatch: pytest.MonkeyPatch) -> Iterator[Harness]:
    yield from build_harness(monkeypatch)


# The exit codes: the design's table, and the mapping from an answer.

def test_the_exit_codes_are_the_designs_table() -> None:
    assert [int(code) for code in Exit] == list(range(12))
    assert set(EXIT_CODES) == set(Exit) and all(EXIT_CODES.values())
    assert (Exit.OK, Exit.ERROR, Exit.USAGE, Exit.AUTH, Exit.FORBIDDEN, Exit.NOT_FOUND, Exit.CONFLICT, Exit.INVALID,
            Exit.RATE_LIMITED, Exit.SERVER, Exit.JOB_FAILED, Exit.TIMEOUT) == tuple(range(12))


@pytest.mark.parametrize(("status", "code", "expected"), [
    (200, None, Exit.OK), (201, None, Exit.OK), (202, None, Exit.OK), (204, None, Exit.OK),
    (400, "bad_request", Exit.USAGE),
    (401, "not_authenticated", Exit.AUTH), (401, "invalid_token", Exit.AUTH),
    (403, "forbidden", Exit.FORBIDDEN), (403, "insufficient_scope", Exit.FORBIDDEN),
    (403, "dangerous_action", Exit.FORBIDDEN), (403, "api_keys_disabled", Exit.FORBIDDEN),
    (403, "cross_origin", Exit.FORBIDDEN),
    (404, "not_found", Exit.NOT_FOUND),
    (409, "conflict", Exit.CONFLICT), (409, "build_blocked", Exit.CONFLICT), (409, "catalog_pending", Exit.CONFLICT),
    (409, "downgrade_refused", Exit.CONFLICT), (409, "key_active", Exit.CONFLICT),
    (422, "invalid_request", Exit.INVALID), (422, "unprocessable", Exit.INVALID),
    (429, "rate_limited", Exit.RATE_LIMITED), (429, "quota_exceeded", Exit.RATE_LIMITED),
    (429, "too_many_requests", Exit.RATE_LIMITED),
    (500, "internal_error", Exit.SERVER), (501, "not_implemented", Exit.SERVER), (502, "bad_gateway", Exit.SERVER),
    (503, "unavailable", Exit.SERVER), (504, "gateway_timeout", Exit.SERVER), (500, None, Exit.SERVER),
    # An external service that failed answers with its own status: a 404 or a 401 of Modrinth's is not ours.
    (404, "upstream_error", Exit.SERVER), (401, "upstream_error", Exit.SERVER), (502, "upstream_error", Exit.SERVER),
    (405, "method_not_allowed", Exit.ERROR), (408, "request_timeout", Exit.ERROR),
    (413, "content_too_large", Exit.ERROR), (418, None, Exit.ERROR), (303, None, Exit.ERROR),
])
def test_an_answer_maps_to_its_exit_code(status: int, code: str | None, expected: Exit) -> None:
    assert exit_code(status, code) == expected


@pytest.mark.server  # it reads the server's own list of codes
def test_every_code_the_api_answers_is_known_here() -> None:
    """The mapping reads the status, and `upstream_error` over it: a code the API adds is still mapped by its status,
    but it must be looked at here. The list is `src/exceptions.py`'s (`tests/test_error_data.py` keeps it true)."""
    from modpack_cli.errors import KNOWN_CODES

    assert set(KNOWN_CODES) == set(ERROR_CODES)


def answer(status: int, body: Any = None, *, text: str | None = None) -> httpx.Response:
    request = httpx.Request("GET", "https://x.example/v1/modpack")
    if text is not None:
        return httpx.Response(status, text=text, request=request)
    return httpx.Response(status, json=body, request=request)


def test_an_error_carries_the_apis_body_untouched() -> None:
    body = {"detail": "Too many requests for this API key: wait 3 s", "code": "rate_limited", "retry_after": 3,
            "nested": {"kept": [1, 2]}}
    error = from_response(answer(429, body))
    assert (error.exit, error.status, error.body) == (Exit.RATE_LIMITED, 429, body)
    assert error.message == "rate_limited: Too many requests for this API key: wait 3 s"


def test_a_validation_error_keeps_fastapis_list() -> None:
    body = {"detail": [{"loc": ["path", "id"], "msg": "String should match pattern", "type": "string_pattern"}],
            "code": "invalid_request"}
    error = from_response(answer(422, body))
    assert error.exit == Exit.INVALID and error.body == body
    assert error.message.startswith("invalid_request: ") and "String should match pattern" in error.message


@pytest.mark.parametrize("response", [answer(502, text="<html>Bad Gateway</html>"), answer(500, ["not", "a dict"]),
                                      answer(503, text="")])
def test_an_error_that_is_not_the_apis_says_its_status(response: httpx.Response) -> None:
    error = from_response(response)
    assert error.exit == Exit.SERVER and error.status == response.status_code
    assert str(response.status_code) in error.message
    assert error.body == (response.json() if response.text.startswith("[") else None)


# The client.

class Recorder(httpx.BaseTransport):
    """Answers every request with `status` and keeps them."""

    def __init__(self, status: int = 200, headers: dict[str, str] | None = None) -> None:
        self.status, self.headers = status, headers or {}
        self.requests: list[httpx.Request] = []

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return httpx.Response(self.status, headers=self.headers, json={"detail": "x", "code": "x"}, request=request)


class Unreachable(httpx.BaseTransport):
    def __init__(self, error: httpx.TransportError) -> None:
        self.error = error

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        raise self.error


def client(transport: httpx.BaseTransport, key: str | None = KEY) -> Client:
    return Client(Config(url="https://x.example", api_key=key), transport=transport)


def test_it_sends_the_key_as_a_bearer_and_names_itself() -> None:
    recorder = Recorder()
    client(recorder).request("GET", "/v1/modpack", params={"tag": "modpack"})
    [sent] = recorder.requests
    assert sent.headers["Authorization"] == f"Bearer {KEY}"
    assert sent.headers["User-Agent"] == USER_AGENT == f"modpack-cli/{modpack_cli.__version__}"
    assert str(sent.url) == "https://x.example/v1/modpack?tag=modpack"


def test_a_built_request_has_no_key_and_nothing_is_sent() -> None:
    """What `--dry-run` shows: the request as it would go, without its credential."""
    recorder = Recorder()
    the_client = client(recorder)
    built = the_client.build("POST", "/v1/modpack/x/project", json=["sodium"])
    assert "Authorization" not in built.headers and KEY not in repr(built) and KEY not in str(built.headers)
    assert recorder.requests == []
    assert KEY not in repr(the_client)


def test_without_a_key_nothing_is_sent() -> None:
    recorder = Recorder()
    with pytest.raises(CliError) as caught:
        client(recorder, key=None).request("GET", "/v1/modpack")
    assert caught.value.exit == Exit.AUTH and recorder.requests == []


def test_it_has_timeouts() -> None:
    the_client = client(Recorder())
    assert the_client.timeout == TIMEOUT
    assert TIMEOUT.connect is not None and TIMEOUT.read is not None
    assert Client(Config(url="https://x.example", api_key=KEY), transport=Recorder(),
                  timeout=httpx.Timeout(5.0)).timeout == httpx.Timeout(5.0)


@pytest.mark.parametrize("status", [500, 502, 503, 429])
@pytest.mark.parametrize("method", ["GET", "POST", "DELETE"])
def test_it_never_retries(status: int, method: str) -> None:
    """Retrying a read on 429 is `call`'s, with the schema in hand (task 5); the transport sends once."""
    recorder = Recorder(status, {"Retry-After": "1"})
    with pytest.raises(CliError):
        client(recorder).request(method, "/v1/modpack")
    assert len(recorder.requests) == 1


def test_it_never_follows_a_redirect() -> None:
    recorder = Recorder(303, {"Location": "https://elsewhere.example/v1/login"})
    response = client(recorder).send(client(recorder).build("GET", "/v1/modpack"))
    assert response.status_code == 303 and len(recorder.requests) == 1


@pytest.mark.parametrize("error", [httpx.ConnectError("[Errno 61] Connection refused"),
                                   httpx.ReadTimeout("timed out"), httpx.RemoteProtocolError("closed")])
def test_a_server_it_cannot_reach_is_exit_9_without_the_key(error: httpx.TransportError) -> None:
    with pytest.raises(CliError) as caught:
        client(Unreachable(error)).request("GET", "/v1/modpack")
    assert caught.value.exit == Exit.SERVER and caught.value.body is None
    assert "https://x.example" in caught.value.message and KEY not in caught.value.message


def test_an_error_answer_raises_and_send_does_not() -> None:
    the_client = client(Recorder(404))
    with pytest.raises(CliError) as caught:
        the_client.request("GET", "/v1/modpack/x")
    assert caught.value.exit == Exit.NOT_FOUND
    assert the_client.send(the_client.build("GET", "/v1/modpack/x")).status_code == 404


def test_the_connection_loads_its_configuration_only_when_asked(tmp_path: Any, monkeypatch: Any) -> None:
    """`modpack --help` needs no server: the configuration is read on the first request, not at start."""
    monkeypatch.setenv("HOME", str(tmp_path))
    for name in ("MODPACK_URL", "MODPACK_API_KEY", "MODPACK_API_KEY_FILE", "XDG_CONFIG_HOME", "XDG_CACHE_HOME"):
        monkeypatch.delenv(name, raising=False)
    connection = Connection()
    with pytest.raises(CliError) as caught:
        connection.client
    assert caught.value.exit == Exit.USAGE
    monkeypatch.setenv("MODPACK_URL", "https://x.example")
    monkeypatch.setenv("MODPACK_API_KEY", KEY)
    assert Connection().config == Config(url="https://x.example", api_key=KEY,
                                         cache_dir=tmp_path / ".cache" / "modpack")


# Through the harness: the real app.

def test_the_harness_answers_a_real_route_with_the_key(harness: Harness) -> None:
    response = harness.client.request("GET", "/v1/modpack")
    assert response.status_code == 200
    assert [b["_id"] for b in response.json()] == [PACK_B, PACK_A]  # newest first by _id
    [sent] = harness.transport.requests
    assert sent.headers["Authorization"] == f"Bearer {harness.key}"
    assert ("bundle_page", (None, 100)) in harness.modpacks.calls


def test_through_the_harness_a_bad_key_is_exit_3_with_the_apis_body(harness: Harness) -> None:
    for key in (KEY, harness.key + "x"):
        with pytest.raises(CliError) as caught:
            harness.connect(key).client.request("GET", "/v1/modpack")
        assert caught.value.exit == Exit.AUTH
        assert caught.value.body == {"detail": "Invalid API key", "code": "invalid_token"}
        assert key not in caught.value.message and harness.key not in caught.value.message


def test_through_the_harness_a_key_without_the_area_is_exit_4(harness: Harness) -> None:
    """The doubles keep the services' key rules (review of 2026-12-07): a key with only Servers cannot list modpacks,
    and the answer is the server's 403, not the double's list."""
    with pytest.raises(CliError) as caught:
        harness.connect(harness.narrow_key).client.request("GET", "/v1/modpack")
    assert caught.value.exit == Exit.FORBIDDEN and caught.value.body["code"] == "insufficient_scope"
    assert harness.connect(harness.narrow_key).client.request("GET", "/v1/server").status_code == 200


def test_through_the_harness_404_and_422(harness: Harness) -> None:
    with pytest.raises(CliError) as missing:
        harness.client.request("GET", f"/v1/modpack/{UNKNOWN_PACK}")
    assert missing.value.exit == Exit.NOT_FOUND and missing.value.body["code"] == "not_found"  # type: ignore[index]
    with pytest.raises(CliError) as malformed:
        harness.client.request("GET", "/v1/modpack/not-an-id")
    assert malformed.value.exit == Exit.INVALID
    assert malformed.value.body["code"] == "invalid_request"  # type: ignore[index]


def test_through_the_harness_one_modpack_and_its_mods(harness: Harness) -> None:
    assert harness.client.request("GET", f"/v1/modpack/{PACK_A}").json()["name"] == "Survival"
    mods = harness.client.request("GET", f"/v1/modpack/{PACK_A}/mods").json()
    assert mods["rows"] == [] and mods["stale"] is False


def test_through_the_harness_adding_a_project(harness: Harness) -> None:
    added = harness.client.request("POST", f"/v1/modpack/{PACK_A}/project", json=["sodium"]).json()
    assert [p["project_id"] for p in added] == ["AANobbMI", "sodium"]
    assert added[-1]["origin"] == "admin"


def follow(harness: Harness, location: str) -> list[dict[str, Any]]:
    seen: list[dict[str, Any]] = []
    while not seen or seen[-1]["status"] not in ("done", "failed"):
        seen.append(harness.client.request("GET", location).json())
    return seen


def test_through_the_harness_a_build_is_202_and_its_job_reaches_done(harness: Harness) -> None:
    queued = harness.client.request("POST", f"/v1/modpack/{PACK_A}/build")
    assert queued.status_code == 202 and queued.headers["Location"] == f"/v1/job/{BUILD_JOB_A}"
    assert queued.json()["status"] == "queued" and queued.json()["kind"] == "build_create"
    assert [j["status"] for j in follow(harness, queued.headers["Location"])] == ["running", "done"]


def test_through_the_harness_another_build_reaches_failed(harness: Harness) -> None:
    queued = harness.client.request("POST", f"/v1/modpack/{PACK_B}/build")
    assert queued.headers["Location"] == f"/v1/job/{BUILD_JOB_B}"
    final = follow(harness, queued.headers["Location"])[-1]
    assert (final["status"], final["error"]) == ("failed", FAILED_ERROR)


def test_through_the_harness_resolve_is_200_or_202_with_the_catalog_job(harness: Harness) -> None:
    resolved = harness.client.request("POST", f"/v1/modpack/{PACK_A}/resolve")
    assert resolved.status_code == 200 and resolved.json()["entries"] == []
    pending = harness.client.request("POST", f"/v1/modpack/{PACK_B}/resolve")
    assert pending.status_code == 202 and pending.headers["Location"] == f"/v1/job/{CATALOG_JOB_B}"
    assert pending.json()["kind"] == "catalog_refresh"
    follow(harness, pending.headers["Location"])
    assert harness.client.request("POST", f"/v1/modpack/{PACK_B}/resolve").status_code == 200


def test_through_the_harness_two_servers_share_a_modpack(harness: Harness) -> None:
    servers = harness.client.request("GET", "/v1/server").json()
    linked = {s["_id"]: s["bundle_id"] for s in servers}
    assert linked == {SERVERS_OF_A[0]: PACK_A, SERVERS_OF_A[1]: PACK_A, SERVER_OF_B: PACK_B}


def test_through_the_harness_an_unknown_job_is_404(harness: Harness) -> None:
    with pytest.raises(CliError) as caught:
        harness.client.request("GET", f"/v1/job/{'e' * 24}")
    assert caught.value.exit == Exit.NOT_FOUND


def test_it_ignores_proxy_settings_from_the_environment() -> None:
    """Review of 2026-12-07: with `HTTP_PROXY` set, a request to http://localhost would carry the key through the
    proxy in clear."""
    client = Client(Config(url="http://localhost:8000", api_key=KEY))
    assert client._http.trust_env is False
