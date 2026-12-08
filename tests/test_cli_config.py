"""The CLI's configuration (task 3 of `docs/superpowers/plans/2026-12-07-cli.md`): the server from `MODPACK_URL` or
`url` in `config.toml`; the key from `MODPACK_API_KEY`, `MODPACK_API_KEY_FILE` or `api_key_file` in `config.toml`, in
that order (the environment wins over the file); `config.toml` under `XDG_CONFIG_HOME`, or `~/.config`. A key file
others can read gets one warning on stderr and is still used. Never a flag for the key, and the key never in any
message or repr."""
import os
from pathlib import Path

import pytest

from modpack_cli.config import Config, config_path, load
from modpack_cli.errors import CliError, Exit

KEY = "mpc_" + "K" * 43
OTHER_KEY = "mpc_" + "F" * 43
FILE_KEY = "mpc_" + "T" * 43


def key_file(directory: Path, secret: str, mode: int = 0o600, name: str = "key") -> Path:
    path = directory / name
    path.write_text(secret + "\n")
    path.chmod(mode)
    return path


def config_file(home: Path, text: str, xdg: Path | None = None) -> Path:
    path = (xdg or home / ".config") / "modpack" / "config.toml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def refused(env: dict[str, str]) -> CliError:
    with pytest.raises(CliError) as caught:
        load(env)
    return caught.value


def test_the_environment_alone(tmp_path: Path) -> None:
    config = load({"HOME": str(tmp_path), "MODPACK_URL": "https://modpacks.example/", "MODPACK_API_KEY": KEY})
    # The trailing slash goes: every path the CLI sends starts with one.
    assert (config.url, config.api_key) == ("https://modpacks.example", KEY)


def test_the_key_comes_from_the_variable_then_its_file_then_the_config_file(tmp_path: Path) -> None:
    config_file(tmp_path, f'url = "https://file.example"\napi_key_file = "{key_file(tmp_path, FILE_KEY, name="f")}"\n')
    env = {"HOME": str(tmp_path)}
    assert load(env).api_key == FILE_KEY
    env["MODPACK_API_KEY_FILE"] = str(key_file(tmp_path, OTHER_KEY, name="e"))
    assert load(env).api_key == OTHER_KEY
    env["MODPACK_API_KEY"] = KEY
    assert load(env).api_key == KEY
    # An empty variable is no variable.
    assert load({**env, "MODPACK_API_KEY": ""}).api_key == OTHER_KEY


def test_the_url_comes_from_the_variable_then_the_config_file(tmp_path: Path) -> None:
    config_file(tmp_path, 'url = "https://file.example"\n')
    assert load({"HOME": str(tmp_path)}).url == "https://file.example"
    assert load({"HOME": str(tmp_path), "MODPACK_URL": "https://env.example"}).url == "https://env.example"


def test_the_config_file_follows_xdg_config_home(tmp_path: Path) -> None:
    xdg = tmp_path / "xdg"
    assert config_path({"HOME": str(tmp_path)}) == tmp_path / ".config" / "modpack" / "config.toml"
    assert config_path({"HOME": str(tmp_path), "XDG_CONFIG_HOME": str(xdg)}) == xdg / "modpack" / "config.toml"
    config_file(tmp_path, 'url = "https://home.example"\n')
    config_file(tmp_path, 'url = "https://xdg.example"\n', xdg=xdg)
    assert load({"HOME": str(tmp_path), "XDG_CONFIG_HOME": str(xdg)}).url == "https://xdg.example"
    # A relative XDG_CONFIG_HOME is ignored, as the XDG Base Directory specification says.
    assert load({"HOME": str(tmp_path), "XDG_CONFIG_HOME": "relative"}).url == "https://home.example"


def test_a_tilde_in_api_key_file_is_the_home(tmp_path: Path) -> None:
    key_file(tmp_path, FILE_KEY)
    config_file(tmp_path, 'api_key_file = "~/key"\n')
    assert load({"HOME": str(tmp_path)}).api_key == FILE_KEY


def test_no_configuration_at_all_is_not_an_error_until_something_is_needed(tmp_path: Path) -> None:
    config = load({"HOME": str(tmp_path)})
    assert (config.url, config.api_key) == (None, None)
    with pytest.raises(CliError) as no_url:
        config.require_url()
    assert no_url.value.exit == Exit.USAGE and "MODPACK_URL" in no_url.value.message
    with pytest.raises(CliError) as no_key:
        config.require_key()
    assert no_key.value.exit == Exit.AUTH
    assert "MODPACK_API_KEY_FILE" in no_key.value.message and "MODPACK_API_KEY" in no_key.value.message


@pytest.mark.parametrize("mode", [0o644, 0o640, 0o604, 0o620])
def test_a_key_file_others_can_open_gets_one_warning_and_is_used(tmp_path: Path, mode: int,
                                                                   capsys: pytest.CaptureFixture[str]) -> None:
    path = key_file(tmp_path, KEY, mode=mode)
    config = load({"HOME": str(tmp_path), "MODPACK_API_KEY_FILE": str(path)})
    assert config.api_key == KEY
    captured = capsys.readouterr()
    assert captured.out == ""
    [warning] = captured.err.splitlines()
    assert str(path) in warning and "chmod 600" in warning and oct(mode)[2:] in warning
    assert KEY not in captured.err


@pytest.mark.parametrize("mode", [0o600, 0o400])
def test_a_private_key_file_gets_no_warning(tmp_path: Path, mode: int, capsys: pytest.CaptureFixture[str]) -> None:
    path = key_file(tmp_path, KEY, mode=mode)
    assert load({"HOME": str(tmp_path), "MODPACK_API_KEY_FILE": str(path)}).api_key == KEY
    assert capsys.readouterr().err == ""


def test_the_config_files_key_file_is_checked_too(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = key_file(tmp_path, KEY, mode=0o644)
    config_file(tmp_path, f'api_key_file = "{path}"\n')
    assert load({"HOME": str(tmp_path)}).api_key == KEY
    assert len(capsys.readouterr().err.splitlines()) == 1


def test_a_key_file_that_cannot_be_read_names_the_file(tmp_path: Path) -> None:
    error = refused({"HOME": str(tmp_path), "MODPACK_API_KEY_FILE": str(tmp_path / "missing")})
    assert error.exit == Exit.AUTH and str(tmp_path / "missing") in error.message


def test_an_empty_key_file_is_no_key(tmp_path: Path) -> None:
    path = key_file(tmp_path, "")
    error = refused({"HOME": str(tmp_path), "MODPACK_API_KEY_FILE": str(path)})
    assert error.exit == Exit.AUTH and str(path) in error.message


@pytest.mark.parametrize("bad", [KEY + " x", KEY[:10] + "\n" + KEY[10:], KEY + "\x00", "clé" + KEY])
def test_a_key_with_characters_no_key_has_is_refused_without_echoing_it(tmp_path: Path, bad: str) -> None:
    for env in ({"MODPACK_API_KEY": bad},
                {"MODPACK_API_KEY_FILE": str(key_file(tmp_path, bad))}):
        error = refused({"HOME": str(tmp_path), **env})
        assert error.exit == Exit.AUTH
        assert KEY[:10] not in error.message and KEY[10:] not in error.message
        assert error.body is None


def test_the_key_is_not_in_the_configs_repr(tmp_path: Path) -> None:
    config = load({"HOME": str(tmp_path), "MODPACK_URL": "https://x.example", "MODPACK_API_KEY": KEY})
    assert KEY not in repr(config) and KEY not in str(config)
    assert KEY not in repr(Config(url="https://x.example", api_key=KEY))


def test_a_setting_the_file_does_not_take_is_refused_without_its_value(tmp_path: Path) -> None:
    """`api_key = "mpc_…"` is the mistake this catches: the key belongs in its own file, never in config.toml."""
    path = config_file(tmp_path, f'url = "https://x.example"\napi_key = "{KEY}"\n')
    error = refused({"HOME": str(tmp_path)})
    assert error.exit == Exit.USAGE
    assert "api_key" in error.message and str(path) in error.message and KEY not in error.message


@pytest.mark.parametrize("text", ['url = "https://x.example"\nurl = 1\n', "url = [", "url = 3\n",
                                  'api_key_file = 3\n'])
def test_a_malformed_config_file_is_a_usage_error_naming_it(tmp_path: Path, text: str) -> None:
    path = config_file(tmp_path, text)
    error = refused({"HOME": str(tmp_path)})
    assert error.exit == Exit.USAGE and str(path) in error.message


@pytest.mark.parametrize("url", ["modpacks.example", "ftp://modpacks.example", "http://modpacks.example",
                                 "http://192.168.1.10:8000", "https://"])
def test_a_url_the_key_should_not_travel_to_is_refused(tmp_path: Path, url: str) -> None:
    """Plain http only to this machine: anywhere else the key would cross the network in clear."""
    error = refused({"HOME": str(tmp_path), "MODPACK_URL": url, "MODPACK_API_KEY": KEY})
    assert error.exit == Exit.USAGE and "MODPACK_URL" in error.message and KEY not in error.message


@pytest.mark.parametrize("url", ["http://localhost:8000", "http://127.0.0.1:8000", "http://[::1]:8000",
                                 "https://modpacks.example:8443/base"])
def test_https_anywhere_and_http_to_this_machine(tmp_path: Path, url: str) -> None:
    assert load({"HOME": str(tmp_path), "MODPACK_URL": url}).url == url


def test_the_process_environment_is_the_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
    monkeypatch.setenv("MODPACK_URL", "https://proc.example")
    monkeypatch.setenv("MODPACK_API_KEY", KEY)
    monkeypatch.delenv("MODPACK_API_KEY_FILE", raising=False)
    assert load() == Config(url="https://proc.example", api_key=KEY, cache_dir=tmp_path / ".cache" / "modpack")
    assert os.environ["MODPACK_API_KEY"] == KEY  # read, never removed or changed
