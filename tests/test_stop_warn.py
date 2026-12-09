"""The stop hook warns and never blocks (`scripts/hooks/stop_warn.py`, the owner, 2026-12-08)."""
import importlib.util
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

SPEC = importlib.util.spec_from_file_location("stop_warn", Path(__file__).parent.parent / "scripts/hooks/stop_warn.py")
assert SPEC and SPEC.loader
stop_warn = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stop_warn)


def test_a_block_becomes_a_warning():
    out = stop_warn.as_warning(json.dumps({"decision": "block", "reason": "delegates: 4 at once"}))
    assert json.loads(out) == {"systemMessage": "Aviso: delegates: 4 at once"}


def test_nothing_to_say_says_nothing():
    assert stop_warn.as_warning("") == "" and stop_warn.as_warning("  \n") == ""


def _run(monkeypatch: Any, effect: Callable[[dict[str, Any]], Any]) -> tuple[int, str]:
    """`main` with `bundle.py hook stop` replaced by `effect`, its printed output and exit status."""
    import io
    import subprocess
    import sys

    def fake_run(*args: Any, **kwargs: Any) -> Any:
        return effect(kwargs)

    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    monkeypatch.setattr(sys, "argv", ["stop_warn.py", "/nowhere"])
    printed = io.StringIO()
    monkeypatch.setattr(sys, "stdout", printed)
    return stop_warn.main(), printed.getvalue()


def test_checks_that_take_too_long_warn_in_a_line_and_the_stop_goes_on(monkeypatch):
    """The owner, 2026-12-09: the hook failed on its 55 s limit while the gate ran beside it, and stopped the
    session. Past its limit it says so in one line and lets the stop go on."""
    import subprocess

    def slow(kwargs: dict[str, Any]) -> Any:
        raise subprocess.TimeoutExpired(cmd="bundle.py", timeout=kwargs["timeout"])

    status, out = _run(monkeypatch, slow)
    assert status == 0
    assert "bundle.py close" in json.loads(out)["systemMessage"]


def test_checks_that_break_warn_and_the_stop_goes_on(monkeypatch):
    def broken(kwargs: dict[str, Any]) -> Any:
        raise OSError("no python")

    status, out = _run(monkeypatch, broken)
    assert status == 0 and "systemMessage" in json.loads(out)


def test_the_checks_get_a_short_limit(monkeypatch):
    """Short enough that a stop never waits long: the hook has no host limit of its own (d-7985ee-d9939f)."""
    import subprocess

    seen: dict[str, Any] = {}

    def quick(kwargs: dict[str, Any]) -> Any:
        seen.update(kwargs)
        return subprocess.CompletedProcess(args=[], returncode=0, stdout="", stderr="")

    status, out = _run(monkeypatch, quick)
    assert status == 0 and out == ""
    assert seen["timeout"] <= 15


def test_any_other_answer_passes_as_it_is():
    assert stop_warn.as_warning('{"systemMessage": "x"}') == '{"systemMessage": "x"}'
    assert stop_warn.as_warning("plain text") == "plain text"


def test_a_block_answer_goes_through_main_as_a_warning(monkeypatch: Any) -> None:
    import subprocess

    def blocks(kwargs: dict[str, Any]) -> Any:
        return subprocess.CompletedProcess(args=[], returncode=0, stderr="",
                                           stdout=json.dumps({"decision": "block", "reason": "x"}))

    status, out = _run(monkeypatch, blocks)
    assert status == 0 and json.loads(out) == {"systemMessage": "Aviso: x"}


def test_an_answer_it_cannot_print_still_exits_0(monkeypatch: Any) -> None:
    """Review of 02947f8: the print was outside the try, and a stdout that cannot encode the answer exited 1."""
    import io
    import subprocess
    import sys

    def answers(kwargs: dict[str, Any]) -> Any:
        return subprocess.CompletedProcess(args=[], returncode=0, stderr="", stdout="ñ")

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: answers(k))
    monkeypatch.setattr(sys, "stdin", io.StringIO("{}"))
    monkeypatch.setattr(sys, "argv", ["stop_warn.py", "/nowhere"])
    monkeypatch.setattr(sys, "stdout", io.TextIOWrapper(io.BytesIO(), encoding="ascii"))
    assert stop_warn.main() == 0
