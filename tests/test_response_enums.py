"""The fields of a response that take one of a few values say which, as an `enum` (T9 of
`docs/superpowers/plans/2026-12-07-api-ia-p2.md`): an agent branches on them without guessing.

`Job.kind`, `AvailableUpdate.kind` and `ModRow.native` validate their values. `AuditEvent.action` gives its enum only
in the schema: the audit log keeps forever what it wrote, an action no longer written included (`bundle.import`), and a
stored value outside a strict type would break reading the log. Its enum is every action the code writes plus the
retired ones, and the test below keeps it so. `ModRow.native` keeps its Spanish values: they are data
(d-7985ee-de70c6)."""
import ast
from pathlib import Path
from typing import Any

from tests.test_openapi import schema

ROOT = Path(__file__).resolve().parents[1]


def components() -> dict[str, Any]:
    found: dict[str, Any] = schema()["components"]["schemas"]
    return found


def literals(node: ast.expr) -> set[str]:
    """A string literal, or both of `"a" if x else "b"`."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return {node.value}
    if isinstance(node, ast.IfExp):
        return literals(node.body) | literals(node.orelse)
    return set()


def literal_calls(function: str, position: int) -> set[str]:
    """The string literals passed at `position` to every call of a method named `function` in src."""
    found: set[str] = set()
    for path in (ROOT / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == function
                    and len(node.args) > position):
                found |= literals(node.args[position])
    return found


def test_job_kind_is_the_enum_of_every_kind_the_code_queues():
    from src.model.jobs import JOB_KINDS

    assert literal_calls("enqueue", 0) == set(JOB_KINDS)
    assert components()["Job"]["properties"]["kind"]["enum"] == list(JOB_KINDS)


def test_audit_action_is_the_enum_of_every_action_written_and_retired():
    from src.model.audit import AUDIT_ACTIONS, RETIRED_AUDIT_ACTIONS

    written = literal_calls("record", 1)
    assert written and written <= set(AUDIT_ACTIONS)
    assert set(AUDIT_ACTIONS) == written | set(RETIRED_AUDIT_ACTIONS)
    assert not written & set(RETIRED_AUDIT_ACTIONS)
    action = components()["AuditEvent"]["properties"]["action"]
    assert action["enum"] == list(AUDIT_ACTIONS)


def test_every_audit_action_has_its_label_in_the_panel():
    from src.model.audit import AUDIT_ACTIONS
    from src.web.audit_labels import ACTIONS

    # `note.unarchive` has had no label since it was written: the panel shows the raw action (in the roadmap).
    assert set(AUDIT_ACTIONS) - set(ACTIONS) <= {"bundle.import", "note.unarchive"}


def test_available_update_kind_is_an_enum():
    kind = components()["AvailableUpdate"]["properties"]["kind"]
    assert kind["enum"] == ["", "beta", "alpha", "leaves_beta"]


def test_mod_row_native_is_an_enum_or_null():
    native = components()["ModRow"]["properties"]["native"]
    values = {v for option in native.get("anyOf", [native]) for v in option.get("enum", [])}
    assert values == {"alcanza", "detrás", "otro canal"}
    assert {"type": "null"} in native.get("anyOf", [])


def test_an_update_check_stored_with_an_old_kind_still_reads():
    """Before T9 a release outside the pack's channels was stored as `kind: "release"` (review of 2026-12-07): it reads,
    as a plain update."""
    from src.model.modpack import AvailableUpdate

    update = AvailableUpdate.model_validate({"project_id": "P", "from_version": "1", "to_version": "2",
                                             "kind": "release"})
    assert update.kind == ""
