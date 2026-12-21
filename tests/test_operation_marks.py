"""Each operation says, in machine form, who may call it, what it does to the state and what a key may not ask of it
(T7 of `docs/superpowers/plans/2026-12-07-api-ia-p2.md`; d-7985ee-1fb8db).

- `x-access`: `operator` (only a key marked as operator reaches it: the operator role, or an action closed to other
  keys), `any-key`, or the
  highest level a key needs, `read` or `edit`, with `x-areas` naming each area and its level.
- `x-safety`: `read-only`, `idempotent`, `creates`, `destructive`, `queues-job` or `writes`.
- `x-dangerous-for-key`: what of this operation answers 403 `dangerous_action` to any key.

They are hints in the vocabulary of MCP's `ToolAnnotations`: the server still decides every request. They are derived
from the same `KEY_METHODS` and `OPERATOR_METHODS` that decide, never written by hand, except the dangerous parts,
which `DANGEROUS_REQUESTS` (the inventory, run against the routes) keeps true."""
import re
from typing import Any

from tests.test_openapi import NEEDS, by_operation_id, route_contexts
from tests.test_routes_key_scopes import DANGEROUS_REQUESTS

ACCESS = {"operator", "any-key", "read", "edit"}
SAFETY = {"read-only", "idempotent", "creates", "destructive", "queues-job", "writes"}


def test_every_operation_has_the_three_marks():
    wrong: dict[str, Any] = {}
    for op_id, op in by_operation_id().items():
        access, safety = op.get("x-access"), op.get("x-safety")
        dangerous = op.get("x-dangerous-for-key")
        if access not in ACCESS or not safety or not set(safety) <= SAFETY or not isinstance(dangerous, list):
            wrong[op_id] = (access, safety, dangerous)
        elif (access in ("read", "edit")) != bool(op.get("x-areas")):
            wrong[op_id] = ("x-areas", op.get("x-areas"))
    assert wrong == {}


def test_x_access_says_what_the_needs_sentence_says():
    """The «Needs …» sentence, which tests/test_openapi.py keeps true against `KEY_METHODS`, and the mark agree."""
    wrong: dict[str, Any] = {}
    for op_id, op in by_operation_id().items():
        needs = NEEDS.findall(" ".join(op.get("description", "").split()))[0]
        access = op["x-access"]
        if "marked as operator" in needs:
            expected = "operator"
        elif "any API key" in needs:
            expected = "any-key"
        else:
            expected = "edit" if re.search(r"\bedit\b", needs) else "read"
        if access != expected:
            wrong[op_id] = (access, needs)
        for area, level in (op.get("x-areas") or {}).items():
            if area not in needs or level not in ("read", "edit"):
                wrong[op_id] = (op.get("x-areas"), needs)
    assert wrong == {}


def test_x_safety_follows_the_method_and_the_answer():
    wrong: dict[str, Any] = {}
    for path_method, op_id, op in operations_with_method():
        method = path_method
        safety = set(op["x-safety"])
        responses = set(op.get("responses", {}))
        if method == "get" and safety != {"read-only", "idempotent"}:
            wrong[op_id] = safety
        if method != "get" and "read-only" in safety:
            wrong[op_id] = safety
        if ("202" in responses) != ("queues-job" in safety):
            wrong[op_id] = safety
        if method == "delete" and "destructive" not in safety:
            wrong[op_id] = safety
        if method in ("put", "patch") and "idempotent" not in safety:
            wrong[op_id] = safety
        if "201" in responses and "creates" not in safety:
            wrong[op_id] = safety
    assert wrong == {}


# The PUTs that replace a whole collection, and can drop several items at once (d-7985ee-d9648d). Every other PUT
# sets one item: a pin, a rule, the recommended build, a server's link.
COLLECTION_PUTS = {"pack_replace"}


def test_a_put_that_replaces_a_whole_collection_is_destructive_and_one_that_sets_an_item_is_not():
    puts = {op_id: set(op["x-safety"]) for method, op_id, op in operations_with_method() if method == "put"}
    assert COLLECTION_PUTS <= set(puts)
    destructive = {op_id for op_id, safety in puts.items() if "destructive" in safety}
    assert destructive == COLLECTION_PUTS


def operations_with_method() -> list[tuple[str, str, dict[str, Any]]]:
    from tests.test_openapi import operations, schema

    return [(method, op["operationId"], op) for method, _, op in operations(schema())]


def operation_of(method: str, tail: str) -> str:
    """The operation a row of `DANGEROUS_REQUESTS` reaches: its method and the path after the pack."""
    from tests.test_openapi import operations, schema

    concrete = f"/v1/modpack/{{id}}{tail}"
    for op_method, path, op in operations(schema()):
        pattern = "^" + re.sub(r"\\\{[^/]+\\\}", "[^/]+", re.escape(path)) + "$"
        if op_method == method.lower() and re.match(pattern, concrete):
            return str(op["operationId"])
    raise AssertionError(f"no operation for {method} {tail}")


def test_x_dangerous_for_key_names_exactly_the_operations_the_inventory_refuses():
    refused = {operation_of(method, tail) for method, tail, _, _, _ in DANGEROUS_REQUESTS}
    marked = {op_id for op_id, op in by_operation_id().items() if op["x-dangerous-for-key"]}
    assert marked == refused


def test_a_panel_only_operation_stays_in_the_schema():
    """d-7985ee-1fb8db: an agent sees what is not for it, marked, rather than nothing."""
    ops = by_operation_id()
    assert ops["server_update_build"]["x-access"] == "operator"
    assert len(route_contexts()) == len(ops)


def test_an_endpoint_without_readable_source_gets_unknown_access_and_the_schema_still_builds():
    """Review of 2026-12-07: the marks read each endpoint's source; one without it (a lambda in an image of .pyc
    files) must not make `/openapi.json` a 500."""
    from fastapi import FastAPI

    from src.routers.v1.marks import add_marks

    app = FastAPI()
    endpoint = eval("lambda: None")  # no source file to read
    app.get("/v1/x", operation_id="x_get")(endpoint)
    schema = add_marks(app, app.openapi(), lambda route: route.operation_id or route.name)
    op = schema["paths"]["/v1/x"]["get"]
    assert op["x-access"] == "unknown" and op["x-safety"] == ["read-only", "idempotent"]
