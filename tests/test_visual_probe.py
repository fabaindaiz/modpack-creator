"""The probe (scripts/visual-probe.sh): one page in one context. Its arguments are untrusted (the script runs outside
the sandbox), so they are checked, in Python, against the sweep's own lists before anything starts. Only the pure
parts are tested: the probe itself needs Docker and Chromium."""
import inspect
import sys
from pathlib import Path
from typing import Any

import scripts.visual_sweep as sweep

PROBE_SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "visual-probe.sh"
IDS = {key: f"id-{key}" for key in ("server", "server_new", "bundle", "pending", "empty", "job", "dryrun", "problems",
                                    "fix", "import_job", "downgrade", "bridged", "issue", "suspicion")}


def test_the_probe_takes_a_known_page_and_defaults_the_context() -> None:
    assert sweep.probe_args(["home"]) == ("home", "light-desktop-1280")
    assert sweep.DEFAULT_PROBE_CONTEXT in [context[0] for context in sweep.REDESIGN_CONTEXTS]


def test_the_probe_accepts_every_page_and_every_redesign_context() -> None:
    for page in sweep.pages(IDS):
        for context in sweep.REDESIGN_CONTEXTS:
            assert sweep.probe_args([page, context[0]]) == (page, context[0])


def test_the_probe_refuses_anything_that_is_not_an_exact_name() -> None:
    bad = ["", "../home", "home/..", "a/b", "..", "home;ls", "ho me", "$(id)", "`id`", "home\n", "HOME", "home ",
           "-x", "--demo", "*", "ho*", "home/../server"]
    for value in bad:
        for args in ([value], ["home", value]):
            try:
                sweep.probe_args(args)
            except ValueError as error:
                assert "válid" in str(error)  # it lists the valid names
            else:
                raise AssertionError(f"{args!r} passed")


def test_the_probe_refuses_a_wrong_number_of_arguments() -> None:
    for args in ([], ["home", "light-desktop-1280", "extra"]):
        try:
            sweep.probe_args(args)
        except ValueError:
            continue
        raise AssertionError(f"{args!r} passed")


def test_the_check_exits_2_and_starts_nothing(monkeypatch: Any, capsys: Any) -> None:
    monkeypatch.setattr(sys, "argv", ["visual_sweep.py", "--probe-check", "$(id)"])
    assert sweep.main() == 2
    assert "home" in capsys.readouterr().err
    monkeypatch.setattr(sys, "argv", ["visual_sweep.py", "--probe-check", "home"])
    assert sweep.main() == 0


def test_the_probe_script_validates_before_it_starts_anything_and_cleans_up() -> None:
    text = PROBE_SCRIPT.read_text()
    assert text.index("--probe-check") < text.index("npm run build") < text.index("docker run") < text.index('--probe "')
    assert 'mktemp -d "${TMPDIR:-/tmp}/visual-probe.XXXXXX"' in text
    assert text.rstrip().splitlines()[-2:] == ['echo "$out"', 'exit "$status"']
    assert "trap cleanup EXIT" in text and "docker stop" in text
    assert '"$@"' in text and "$1" not in text and "$2" not in text and "eval " not in text.replace("--eval ", "")


def test_the_probe_script_is_executable() -> None:
    assert PROBE_SCRIPT.stat().st_mode & 0o111


def test_the_probe_filters_check_redesign_without_changing_the_default() -> None:
    params = inspect.signature(sweep.check_redesign).parameters
    assert params["only_page"].default is None and params["only_context"].default is None
