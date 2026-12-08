"""The stop hook warns and never blocks (`scripts/hooks/stop_warn.py`, the owner, 2026-12-08)."""
import importlib.util
import json
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("stop_warn", Path(__file__).parent.parent / "scripts/hooks/stop_warn.py")
assert SPEC and SPEC.loader
stop_warn = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stop_warn)


def test_a_block_becomes_a_warning():
    out = stop_warn.as_warning(json.dumps({"decision": "block", "reason": "delegates: 4 at once"}))
    assert json.loads(out) == {"systemMessage": "Aviso: delegates: 4 at once"}


def test_nothing_to_say_says_nothing():
    assert stop_warn.as_warning("") == "" and stop_warn.as_warning("  \n") == ""


def test_any_other_answer_passes_as_it_is():
    assert stop_warn.as_warning('{"systemMessage": "x"}') == '{"systemMessage": "x"}'
    assert stop_warn.as_warning("plain text") == "plain text"
